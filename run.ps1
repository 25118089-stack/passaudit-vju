$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSCommandPath
Push-Location $root
$server = $null

try {
    if ([string]::IsNullOrWhiteSpace($env:PORT)) {
        $port = 8000
    } else {
        $port = [int]$env:PORT
    }

    $distIndex = Join-Path $root 'frontend\dist\index.html'
    $npmCommand = Get-Command npm -ErrorAction SilentlyContinue
    if ($npmCommand) {
        $viteEntry = Join-Path $root 'frontend\node_modules\vite\bin\vite.js'
        if (-not (Test-Path $viteEntry)) {
            & $npmCommand.Source --prefix frontend install --no-audit --no-fund
            if ($LASTEXITCODE -ne 0) {
                throw "npm install failed with exit code $LASTEXITCODE"
            }
        }
        & $npmCommand.Source --prefix frontend run build
        if ($LASTEXITCODE -ne 0) {
            throw "Frontend build failed with exit code $LASTEXITCODE"
        }
    } elseif (-not (Test-Path $distIndex)) {
        throw 'Node.js/npm is required to build the frontend. Install Node.js 20+ or provide frontend\dist first.'
    }

    $pythonCommand = Get-Command python -ErrorAction Stop
    $server = Start-Process -FilePath $pythonCommand.Source `
        -ArgumentList @('-m', 'uvicorn', 'api.main:app', '--host', '127.0.0.1', '--port', "$port") `
        -PassThru -NoNewWindow

    $healthy = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        if ($server.HasExited) {
            throw "Uvicorn exited early with code $($server.ExitCode)"
        }
        try {
            $health = Invoke-RestMethod -Uri "http://127.0.0.1:$port/api/health" -TimeoutSec 2
            if ($health.status -eq 'ok') {
                $healthy = $true
                break
            }
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    if (-not $healthy) {
        throw "PassAudit API did not become healthy on port $port within 15 seconds"
    }

    Start-Process "http://127.0.0.1:$port/"
    Write-Host "PassAudit is running at http://127.0.0.1:$port/ - press Ctrl+C to stop."
    Wait-Process -Id $server.Id
} finally {
    if ($server -and -not $server.HasExited) {
        Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue
    }
    Pop-Location
}
