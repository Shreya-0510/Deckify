$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Split-Path -Parent $ScriptDir
Set-Location $BackendDir

function Run-Step {
  param([string]$Command)
  Write-Host "`n$ $Command" -ForegroundColor Cyan
  Invoke-Expression $Command
}

function Wait-ForJob {
  param(
    [string]$JobId,
    [int]$TimeoutSeconds = 120
  )

  $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  while ((Get-Date) -lt $deadline) {
    $pollCmd = "Invoke-RestMethod -Method Get -Uri http://localhost:8000/api/v1/jobs/$JobId"
    Write-Host "`n$ $pollCmd" -ForegroundColor Cyan
    $job = Invoke-RestMethod -Method Get -Uri "http://localhost:8000/api/v1/jobs/$JobId"
    $json = $job | ConvertTo-Json -Depth 10
    Write-Host $json

    if ($job.status -eq "succeeded" -or $job.status -eq "failed") {
      return $job
    }

    Start-Sleep -Seconds 2
  }

  throw "Timed out waiting for job $JobId"
}

Write-Host "=== Deckify Interview Demo (PowerShell) ===" -ForegroundColor Green

Run-Step "docker compose up -d --build"

Write-Host "`n--- Forced Failure Demo ---" -ForegroundColor Yellow
Run-Step "$env:DECK_FAIL_PROB='1.0'; docker compose up -d --force-recreate api worker"
$failTriggerCmd = "Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/deck/generate -ContentType 'application/json' -Body '{\"templateId\":1}'"
Write-Host "`n$ $failTriggerCmd" -ForegroundColor Cyan
$failedJob = Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/v1/deck/generate" -ContentType "application/json" -Body '{"templateId":1}'
Write-Host ($failedJob | ConvertTo-Json -Depth 5)
$failedResult = Wait-ForJob -JobId $failedJob.jobId -TimeoutSeconds 120
Write-Host "`nFinal forced-failure status: $($failedResult.status)" -ForegroundColor Magenta

Write-Host "`n--- Success Demo ---" -ForegroundColor Yellow
Run-Step "$env:DECK_FAIL_PROB='0.0'; docker compose up -d --force-recreate api worker"
$successTriggerCmd = "Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/deck/generate -ContentType 'application/json' -Body '{\"templateId\":1}'"
Write-Host "`n$ $successTriggerCmd" -ForegroundColor Cyan
$successJob = Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/v1/deck/generate" -ContentType "application/json" -Body '{"templateId":1}'
Write-Host ($successJob | ConvertTo-Json -Depth 5)
$successResult = Wait-ForJob -JobId $successJob.jobId -TimeoutSeconds 120
Write-Host "`nFinal success status: $($successResult.status)" -ForegroundColor Magenta

Write-Host "`n=== Demo Complete ===" -ForegroundColor Green
