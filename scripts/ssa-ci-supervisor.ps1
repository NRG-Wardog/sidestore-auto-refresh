<#
.SYNOPSIS
  Persistent SSA CI supervisor: watches the required workflows for one candidate,
  persists state, structures failures, and (optionally) drives a coding agent to
  fix them in an isolated worktree before re-qualifying.

.DESCRIPTION
  Runs independently of the interactive session. `Start` spawns a detached
  process so the supervisor keeps operating after the terminal closes.

  It never merges pull requests and never publishes a stable release. On full
  success it verifies the packaged IPA, preserves it in a DRAFT pre-release,
  updates the acceptance matrix in SSA_TASKS.md and publishes one marked
  evidence comment on the pull request.

.EXAMPLE
  ./scripts/ssa-ci-supervisor.ps1 -Action Start
  ./scripts/ssa-ci-supervisor.ps1 -Action Status
  ./scripts/ssa-ci-supervisor.ps1 -Action Stop
  ./scripts/ssa-ci-supervisor.ps1 -Action Resume
  ./scripts/ssa-ci-supervisor.ps1 -Action Deliver
#>
[CmdletBinding()]
param(
    [ValidateSet('Start', 'Run', 'Tick', 'Status', 'Stop', 'Resume', 'Deliver')]
    [string]$Action = 'Status',
    [string]$Repo = 'NRG-Wardog/sidestore-auto-refresh',
    [string]$Branch = 'fix/ssa-84-85-86',
    [string]$Root = '',
    [string]$StatePath,
    [string[]]$RequiredWorkflows = @(
        'Check current documentation',
        'Verify reusable custom integration contracts',
        'Validate current repository contracts',
        'Build and package pinned maintained graph (6.0.1 basis)'
    ),
    [int]$PollSeconds = 60,
    [int]$MaxCycles = 8,
    [int]$MaxRepeatedSignature = 3,
    [int]$MaxTicks = 0,
    [string]$AgentCommand = '',
    [string]$FocusedTestCommand = '',
    [string]$SyntheticRunsPath = '',
    [string]$SyntheticLogsDir = '',
    [string]$SyntheticCandidateSha = '',
    [switch]$AllowAgentInSynthetic,
    [string]$GhCommand = '',
    [string]$TasksPath = '',
    [string]$AcceptanceRecordPath = '',
    [int]$PullRequest = 87,
    [switch]$NoDelivery,
    [switch]$NoPreserve
)

$ErrorActionPreference = 'Stop'
if (-not $Root) { $Root = Split-Path -Parent (Resolve-Path -LiteralPath $MyInvocation.MyCommand.Path).Path }
if (-not $StatePath) { $StatePath = Join-Path $Root '.audit/supervisor/state.json' }
if (-not $TasksPath) { $TasksPath = Join-Path $Root 'SSA_TASKS.md' }
if (-not $AcceptanceRecordPath) { $AcceptanceRecordPath = Join-Path (Split-Path -Parent $StatePath) 'acceptance.json' }
$SupervisorDir = Split-Path -Parent $StatePath
$DeliveryMarker = '<!-- ssa-supervisor-delivery -->'
$MatrixStart = '<!-- ssa-supervisor-delivery:start -->'
$MatrixEnd = '<!-- ssa-supervisor-delivery:end -->'
$LogPath = Join-Path $SupervisorDir 'supervisor.log'
$ReportDir = Join-Path $SupervisorDir 'reports'
$MutexName = 'Global\SSA-CI-Supervisor-' + ($Repo -replace '[^A-Za-z0-9]', '-')

New-Item -ItemType Directory -Force -Path $SupervisorDir, $ReportDir | Out-Null

function Write-Log([string]$Message) {
    $line = '{0} {1}' -f (Get-Date).ToUniversalTime().ToString('o'), $Message
    Add-Content -Path $LogPath -Value $line -Encoding utf8
    Write-Host $line
}

function ConvertTo-Hashtable($Value) {
    if ($null -eq $Value) { return $null }
    if ($Value -is [System.Management.Automation.PSCustomObject]) {
        $result = @{}
        foreach ($property in $Value.PSObject.Properties) {
            $result[$property.Name] = ConvertTo-Hashtable $property.Value
        }
        return $result
    }
    if ($Value -is [System.Collections.IList]) {
        return ,@($Value | ForEach-Object { ConvertTo-Hashtable $_ })
    }
    return $Value
}

function Read-State {
    if (Test-Path $StatePath) {
        return ConvertTo-Hashtable (Get-Content -Raw -Path $StatePath | ConvertFrom-Json)
    }
    return @{
        schema = 'ssa-ci-supervisor-state-v1'
        repo = $Repo; branch = $Branch
        candidateSha = ''; componentPins = @{}; requiredWorkflows = @()
        workflows = @{}; phase = 'IDLE'; cycles = 0
        signatures = @{}; previousCandidates = @(); ipa = @{}
        acceptance = @{}; delivery = @{}
        stopRequested = $false; blockedReason = ''
        startedAt = (Get-Date).ToUniversalTime().ToString('o')
        updatedAt = (Get-Date).ToUniversalTime().ToString('o')
    }
}

function Save-State($State) {
    $State.updatedAt = (Get-Date).ToUniversalTime().ToString('o')
    $temp = "$StatePath.tmp"
    ($State | ConvertTo-Json -Depth 12) | Set-Content -Path $temp -Encoding utf8
    Move-Item -Force -Path $temp -Destination $StatePath
}

function Invoke-Gh {
    param([string[]]$GhArguments)
    $command = 'gh'
    if ($GhCommand) { $command = $GhCommand }
    $output = & $command @GhArguments 2>&1
    $code = $LASTEXITCODE
    if ($null -eq $code) { $code = 0 }
    if ($code -ne 0) {
        throw ("gh invocation failed ({0}): {1}" -f ($GhArguments -join ' '), (($output | Out-String).Trim()))
    }
    return [string]($output | Out-String)
}

function Get-RemoteHead {
    if ($SyntheticCandidateSha) { return $SyntheticCandidateSha }
    $out = git -C $Root ls-remote origin "refs/heads/$Branch" 2>$null
    if (-not $out) { return '' }
    return ($out -split '\s+')[0]
}

function Get-ComponentPins {
    $graph = Join-Path $Root 'ci/build/candidate-graph.json'
    if (-not (Test-Path $graph)) { return @{} }
    $value = Get-Content -Raw $graph | ConvertFrom-Json
    $pins = @{}
    foreach ($owner in $value.owners.PSObject.Properties) {
        $pins[$owner.Name] = $owner.Value[1]
    }
    return $pins
}

function Get-Runs {
    if ($SyntheticRunsPath) {
        if (-not (Test-Path $SyntheticRunsPath)) { throw "Synthetic runs file missing: $SyntheticRunsPath" }
        return @(Get-Content -Raw $SyntheticRunsPath | ConvertFrom-Json)
    }
    $raw = gh run list --repo $Repo --branch $Branch --limit 60 `
        --json databaseId,name,status,conclusion,headSha,createdAt,updatedAt
    return @($raw | ConvertFrom-Json)
}

function Get-FailedLog([int64]$RunId) {
    if ($SyntheticLogsDir) {
        $file = Join-Path $SyntheticLogsDir "$RunId.log"
        if (Test-Path $file) { return Get-Content -Raw $file }
        return ''
    }
    return (gh run view $RunId --repo $Repo --log-failed 2>$null | Out-String)
}

function Get-StructuredFailures([string]$Log) {
    $errors = [System.Collections.Generic.SortedSet[string]]::new()
    foreach ($pattern in @('(?:^|\s)error: [^\r\n]+', '^FAIL: [^\r\n]+', '^ERROR: [^\r\n]+',
                          'AssertionError: [^\r\n]+', 'ValueError: [^\r\n]+', 'Precondition failed: [^\r\n]+')) {
        foreach ($match in [regex]::Matches($Log, $pattern, 'Multiline')) {
            $line = $match.Value.Trim()
            if ($line.Length -gt 240) { $line = $line.Substring(0, 240) }
            [void]$errors.Add($line)
        }
    }
    return @($errors)
}

function Get-Signature([string[]]$Failures) {
    $normalized = $Failures | ForEach-Object {
        $_ -replace '[0-9a-fA-F]{8}-[0-9a-fA-F-]{20,}', '<uuid>' -replace '\d+', '<n>'
    } | Sort-Object -Unique
    $text = $normalized -join "`n"
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $hash = $sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($text))
    return (($hash | ForEach-Object { $_.ToString('x2') }) -join '')
}

function Invoke-AgentFix($State, $Report, [string]$CommandOverride = '') {
    $command = if ($CommandOverride) { $CommandOverride } else { $AgentCommand }
    if (-not $command) {
        foreach ($candidate in @('opencode', 'claude', 'codex')) {
            if (Get-Command $candidate -ErrorAction SilentlyContinue) { $command = $candidate; break }
        }
    }
    if (-not $command) {
        return @{ invoked = $false; reason = 'no authenticated agent CLI configured' }
    }
    $worktree = Join-Path $SupervisorDir "agent-worktree-$($State.candidateSha.Substring(0, 8))"
    $reportPath = $State.lastReport
    $prompt = "SSA CI repair. Read the failure report at $reportPath. Work only in $worktree (create it from the current candidate if absent). Fix the actionable failures, preserve all security, identity and integrity checks, run focused tests before pushing, and do not merge pull requests or publish releases. Report the exact files changed and the tests executed."
    $promptPath = Join-Path $SupervisorDir 'agent-prompt.txt'
    Set-Content -Path $promptPath -Value $prompt -Encoding utf8
    $logFile = Join-Path $SupervisorDir ("agent-{0}.log" -f (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmss'))
    $resolved = (Get-Command $command -ErrorAction SilentlyContinue)
    if (-not $resolved) { return @{ invoked = $false; reason = "agent command not found: $command" } }
    $engineArgs = switch ($resolved.Name) {
        'opencode.ps1' { @('run', $prompt, '--auto') }
        'claude.ps1' { @('-p', $prompt) }
        'codex.ps1' { @('exec', $prompt) }
        default { @('-p', $prompt) }
    }
    $file = $resolved.Source
    $arguments = $engineArgs
    if ($file -like '*.ps1') {
        $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $file) + $engineArgs
        $file = 'powershell'
    }
    # Start-Process joins an array with spaces without quoting, so quote each
    # argument that contains whitespace.
    $argumentLine = ($arguments | ForEach-Object {
        if ($_ -match '\s') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ }
    }) -join ' '
    try {
        $process = Start-Process -FilePath $file -ArgumentList $argumentLine `
            -WorkingDirectory $Root -RedirectStandardOutput $logFile -RedirectStandardError "$logFile.err" `
            -PassThru -WindowStyle Hidden
        if (-not $process.WaitForExit(1200000)) {
            $process.Kill()
            return @{ invoked = $false; reason = "agent timed out (${command})"; log = $logFile
                      command = $resolved.Name }
        }
        $stdoutBytes = if (Test-Path $logFile) { (Get-Item $logFile).Length } else { 0 }
        $stderrBytes = if (Test-Path "$logFile.err") { (Get-Item "$logFile.err").Length } else { 0 }
        return @{ invoked = $true; exitCode = $process.ExitCode; log = $logFile
                  command = $resolved.Name
                  stdoutBytes = $stdoutBytes; stderrBytes = $stderrBytes }
    } catch {
        return @{ invoked = $false; reason = $_.Exception.Message }
    }
}

function Step-Tick($State) {
    if ($State.stopRequested) { $State.phase = 'STOPPED'; return 'stop' }
    $head = Get-RemoteHead
    if (-not $head) { Write-Log 'no remote head observed'; return 'poll' }
    if ($State.candidateSha -and $State.candidateSha -ne $head) {
        $State.previousCandidates = @($State.previousCandidates + $State.candidateSha) | Select-Object -Last 10
        Write-Log "candidate advanced $($State.candidateSha.Substring(0,8)) -> $($head.Substring(0,8)); previous evidence retired"
        $State.signatures = @{}
    }
    $State.candidateSha = $head
    $State.componentPins = Get-ComponentPins
    $State.requiredWorkflows = $RequiredWorkflows
    $runs = Get-Runs
    $latest = @{}
    foreach ($run in $runs) {
        $name = $run.name
        if ($RequiredWorkflows -notcontains $name) { continue }
        if (-not $latest.ContainsKey($name) -or [string]$run.createdAt -gt [string]$latest[$name].createdAt) {
            $latest[$name] = $run
        }
    }
    $records = @{}
    $pending = 0; $failed = @(); $succeeded = 0; $stale = 0
    foreach ($name in $RequiredWorkflows) {
        $run = $latest[$name]
        if (-not $run) { $records[$name] = @{ status = 'absent' }; $pending++; continue }
        $isStale = $run.headSha -ne $State.candidateSha
        if ($isStale) { $stale++ }
        $records[$name] = @{
            id = $run.databaseId; headSha = $run.headSha; status = $run.status
            conclusion = $run.conclusion; stale = $isStale; updatedAt = $run.updatedAt
        }
        if ($isStale) { $pending++; continue }
        if ($run.status -ne 'completed') { $pending++; continue }
        if ($run.conclusion -eq 'success') { $succeeded++ }
        elseif ($run.conclusion -eq 'cancelled') { $pending++ }
        else { $failed += , @{ name = $name; id = $run.databaseId } }
    }
    $State.workflows = $records
    if ($pending -gt 0) {
        $State.phase = 'QUALIFYING'
        Write-Log "qualifying $($State.candidateSha.Substring(0,8)): pending=$pending stale=$stale succeeded=$succeeded failed=$($failed.Count)"
        return 'poll'
    }
    if ($failed.Count -eq 0) {
        $State.phase = 'QUALIFIED'
        Write-Log "all required workflows succeeded for $($State.candidateSha.Substring(0,8))"
        return 'qualified'
    }
    $State.phase = 'FAILED'
    $allFailures = @()
    foreach ($item in $failed) {
        $log = Get-FailedLog $item.id
        $logFile = Join-Path $SupervisorDir ("failed-{0}-{1}.log" -f $item.id, ($item.name -replace '[^A-Za-z0-9]', '_'))
        Set-Content -Path $logFile -Value $log -Encoding utf8
        $structured = Get-StructuredFailures $log
        $allFailures += $structured
        Write-Log "workflow failed: $($item.name) run=$($item.id) errors=$($structured.Count)"
    }
    $signature = Get-Signature $allFailures
    $count = 1
    if ($State.signatures.ContainsKey($signature)) { $count = [int]$State.signatures[$signature] + 1 }
    $State.signatures[$signature] = $count
    $reportPath = Join-Path $ReportDir ('{0}-{1}.md' -f $State.candidateSha.Substring(0, 8), $signature.Substring(0, 12))
    $report = "# CI failure report`n`nCandidate: $($State.candidateSha)`nSignature: $signature (seen $count time(s))`n`n" +
        (($allFailures | Sort-Object -Unique | ForEach-Object { "- ``$_``" }) -join "`n")
    Set-Content -Path $reportPath -Value $report -Encoding utf8
    $State.lastReport = $reportPath
    if ($count -ge $MaxRepeatedSignature) {
        $State.phase = 'BLOCKED'
        $State.blockedReason = "repeated failure signature $($signature.Substring(0,12)) after $count attempts; external decision required"
        Write-Log $State.blockedReason
        return 'blocked'
    }
    if ($State.cycles -ge $MaxCycles) {
        $State.phase = 'BLOCKED'
        $State.blockedReason = "maximum cycles ($MaxCycles) reached"
        return 'blocked'
    }
    if ($SyntheticRunsPath -and -not $AllowAgentInSynthetic) {
        Write-Log 'synthetic mode: agent invocation suppressed'
        return 'blocked'
    }
    $State.cycles = [int]$State.cycles + 1
    Write-Log "cycle $($State.cycles): invoking agent repair"
    $agent = Invoke-AgentFix $State $report
    if (-not $agent.invoked -or $agent.exitCode -ne 0) {
        # One bounded fallback per other authenticated agent CLI. The resolved
        # primary is excluded so a failed engine is never retried as fallback.
        $primaryCommand = if ($agent.command) { $agent.command } else { $AgentCommand }
        $primary = ($primaryCommand -replace '\.ps1$', '')
        foreach ($fallback in @('opencode', 'codex', 'claude')) {
            if ($fallback -eq $primary) { continue }
            if (-not (Get-Command $fallback -ErrorAction SilentlyContinue)) { continue }
            Write-Log "primary agent unsuccessful; trying $fallback"
            $agent = Invoke-AgentFix $State $report $fallback
            if ($agent.invoked -and $agent.exitCode -eq 0) { break }
        }
    }
    if (-not $agent.invoked) {
        $State.phase = 'BLOCKED'
        $State.blockedReason = "agent unavailable: $($agent.reason)"
        Write-Log $State.blockedReason
        return 'blocked'
    }
    if ($agent.exitCode -ne 0) {
        $State.phase = 'BLOCKED'
        $State.blockedReason = "agent exited $($agent.exitCode); inspect $($agent.log)"
        Write-Log $State.blockedReason
        return 'blocked'
    }
    Write-Log "agent completed exit=0 log=$($agent.log)"
    if ($FocusedTestCommand) {
        Write-Log "focused regression: $FocusedTestCommand"
        $focused = & powershell -NoProfile -Command $FocusedTestCommand 2>&1 | Out-String
        Set-Content -Path (Join-Path $SupervisorDir "focused-$($State.cycles).log") -Value $focused -Encoding utf8
        if ($LASTEXITCODE -ne 0) {
            $State.phase = 'BLOCKED'
            $State.blockedReason = 'focused regression failed after agent repair'
            return 'blocked'
        }
    } else {
        Write-Log 'no focused test command configured; qualification is not re-triggered automatically'
    }
    return 'poll'
}

function Invoke-RunLoop {
    $mutex = New-Object System.Threading.Mutex($false, $MutexName)
    if (-not $mutex.WaitOne(0)) {
        Write-Host 'another supervisor instance owns this repository'
        return 2
    }
    try {
        Write-Log "supervisor started pid=$PID repo=$Repo branch=$Branch"
        $state = Read-State
        $state.stopRequested = $false
        $ticks = 0
        while ($true) {
            $state = Read-State
            $outcome = Step-Tick $state
            Save-State $state
            if ($outcome -eq 'stop') { Write-Log 'stop requested'; return 0 }
            if ($outcome -eq 'blocked') { Write-Log 'blocked: ' + $state.blockedReason; return 3 }
            if ($outcome -eq 'qualified') {
                if (-not $SyntheticRunsPath) {
                    Complete-Qualification $state
                    Complete-Delivery $state
                    Save-State $state
                }
                return 0
            }
            $ticks++
            if ($MaxTicks -gt 0 -and $ticks -ge $MaxTicks) { Write-Log "max ticks reached ($MaxTicks)"; return 0 }
            Start-Sleep -Seconds $PollSeconds
        }
    } finally {
        $mutex.ReleaseMutex()
        $mutex.Dispose()
    }
}

function Complete-Qualification($State) {
    if ($NoPreserve) { Write-Log 'preservation disabled by flag'; return }
    $head = $State.candidateSha
    $runs = Get-Runs
    $native = $runs | Where-Object { $_.headSha -eq $head -and $_.name -like 'Build and package*' -and $_.conclusion -eq 'success' } |
        Sort-Object createdAt -Descending | Select-Object -First 1
    if (-not $native) { Write-Log 'no successful native run to preserve'; return }
    $download = Join-Path $SupervisorDir ("artifact-" + $head.Substring(0, 8))
    New-Item -ItemType Directory -Force -Path $download | Out-Null
    $artifacts = (Invoke-Gh @('api', "repos/$Repo/actions/runs/$($native.databaseId)/artifacts")) | ConvertFrom-Json
    $artifact = $artifacts.artifacts | Where-Object { $_.name -like 'experimental-issues*' } | Select-Object -First 1
    if (-not $artifact) { Write-Log 'experimental artifact not found'; return }
    Invoke-Gh @('run', 'download', [string]$native.databaseId, '--repo', $Repo, '--name', $artifact.name, '--dir', $download) | Out-Null
    $ipa = Get-ChildItem -Path $download -Filter '*.ipa' -Recurse | Select-Object -First 1
    if (-not $ipa) { Write-Log 'IPA missing from artifact'; return }
    $sums = Get-ChildItem -Path $download -Filter 'SHA256SUMS' -Recurse | Select-Object -First 1
    $actual = (Get-FileHash -Algorithm SHA256 -Path $ipa.FullName).Hash.ToLower()
    $expected = if ($sums) { ((Get-Content $sums.FullName | Select-Object -First 1) -split '\s+')[0].ToLower() } else { '' }
    $verified = $expected -and ($expected -eq $actual)
    $State.ipa = @{ verified = [bool]$verified; sha256 = $actual; bytes = $ipa.Length
                   artifact = $artifact.name; run = $native.databaseId; candidateSha = $head }
    Write-Log "IPA verified=$verified sha256=$actual"
    if (-not $verified) { return }
    $tag = 'ssa-supervisor-' + $head.Substring(0, 8)
    $readbackJson = ''
    try {
        $readbackJson = Invoke-Gh @('release', 'view', $tag, '--repo', $Repo, '--json', 'tagName,isDraft,isPrerelease,assets')
    } catch {
        $readbackJson = ''
    }
    if ($readbackJson.Trim()) {
        Write-Log "preservation: draft pre-release $tag already exists; verifying readback"
    } else {
        $releaseArguments = @('release', 'create', $tag, '--draft', '--prerelease', '--target', $head,
            '--repo', $Repo, '--title', "SSA experimental candidate $($head.Substring(0,8)) (supervisor)",
            '--notes', 'Experimental candidate preserved by the CI supervisor. Not a stable release.',
            $ipa.FullName)
        if ($sums) { $releaseArguments += $sums.FullName }
        $result = Invoke-Gh $releaseArguments
        Write-Log "preservation: $($result.Trim())"
        try {
            $readbackJson = Invoke-Gh @('release', 'view', $tag, '--repo', $Repo, '--json', 'tagName,isDraft,isPrerelease,assets')
        } catch {
            $readbackJson = ''
        }
    }
    $releaseVerified = $false
    if ($readbackJson.Trim()) {
        try {
            $readback = $readbackJson | ConvertFrom-Json
            $assetNames = @($readback.assets | ForEach-Object { $_.name })
            $releaseVerified = ($readback.tagName -eq $tag) -and [bool]$readback.isDraft -and [bool]$readback.isPrerelease `
                -and ($assetNames -contains $ipa.Name)
            if ($sums) { $releaseVerified = $releaseVerified -and ($assetNames -contains $sums.Name) }
        } catch {
            $releaseVerified = $false
        }
    }
    $State.ipa.release = $tag
    $State.ipa.releaseVerified = [bool]$releaseVerified
    Write-Log "preservation readback: tag=$tag verified=$releaseVerified"
}

function Get-DefaultDeliveryTasks {
    # The durable acceptance record may override every field. Defaults map the
    # T01-T10 matrix onto the SSA owner-acceptance domains; device evidence is
    # never inferred from CI.
    return @(
        @{ id = 'T01'; title = 'Physical installation and launch'; evidence = 'device' },
        @{ id = 'T02'; title = 'Pairing and account sign-in'; evidence = 'device' },
        @{ id = 'T03'; title = 'Manual refresh and per-app outcomes'; evidence = 'device' },
        @{ id = 'T04'; title = 'Refresh All with a deliberately failing app'; evidence = 'device' },
        @{ id = 'T05'; title = 'Interrupted refresh recovery and exact-run acknowledgment'; evidence = 'device' },
        @{ id = 'T06'; title = 'Preservation refresh (Spotify, PR #83 case)'; evidence = 'device' },
        @{ id = 'T07'; title = 'Background schedule, trigger and VPN readiness'; evidence = 'device' },
        @{ id = 'T08'; title = 'LiveContainer2/3 clone creation and launch'; evidence = 'device' },
        @{ id = 'T09'; title = 'Expiration advance after a verified refresh'; evidence = 'device' },
        @{ id = 'T10'; title = 'Diagnostic export and redaction'; evidence = 'device' }
    )
}

function Get-CiQualification($State) {
    $workflows = @()
    $missing = @()
    if (-not $State.candidateSha) { $missing += 'candidate SHA' }
    $required = @($State.requiredWorkflows)
    if ($required.Count -eq 0) { $missing += 'required workflow list' }
    foreach ($name in $required) {
        $run = $State.workflows[$name]
        if (-not $run) { $missing += "$name (absent)"; continue }
        $isStale = [bool]$run.stale
        $ok = (-not $isStale) -and ($run.status -eq 'completed') -and ($run.conclusion -eq 'success')
        $workflows += @{ name = $name; id = $run.id; conclusion = [string]$run.conclusion
                         stale = $isStale; ok = [bool]$ok }
        if (-not $ok) {
            $observed = "$($run.status)/$($run.conclusion)"
            if ($isStale) { $observed += ', stale' }
            $missing += "$name ($observed)"
        }
    }
    if (-not $State.componentPins -or $State.componentPins.Count -eq 0) { $missing += 'component pins' }
    return @{ qualified = ($missing.Count -eq 0); workflows = $workflows; missing = $missing }
}

function Get-IpaEvidence($State) {
    $ipa = $State.ipa
    $sha = ''
    $bytes = 0
    $verified = $false
    $release = ''
    $releaseVerified = $false
    $artifact = ''
    $run = ''
    if ($ipa) {
        if ($ipa.sha256) { $sha = ([string]$ipa.sha256).ToLower() }
        if ($ipa.bytes) { $bytes = [int64]$ipa.bytes }
        if ($ipa.artifact) { $artifact = [string]$ipa.artifact }
        if ($ipa.run) { $run = [string]$ipa.run }
        if ($ipa.release) { $release = [string]$ipa.release }
        if ($ipa.verified -eq $true) { $verified = $true }
        if ($ipa.releaseVerified -eq $true) { $releaseVerified = $true }
        # An IPA preserved for another candidate is not evidence for this one.
        if ($ipa.candidateSha -and $State.candidateSha -and ([string]$ipa.candidateSha -ne [string]$State.candidateSha)) {
            $verified = $false
        }
    }
    $verified = $verified -and ($sha -match '^[0-9a-f]{64}$') -and ($bytes -gt 0) -and [bool]$artifact
    $releaseVerified = $releaseVerified -and $verified -and [bool]$release
    return @{ verified = [bool]$verified; sha256 = $sha; bytes = $bytes; artifact = $artifact
              run = $run; release = $release; releaseVerified = [bool]$releaseVerified }
}

function Import-MatrixRecords([string]$Path) {
    $records = @{}
    if (-not (Test-Path $Path)) { return $records }
    $text = [IO.File]::ReadAllText($Path)
    $startIndex = $text.IndexOf($MatrixStart)
    $endIndex = $text.IndexOf($MatrixEnd)
    if ($startIndex -lt 0 -or $endIndex -le $startIndex) { return $records }
    $block = $text.Substring($startIndex, $endIndex - $startIndex)
    foreach ($line in ($block -split '\r?\n')) {
        if ($line -notmatch '^\|\s*(T\d+)\s*\|') { continue }
        $cells = [regex]::Split($line.Trim().Trim('|'), '(?<!\\)\|')
        if ($cells.Count -lt 4) { continue }
        $id = $cells[0].Trim()
        $statusText = $cells[2].Trim().ToLower()
        $status = 'NOT_ESTABLISHED'
        if ($statusText -eq 'verified') { $status = 'VERIFIED' }
        elseif ($statusText -eq 'implemented-pending-device') { $status = 'IMPLEMENTED_PENDING_DEVICE' }
        $records[$id] = @{
            id = $id
            title = $cells[1].Trim()
            status = $status
            provenance = ('preserved from the existing matrix block: ' + ($cells[3].Trim() -replace '\\\|', '|'))
        }
    }
    return $records
}

function Get-DeliveryRecord($State) {
    $tasks = @{}
    $source = 'none'
    if ($State.acceptance -and $State.acceptance.Count -gt 0) {
        $source = 'state.json'
        foreach ($key in $State.acceptance.Keys) {
            $tasks[$key] = ConvertTo-Hashtable $State.acceptance[$key]
        }
    }
    if ($AcceptanceRecordPath -and (Test-Path $AcceptanceRecordPath)) {
        $document = ConvertTo-Hashtable (Get-Content -Raw $AcceptanceRecordPath | ConvertFrom-Json)
        $source = $AcceptanceRecordPath
        $entries = @()
        if ($document.tasks) {
            if ($document.tasks -is [System.Collections.IDictionary]) {
                foreach ($key in $document.tasks.Keys) {
                    $entry = ConvertTo-Hashtable $document.tasks[$key]
                    if (-not $entry.ContainsKey('id')) { $entry.id = $key }
                    $entries += $entry
                }
            } else {
                foreach ($item in @($document.tasks)) {
                    $entries += (ConvertTo-Hashtable $item)
                }
            }
        }
        foreach ($entry in $entries) {
            $id = [string]$entry.id
            if (-not $id) { continue }
            if ($tasks.ContainsKey($id)) {
                $merged = $tasks[$id]
                foreach ($key in $entry.Keys) { $merged[$key] = $entry[$key] }
                $tasks[$id] = $merged
            } else {
                $tasks[$id] = $entry
            }
        }
    }
    return @{ tasks = $tasks; source = $source }
}

function Get-DeliveryTaskList($Record) {
    $catalog = @{}
    foreach ($task in (Get-DefaultDeliveryTasks)) { $catalog[$task.id] = $task }
    $ids = @(@($catalog.Keys) + @($Record.tasks.Keys) | Sort-Object -Unique)
    $result = @()
    foreach ($id in $ids) {
        $title = 'Recorded acceptance task'
        $evidence = 'device'
        if ($catalog.ContainsKey($id)) { $title = $catalog[$id].title; $evidence = $catalog[$id].evidence }
        $taskRecord = $Record.tasks[$id]
        if ($taskRecord) {
            if ($taskRecord.title) { $title = [string]$taskRecord.title }
            if ($taskRecord.evidence) { $evidence = [string]$taskRecord.evidence }
        }
        $result += @{ id = $id; title = $title; evidence = $evidence; record = $taskRecord }
    }
    return $result
}

function Get-TaskDeliveryStatus($Task, $Ci, $Ipa) {
    $record = $Task.record
    if ($record) {
        $raw = [string]$record.status
        $upper = $raw.ToUpperInvariant()
        $provenance = [string]$record.provenance
        if (-not $provenance) { $provenance = [string]$record.basis }
        $categories = ''
        if ($record.categories) { $categories = (@($record.categories) -join ', ') }
        $recordedAt = [string]$record.candidateSha
        $semantics = [string]$record.semantics
        if ($upper -eq 'VERIFIED' -or $upper -eq 'DEVICE_VERIFIED' -or $upper -eq 'HISTORICALLY_VERIFIED' -or $upper -eq 'PASS' -or $upper -eq 'COMPLETE') {
            $basis = 'device record'
            if ($categories) { $basis += ": $categories" }
            if ($provenance) { $basis += "; $provenance" }
            if ($recordedAt) { $basis += " (candidate $($recordedAt.Substring(0, [Math]::Min(8, $recordedAt.Length))))" }
            if ($semantics) { $basis += "; $semantics" }
            return @{ status = 'verified'; basis = $basis; raw = $raw }
        }
        if ($upper -eq 'IMPLEMENTED_PENDING_DEVICE' -or $upper -eq 'PENDING_DEVICE' -or $upper -eq 'IMPLEMENTED') {
            $basis = 'durable record: implemented, device validation pending'
            if ($provenance) { $basis += "; $provenance" }
            if ($semantics) { $basis += "; $semantics" }
            return @{ status = 'implemented-pending-device'; basis = $basis; raw = $raw }
        }
        if ($upper) {
            $basis = "durable record: $raw"
            if ($provenance) { $basis += "; $provenance" }
            if ($semantics) { $basis += "; $semantics" }
            return @{ status = 'not-established'; basis = $basis; raw = $raw }
        }
    }
    if ($Task.evidence -eq 'ci') {
        if ($Ci.qualified) { return @{ status = 'verified'; basis = 'CI qualification at the candidate (not device evidence)'; raw = '' } }
        return @{ status = 'not-established'; basis = 'CI qualification incomplete'; raw = '' }
    }
    if ($Ci.qualified -and $Ipa.verified) {
        return @{ status = 'implemented-pending-device'; basis = 'candidate CI and IPA verified; no durable device record'; raw = '' }
    }
    return @{ status = 'not-established'; basis = 'no durable device record and no verified candidate evidence'; raw = '' }
}

function Format-DeliveryCell([string]$Text) {
    if (-not $Text) { return '-' }
    $value = ($Text -replace '\r?\n', ' ').Trim()
    if (-not $value) { return '-' }
    return ($value -replace '\|', '\|')
}

function Format-DeliveryLines($State, $Record, $Ci, $Ipa) {
    $lines = @()
    $candidate = [string]$State.candidateSha
    if (-not $candidate) { $candidate = 'unknown' }
    $lines += "Candidate: ``$candidate`` on branch ``$($State.branch)``"
    $ciText = 'NOT QUALIFIED'
    if ($Ci.qualified) { $ciText = 'QUALIFIED' }
    $lines += "CI: ``$ciText``"
    foreach ($workflow in $Ci.workflows) {
        $observed = 'success'
        if (-not $workflow.ok) { $observed = [string]$workflow.conclusion }
        if (-not $observed) { $observed = 'unknown' }
        if ($workflow.stale) { $observed += ', stale' }
        $lines += "- $($workflow.name): run ``$($workflow.id)`` = ``$observed``"
    }
    if ($Ci.missing.Count -gt 0) { $lines += "- Missing: $($Ci.missing -join '; ')" }
    $pins = @()
    foreach ($owner in ($State.componentPins.Keys | Sort-Object)) {
        $pin = [string]$State.componentPins[$owner]
        $pins += "$owner@$($pin.Substring(0, [Math]::Min(8, $pin.Length)))"
    }
    if ($pins.Count -gt 0) { $lines += "Components: $($pins -join ', ')" }
    if ($Ipa.verified) {
        $lines += "IPA: ``$($Ipa.sha256)`` ($($Ipa.bytes) bytes, artifact ``$($Ipa.artifact)``, run ``$($Ipa.run)``)"
    } else {
        $lines += 'IPA: not verified'
    }
    if ($Ipa.releaseVerified) {
        $lines += "Preservation: draft pre-release ``$($Ipa.release)`` verified by readback"
    } elseif ($Ipa.release) {
        $lines += "Preservation: pre-release ``$($Ipa.release)`` recorded but not verified by readback"
    } else {
        $lines += 'Preservation: no draft pre-release recorded'
    }
    $lines += "Acceptance record: $($Record.source) ($($Record.tasks.Count) task record(s))"
    $lines += ''
    $lines += '| Task | Capability | Status | Basis |'
    $lines += '|---|---|---|---|'
    foreach ($task in (Get-DeliveryTaskList $Record)) {
        $resolved = Get-TaskDeliveryStatus $task $Ci $Ipa
        $lines += "| $($task.id) | $(Format-DeliveryCell $task.title) | $($resolved.status) | $(Format-DeliveryCell $resolved.basis) |"
    }
    return $lines
}

function Update-TasksMatrix([string]$Path, [string]$Block) {
    if (-not (Test-Path $Path)) { Write-Log "matrix target missing: $Path"; return $false }
    $text = [IO.File]::ReadAllText($Path)
    $newline = "`n"
    if ($text.Contains("`r`n")) { $newline = "`r`n" }
    $blockText = (($Block -replace "`r`n", "`n") -replace "`n", $newline)
    $startIndex = $text.IndexOf($MatrixStart)
    $endIndex = $text.IndexOf($MatrixEnd)
    if ($startIndex -ge 0 -and $endIndex -gt $startIndex) {
        $endIndex += $MatrixEnd.Length
        $updated = $text.Substring(0, $startIndex) + $blockText + $text.Substring($endIndex)
    } elseif ($startIndex -ge 0 -or $endIndex -ge 0) {
        Write-Log 'matrix markers are incomplete; refusing to rewrite the tasks file'
        return $false
    } else {
        $updated = $text
        if (-not $updated.EndsWith($newline)) { $updated += $newline }
        $updated += $newline + $blockText + $newline
    }
    if ($updated -eq $text) { Write-Log 'matrix unchanged'; return $true }
    $encoding = New-Object System.Text.UTF8Encoding($false)
    [IO.File]::WriteAllText($Path, $updated, $encoding)
    Write-Log "matrix updated: $Path"
    return $true
}

function Publish-DeliveryComment([string]$Body) {
    $comments = @()
    $raw = Invoke-Gh @('api', "repos/$Repo/issues/$PullRequest/comments", '--paginate')
    if ($raw -and $raw.Trim()) {
        $parsed = $raw | ConvertFrom-Json
        if ($parsed) { $comments = @($parsed) }
    }
    $marked = @($comments | Where-Object { $_.body -and ([string]$_.body).Contains($DeliveryMarker) })
    if ($marked.Count -gt 0) {
        $target = $marked[0]
        if ([string]$target.body -eq $Body) {
            Write-Log "delivery comment unchanged: id=$($target.id)"
            return 'unchanged'
        }
        Invoke-Gh @('api', '-X', 'PATCH', "repos/$Repo/issues/comments/$($target.id)", '-f', "body=$Body") | Out-Null
        Write-Log "delivery comment updated: id=$($target.id)"
        return 'updated'
    }
    Invoke-Gh @('api', '-X', 'POST', "repos/$Repo/issues/$PullRequest/comments", '-f', "body=$Body") | Out-Null
    Write-Log 'delivery comment posted'
    return 'posted'
}

function Complete-Delivery($State) {
    if ($NoDelivery) { Write-Log 'delivery disabled by flag'; return }
    $ci = Get-CiQualification $State
    $ipa = Get-IpaEvidence $State
    if (-not $ci.qualified) {
        Write-Log "delivery skipped: qualification not verified ($($ci.missing -join '; '))"
        return
    }
    if (-not $ipa.verified) { Write-Log 'delivery skipped: IPA not verified for this candidate'; return }
    $record = Get-DeliveryRecord $State
    # The existing marked block is the last-resort durable record: when no
    # record exists at all, a result it already states is preserved rather
    # than downgraded because the record is absent.
    $existing = @{}
    if ($record.tasks.Count -eq 0) { $existing = Import-MatrixRecords $TasksPath }
    foreach ($id in $existing.Keys) {
        if (-not $record.tasks.ContainsKey($id)) { $record.tasks[$id] = $existing[$id] }
    }
    $State.acceptance = $record.tasks
    $lines = Format-DeliveryLines $State $record $ci $ipa
    $block = (@($MatrixStart) + $lines + @($MatrixEnd)) -join "`n"
    $matrixOk = Update-TasksMatrix $TasksPath $block
    $commentAction = 'skipped'
    if ($matrixOk) {
        $commentBody = (@($DeliveryMarker) + $lines + @('',
            'Generated by `scripts/ssa-ci-supervisor.ps1` from persisted supervisor state and verified evidence. CI alone never proves a device task; this step never merges a pull request or publishes a release.')) -join "`n"
        $commentAction = Publish-DeliveryComment $commentBody
    }
    $State.delivery = @{
        matrix = $TasksPath; matrixUpdated = [bool]$matrixOk
        pullRequest = $PullRequest; commentMarker = $DeliveryMarker
        commentAction = $commentAction; candidateSha = $State.candidateSha
        updatedAt = (Get-Date).ToUniversalTime().ToString('o')
    }
    Write-Log "delivery: matrix=$matrixOk comment=$commentAction pr=$PullRequest"
}

function Show-Status {
    $state = Read-State
    Write-Host "phase       : $($state.phase)"
    Write-Host "candidate   : $($state.candidateSha)"
    Write-Host "cycles      : $($state.cycles)"
    Write-Host "blocked     : $($state.blockedReason)"
    Write-Host "updated     : $($state.updatedAt)"
    if ($state.ipa) { Write-Host "ipa         : $($state.ipa.sha256) verified=$($state.ipa.verified)" }
    foreach ($name in $state.workflows.Keys) {
        $run = $state.workflows[$name]
        Write-Host ("  {0,-55} {1}/{2} stale={3} run={4}" -f $name, $run.status, $run.conclusion, $run.stale, $run.id)
    }
    $owner = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Id -and (Get-Content "$SupervisorDir/owner.pid" -ErrorAction SilentlyContinue) -eq $_.Id }
    Write-Host "state file  : $StatePath"
}

switch ($Action) {
    'Status' { Show-Status; break }
    'Stop' {
        $state = Read-State; $state.stopRequested = $true; Save-State $state
        Write-Host 'stop requested; the running supervisor will exit at its next poll'
        break
    }
    'Resume' {
        $state = Read-State; $state.stopRequested = $false; $state.blockedReason = ''
        # An explicit human resume starts a fresh bounded attempt.
        $state.signatures = @{}
        $state.cycles = 0
        if ($state.phase -eq 'BLOCKED') { $state.phase = 'QUALIFYING' }
        Save-State $state
        Write-Host 'resumed state; use -Action Start if no supervisor is running'
        break
    }
    'Start' {
        $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $PSCommandPath,
            '-Action', 'Run', '-Repo', $Repo, '-Branch', $Branch, '-Root', $Root,
            '-PollSeconds', $PollSeconds, '-MaxCycles', $MaxCycles,
            '-MaxRepeatedSignature', $MaxRepeatedSignature,
            '-StatePath', $StatePath)
        if ($AgentCommand) { $arguments += @('-AgentCommand', $AgentCommand) }
        if ($FocusedTestCommand) { $arguments += @('-FocusedTestCommand', $FocusedTestCommand) }
        $process = Start-Process -FilePath 'powershell' -ArgumentList $arguments -WindowStyle Hidden -PassThru
        Set-Content -Path (Join-Path $SupervisorDir 'owner.pid') -Value $process.Id
        Write-Host "supervisor started detached pid=$($process.Id); it survives this session"
        break
    }
    'Run' { exit (Invoke-RunLoop) }
    'Deliver' {
        $state = Read-State
        Complete-Delivery $state
        Save-State $state
        Write-Host "delivery matrix=$($state.delivery.matrixUpdated) comment=$($state.delivery.commentAction)"
        break
    }
    'Tick' {
        $state = Read-State
        $outcome = Step-Tick $state
        Save-State $state
        Write-Host "tick outcome: $outcome phase=$($state.phase)"
        break
    }
}
