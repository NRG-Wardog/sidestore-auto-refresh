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
if ($failures -gt 0) { throw "$failures supervisor fixture(s) failed" }
'SYNTHETIC_SUPERVISOR_TESTS_PASS'
