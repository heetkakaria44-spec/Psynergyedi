<#
.SYNOPSIS
    Safe local startup script for PSYNERGY AI (Docker PostgreSQL + native Python 3.11 backend + Vite frontend).
.DESCRIPTION
    Idempotently starts PostgreSQL, runs Alembic migrations, checks RAG ingestion and Ollama,
    and launches the FastAPI backend (port 8000) and React frontend (port 5173).
    Does not delete volumes, overwrite .env secrets, reinstall dependencies, or bypass execution policy.
#>

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"
$PythonExe = Join-Path $BackendDir ".venv311\Scripts\python.exe"
$EnvFile = Join-Path $RepoRoot ".env"

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    $DockerBin = "C:\Program Files\Docker\Docker\resources\bin"
    if (Test-Path (Join-Path $DockerBin "docker.exe")) {
        $env:Path = "$DockerBin;$env:Path"
    }
}

Write-Host "==> Checking prerequisites..." -ForegroundColor Cyan
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker CLI not found. Install/start Docker Desktop and ensure docker.exe is on PATH."
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Docker Engine is not responding. Start Docker Desktop before running this script."
}

if (-not (Test-Path $PythonExe)) {
    throw "Python 3.11 virtual environment not found at $PythonExe. Create it and install backend\requirements.txt."
}

if (-not (Test-Path $EnvFile)) {
    throw ".env file missing at $EnvFile. Copy .env.example to .env and configure SECRET_KEY and DATABASE_URL."
}

Write-Host "==> Starting PostgreSQL (pgvector) container..." -ForegroundColor Cyan
Push-Location $RepoRoot
try {
    docker compose up -d postgres | Out-Null
    $maxWait = 30
    $healthy = $false
    for ($i = 0; $i -lt $maxWait; $i++) {
        $state = docker inspect --format "{{.State.Health.Status}}" psynergy-postgres 2>$null
        if ($state -eq "healthy") {
            $healthy = $true
            break
        }
        Start-Sleep -Seconds 2
    }
    if (-not $healthy) {
        throw "psynergy-postgres container did not become healthy in time."
    }
    Write-Host "    psynergy-postgres is healthy." -ForegroundColor Green
} finally {
    Pop-Location
}

Write-Host "==> Checking Ollama runtime (http://localhost:11434)..." -ForegroundColor Cyan
try {
    $tags = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 3
    $modelNames = @($tags.models | ForEach-Object { $_.name })
    if ($modelNames -contains "llama3.2:3b") {
        Write-Host "    Ollama running with llama3.2:3b ready." -ForegroundColor Green
    } else {
        Write-Warning "Ollama is running, but 'llama3.2:3b' is not pulled yet. Run: ollama pull llama3.2:3b"
    }
} catch {
    Write-Warning "Ollama server not reachable at http://localhost:11434. Emotional Support & Intervention agents will use safe fallback responses until Ollama is started."
}

Write-Host "==> Running non-destructive Alembic migrations..." -ForegroundColor Cyan
Push-Location $BackendDir
try {
    & $PythonExe -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) {
        throw "Alembic migration failed."
    }

    Write-Host "==> Checking wellness knowledge base ingestion..." -ForegroundColor Cyan
    $docCount = & $PythonExe -c "from sqlalchemy import text; from app.database.session import get_engine; print(get_engine().connect().execute(text('SELECT COUNT(*) FROM knowledge_documents')).scalar())"
    if ([int]$docCount -eq 0) {
        Write-Host "    Knowledge base empty; running ingestion..." -ForegroundColor Yellow
        & $PythonExe -m app.ai.ingestion
    } else {
        Write-Host "    Knowledge base already contains $docCount document(s)." -ForegroundColor Green
    }
} finally {
    Pop-Location
}

$Port8000InUse = (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue)
if ($Port8000InUse) {
    Write-Warning "Port 8000 is already listening; skipping duplicate backend launch."
} else {
    Write-Host "==> Starting FastAPI backend on http://localhost:8000 ..." -ForegroundColor Cyan
    Start-Process -FilePath $PythonExe `
        -ArgumentList "-m", "uvicorn", "app.main:app", "--app-dir", $BackendDir, "--host", "127.0.0.1", "--port", "8000" `
        -WorkingDirectory $BackendDir
}

$Port5173InUse = (Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue)
if ($Port5173InUse) {
    Write-Warning "Port 5173 is already listening; skipping duplicate frontend launch."
} else {
    if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
        throw "frontend\node_modules missing. Run 'npm ci' inside $FrontendDir first."
    }
    Write-Host "==> Starting Vite frontend on http://localhost:5173 ..." -ForegroundColor Cyan
    Start-Process -FilePath "npm.cmd" `
        -ArgumentList "run", "dev", "--", "--host", "127.0.0.1" `
        -WorkingDirectory $FrontendDir
}

Write-Host ""
Write-Host "PSYNERGY AI Local Services:" -ForegroundColor Green
Write-Host "  Frontend : http://localhost:5173"
Write-Host "  Backend  : http://localhost:8000"
Write-Host "  Swagger  : http://localhost:8000/docs"
Write-Host "  Health   : http://localhost:8000/health"
Write-Host "  Ollama   : http://localhost:11434"
