\
    $ErrorActionPreference = "Stop"

    # Stress benchmark in the isolated anomaly-lab database.
    # 50 users x 6 months yields approximately 14.5k synthetic transactions.
    $compose = @(
        "docker", "compose",
        "-f", "docker-compose.yml",
        "-f", "docker-compose.anomaly-lab.yml"
    )

    Write-Host "[1/4] Validando configuracao do Docker Compose..."
    & $compose[0] $compose[1..($compose.Length - 1)] config --quiet
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose config falhou." }

    Write-Host "[2/4] Subindo banco isolado e MLflow..."
    & $compose[0] $compose[1..($compose.Length - 1)] up -d anomaly-db mlflow
    if ($LASTEXITCODE -ne 0) { throw "Falha ao iniciar anomaly-db/mlflow." }

    Write-Host "[3/4] Aguardando MLflow..."
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        try {
            $response = Invoke-WebRequest -Uri "http://localhost:5000/health" -TimeoutSec 3
            if ($response.StatusCode -eq 200) { $ready = $true; break }
        } catch {
            Start-Sleep -Seconds 5
        }
    }
    if (-not $ready) { throw "MLflow nao ficou saudavel em http://localhost:5000/health." }

    Write-Host "[4/4] Executando benchmark de estresse e registrando runs no MLflow..."
    & $compose[0] $compose[1..($compose.Length - 1)] run --rm `
        -e LAB_VERSION=v2 `
        -e LAB_USER_COUNT=50 `
        -e LAB_MONTHS=6 `
        -e LAB_DATA_SEEDS=2026 `
        -e LAB_MODEL_SEEDS=42 `
        -e LAB_SEARCH_MODEL_SEED=42 `
        -e LAB_OUTPUT_DIR=/output `
        anomaly-runner

    if ($LASTEXITCODE -ne 0) { throw "Benchmark falhou. Consulte os logs do container." }

    Write-Host "Concluido. Consulte http://localhost:5000 e experiments/anomalies/output-v2."

