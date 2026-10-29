param(
    [string]$BaseUrl = "http://localhost:5173",
    [switch]$CreateTestLead,
    [switch]$RunQualification,
    [switch]$TestHubSpotStatus
)

$ErrorActionPreference = "Stop"
$BaseUrl = $BaseUrl.TrimEnd("/")
$Api = "$BaseUrl/api/v1"
$script:Passed = 0
$script:Failed = 0
$script:CreatedLead = $null

function Write-Result([string]$Name, [bool]$Ok, [string]$Details = "") {
    if ($Ok) {
        $script:Passed++
        Write-Host "[PASS] $Name" -ForegroundColor Green
    } else {
        $script:Failed++
        Write-Host "[FAIL] $Name" -ForegroundColor Red
    }
    if ($Details) { Write-Host "       $Details" }
}

function Invoke-Json([string]$Url, [string]$Method = "GET", $Body = $null) {
    $args = @{ Uri = $Url; Method = $Method; TimeoutSec = 20 }
    if ($null -ne $Body) {
        $args.ContentType = "application/json"
        $args.Body = ($Body | ConvertTo-Json -Depth 10)
    }
    return Invoke-RestMethod @args
}

Write-Host "`nLeadOps AI 2.0 dashboard smoke tests" -ForegroundColor Cyan
Write-Host "Target: $BaseUrl"
Write-Host "These tests do not sync records to HubSpot unless you explicitly do that in the UI.`n"

# Frontend reachability
try {
    $page = Invoke-WebRequest -Uri "$BaseUrl/" -TimeoutSec 15
    Write-Result "Frontend responds with HTTP 200" ($page.StatusCode -eq 200) "HTTP $($page.StatusCode)"
} catch {
    Write-Result "Frontend reachable" $false $_.Exception.Message
    Write-Host "`nStart the frontend first (npm run dev) and rerun this script." -ForegroundColor Yellow
    exit 1
}

# Read-only API checks
try {
    $leadsResponse = Invoke-Json "$Api/leads?limit=100"
    $leads = if ($leadsResponse -is [System.Array]) { $leadsResponse } elseif ($leadsResponse.items) { $leadsResponse.items } elseif ($leadsResponse.leads) { $leadsResponse.leads } else { @() }
    Write-Result "GET /api/v1/leads?limit=100" ($null -ne $leadsResponse) "Returned $($leads.Count) lead records (response shape may be paginated)."
} catch { Write-Result "GET leads endpoint" $false $_.Exception.Message; $leads = @() }

try {
    $analytics = Invoke-Json "$Api/leads/analytics/summary"
    $hasAnalytics = ($null -ne $analytics.total_leads) -and ($null -ne $analytics.status_counts) -and ($null -ne $analytics.tier_counts) -and ($null -ne $analytics.creation_trend)
    Write-Result "GET analytics summary + expected fields" $hasAnalytics "total_leads=$($analytics.total_leads); scored_leads=$($analytics.scored_leads); trend_points=$(@($analytics.creation_trend).Count)"
    if ($hasAnalytics) {
        $trendTotal = 0
        foreach ($point in $analytics.creation_trend) { $trendTotal += [int]$point.count }
        Write-Result "Trend data has non-negative counts" (@($analytics.creation_trend | Where-Object { [int]$_.count -lt 0 }).Count -eq 0) "Sum of displayed trend buckets: $trendTotal"
        Write-Result "Trend contains data points" (@($analytics.creation_trend).Count -gt 0) "$(@($analytics.creation_trend).Count) points"
    }
} catch { Write-Result "GET analytics summary" $false $_.Exception.Message; $analytics = $null }

try {
    $jobsResponse = Invoke-Json "$Api/integrations/jobs?limit=50"
    Write-Result "GET integration/qualification jobs" ($null -ne $jobsResponse) "Endpoint returned a response."
} catch { Write-Result "GET jobs endpoint" $false $_.Exception.Message }

if ($TestHubSpotStatus) {
    try {
        $hubspot = Invoke-Json "$Api/integrations/hubspot/status"
        Write-Result "GET HubSpot status" ($null -ne $hubspot) "configured=$($hubspot.configured); synced=$($hubspot.synced); failed=$($hubspot.failed)"
    } catch { Write-Result "GET HubSpot status" $false $_.Exception.Message }
} else {
    Write-Host "[SKIP] HubSpot status (rerun with -TestHubSpotStatus)" -ForegroundColor DarkYellow
}

# Optional create test lead; this creates a real record in the configured database.
if ($CreateTestLead) {
    $stamp = Get-Date -Format "yyyyMMddHHmmss"
    $payload = @{
        first_name = "LeadOps"
        last_name = "SmokeTest"
        email = "leadops.smoketest.$stamp@example.com"
        company = "LeadOps Automated Test"
        job_title = "QA Test Contact"
        phone = $null
        website = $null
        qualification_notes = "Automated smoke test record. Budget: approved. Authority: decision maker. Need: lead qualification automation. Timeline: within 30 days."
        source = "automated-smoke-test"
    }
    try {
        $script:CreatedLead = Invoke-Json "$Api/leads" "POST" $payload
        $leadId = $script:CreatedLead.id
        Write-Result "Create a uniquely named test lead" ($null -ne $leadId) "id=$leadId; email=$($payload.email)"
        if ($leadId) {
            try {
                $detail = Invoke-Json "$Api/leads/$leadId"
                Write-Result "Read created lead detail" ($detail.id -eq $leadId) "id=$($detail.id); status=$($detail.status)"
            } catch { Write-Result "Read created lead detail" $false $_.Exception.Message }
        }
    } catch { Write-Result "Create test lead" $false $_.Exception.Message }
} else {
    Write-Host "[SKIP] Create lead (rerun with -CreateTestLead; this writes a record to your database)" -ForegroundColor DarkYellow
}

# Optional qualification; may invoke n8n/Gemini and create persisted workflow results.
if ($RunQualification) {
    if (-not $script:CreatedLead) {
        Write-Host "[SKIP] Qualification requires a lead created in this same run. Add -CreateTestLead." -ForegroundColor DarkYellow
    } else {
        try {
            $qualificationUrl = "$BaseUrl/n8n/webhook/leadops-qualify"
            $result = Invoke-Json $qualificationUrl "POST" @{
                lead_id = $script:CreatedLead.id
                request_id = "smoke-test-$($script:CreatedLead.id)-$([guid]::NewGuid().ToString('N'))"
            }
            Write-Result "Qualification webhook accepts the test lead" ($null -ne $result) ($result.message | Out-String).Trim()
            Start-Sleep -Seconds 2
            try {
                $after = Invoke-Json "$Api/leads/$($script:CreatedLead.id)"
                Write-Result "Read lead after qualification request" ($null -ne $after.id) "status=$($after.status); score=$($after.score); tier=$($after.tier)"
            } catch { Write-Result "Read lead after qualification" $false $_.Exception.Message }
        } catch {
            Write-Result "Qualification webhook" $false $_.Exception.Message
            Write-Host "       Check that n8n is running and the production webhook path is active." -ForegroundColor Yellow
        }
    }
} else {
    Write-Host "[SKIP] AI qualification (rerun with -CreateTestLead -RunQualification; may call n8n/Gemini)" -ForegroundColor DarkYellow
}

Write-Host "`nSummary: $script:Passed passed; $script:Failed failed." -ForegroundColor Cyan
if ($script:Failed -gt 0) { exit 1 } else { exit 0 }
