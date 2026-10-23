[CmdletBinding()]
param(
    [string]$ApiBaseUrl = "http://127.0.0.1:8000",
    [string]$ApiBase = "http://127.0.0.1:8000",
    [string]$WebhookUrl = "http://localhost:5678/webhook/leadops-qualify",
    [string]$LeadId = "051a79ca-e7da-4b31-8b9f-494aa08d44a3",
    [string]$RequestId = ""
)

$ErrorActionPreference = "Stop"
$script:Passed = 0
$script:Failed = 0
$script:Results = [System.Collections.Generic.List[object]]::new()

function Add-Check {
    param([string]$Name, [bool]$Passed, [string]$Detail)
    if ($Passed) { $script:Passed++ } else { $script:Failed++ }
    $script:Results.Add([pscustomobject]@{
        Check = $Name
        Status = if ($Passed) { "PASS" } else { "FAIL" }
        Detail = $Detail
    })
    $color = if ($Passed) { "Green" } else { "Red" }
    Write-Host ("[{0}] {1} - {2}" -f $(if ($Passed) {"PASS"} else {"FAIL"}), $Name, $Detail) -ForegroundColor $color
}

function Invoke-JsonGet {
    param([string]$Uri)
    return Invoke-RestMethod -Uri $Uri -Method GET -TimeoutSec 20
}

Write-Host "`nLeadOps AI 2.0 - Phase 2 End-to-End Verification" -ForegroundColor Cyan
Write-Host "API: $ApiBaseUrl"
Write-Host "Webhook: $WebhookUrl"
Write-Host "Lead: $LeadId"

if ([string]::IsNullOrWhiteSpace($RequestId)) {
    $RequestId = "phase2-e2e-" + (Get-Date -Format "yyyyMMdd-HHmmss") + "-" + ([guid]::NewGuid().ToString("N").Substring(0, 6))
}
Write-Host "Request ID: $RequestId`n"

# 1. API health
try {
    $health = Invoke-JsonGet -Uri "$ApiBaseUrl/health"
    Add-Check "FastAPI health endpoint" ($null -ne $health) ("GET /health responded: " + ($health | ConvertTo-Json -Compress -Depth 5))
} catch {
    Add-Check "FastAPI health endpoint" $false $_.Exception.Message
    Write-Host "`nAPI health failed. Fix that first; remaining checks cannot be trusted." -ForegroundColor Red
    $script:Results | Format-Table -AutoSize
    exit 1
}

# 2. Lead exists
try {
    $lead = Invoke-JsonGet -Uri "$ApiBaseUrl/api/v1/leads/$LeadId"
    $leadReturnedId = [string]$lead.id
    Add-Check "Test lead exists" ($leadReturnedId -eq $LeadId) ("Returned lead ID: $leadReturnedId")
} catch {
    Add-Check "Test lead exists" $false $_.Exception.Message
    Write-Host "`nLead lookup failed. Check LeadId and backend availability." -ForegroundColor Red
    $script:Results | Format-Table -AutoSize
    exit 1
}

# 3. Execute actual n8n workflow once
$body = @{
    lead_id = $LeadId
    request_id = $RequestId
    idempotency_key = $RequestId
    api_base_url = $ApiBaseUrl
} | ConvertTo-Json

try {
    $response = Invoke-RestMethod `
        -Uri $WebhookUrl `
        -Method POST `
        -ContentType "application/json" `
        -Body $body `
        -TimeoutSec 180

    $responseSuccess = ($response.success -eq $true)
    Add-Check "Webhook reports success" $responseSuccess ("success=$($response.success); status=$($response.status)")
    $responseLeadMatch = ([string]$response.lead_id -eq $LeadId)
    Add-Check "Webhook returns matching lead ID" $responseLeadMatch ("lead_id=$($response.lead_id)")
    $responseHasResult = -not [string]::IsNullOrWhiteSpace([string]$response.result_id)
    Add-Check "Webhook returns result_id" $responseHasResult ("result_id=$($response.result_id)")
    $responseHasJob = -not [string]::IsNullOrWhiteSpace([string]$response.job_id)
    Add-Check "Webhook returns job_id" $responseHasJob ("job_id=$($response.job_id)")
    $responseSucceeded = ([string]$response.status -eq "succeeded")
    Add-Check "Webhook status is succeeded" $responseSucceeded ("status=$($response.status)")
} catch {
    Add-Check "Webhook execution" $false $_.Exception.Message
    Write-Host "`nWebhook execution failed. See the n8n execution details and FastAPI logs." -ForegroundColor Red
    $script:Results | Format-Table -AutoSize
    exit 1
}

# 4. Read job records and verify the returned job/result IDs match persisted state
try {
    $jobsUrl = "$ApiBase/api/v1/leads/$LeadId/qualification-jobs"
    $jobs = Invoke-RestMethod -Uri $jobsUrl -Method Get
    $job = @($jobs) | Where-Object {$_.request_id -eq $RequestId } | Select-Object -First 1

    Add-Check "Job record found for request" ($null -ne $job) ("request_id=$RequestId")
    if ($null -ne $job) {
        $jobIdMatches = ([string]$job.id -eq [string]$response.job_id)
        Add-Check "Persisted job ID matches webhook" $jobIdMatches ("API job id=$($job.id); webhook job_id=$($response.job_id)")
        $jobStatusMatches = ([string]$job.status -eq "succeeded")
        Add-Check "Persisted job status is succeeded" $jobStatusMatches ("status=$($job.status)")
        $jobResultMatches = (
            -not [string]::IsNullOrWhiteSpace([string]$job.result_id) -and
            [string]$job.result_id -eq [string]$response.result_id
        )
        Add-Check "Persisted result_id matches webhook" $jobResultMatches ("API result_id=$($job.result_id); webhook result_id=$($response.result_id)")
        $noError = [string]::IsNullOrWhiteSpace([string]$job.last_error)
        Add-Check "Successful job has no last_error" $noError ("last_error=$($job.last_error)")
    }
} catch {
    Add-Check "Read persisted job state" $false $_.Exception.Message
}

Write-Host "`n--- Summary ---" -ForegroundColor Cyan
$script:Results | Format-Table -AutoSize
Write-Host ("Passed: {0} | Failed: {1}" -f $script:Passed, $script:Failed)
Write-Host "Request ID: $RequestId"
if ($null -ne $response) {
    Write-Host ("Job ID: {0}" -f $response.job_id)
    Write-Host ("Result ID: {0}" -f $response.result_id)
}
if ($script:Failed -gt 0) {
    Write-Host "PHASE 2 E2E VERIFICATION: FAIL" -ForegroundColor Red
    exit 1
}
Write-Host "PHASE 2 E2E VERIFICATION: PASS" -ForegroundColor Green
exit 0
