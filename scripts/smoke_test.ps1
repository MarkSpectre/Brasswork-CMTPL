# Smoke test: run the tests, then the offline Phase 1 pipeline on the supplied data.
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "== Python tests =="
python -m pytest
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "== Offline pipeline =="
python -m pipeline --input data --output output --offline
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "== Output files =="
Get-ChildItem output | Select-Object Name, Length | Format-Table -AutoSize
