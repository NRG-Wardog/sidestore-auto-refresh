# Long-lived entry point for the SSA CI supervisor. Registered with Task
# Scheduler so it survives the interactive coding session.
$root = Split-Path -Parent (Split-Path -Parent (Resolve-Path -LiteralPath $MyInvocation.MyCommand.Path).Path)
& (Join-Path $root 'scripts/ssa-ci-supervisor.ps1') -Action Run -Root $root `
    -PollSeconds 120 -MaxCycles 5 `
    -FocusedTestCommand 'py -3.12 -B -m unittest tests.installation.test_v3_operation_recovery'
