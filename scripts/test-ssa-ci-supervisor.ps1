$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$supervisor = Join-Path $PSScriptRoot 'ssa-ci-supervisor.ps1'
$base = Join-Path $root '.audit/supervisor-tests'
if (Test-Path $base) { Remove-Item -Recurse -Force $base }
New-Item -ItemType Directory -Force -Path $base | Out-Null
$sha = 'a' * 40
$sha2 = 'b' * 40
$workflows = @('Check current documentation', 'Verify reusable custom integration contracts',
    'Validate current repository contracts', 'Build and package pinned maintained graph (6.0.1 basis)',
    'Simulator UI preview')

function Rows([string]$head, [hashtable]$overrides = @{}) {
    $i = 0
    $rows = @()
    foreach ($name in $workflows) {
        $i++
        $status = 'completed'; $conclusion = 'success'
        if ($overrides.ContainsKey($name)) { $status = $overrides[$name][0]; $conclusion = $overrides[$name][1] }
        $rows += [pscustomobject]@{ databaseId = 1000 + $i; name = $name; status = $status; conclusion = $conclusion
            headSha = $head; createdAt = "2026-12-12T00:0$i`:00Z"; updatedAt = "2026-12-12T00:1$i`:00Z" }
    }
    return $rows
}

function Fixture([string]$label, $rows, [string]$candidate = $sha, [string]$logs = '') {
    $dir = Join-Path $base $label
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $runs = Join-Path $dir 'runs.json'
    ($rows | ConvertTo-Json -Depth 5) | Set-Content -Path $runs -Encoding utf8
    $statePath = Join-Path $dir 'state.json'
    $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $supervisor, '-Action', 'Tick',
        '-Root', $root, '-StatePath', $statePath, '-SyntheticRunsPath', $runs,
        '-SyntheticCandidateSha', $candidate, '-PollSeconds', '0')
    if ($logs) { $arguments += @('-SyntheticLogsDir', $logs) }
    $output = & powershell @arguments 2>&1 | Out-String
    $state = Get-Content -Raw $statePath | ConvertFrom-Json
    return [pscustomobject]@{ label = $label; phase = $state.phase; output = $output; state = $state }
}

$logDir = Join-Path $base 'logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
Set-Content -Path (Join-Path $logDir '1003.log') -Encoding utf8 -Value @(
    "error: cannot find type 'Foo' in scope",
    'FAIL: test_example (pkg.Example.test_example)')

$results = @()
$results += Fixture 'success' (Rows $sha)
$results += Fixture 'failed' (Rows $sha @{ 'Validate current repository contracts' = @('completed', 'failure') }) $sha $logDir
$results += Fixture 'interrupted' (Rows $sha @{ 'Build and package pinned maintained graph (6.0.1 basis)' = @('in_progress', '') })
$results += Fixture 'stale' (Rows $sha2) $sha
$noSimulatorRows = @(Rows $sha | Where-Object { $_.name -ne 'Simulator UI preview' })
$results += Fixture 'simulator-missing' $noSimulatorRows
$staleSimulatorRows = @(Rows $sha | ForEach-Object { if ($_.name -eq 'Simulator UI preview') { $_.headSha = $sha2 }; $_ })
$results += Fixture 'simulator-stale' $staleSimulatorRows

$expected = @{ success = 'QUALIFIED'; failed = 'FAILED'; interrupted = 'QUALIFYING'; stale = 'QUALIFYING'
    'simulator-missing' = 'QUALIFYING'; 'simulator-stale' = 'QUALIFYING' }
$failures = 0
foreach ($result in $results) {
    $want = $expected[$result.label]
    $ok = $result.phase -eq $want
    if (-not $ok) { $failures++ }
    "{0,-18} phase={1,-12} expected={2,-12} {3}" -f $result.label, $result.phase, $want, $(if ($ok) { 'PASS' } else { 'FAIL' })
}
$failedState = ($results | Where-Object { $_.label -eq 'failed' }).state
if (-not $failedState.lastReport -or -not (Test-Path $failedState.lastReport)) {
    'FAIL: no structured failure report'; $failures++
} else {
    "report: $($failedState.lastReport)"
    Get-Content $failedState.lastReport | Select-Object -First 8
}

# --- delivery scenarios ------------------------------------------------------
function Check([string]$name, [bool]$ok) {
    if ($ok) { "PASS $name" } else { "FAIL $name"; $script:failures++ }
}
function Row([string]$text, [string]$id) {
    return (($text -split '\r?\n') | Where-Object { $_ -match ('^\|\s*' + $id + '\s*\|') } | Select-Object -First 1)
}
function Count-Matches([string]$text, [string]$needle) {
    return ([regex]::Matches($text, [regex]::Escape($needle))).Count
}
function Read-Comments([string]$dir) {
    $path = Join-Path $dir 'comments.json'
    if (-not (Test-Path $path)) { return @() }
    $raw = Get-Content -Raw $path
    if (-not $raw.Trim()) { return @() }
    $parsed = $raw | ConvertFrom-Json
    if (-not $parsed) { return @() }
    return @($parsed)
}
function Read-GhLog([string]$dir) {
    $path = Join-Path $dir 'gh-calls.log'
    if (-not (Test-Path $path)) { return @() }
    return @(Get-Content $path)
}

$ghStub = Join-Path $base 'fake-gh.ps1'
$stub = @'
$ErrorActionPreference = 'Stop'
$dir = $env:SSA_GH_STUB_DIR
$commentsPath = Join-Path $dir 'comments.json'
Add-Content -Path (Join-Path $dir 'gh-calls.log') -Value (($args | ForEach-Object { ([string]$_ -replace "`r?`n", '<NL>') }) -join ' ')
if (-not (Test-Path $commentsPath)) { Set-Content -Path $commentsPath -Value '[]' -Encoding utf8 }
$comments = @()
$rawComments = Get-Content -Raw $commentsPath
if ($rawComments.Trim()) {
    $parsedComments = $rawComments | ConvertFrom-Json
    if ($parsedComments) { $comments = @($parsedComments) }
}
if ($args.Count -ge 2 -and $args[0] -eq 'pr' -and $args[1] -eq 'edit') { exit 0 }
if ($args.Count -ge 2 -and $args[0] -eq 'api') {
    $target = ''
    foreach ($arg in $args) { if ([string]$arg -match '^(repos|orgs|users|gists)/') { $target = [string]$arg; break } }
    $body = ''
    foreach ($arg in $args) { if ([string]$arg -like 'body=*') { $body = ([string]$arg).Substring(5) } }
    $method = ''
    if (($args -join ' ') -match '-X\s+(POST|PATCH|PUT|DELETE)') { $method = $Matches[1] }
    if ($target -match '/issues/(\d+)/comments$') {
        if ($method -eq 'POST') {
            if ($env:SSA_GH_FAIL_POST -eq '1') { Write-Error 'synthetic transient comment failure'; exit 1 }
            $comments += [pscustomobject]@{ id = (1000 + $comments.Count + 1); body = $body }
            (ConvertTo-Json -InputObject @($comments) -Depth 5) | Set-Content -Path $commentsPath -Encoding utf8
            exit 0
        }
        (ConvertTo-Json -InputObject @($comments) -Depth 5)
        exit 0
    }
    if ($target -match '/issues/comments/(\d+)$' -and $method -eq 'PATCH') {
        $id = [int]$Matches[1]
        foreach ($comment in $comments) { if ([int]$comment.id -eq $id) { $comment.body = $body } }
        (ConvertTo-Json -InputObject @($comments) -Depth 5) | Set-Content -Path $commentsPath -Encoding utf8
        exit 0
    }
}
Write-Error "unhandled fake gh invocation: $($args -join ' ')"
exit 1
'@
Set-Content -Path $ghStub -Value $stub -Encoding utf8

function SeedDelivery {
    param([string]$Label, [string]$Candidate = $sha, $RowsValue = $null)
    $dir = Join-Path $base $Label
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $statePath = Join-Path $dir 'state.json'
    $runsPath = Join-Path $dir 'runs.json'
    if ($null -eq $RowsValue) { $RowsValue = Rows $Candidate }
    ($RowsValue | ConvertTo-Json -Depth 5) | Set-Content -Path $runsPath -Encoding utf8
    & powershell -NoProfile -ExecutionPolicy Bypass -File $supervisor -Action Tick -Root $root `
        -StatePath $statePath -SyntheticRunsPath $runsPath -SyntheticCandidateSha $Candidate `
        -SyntheticLogsDir $logDir -PollSeconds 0 | Out-Null
    $stateValue = Get-Content -Raw $statePath | ConvertFrom-Json
    $stateValue.ipa = [pscustomobject]@{
        verified = $true; qualificationVerified = $true; provenanceVerified = $true
        graphVerified = $true; nativeClosureVerified = $true
        sha256 = ('c' * 64); bytes = 123456; artifact = 'experimental-issues-test'; run = 4242
        candidateSha = $Candidate; release = 'ssa-supervisor-aaaaaaaa'; releaseVerified = $true
    }
    $stateValue | ConvertTo-Json -Depth 12 | Set-Content -Path $statePath -Encoding utf8
    $tasks = Join-Path $dir 'SSA_TASKS.md'
    Copy-Item -LiteralPath (Join-Path $root 'SSA_TASKS.md') -Destination $tasks
    return [pscustomobject]@{
        dir = $dir; state = $statePath; runs = $runsPath; tasks = $tasks
        checklist = (Join-Path $dir 'SSA_DEVICE_CHECKLIST.md')
        record = (Join-Path $dir 'acceptance.json')
    }
}

function Write-Record([string]$Path) {
    $record = @{
        schema = 'ssa-acceptance-record-v1'
        tasks = @{
            T01 = @{ status = 'DEVICE_VERIFIED'; categories = @('COMPLETE'); provenance = 'physical device run 2026-12-09'; candidateSha = 'def9eba' }
            T06 = @{ title = 'Preservation refresh (Spotify)'; status = 'DEVICE_VERIFIED'; categories = @('COMPLETE')
                      provenance = 'device preservation run'; semantics = 'installed app preserved; main profile renewed' }
            T07 = @{ title = 'Background trigger and VPN'; status = 'DEVICE_VERIFIED'; categories = @('SCHEDULE_PASS', 'TRIGGER')
                      provenance = 'device background run'; semantics = 'trigger observed; COMPLETE not claimed' }
            T10 = @{ title = 'Expiration advance'; status = 'DEVICE_VERIFIED'; categories = @('COMPLETE')
                      provenance = 'device expiration observation'; semantics = 'expiration advanced before/after' }
        }
    }
    $record | ConvertTo-Json -Depth 8 | Set-Content -Path $Path -Encoding utf8
}

function Invoke-Deliver {
    param($Fixture, [string]$RecordFile, [switch]$FailPost)
    if (-not $RecordFile) { $RecordFile = Join-Path $Fixture.dir 'absent.json' }
    $env:SSA_GH_STUB_DIR = $Fixture.dir
    if ($FailPost) { $env:SSA_GH_FAIL_POST = '1' } else { Remove-Item Env:\SSA_GH_FAIL_POST -ErrorAction SilentlyContinue }
    $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $supervisor, '-Action', 'Deliver',
        '-Root', $root, '-StatePath', $Fixture.state, '-GhCommand', $ghStub, '-TasksPath', $Fixture.tasks,
        '-DeviceChecklistPath', $Fixture.checklist, '-AcceptanceRecordPath', $RecordFile, '-PullRequest', '87')
    $output = & powershell @arguments 2>&1 | Out-String
    $code = $LASTEXITCODE
    $checklistText = ''
    if (Test-Path $Fixture.checklist) { $checklistText = [IO.File]::ReadAllText($Fixture.checklist) }
    return [pscustomobject]@{
        exit = $code; output = $output
        comments = (Read-Comments $Fixture.dir)
        tasks = [IO.File]::ReadAllText($Fixture.tasks)
        checklist = $checklistText
        ghLog = (Read-GhLog $Fixture.dir)
    }
}

function Invoke-SupervisorRun {
    param($Fixture, [string]$RecordFile, [switch]$FailPost, [int]$MaxTicks = 1)
    $env:SSA_GH_STUB_DIR = $Fixture.dir
    if ($FailPost) { $env:SSA_GH_FAIL_POST = '1' } else { Remove-Item Env:\SSA_GH_FAIL_POST -ErrorAction SilentlyContinue }
    $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $supervisor, '-Action', 'Run',
        '-Repo', 'synthetic/repo', '-Root', $root, '-StatePath', $Fixture.state, '-GhCommand', $ghStub,
        '-TasksPath', $Fixture.tasks, '-DeviceChecklistPath', $Fixture.checklist,
        '-AcceptanceRecordPath', $RecordFile, '-PullRequest', '87',
        '-SyntheticRunsPath', $Fixture.runs, '-SyntheticCandidateSha', $sha,
        '-PollSeconds', '0', '-MaxTicks', [string]$MaxTicks)
    $output = & powershell @arguments 2>&1 | Out-String
    return [pscustomobject]@{ exit = $LASTEXITCODE; output = $output
        comments = (Read-Comments $Fixture.dir); ghLog = (Read-GhLog $Fixture.dir) }
}

# 1. Successful delivery is idempotent: one matrix block, one checklist block,
#    one marked PR comment, and no second POST/PATCH.
$delivery = SeedDelivery 'delivery'
Write-Record $delivery.record
$first = Invoke-Deliver $delivery $delivery.record
$second = Invoke-Deliver $delivery $delivery.record
$marked = @($second.comments | Where-Object { ([string]$_.body).Contains('<!-- ssa-supervisor-delivery -->') })
$postCount = @($second.ghLog | Where-Object { $_ -match '-X POST' }).Count
$patchCount = @($second.ghLog | Where-Object { $_ -match '-X PATCH' }).Count

Check 'first delivery succeeds' ($first.exit -eq 0)
Check 'second delivery succeeds idempotently' ($second.exit -eq 0)
Check 'matrix block appears exactly once' ((Count-Matches $second.tasks '<!-- ssa-supervisor-delivery:start -->') -eq 1 -and (Count-Matches $second.tasks '<!-- ssa-supervisor-delivery:end -->') -eq 1)
Check 'device checklist block appears exactly once' ((Count-Matches $second.checklist '<!-- ssa-device-checklist:start -->') -eq 1 -and (Count-Matches $second.checklist '<!-- ssa-device-checklist:end -->') -eq 1)
Check 'one marked PR comment after two runs' ($marked.Count -eq 1)
Check 'PR comment is posted once and never patched' (($postCount -eq 1) -and ($patchCount -eq 0))
Check 'verified IPA and candidate are recorded' (($second.tasks -match [regex]::Escape(('c' * 64))) -and ($second.tasks -match [regex]::Escape($sha)))
Check 'T01 historical physical result is preserved' (((Row $second.tasks 'T01') -match '\|\s*verified\s*\|') -and ((Row $second.tasks 'T01') -match 'physical device run 2026-12-09'))
Check 'T02 is not promoted by CI alone' (((Row $second.tasks 'T02') -match 'implemented-pending-device') -and ((Row $second.tasks 'T02') -notmatch '\|\s*verified\s*\|'))
Check 'T06 record semantics are preserved' (((Row $second.tasks 'T06') -match 'verified') -and ((Row $second.tasks 'T06') -match 'installed app preserved'))
Check 'T07 categories and semantics are preserved' (((Row $second.tasks 'T07') -match 'SCHEDULE_PASS, TRIGGER') -and ((Row $second.tasks 'T07') -match 'COMPLETE not claimed'))
Check 'T10 record semantics are preserved' (((Row $second.tasks 'T10') -match 'verified') -and ((Row $second.tasks 'T10') -match 'expiration advanced'))
Check 'checklist keeps T01 verified with its original candidate identity' (($second.checklist -match '\[x\] T01') -and ($second.checklist -match 'candidate def9eba'))
Check 'checklist does not promote T02 from CI' (($second.checklist -match '\[ \] T02') -and -not ($second.checklist -match '\[x\] T02'))
Check 'matrix asserts no task fixed from CI alone' ((($second.tasks -match '<!-- ssa-supervisor-delivery:start -->') -and -not (([string]$marked[0].body) -match '\bfixed\b')))

# 2. A durable device result survives record-file loss and a candidate advance.
Remove-Item -LiteralPath $delivery.record
$advanceRuns = Join-Path $delivery.dir 'runs-advanced.json'
(Rows $sha2) | ConvertTo-Json -Depth 5 | Set-Content -Path $advanceRuns -Encoding utf8
& powershell -NoProfile -ExecutionPolicy Bypass -File $supervisor -Action Tick -Root $root `
    -StatePath $delivery.state -SyntheticRunsPath $advanceRuns -SyntheticCandidateSha $sha2 `
    -SyntheticLogsDir $logDir -PollSeconds 0 | Out-Null
$advancedState = Get-Content -Raw $delivery.state | ConvertFrom-Json
$advancedState.ipa = [pscustomobject]@{
    verified = $true; qualificationVerified = $true; provenanceVerified = $true
    graphVerified = $true; nativeClosureVerified = $true
    sha256 = ('c' * 64); bytes = 123456; artifact = 'experimental-issues-test'; run = 4242
    candidateSha = $sha2; release = 'ssa-supervisor-bbbbbbbb'; releaseVerified = $true
}
$advancedState | ConvertTo-Json -Depth 12 | Set-Content -Path $delivery.state -Encoding utf8
$advanced = Invoke-Deliver $delivery $delivery.record
Check 'historical T01 survives record loss and candidate advance' (((Row $advanced.tasks 'T01') -match '\|\s*verified\s*\|') -and ((Row $advanced.tasks 'T01') -match 'physical device run 2026-12-09'))
Check 'matrix block is still unique after the advance' ((Count-Matches $advanced.tasks '<!-- ssa-supervisor-delivery:start -->') -eq 1)

# 3. Evidence bound to another candidate blocks delivery.
$stale = SeedDelivery 'delivery-stale'
$staleState = Get-Content -Raw $stale.state | ConvertFrom-Json
$staleState.ipa.candidateSha = $sha2
$staleState | ConvertTo-Json -Depth 12 | Set-Content -Path $stale.state -Encoding utf8
$staleResult = Invoke-Deliver $stale ''
Check 'stale candidate evidence blocks delivery' ($staleResult.exit -ne 0)
Check 'stale candidate evidence posts no comment' (@($staleResult.comments).Count -eq 0)

# 4. A provenance/graph mismatch blocks delivery even with qualification=true.
$mismatch = SeedDelivery 'delivery-mismatch'
$mismatchState = Get-Content -Raw $mismatch.state | ConvertFrom-Json
$mismatchState.ipa.graphVerified = $false
$mismatchState | ConvertTo-Json -Depth 12 | Set-Content -Path $mismatch.state -Encoding utf8
$mismatchResult = Invoke-Deliver $mismatch ''
Check 'provenance/graph mismatch blocks delivery' ($mismatchResult.exit -ne 0)
Check 'provenance/graph mismatch posts no comment' (@($mismatchResult.comments).Count -eq 0)

# 5. Without a record, CI never promotes device tasks.
$noRecord = SeedDelivery 'delivery-norecord'
# Isolate this property from the checked-in matrix's current content: the
# seeded block states only pending statuses, so the assertion tests the
# no-record path rather than whatever the real delivery record last rendered.
$pendingBlock = @"
<!-- ssa-supervisor-delivery:start -->
| Task | Capability | Status | Basis |
|---|---|---|---|
| T02 | Pairing and account sign-in | implemented-pending-device | seeded pending |
| T03 | Manual refresh and per-app outcomes | implemented-pending-device | seeded pending |
| T07 | Background schedule, trigger and VPN readiness | implemented-pending-device | seeded pending |
| T10 | Diagnostic export and redaction | implemented-pending-device | seeded pending |
<!-- ssa-supervisor-delivery:end -->
"@
$seededTasks = [IO.File]::ReadAllText($noRecord.tasks)
$seededTasks = [regex]::Replace($seededTasks,
    '(?s)<!-- ssa-supervisor-delivery:start -->.*?<!-- ssa-supervisor-delivery:end -->', $pendingBlock.TrimEnd())
[IO.File]::WriteAllText($noRecord.tasks, $seededTasks)
$noRecordResult = Invoke-Deliver $noRecord (Join-Path $noRecord.dir 'absent.json')
Check 'record-free delivery succeeds with truthful statuses' ($noRecordResult.exit -eq 0)
foreach ($id in @('T02', 'T03', 'T07', 'T10')) {
    $line = Row $noRecordResult.tasks $id
    Check "$id is not physically verified by CI" (($line -match 'implemented-pending-device') -and ($line -notmatch '\|\s*verified\s*\|'))
}

# 6. Missing simulator evidence blocks delivery.
$missingSimulator = SeedDelivery 'delivery-simulator-missing' $sha $noSimulatorRows
$missingSimulatorResult = Invoke-Deliver $missingSimulator ''
Check 'missing simulator evidence blocks delivery' ($missingSimulatorResult.exit -ne 0)
Check 'missing simulator evidence posts no comment' (@($missingSimulatorResult.comments).Count -eq 0)

# 7. A transient comment failure is retried without duplicating anything.
$failed = SeedDelivery 'delivery-failed'
Write-Record $failed.record
$failedFirst = Invoke-Deliver $failed $failed.record -FailPost
$failedSecond = Invoke-Deliver $failed $failed.record
Check 'transient delivery failure is reported' ($failedFirst.exit -ne 0)
Check 'transient delivery failure leaves no comment' (@($failedFirst.comments).Count -eq 0)
Check 'delivery resumes after a transient failure' ($failedSecond.exit -eq 0)
Check 'resumed delivery has one comment and one matrix block' ((@($failedSecond.comments).Count -eq 1) -and ((Count-Matches $failedSecond.tasks '<!-- ssa-supervisor-delivery:start -->') -eq 1))

# 8. The run loop terminates successfully only after verified delivery and
#    resumes an interrupted delivery without rebuilding or re-qualifying.
$loop = SeedDelivery 'run-loop'
Write-Record $loop.record
$loopFailed = Invoke-SupervisorRun $loop $loop.record -FailPost
Remove-Item (Join-Path $loop.dir 'gh-calls.log') -ErrorAction SilentlyContinue
$loopResumed = Invoke-SupervisorRun $loop $loop.record
$loopRepeated = Invoke-SupervisorRun $loop $loop.record
$loopPostCount = @($loopResumed.ghLog | Where-Object { $_ -match '-X POST' }).Count
Check 'run loop does not report success for incomplete delivery' ($loopFailed.exit -eq 4)
Check 'run loop resumes delivery and succeeds' ($loopResumed.exit -eq 0)
Check 'run loop repeats without another comment' (($loopRepeated.exit -eq 0) -and (@($loopRepeated.comments).Count -eq 1))
Check 'run loop posts the comment once' ($loopPostCount -eq 1)
Check 'run loop never rebuilds or re-downloads the qualified artifact' (@($loopResumed.ghLog | Where-Object { $_ -match 'run download' }).Count -eq 0)
Remove-Item Env:\SSA_GH_STUB_DIR -ErrorAction SilentlyContinue
Remove-Item Env:\SSA_GH_FAIL_POST -ErrorAction SilentlyContinue

if ($failures -gt 0) { throw "$failures supervisor fixture(s) failed" }
'SYNTHETIC_SUPERVISOR_TESTS_PASS'
