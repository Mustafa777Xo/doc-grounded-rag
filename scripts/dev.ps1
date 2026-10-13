# Compatibility wrapper; the portable task implementation lives in dev.py.
param(
    [ValidateSet('setup', 'check', 'noop', 'smoke')]
    [string]$Task = 'check'
)

$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    & uv run --locked --extra dev python scripts/dev.py $Task
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    Pop-Location
}
