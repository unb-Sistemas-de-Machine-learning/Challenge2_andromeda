param(
    [ValidateSet('up', 'check', 'logs', 'down')]
    [string]$Action = 'check'
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $repoRoot
try {
    if ($Action -eq 'up') {
        python scripts/init_demo_env.py
        if ($LASTEXITCODE -ne 0) { throw 'Não foi possível criar .env.demo.' }
    }
    if (-not (Test-Path -LiteralPath '.env.demo')) {
        throw 'Execute scripts/demo.ps1 -Action up para criar .env.demo.'
    }

    $composeArgs = @('compose', '--env-file', '.env.demo', '-p', 'finapp_demo', '-f', 'docker-compose.demo.yml')
    switch ($Action) {
        'up' {
            & docker @composeArgs config --quiet
            if ($LASTEXITCODE -ne 0) { throw 'Configuração Compose inválida.' }
            & docker @composeArgs up -d --build db minio silo-init
            if ($LASTEXITCODE -ne 0) { throw 'Falha ao iniciar banco ou SILO.' }
            & docker @composeArgs --profile tools run --rm --build migrator
            if ($LASTEXITCODE -ne 0) { throw 'Falha nas migrações do banco de demonstração.' }
            & docker @composeArgs up -d --build airflow-init mlflow airflow-webserver airflow-scheduler backend frontend gateway
            if ($LASTEXITCODE -ne 0) { throw 'Falha ao iniciar a demonstração.' }
            & docker @composeArgs exec -T airflow-scheduler python /opt/airflow/scripts/register_demo_classifier.py
            if ($LASTEXITCODE -ne 0) { throw 'Falha ao registrar o classificador da demonstração.' }
            Write-Host 'Ambiente de demonstração iniciado. Entrada local: http://localhost:3001'
            Write-Host 'Execute: .\scripts\demo.ps1 -Action check'
        }
        'check' {
            & docker @composeArgs ps --all
            if ($LASTEXITCODE -ne 0) { throw 'Não foi possível consultar os serviços.' }
            foreach ($path in @('/login', '/api/health')) {
                $url = "http://localhost:3001$path"
                $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 20
                Write-Host "$path $($response.StatusCode)"
            }
        }
        'logs' {
            & docker @composeArgs logs --tail=80 gateway frontend backend airflow-scheduler
        }
        'down' {
            foreach ($tunnelName in @('finapp_demo_ngrok')) {
                $tunnelId = & docker ps -q --filter "name=^$tunnelName`$"
                if ($tunnelId) {
                    & docker stop $tunnelName | Out-Null
                    if ($LASTEXITCODE -ne 0) { throw 'Falha ao encerrar o túnel.' }
                }
            }
            & docker @composeArgs down
            if ($LASTEXITCODE -ne 0) { throw 'Falha ao parar a demonstração.' }
            Write-Host 'Containers parados. Os volumes de demonstração foram preservados.'
        }
    }
} finally {
    Pop-Location
}
