$ErrorActionPreference = "Continue"

$root = $PSScriptRoot

Write-Host "`n========== SERVER TESTS ==========" -ForegroundColor Cyan
Set-Location "$root\server"
pytest --cov=src --cov-report=term-missing --cov-report=html:reports/coverage -q
$serverExitCode = $LASTEXITCODE

Write-Host "`n========== TIME OFF SERVICE TESTS ==========" -ForegroundColor Cyan
Set-Location "$root\time_off_service"
pytest --cov=src --cov-report=term-missing --cov-report=html:reports/coverage -q
$timeOffExitCode = $LASTEXITCODE

Write-Host "`n========== CLIENT TESTS ==========" -ForegroundColor Cyan
Set-Location "$root\client"
npm run test -- --run
$clientExitCode = $LASTEXITCODE

Set-Location $root

Write-Host "`n========== RESULTS ==========" -ForegroundColor Cyan
Write-Host "Server: $serverExitCode"
Write-Host "Time Off Service: $timeOffExitCode"
Write-Host "Client: $clientExitCode"

if ($serverExitCode -ne 0 -or $timeOffExitCode -ne 0 -or $clientExitCode -ne 0) {
    exit 1
}

Write-Host "`nAll tests passed!" -ForegroundColor Green

