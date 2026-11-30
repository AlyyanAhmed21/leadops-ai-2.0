[CmdletBinding()]
param(
    [string]$BackendUrl = "http://127.0.0.1:8000",
    [string]$FrontendUrl = "http://127.0.0.1:5173",
    [string]$N8nUrl = "http://127.0.0.1:5678"
)

$ErrorActionPreference = "Stop"
$Root = (Get-Location).Path
$ReportDir = Join-Path $Root "reports"
$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$ReportPath = Join-Path $ReportDir "PHASE3_4_TEST_RESULTS_$Timestamp.md"
$Results = [System.Collections.Generic.List[object]]::new()

New-Item -ItemType Directory -Force -Path $ReportDir | Out-Null

function Add-Result {
    param(
        [string]$Name,
        [string]$Status,
        [string]$Details
    )

    $Results.Add([PSCustomObject]@{
        Name = $Name
        Status = $Status
        Details = ($Details -replace '\r?\n', ' ').Trim()
    })

    $color = switch ($Status) {
        "PASS" { "Green" }
        "FAIL" { "Red" }
        default { "Yellow" }
    }

    Write-Host "[$Status] $Name" -ForegroundColor $color
    if ($Details) { Write-Host "       $Details" }
}

function Test-HttpEndpoint {
    param(
        [string]$Name,
        [string]$Url
    )

    try {
        $response = Invoke-WebRequest -Uri $Url -TimeoutSec 8 -UseBasicParsing
        Add-Result $Name "PASS" "HTTP $($response.StatusCode): $Url"
        return $true
    }
    catch {
        Add-Result $Name "BLOCKED" "$Url - $($_.Exception.Message)"
        return $false
    }
}

function Invoke-Check {
    param(
        [string]$Name,
        [string]$WorkingDirectory,
        [string]$File,
        [string[]]$Arguments
    )

    Write-Host "`n========== $Name ==========" -ForegroundColor Cyan

    $output = & $File @Arguments 2>&1
    $exitCode = $LASTEXITCODE
    $details = ($output | Out-String).Trim()

    if ($exitCode -eq 0) {
        Add-Result $Name "PASS" "Exit code 0. $details"
    }
    else {
        Add-Result $Name "FAIL" "Exit code $exitCode. $details"
    }

    return $exitCode -eq 0
}

Write-Host "`nLeadOps AI 2.0 - Consolidated Validation" -ForegroundColor Cyan
Write-Host "Repository: $Root"
Write-Host "Report: $ReportPath"

# 1. Backend regression suite
$python = (Get-Command python -ErrorAction Stop).Source

$backendPassed = Invoke-Check `
    -Name "Backend pytest suite" `
    -WorkingDirectory $Root `
    -File $python `
    -Arguments @("-m", "pytest", "backend/tests", "-v")

# 2. Frontend production build
$npm = (Get-Command npm.cmd -ErrorAction Stop).Source

$frontendPassed = Invoke-Check `
    -Name "Frontend production build" `
    -WorkingDirectory $Root `
    -File $npm `
    -Arguments @("--prefix", "frontend", "run", "build")

# 3. Offline n8n workflow validation
Write-Host "`n========== N8N WORKFLOW VALIDATION ==========" -ForegroundColor Cyan

$workflowFiles = @(
    Get-ChildItem (Join-Path $Root "workflows/n8n") -Filter "*.json" -File
)

if ($workflowFiles.Count -eq 0) {
    Add-Result "n8n workflow exports" "FAIL" "No JSON workflow files found."
}
else {
    foreach ($file in $workflowFiles) {
        try {
            $workflow = Get-Content $file.FullName -Raw | ConvertFrom-Json

            $nodes = @($workflow.nodes)
            $nodeNames = @($nodes | ForEach-Object { $_.name })
            $duplicates = @($nodeNames | Group-Object | Where-Object Count -gt 1)

            $problems = [System.Collections.Generic.List[string]]::new()

            if ($nodes.Count -eq 0) {
                $problems.Add("No nodes found.")
            }

            if ($duplicates.Count -gt 0) {
                $problems.Add("Duplicate node names: $(($duplicates.Name) -join ', ')")
            }

            $knownNames = @{}
            foreach ($node in $nodes) {
                $knownNames[$node.name] = $true
            }

            foreach ($source in $workflow.connections.PSObject.Properties) {
                if (-not $knownNames.ContainsKey($source.Name)) {
                    $problems.Add("Unknown connection source: $($source.Name)")
                }

                foreach ($output in $source.Value.PSObject.Properties) {
                    foreach ($branch in @($output.Value)) {
                        foreach ($connection in @($branch)) {
                            if (-not $knownNames.ContainsKey($connection.node)) {
                                $problems.Add("Unknown target node: $($connection.node)")
                            }
                        }
                    }
                }
            }
            # Terminal nodes are valid; connection references are validated above.


            if ($problems.Count -eq 0) {
                Add-Result "Workflow: $($file.Name)" "PASS" "$($nodes.Count) nodes; connection references valid."
            }
            else {
                Add-Result "Workflow: $($file.Name)" "FAIL" ($problems -join "; ")
            }
        }
        catch {
            Add-Result "Workflow: $($file.Name)" "FAIL" $_.Exception.Message
        }
    }
}

# 4. Live service availability
Write-Host "`n========== LOCAL SERVICE CHECKS ==========" -ForegroundColor Cyan

$backendAvailable = Test-HttpEndpoint "FastAPI health" "$BackendUrl/health"
$frontendAvailable = Test-HttpEndpoint "Frontend availability" "$FrontendUrl/"
$n8nAvailable = Test-HttpEndpoint "n8n health" "$N8nUrl/healthz"

# 5. Read-only dashboard/API smoke checks.
if ($frontendAvailable -and $backendAvailable) {
    Write-Host "`n========== DASHBOARD READ-ONLY API CHECKS ==========" -ForegroundColor Cyan

    $api = "$BackendUrl/api/v1"

    foreach ($check in @(
        @{ Name = "Leads endpoint"; Url = "$api/leads?limit=100" },
        @{ Name = "Analytics summary"; Url = "$api/leads/analytics/summary" },
        @{ Name = "Integration jobs"; Url = "$api/integrations/jobs?limit=50" },
        @{ Name = "HubSpot status"; Url = "$api/integrations/hubspot/status" }
    )) {
        try {
            $response = Invoke-RestMethod -Uri $check.Url -Method GET -TimeoutSec 15
            Add-Result $check.Name "PASS" "Read-only endpoint returned a response."
        }
        catch {
            Add-Result $check.Name "FAIL" "$($_.Exception.Message)"
        }
    }
}
else {
    Add-Result "Dashboard/API smoke checks" "BLOCKED" "Frontend or backend unavailable."
}
# 6. Summarize
$passed = @($Results | Where-Object Status -eq "PASS").Count
$failed = @($Results | Where-Object Status -eq "FAIL").Count
$blocked = @($Results | Where-Object Status -eq "BLOCKED").Count

$lines = [System.Collections.Generic.List[string]]::new()

$lines.Add("# LeadOps AI 2.0 - Consolidated Validation")
$lines.Add("")
$lines.Add("- **Date:** $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')")
$lines.Add("- **Repository:** $Root")
$lines.Add("- **Backend URL:** $BackendUrl")
$lines.Add("- **Frontend URL:** $FrontendUrl")
$lines.Add("- **n8n URL:** $N8nUrl")
$lines.Add("")
$lines.Add("## Summary")
$lines.Add("")
$lines.Add("| Result | Count |")
$lines.Add("|---|---:|")
$lines.Add("| Passed | $passed |")
$lines.Add("| Failed | $failed |")
$lines.Add("| Blocked / unavailable | $blocked |")
$lines.Add("")
$lines.Add("## Detailed results")
$lines.Add("")
$lines.Add("| Check | Status | Details |")
$lines.Add("|---|---|---|")

foreach ($result in $Results) {
    $safeName = $result.Name -replace '\|', '\|'
    $safeDetails = $result.Details -replace '\|', '\|'
    $lines.Add("| $safeName | $($result.Status) | $safeDetails |")
}

$lines.Add("")
$lines.Add("## Scope and limitations")
$lines.Add("")
$lines.Add("- Backend tests executed from `backend/tests` only.")
$lines.Add("- `backend/test_db.py` was deliberately excluded because it connects through DATABASE_URL.")
$lines.Add("- Frontend verification uses the existing production build.")
$lines.Add("- n8n exports were checked offline; no workflow was imported or modified.")
$lines.Add("- Dashboard smoke checks use the existing script without write/qualification switches.")
$lines.Add("- No lead creation, Gemini execution, HubSpot write, database migration, or cleanup was performed.")
$lines.Add("- A successful build does not establish that the dashboard was visually verified in a browser.")
$lines.Add("")

if ($failed -eq 0 -and $blocked -eq 0) {
    $lines.Add("**Overall status: PASS**")
}
elseif ($failed -gt 0) {
    $lines.Add("**Overall status: FAIL**")
}
else {
    $lines.Add("**Overall status: PARTIAL - one or more services/checks were unavailable.**")
}

$lines | Set-Content -Path $ReportPath -Encoding UTF8

Write-Host "`n========== FINAL SUMMARY ==========" -ForegroundColor Cyan
Write-Host "Passed: $passed" -ForegroundColor Green
Write-Host "Failed: $failed" -ForegroundColor Red
Write-Host "Blocked: $blocked" -ForegroundColor Yellow
Write-Host "Report: $ReportPath" -ForegroundColor Cyan

if ($failed -gt 0) {
    exit 1
}
elseif ($blocked -gt 0) {
    exit 2
}
else {
    exit 0
}


