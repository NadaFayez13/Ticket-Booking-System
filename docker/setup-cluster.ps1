$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$composeFile = Join-Path $PSScriptRoot "docker-compose.yaml"
$schemaFile = Join-Path $repoRoot "database\schema.sql"

function Invoke-Compose([string[]]$composeArgs) {
    & docker compose -f $composeFile @composeArgs
    if ($LASTEXITCODE -ne 0) {
        throw "docker compose failed with exit code $LASTEXITCODE"
    }
}

Write-Host "Starting CockroachDB nodes and HAProxy..."
Invoke-Compose -composeArgs @("up", "-d", "node1", "node2", "node3", "haproxy")

Write-Host "Initializing the cluster if needed..."
$initialized = $false
for ($attempt = 1; $attempt -le 30; $attempt++) {
    $initOutput = & docker exec node1 ./cockroach init --insecure --host=node1 2>&1
    if ($LASTEXITCODE -eq 0) {
        $initialized = $true
        break
    }

    $statusOutput = & docker exec node1 ./cockroach node status --insecure --host=node1 2>&1
    if ($LASTEXITCODE -eq 0) {
        $initialized = $true
        break
    }

    Start-Sleep -Seconds 2
}
if (-not $initialized) {
    throw "CockroachDB did not initialize. Last output: $initOutput"
}

Write-Host "Applying database schema..."
$schema = Get-Content -LiteralPath $schemaFile -Raw
$schema | & docker exec -i node1 ./cockroach sql --insecure --host=node1
if ($LASTEXITCODE -ne 0) {
    throw "Schema application failed with exit code $LASTEXITCODE"
}

Write-Host "Starting the API..."
Invoke-Compose -composeArgs @("up", "-d", "--build", "api")
Write-Host "Ready: API http://localhost:8000, CockroachDB via HAProxy localhost:26257"
