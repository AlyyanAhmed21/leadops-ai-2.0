[CmdletBinding()]
param(
    [string]$ApiBaseUrl = "http://127.0.0.1:8000",
    [string]$WebhookUrl = "http://localhost:5678/webhook/leadops-qualify"
)

$ErrorActionPreference = "Stop"
$Api = "$($ApiBaseUrl.TrimEnd('/'))/api/v1"
$RunId = (Get-Date -Format "yyyyMMddHHmmss") + "-" + [guid]::NewGuid().ToString("N").Substring(0,6)
$Results = [System.Collections.Generic.List[object]]::new()

function Add-Check {
    param([string]$Name, [bool]$Passed, [string]$Detail)
    $Results.Add([pscustomobject]@{
        Check = $Name
        Status = if ($Passed) { "PASS" } else { "FAIL" }
        Detail = $Detail
    })
    $color = if ($Passed) { "Green" } else { "Red" }
    Write-Host ("[{0}] {1} - {2}" -f $(if ($Passed) {"PASS"} else {"FAIL"}), $Name, $Detail) -ForegroundColor $color
}

function Invoke-Json {
    param([string]$Url, [string]$Method = "GET", $Body = $null)
    $params = @{
        Uri = $Url
        Method = $Method
        TimeoutSec = 180
    }
    if ($null -ne $Body) {
        $params.ContentType = "application/json"
        $params.Body = ConvertTo-Json -InputObject $Body -Depth 12
    }
    Invoke-RestMethod @params
}

$Scenarios = @(
    @{
        Name = "Weak"
        FirstName = "Weak"
        Company = "Synthetic Weak Prospect"
        Notes = "The prospect has no approved budget and no allocated funding. The contact is unsure who makes the purchasing decision and cannot identify the final authority. The business has no clearly defined requirement or active project for AI lead qualification. They are only casually researching possible automation options and have no implementation schedule or target date."
    },
    @{
        Name = "Intermediate"
        FirstName = "Intermediate"
        Company = "Synthetic Intermediate Prospect"
        Notes = "The company has approximately 120 employees and is exploring AI lead qualification and CRM automation. The project scope is not finalized and no budget has been approved. The contact is an IT Manager, while the CTO is expected to approve the purchase. The company may consider implementation within 3 to 6 months, depending on scope and budget approval."
    },
    @{
        Name = "Strong"
        FirstName = "Strong"
        Company = "Synthetic Strong Prospect"
        Notes = "The company has an approved budget of approximately USD 25,000 for AI-powered lead qualification and CRM automation. The contact is the CTO and final decision-maker. The company has a clearly defined requirement to automate inbound lead scoring and HubSpot CRM routing. Vendor selection is planned within 30 days, with implementation expected to begin within 60 days. The team is actively evaluating solutions and is ready to proceed."
    }
)

Write-Host "`nLeadOps AI 2.0 - Live BANT Scenario Validation" -ForegroundColor Cyan
Write-Host "Run ID: $RunId"
Write-Host "API: $ApiBaseUrl"
Write-Host "Webhook: $WebhookUrl"
Write-Host "This creates 3 synthetic database records and invokes Gemini 3 times."
Write-Host "No HubSpot sync is requested by this script.`n"

# Confirm services before creating records.
try {
    $health = Invoke-Json "$ApiBaseUrl/health"
    Add-Check "Backend health" ($null -ne $health) "API responded."
} catch {
    Add-Check "Backend health" $false $_.Exception.Message
    throw "Backend unavailable. No test leads were created."
}

try {
    $n8nHealth = Invoke-Json "http://localhost:5678/healthz"
    Add-Check "n8n health" ($null -ne $n8nHealth) "n8n responded."
} catch {
    Add-Check "n8n health" $false $_.Exception.Message
    throw "n8n unavailable. No test leads were created."
}

foreach ($scenario in $Scenarios) {
    Write-Host "`n========== $($scenario.Name.ToUpper()) SCENARIO ==========" -ForegroundColor Cyan

    $email = "leadops.$($scenario.Name.ToLower()).$RunId@example.com"
    $requestId = "bant-$($scenario.Name.ToLower())-$RunId"

    try {
        # 1. Create a unique synthetic lead.
        $leadPayload = @{
            first_name = $scenario.FirstName
            last_name = "BANTTest"
            email = $email
            company = $scenario.Company
            job_title = "Synthetic QA Contact"
            source = "phase3-4-bant-validation"
            qualification_notes = $scenario.Notes
        }

        $lead = Invoke-Json "$Api/leads" "POST" $leadPayload
        $leadId = [string]$lead.id
        Add-Check "$($scenario.Name): lead created" (-not [string]::IsNullOrWhiteSpace($leadId)) "Lead ID: $leadId"

        if ([string]::IsNullOrWhiteSpace($leadId)) {
            continue
        }

        # 2. Execute the live qualification workflow.
        $webhookPayload = @{
            lead_id = $leadId
            request_id = $requestId
            idempotency_key = $requestId
            api_base_url = $ApiBaseUrl
        }

        $first = Invoke-Json $WebhookUrl "POST" $webhookPayload

        $firstSuccess = ($first.success -eq $true -and $first.status -eq "succeeded")
        Add-Check "$($scenario.Name): qualification succeeded" $firstSuccess "success=$($first.success); status=$($first.status)"

        $firstIdsValid = (
            -not [string]::IsNullOrWhiteSpace([string]$first.job_id) -and
            -not [string]::IsNullOrWhiteSpace([string]$first.result_id)
        )
        Add-Check "$($scenario.Name): job and result IDs returned" $firstIdsValid "job=$($first.job_id); result=$($first.result_id)"

        if (-not $firstSuccess -or -not $firstIdsValid) {
            continue
        }

        # 3. Verify the job persisted in the backend.
        $jobsResponse = Invoke-Json "$Api/leads/$leadId/qualification-jobs"
        $jobs = if ($jobsResponse -is [array]) {
            $jobsResponse
        } elseif ($jobsResponse.items) {
            $jobsResponse.items
        } else {
            @($jobsResponse)
        }

        $job = @($jobs) | Where-Object { $_.request_id -eq $requestId } | Select-Object -First 1
        $jobValid = (
            $null -ne $job -and
            [string]$job.id -eq [string]$first.job_id -and
            [string]$job.status -eq "succeeded" -and
            [string]$job.result_id -eq [string]$first.result_id -and
            [string]::IsNullOrWhiteSpace([string]$job.last_error)
        )
        Add-Check "$($scenario.Name): persisted job matches webhook" $jobValid "request=$requestId; status=$($job.status)"

        # 4. Verify the lead received a qualification score.
        $updatedLead = Invoke-Json "$Api/leads/$leadId"
        $scoreValid = ($null -ne $updatedLead.score -and $updatedLead.tier -in @("cold","warm","hot"))
        Add-Check "$($scenario.Name): lead has qualification score and tier" $scoreValid "score=$($updatedLead.score); tier=$($updatedLead.tier)"

        # 5. Replay the exact same request. It must return the same job/result.
        $replay = Invoke-Json $WebhookUrl "POST" $webhookPayload
        $replayValid = (
            $replay.success -eq $true -and
            [string]$replay.job_id -eq [string]$first.job_id -and
            [string]$replay.result_id -eq [string]$first.result_id
        )
        Add-Check "$($scenario.Name): idempotent replay" $replayValid "same job=$($replay.job_id); same result=$($replay.result_id)"
    }
    catch {
        Add-Check "$($scenario.Name): scenario execution" $false $_.Exception.Message
        Write-Host "Continuing to the next scenario." -ForegroundColor Yellow
    }
}

$passed = @($Results | Where-Object Status -eq "PASS").Count
$failed = @($Results | Where-Object Status -eq "FAIL").Count

$reportPath = Join-Path (Get-Location) "reports\BANT_SCENARIO_RESULTS_$RunId.md"
$report = @(
    "# Live BANT Scenario Validation"
    ""
    "- Run ID: $RunId"
    "- Date: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
    "- Passed: $passed"
    "- Failed: $failed"
    ""
    "| Check | Status | Detail |"
    "|---|---|---|"
)

foreach ($result in $Results) {
    $detail = ([string]$result.Detail).Replace("|", "\|").Replace("`r", " ").Replace("`n", " ")
    $report += "| $($result.Check) | $($result.Status) | $detail |"
}

$report | Set-Content -Path $reportPath -Encoding UTF8

Write-Host "`n========== FINAL SUMMARY ==========" -ForegroundColor Cyan
$Results | Format-Table -AutoSize
Write-Host "Passed: $passed | Failed: $failed"
Write-Host "Report: $reportPath"

if ($failed -gt 0) {
    exit 1
}
exit 0