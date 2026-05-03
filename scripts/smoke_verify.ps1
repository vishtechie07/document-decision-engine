$base = if ($env:API) { $env:API.TrimEnd('/') } else { 'http://localhost:8000' }
try {
  Invoke-RestMethod -Uri "$base/health" -Method Get | Out-Null
  Write-Host "OK: GET /health reachable ($base)"
} catch {
  Write-Error $_
  exit 1
}
