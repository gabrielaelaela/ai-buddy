$ErrorActionPreference = "Continue"

$results = @{}

# SERVER
Write-Host "`n========== SERVER TESTS ==========" -ForegroundColor Cyan

Push-Location "$PSScriptRoot/server"

& ".\.venv\Scripts\python.exe" -m pytest `
    --cov=src `
    --cov-report=term-missing `
    --cov-report=html:reports/coverage

$results["Server"] = $LASTEXITCODE

Pop-Location


# TIME OFF SERVICE
Write-Host "`n========== TIME OFF SERVICE TESTS ==========" -ForegroundColor Cyan

Push-Location "$PSScriptRoot/time_off_service"

& ".\.venv\Scripts\python.exe" -m pytest `
    --cov=src `
    --cov-report=term-missing `
    --cov-report=html:reports/coverage

$results["Time Off Service"] = $LASTEXITCODE

Pop-Location


# CLIENT
Write-Host "`n========== CLIENT TESTS ==========" -ForegroundColor Cyan

Push-Location "$PSScriptRoot/client"

npm run test:coverage

$results["Client"] = $LASTEXITCODE

Pop-Location


# RESULTS
Write-Host "`n========== FINAL RESULTS ==========" -ForegroundColor Cyan

foreach ($name in $results.Keys) {
    if ($results[$name] -eq 0) {
        Write-Host "${name}: PASSED" -ForegroundColor Green
    }
    else {
        Write-Host "${name}: FAILED (exit code $($results[$name]))" -ForegroundColor Red
    }
}

if (($results.Values | Where-Object { $_ -ne 0 }).Count -eq 0) {
    Write-Host "`nAll tests passed!" -ForegroundColor Green
    exit 0
}

Write-Host "`nSome tests failed!" -ForegroundColor Red
exit 1