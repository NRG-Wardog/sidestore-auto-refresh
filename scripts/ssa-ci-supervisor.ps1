<#
.SYNOPSIS
  Persistent SSA CI supervisor: watches the required workflows for one candidate,
  persists state, structures failures, and (optionally) drives a coding agent to
  fix them in an isolated worktree before re-qualifying.

.DESCRIPTION
  Runs independently of the interactive session. `Start` spawns a detached
  process so the supervisor keeps operating after the terminal closes.

  It never merges pull requests and never publishes a stable release. On full
  success it verifies the packaged IPA and preserves it in a DRAFT pre-release.

.EXAMPLE
  ./scripts/ssa-ci-supervisor.ps1 -Action Start
  ./scripts/ssa-ci-supervisor.ps1 -Action Status
  ./scripts/ssa-ci-supervisor.ps1 -Action Stop
  ./scripts/ssa-ci-supervisor.ps1 -Action Resume
#>
[CmdletBinding()]
param(
    [ValidateSet('Start', 'Run', 'Tick', 'Status', 'Stop', 'Resume')]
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
    [switch]$NoPreserve
)

$ErrorActionPreference = 'Stop'
if (-not $Root) { $Root = Split-Path -Parent (Resolve-Path -LiteralPath $MyInvocation.MyCommand.Path).Path }
if (-not $StatePath) { $StatePath = Join-Path $Root '.audit/supervisor/state.json' }
$SupervisorDir = Split-Path -Parent $StatePath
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
        $primary = (($agent.command ?? $AgentCommand) -replace '\.ps1$', '')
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
                if (-not $SyntheticRunsPath) { Complete-Qualification $state; Save-State $state }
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
    $artifacts = gh api "repos/$Repo/actions/runs/$($native.databaseId)/artifacts" | ConvertFrom-Json
    $artifact = $artifacts.artifacts | Where-Object { $_.name -like 'experimental-issues*' } | Select-Object -First 1
    if (-not $artifact) { Write-Log 'experimental artifact not found'; return }
    gh run download $native.databaseId --repo $Repo --name $artifact.name --dir $download | Out-Null
    $ipa = Get-ChildItem -Path $download -Filter '*.ipa' -Recurse | Select-Object -First 1
    if (-not $ipa) { Write-Log 'IPA missing from artifact'; return }
    $sums = Get-ChildItem -Path $download -Filter 'SHA256SUMS' -Recurse | Select-Object -First 1
    $actual = (Get-FileHash -Algorithm SHA256 -Path $ipa.FullName).Hash.ToLower()
    $expected = if ($sums) { ((Get-Content $sums.FullName | Select-Object -First 1) -split '\s+')[0].ToLower() } else { '' }
    $verified = $expected -and ($expected -eq $actual)
    $State.ipa = @{ verified = [bool]$verified; sha256 = $actual; bytes = $ipa.Length
                   artifact = $artifact.name; run = $native.databaseId }
    Write-Log "IPA verified=$verified sha256=$actual"
    if ($verified) {
        $tag = 'ssa-supervisor-' + $head.Substring(0, 8)
        $result = gh release create $tag --draft --prerelease --target $head --repo $Repo `
            --title "SSA experimental candidate $($head.Substring(0,8)) (supervisor)" `
            --notes 'Experimental candidate preserved by the CI supervisor. Not a stable release.' `
            $ipa.FullName $sums.FullName 2>&1 | Out-String
        Write-Log "preservation: $($result.Trim())"
        $State.ipa.release = $tag
    }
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
    'Tick' {
        $state = Read-State
        $outcome = Step-Tick $state
        Save-State $state
        Write-Host "tick outcome: $outcome phase=$($state.phase)"
        break
    }
}
