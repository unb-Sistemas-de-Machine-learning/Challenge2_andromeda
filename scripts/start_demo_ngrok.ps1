$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$tokenFile = Join-Path $repoRoot '.env.ngrok'
$policyFile = Join-Path $repoRoot 'docker\demo\ngrok-policy.json'

if (-not (Test-Path -LiteralPath $tokenFile)) {
    $secureToken = Read-Host 'Cole o authtoken da sua conta ngrok (não será exibido)' -AsSecureString
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureToken)
    try {
        $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
        if ([string]::IsNullOrWhiteSpace($token) -or $token -match '\s') {
            throw 'Authtoken inválido.'
        }
        [IO.File]::WriteAllText($tokenFile, "NGROK_AUTHTOKEN=$token`n")
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
        $token = $null
    }
    Write-Host 'Authtoken salvo em .env.ngrok, ignorado pelo Git.'
}

$health = Invoke-WebRequest -Uri 'http://localhost:3001/api/health' -UseBasicParsing -TimeoutSec 10
if ($health.StatusCode -ne 200) { throw 'Inicie a demonstração local antes do túnel.' }

$image = 'ngrok/ngrok:latest'
$previousPreference = $ErrorActionPreference
try {
    $ErrorActionPreference = 'Continue'
    & docker pull $image | Out-Null
    $pullExitCode = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $previousPreference
}
if ($pullExitCode -ne 0) { throw 'Não foi possível obter a imagem oficial do ngrok.' }

Write-Host 'Abrindo ngrok com login Google limitado às duas contas autorizadas pela política.'
Write-Host 'A URL HTTPS será mostrada abaixo. Ctrl+C encerra o túnel.'
& docker run --rm --name finapp_demo_ngrok --network finapp_demo_default `
    --env-file $tokenFile `
    --mount "type=bind,source=$policyFile,target=/etc/ngrok/policy.json,readonly" `
    $image http http://gateway:8080 --traffic-policy-file /etc/ngrok/policy.json
if ($LASTEXITCODE -ne 0) { throw 'O ngrok não iniciou. Confira o authtoken da conta.' }
