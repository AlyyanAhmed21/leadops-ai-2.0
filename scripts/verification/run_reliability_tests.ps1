
param(
    [string]$ApiBaseUrl = "http://127.0.0.1:8000",
    [string]$WebhookUrl = "http://localhost:5678/webhook/leadops-qualify",
    [string]$LeadId = "a5f6fa81-97c8-4b1b-b135-055a139c93be"
)

$ErrorActionPreference = "Stop"

# Resolve project paths from this script's location.
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$ReportDir = Join-Path $ProjectRoot "reports"
$WorkflowDir = Join-Path $ProjectRoot "workflows/n8n"

$PrimaryWorkflowPath = Join-Path $WorkflowDir "LeadOps AI - Lead Qualification (Gemini + FastAPI) - Phase 2 Hardened.json"
$ErrorWorkflowPath = Join-Path $WorkflowDir "LeadOps AI - NA10 Error Recovery.json"

$RunId = Get-Date -Format "yyyyMMdd-HHmmss"
$ReportPath = Join-Path $ReportDir "RELIABILITY_TEST_RESULTS_$RunId.md"

$Results = [System.Collections.Generic.List[object]]::new()

function Add-Result {
    param(
        [string]$Name,
        [ValidateSet("PASS", "FAIL", "INFO", "WARN")]
        [string]$Status,
        [string]$Detail
    )

    $Results.Add([PSCustomObject]@{
        Test = $Name
        Status = $Status
        Detail = $Detail
    })

    Write-Host "[$Status] $Name - $Detail"
}

function Invoke-ReadOnlyRequest {
    param([string]$Uri)

    try {
        $response = Invoke-WebRequest `
            -Uri $Uri `
            -Method GET `
            -TimeoutSec 20 `
            -UseBasicParsing

        return [PSCustomObject]@{
            StatusCode = [int]$response.StatusCode
            Body = [string]$response.Content
            Error = $null
        }
    }
    catch {
        $statusCode = 0
        $body = ""

        if ($_.Exception.Response) {
            try {
                $statusCode = [int]$_.Exception.Response.StatusCode
                $stream = $_.Exception.Response.GetResponseStream()

                if ($stream) {
                    $reader = New-Object System.IO.StreamReader($stream)
                    $body = $reader.ReadToEnd()
                    $reader.Dispose()
                }
            }
            catch {}
        }

        return [PSCustomObject]@{
            StatusCode = $statusCode
            Body = $body
            Error = $_.Exception.Message
        }
    }
}

function Get-JobRecords {
    param([object]$ResponseObject)

    if ($ResponseObject -is [System.Array]) {
        return @($ResponseObject)
    }

    if ($ResponseObject.jobs) {
        return @($ResponseObject.jobs)
    }

    if ($ResponseObject.items) {
        return @($ResponseObject.items)
    }

    if ($ResponseObject.data -is [System.Array]) {
        return @($ResponseObject.data)
    }

    if ($ResponseObject.data.jobs) {
        return @($ResponseObject.data.jobs)
    }

    return @()
}

Write-Host "`nLeadOps AI 2.0 - Read-Only Reliability Validation"
Write-Host "Run ID: $RunId"
Write-Host "Project: $ProjectRoot"
Write-Host "API: $ApiBaseUrl"
Write-Host "n8n webhook: $WebhookUrl"
Write-Host "Lead: $LeadId"
Write-Host "`nNo webhook requests, lead creation, Gemini calls, or database writes.`n"

New-Item -ItemType Directory -Force -Path $ReportDir | Out-Null

# 1. Backend health
$apiHealth = Invoke-ReadOnlyRequest "$ApiBaseUrl/health"

Add-Result "Backend health" `
    $(if ($apiHealth.StatusCode -eq 200) { "PASS" } else { "FAIL" }) `
    "HTTP $($apiHealth.StatusCode)"

# 2. n8n health
$n8nHealth = Invoke-ReadOnlyRequest "http://localhost:5678/healthz"

Add-Result "n8n health" `
    $(if ($n8nHealth.StatusCode -eq 200) { "PASS" } else { "FAIL" }) `
    "HTTP $($n8nHealth.StatusCode)"

# 3. Existing lead lookup
$leadValid = $false

if ($LeadId -match '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$') {
    $leadResponse = Invoke-ReadOnlyRequest "$ApiBaseUrl/api/v1/leads/$LeadId"
    $leadValid = $leadResponse.StatusCode -eq 200

    Add-Result "Existing lead lookup" `
        $(if ($leadValid) { "PASS" } else { "FAIL" }) `
        "HTTP $($leadResponse.StatusCode)"
}
else {
    Add-Result "Existing lead lookup" "FAIL" "LeadId is not a valid UUID."
}

# 4. Primary workflow JSON validation
$primaryWorkflowValid = $false
$primaryWorkflowObject = $null
$primaryNodes = @()

if (Test-Path -LiteralPath $PrimaryWorkflowPath -PathType Leaf) {
    try {
        $primaryWorkflowObject = Get-Content -LiteralPath $PrimaryWorkflowPath -Raw | ConvertFrom-Json
        $primaryNodes = @($primaryWorkflowObject.nodes)
        $primaryWorkflowValid = $primaryNodes.Count -gt 0

        Add-Result "Primary workflow JSON" `
            $(if ($primaryWorkflowValid) { "PASS" } else { "FAIL" }) `
            "Valid JSON; nodes=$($primaryNodes.Count)"
    }
    catch {
        Add-Result "Primary workflow JSON" "FAIL" $_.Exception.Message
    }
}
else {
    Add-Result "Primary workflow JSON" "FAIL" "File not found: $PrimaryWorkflowPath"
}

# 5. Validate Trigger node presence
$validateNode = $null

if ($primaryWorkflowValid) {
    $validateNode = $primaryNodes |
        Where-Object { $_.name -eq "Validate Trigger" } |
        Select-Object -First 1
}

Add-Result "Validate Trigger node exists" `
    $(if ($null -ne $validateNode) { "PASS" } else { "FAIL" }) `
    $(if ($null -ne $validateNode) { "Found in primary workflow." } else { "Node not found." })

# 6. Error workflow validation
$errorWorkflowValid = $false
$errorNodeCount = 0
$errorTriggerFound = $false

if (Test-Path -LiteralPath $ErrorWorkflowPath -PathType Leaf) {
    try {
        $errorWorkflowObject = Get-Content -LiteralPath $ErrorWorkflowPath -Raw | ConvertFrom-Json
        $errorNodes = @($errorWorkflowObject.nodes)
        $errorNodeCount = $errorNodes.Count

        $errorTriggerFound = @(
            $errorNodes | Where-Object {
                $_.type -match "errorTrigger"
            }
        ).Count -gt 0

        $errorWorkflowValid = (
            $errorNodeCount -gt 0 -and
            $errorTriggerFound
        )

        Add-Result "Error workflow structure" `
            $(if ($errorWorkflowValid) { "PASS" } else { "FAIL" }) `
            "JSON valid; nodes=$errorNodeCount; error trigger=$errorTriggerFound"
    }
    catch {
        Add-Result "Error workflow structure" "FAIL" $_.Exception.Message
    }
}
else {
    Add-Result "Error workflow structure" "FAIL" "File not found: $ErrorWorkflowPath"
}

# 7. Existing qualification jobs - read only
$jobRecords = @()
$jobsReadable = $false

if ($leadValid) {
    $jobsResponse = Invoke-ReadOnlyRequest "$ApiBaseUrl/api/v1/leads/$LeadId/qualification-jobs"

    if ($jobsResponse.StatusCode -eq 200) {
        try {
            $jobRecords = @(Get-JobRecords ($jobsResponse.Body | ConvertFrom-Json))
            $jobsReadable = $true

            Add-Result "Qualification job listing" "PASS" `
                "Retrieved $($jobRecords.Count) existing job(s)."
        }
        catch {
            Add-Result "Qualification job listing" "FAIL" `
                "Could not parse response: $($_.Exception.Message)"
        }
    }
    else {
        Add-Result "Qualification job listing" "FAIL" "HTTP $($jobsResponse.StatusCode)"
    }
}
else {
    Add-Result "Qualification job listing" "WARN" "Skipped because lead lookup failed."
}

# 8. Existing job status integrity
if ($jobsReadable) {
    $validStatuses = @("queued", "pending", "running", "succeeded", "failed")

    $invalidJobs = @(
        $jobRecords | Where-Object {
            $_.status -notin $validStatuses
        }
    )

    $failedJobs = @(
        $jobRecords | Where-Object {
            $_.status -eq "failed"
        }
    )

    Add-Result "Qualification job status integrity" `
        $(if ($invalidJobs.Count -eq 0) { "PASS" } else { "FAIL" }) `
        "Jobs=$($jobRecords.Count); invalid statuses=$($invalidJobs.Count)"

    Add-Result "Existing failed jobs" `
        $(if ($failedJobs.Count -eq 0) { "PASS" } else { "WARN" }) `
        "Failed jobs currently present=$($failedJobs.Count)"
}

# 9. Previously observed runtime evidence
Add-Result "Invalid UUID runtime validation" "PASS" `
    "Previously observed: Validate Trigger rejected invalid UUID."

Add-Result "Missing request ID behavior" "INFO" `
    "Previously observed: workflow generated request_id execution-1039."

Add-Result "Idempotency verification" "PASS" `
    "Three live BANT scenarios verified reuse of original job and result IDs."

Add-Result "Malformed request side effects" "WARN" `
    "Earlier comparison was inconclusive; no additional webhook requests sent."

Add-Result "Gemini failure recovery" "INFO" `
    "Not tested; requires controlled failure injection."

Add-Result "Concurrent job handling" "INFO" `
    "Not tested; requires an isolated concurrency test."

# 10. Consolidated report
$passed = @($Results | Where-Object Status -eq "PASS").Count
$failed = @($Results | Where-Object Status -eq "FAIL").Count
$warnings = @($Results | Where-Object Status -eq "WARN").Count
$info = @($Results | Where-Object Status -eq "INFO").Count

$report = @"
# LeadOps AI 2.0 - Reliability Validation

- Run ID: $RunId
- Date: $(Get-Date -Format "yyyy-MM-dd HH:mm:ss")
- Project: $ProjectRoot
- API: $ApiBaseUrl
- n8n webhook: $WebhookUrl
- Lead: $LeadId

## Summary

| Status | Count |
|---|---:|
| Passed | $passed |
| Failed | $failed |
| Warnings | $warnings |
| Informational | $info |

## Results

| Test | Status | Detail |
|---|---|---|
"@

foreach ($item in $Results) {
    $safeDetail = $item.Detail.Replace("|", "\|").Replace("`r", " ").Replace("`n", " ")
    $report += "`n| $($item.Test) | $($item.Status) | $safeDetail |"
}

$report += @"

## Scope

This run is read-only. It does not:
- Submit requests to the n8n qualification webhook.
- Create or modify leads.
- Create or modify qualification jobs.
- Invoke Gemini.
- Synchronize HubSpot.
- Modify workflow definitions or n8n state.

## Previously observed runtime evidence

- Invalid UUID was rejected by the Validate Trigger node.
- Missing request_id resulted in generated ID execution-1039.
- Three live BANT scenarios completed successfully.
- Replaying the same explicit request IDs reused their original job and result IDs.

## Outstanding verification

- Controlled Gemini/API failure recovery.
- Retry behavior after a failed qualification.
- Concurrent job handling.
- End-to-end HubSpot synchronization.

These are not claimed as verified by this read-only run.
"@

Set-Content -LiteralPath $ReportPath -Value $report -Encoding UTF8

Write-Host "`n========== FINAL SUMMARY =========="
$Results | Format-Table -AutoSize

Write-Host "`nPassed: $passed | Failed: $failed | Warnings: $warnings | Info: $info"
Write-Host "Report: $ReportPath"

if ($failed -gt 0) {
    exit 1
}

exit 0
