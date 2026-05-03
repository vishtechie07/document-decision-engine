# End-to-end trial: health -> upload demo_policy.txt -> process -> embed RAG ask -> chat answer.
$ErrorActionPreference = "Stop"
$base = if ($env:ENGINE_URL) { $env:ENGINE_URL.TrimEnd("/") } else { "http://localhost:8000" }
$samplesDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)

function Wait-Health {
    param([int]$MaxSec = 120)
    $deadline = (Get-Date).AddSeconds($MaxSec)
    while ((Get-Date) -lt $deadline) {
        try {
            $h = Invoke-RestMethod -Uri "$base/health" -TimeoutSec 5
            if ($h.checks.database -eq $true) {
                Write-Host "OK: API + database healthy ($base)"
                return
            }
            Write-Host "Waiting for database ($( $h.status ))..."
        }
        catch {
            Write-Host "Waiting for API..."
        }
        Start-Sleep -Seconds 3
    }
    throw "Timeout waiting for healthy API + database."
}

Wait-Health
$demo = Join-Path $samplesDir "sample_docs\demo_policy.txt"
if (-not (Test-Path $demo)) { throw "Missing $demo - clone repo or run from doc-decision-engine root." }

Write-Host "`n>>> Upload ..."
$upJson = & curl.exe -s -S --max-time 180 -X POST "$base/api/documents/upload" -F "file=@$demo" -F "document_type=policy"
if (-not $upJson) { throw "Upload failed (empty response)" }
$up = $upJson | ConvertFrom-Json
$id = [int]$up.id
Write-Host "Document id=$id"

Write-Host "`n>>> Process (embed + chunks) ..."
$proc = Invoke-RestMethod -Uri "$base/api/documents/process/$id" -Method Post -TimeoutSec 600
Write-Host ("Status: {0}, chunks={1}" -f $proc.status, $proc.chunks_created)

$q = "What does the liability section say about yearly limits?"
Write-Host "`n>>> RAG question ...`n    $q"
$askBody = @{ document_ids = @($id); question = $q } | ConvertTo-Json
$ask = Invoke-RestMethod -Uri "$base/api/decisions/ask" -Method Post -Body $askBody -ContentType "application/json" -TimeoutSec 300
Write-Host "Answer excerpt:"
Write-Host ($ask.answer.Substring(0, [Math]::Min(500, $ask.answer.Length)))
if ($ask.citations) { Write-Host ("Citations: {0}" -f $ask.citations.Count) }

Write-Host "`n>>> Trial complete."
