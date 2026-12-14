$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$supervisor = Join-Path $PSScriptRoot 'ssa-ci-supervisor.ps1'
$base = Join-Path $root '.audit/supervisor-tests'
if (Test-Path $base) { Remove-Item -Recurse -Force $base }
New-Item -ItemType Directory -Force -Path $base | Out-Null
$sha = 'a' * 40
$sha2 = 'b' * 40
$workflows = @('Check current documentation', 'Verify reusable custom integration contracts',
    'Validate current repository contracts', 'Build and package pinned maintained graph (6.0.1 basis)')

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

$expected = @{ success = 'QUALIFIED'; failed = 'FAILED'; interrupted = 'QUALIFYING'; stale = 'QUALIFYING' }
$failures = 0
foreach ($result in $results) {
    $want = $expected[$result.label]
    $ok = $result.phase -eq $want
    if (-not $ok) { $failures++ }
    "{0,-12} phase={1,-12} expected={2,-12} {3}" -f $result.label, $result.phase, $want, $(if ($ok) { 'PASS' } else { 'FAIL' })
}
$failedState = ($results | Where-Object { $_.label -eq 'failed' }).state
if (-not $failedState.lastReport -or -not (Test-Path $failedState.lastReport)) {
    'FAIL: no structured failure report'; $failures++
} else {
    "report: $($failedState.lastReport)"
    Get-Content $failedState.lastReport | Select-Object -First 8
}

# --- delivery scenario -------------------------------------------------------
function Check([string]$name, [bool]$ok) {
    if ($ok) { "PASS $name" } else { "FAIL $name"; $script:failures++ }
}
function Row([string]$text, [string]$id) {
    return (($text -split '\r?\n') | Where-Object { $_ -match ('^\|\s*' + $id + '\s*\|') } | Select-Object -First 1)
}

$delivery = Join-Path $base 'delivery'
New-Item -ItemType Directory -Force -Path $delivery | Out-Null
$env:SSA_GH_STUB_DIR = $delivery
$deliveryState = Join-Path $delivery 'state.json'
$deliveryRuns = Join-Path $delivery 'runs.json'
(Rows $sha) | ConvertTo-Json -Depth 5 | Set-Content -Path $deliveryRuns -Encoding utf8
& powershell -NoProfile -ExecutionPolicy Bypass -File $supervisor -Action Tick -Root $root `
    -StatePath $deliveryState -SyntheticRunsPath $deliveryRuns -SyntheticCandidateSha $sha -PollSeconds 0 | Out-Null
$deliveryStateValue = Get-Content -Raw $deliveryState | ConvertFrom-Json
$deliveryStateValue.ipa = [pscustomobject]@{ verified = $true; sha256 = ('c' * 64); bytes = 123456
    artifact = 'experimental-issues-test'; run = 4242; candidateSha = $sha
    release = 'ssa-supervisor-aaaaaaaa'; releaseVerified = $true }
$deliveryStateValue | ConvertTo-Json -Depth 12 | Set-Content -Path $deliveryState -Encoding utf8

$recordPath = Join-Path $delivery 'acceptance.json'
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
$record | ConvertTo-Json -Depth 8 | Set-Content -Path $recordPath -Encoding utf8

$tasksCopy = Join-Path $delivery 'SSA_TASKS.md'
Copy-Item -LiteralPath (Join-Path $root 'SSA_TASKS.md') -Destination $tasksCopy

$ghStub = Join-Path $delivery 'fake-gh.ps1'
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
if ($args.Count -ge 2 -and $args[0] -eq 'api') {
    $target = ''
    foreach ($arg in $args) { if ([string]$arg -match '^(repos|orgs|users|gists)/') { $target = [string]$arg; break } }
    $body = ''
    foreach ($arg in $args) { if ([string]$arg -like 'body=*') { $body = ([string]$arg).Substring(5) } }
    $method = ''
    if (($args -join ' ') -match '-X\s+(POST|PATCH|PUT|DELETE)') { $method = $Matches[1] }
    if ($target -match '/issues/(\d+)/comments$') {
        if ($method -eq 'POST') {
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

function Deliver([string]$statePath, [string]$recordFile, [string]$tasksFile) {
    $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $supervisor, '-Action', 'Deliver',
        '-Root', $root, '-StatePath', $statePath, '-GhCommand', $ghStub, '-TasksPath', $tasksFile,
        '-AcceptanceRecordPath', $recordFile, '-PullRequest', '87')
    return (& powershell @arguments 2>&1 | Out-String)
}

$out1 = Deliver $deliveryState $recordPath $tasksCopy
$out2 = Deliver $deliveryState $recordPath $tasksCopy
$commentsPath = Join-Path $delivery 'comments.json'
$comments = @()
$rawComment = Get-Content -Raw $commentsPath
if ($rawComment.Trim()) {
    $parsedComment = $rawComment | ConvertFrom-Json
    if ($parsedComment) { $comments = @($parsedComment) }
}
$tasksText = [IO.File]::ReadAllText($tasksCopy)
$startCount = ([regex]::Matches($tasksText, [regex]::Escape('<!-- ssa-supervisor-delivery:start -->'))).Count
$endCount = ([regex]::Matches($tasksText, [regex]::Escape('<!-- ssa-supervisor-delivery:end -->'))).Count
$marked = @($comments | Where-Object { ([string]$_.body).Contains('<!-- ssa-supervisor-delivery -->') })
$ghCalls = Get-Content (Join-Path $delivery 'gh-calls.log')
$postCount = @($ghCalls | Where-Object { $_ -match '-X POST' }).Count
$patchCount = @($ghCalls | Where-Object { $_ -match '-X PATCH' }).Count
$blockStart = $tasksText.IndexOf('<!-- ssa-supervisor-delivery:start -->')
$blockEnd = $tasksText.IndexOf('<!-- ssa-supervisor-delivery:end -->')
$blockText = ''
if ($blockStart -ge 0 -and $blockEnd -gt $blockStart) { $blockText = $tasksText.Substring($blockStart, $blockEnd - $blockStart) }

Check 'delivery matrix block appears exactly once' (($startCount -eq 1) -and ($endCount -eq 1))
Check 'delivery PR comment appears exactly once after two runs' ($marked.Count -eq 1)
Check 'delivery posts the PR comment only once' (($postCount -eq 1) -and ($patchCount -eq 0))
Check 'verified IPA and candidate are recorded' (($tasksText -match [regex]::Escape(('c' * 64))) -and ($tasksText -match [regex]::Escape($sha)))
Check 'T01 historical physical result is preserved' (((Row $tasksText 'T01') -match '\|\s*verified\s*\|') -and ((Row $tasksText 'T01') -match 'physical device run 2026-12-09'))
Check 'T02 is not promoted by CI alone' (((Row $tasksText 'T02') -match 'implemented-pending-device') -and ((Row $tasksText 'T02') -notmatch '\|\s*verified\s*\|'))
Check 'T06 record semantics are preserved' (((Row $tasksText 'T06') -match 'verified') -and ((Row $tasksText 'T06') -match 'installed app preserved'))
Check 'T07 categories and semantics are preserved' (((Row $tasksText 'T07') -match 'SCHEDULE_PASS, TRIGGER') -and ((Row $tasksText 'T07') -match 'COMPLETE not claimed'))
Check 'T10 record semantics are preserved' (((Row $tasksText 'T10') -match 'verified') -and ((Row $tasksText 'T10') -match 'expiration advanced'))
Check 'matrix asserts no task fixed from CI alone' (($blockText -notmatch '\bfixed\b') -and (([string]$marked[0].body) -notmatch '\bfixed\b'))

# The durable state record must survive removal of the record file and a
# candidate advance: a historical device result is never downgraded.
Remove-Item -LiteralPath $recordPath
$deliveryRuns2 = Join-Path $delivery 'runs2.json'
(Rows $sha2) | ConvertTo-Json -Depth 5 | Set-Content -Path $deliveryRuns2 -Encoding utf8
& powershell -NoProfile -ExecutionPolicy Bypass -File $supervisor -Action Tick -Root $root `
    -StatePath $deliveryState -SyntheticRunsPath $deliveryRuns2 -SyntheticCandidateSha $sha2 -PollSeconds 0 | Out-Null
$advancedState = Get-Content -Raw $deliveryState | ConvertFrom-Json
$advancedState.ipa.candidateSha = $sha2
$advancedState | ConvertTo-Json -Depth 12 | Set-Content -Path $deliveryState -Encoding utf8
$out3 = Deliver $deliveryState $recordPath $tasksCopy
$tasksText = [IO.File]::ReadAllText($tasksCopy)
$startCount = ([regex]::Matches($tasksText, [regex]::Escape('<!-- ssa-supervisor-delivery:start -->'))).Count
$comments = @()
$rawComment = Get-Content -Raw $commentsPath
if ($rawComment.Trim()) {
    $parsedComment = $rawComment | ConvertFrom-Json
    if ($parsedComment) { $comments = @($parsedComment) }
}
Check 'historical T01 survives a record-file loss and candidate advance' (((Row $tasksText 'T01') -match '\|\s*verified\s*\|') -and ((Row $tasksText 'T01') -match 'physical device run 2026-12-09'))
Check 'matrix block is still unique after the third run' ($startCount -eq 1)
Check 'PR comment is still unique after the third run' ($comments.Count -eq 1)

# A failed qualification must not rewrite or downgrade the matrix.
$deliveryRuns3 = Join-Path $delivery 'runs3.json'
(Rows $sha2 @{ 'Validate current repository contracts' = @('completed', 'failure') }) | ConvertTo-Json -Depth 5 | Set-Content -Path $deliveryRuns3 -Encoding utf8
& powershell -NoProfile -ExecutionPolicy Bypass -File $supervisor -Action Tick -Root $root `
    -StatePath $deliveryState -SyntheticRunsPath $deliveryRuns3 -SyntheticCandidateSha $sha2 -SyntheticLogsDir $logDir -PollSeconds 0 | Out-Null
$out4 = Deliver $deliveryState $recordPath $tasksCopy
$tasksText = [IO.File]::ReadAllText($tasksCopy)
Check 'failed qualification leaves the historical T01 result intact' (((Row $tasksText 'T01') -match '\|\s*verified\s*\|') -and ((Row $tasksText 'T01') -match 'physical device run 2026-12-09'))
Remove-Item Env:\SSA_GH_STUB_DIR -ErrorAction SilentlyContinue

if ($failures -gt 0) { throw "$failures supervisor fixture(s) failed" }
'SYNTHETIC_SUPERVISOR_TESTS_PASS'
