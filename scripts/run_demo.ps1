[CmdletBinding()]
param(
    [switch]$ForceInstall,
    [switch]$StopAfterDemo
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"
$VenvDir = Join-Path $BackendDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$VenvPip = Join-Path $VenvDir "Scripts\pip.exe"
$VenvUvicorn = Join-Path $VenvDir "Scripts\uvicorn.exe"

function Stop-ProcessTree {
    param([int]$ProcessId)
    if ($ProcessId -le 0) { return }
    try {
        $null = Get-Process -Id $ProcessId -ErrorAction Stop
        & taskkill /PID $ProcessId /T /F 2>$null | Out-Null
    } catch {
        # Process already exited
    }
}

function Test-PortInUse {
    param([int]$Port)
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
        if ($async.AsyncWaitHandle.WaitOne(250, $false)) {
            $client.EndConnect($async)
            return $true
        }
        return $false
    } catch {
        return $false
    } finally {
        $client.Dispose()
    }
}

Write-Host "=== VoxGuard AI One-Command Demo Runner ===" -ForegroundColor Cyan

# 1. Verify repository structure
foreach ($required in @(
    (Join-Path $BackendDir "requirements.txt"),
    (Join-Path $BackendDir "app\main.py"),
    (Join-Path $FrontendDir "package.json"),
    (Join-Path $FrontendDir "package-lock.json")
)) {
    if (-not (Test-Path $required)) {
        throw "Required file missing: $required. Run this script from the VoxGuard-AI repository."
    }
}

# 2. Check Python 3.12, Node.js, and npm
$usePyLauncher = $false
try {
    $py312Ver = (& py -3.12 --version 2>&1)
    if ($LASTEXITCODE -eq 0 -and $py312Ver -match "3\.12") {
        $usePyLauncher = $true
        Write-Host "[prereq] Python: $py312Ver"
    }
} catch {}

if (-not $usePyLauncher) {
    $pyCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pyCmd) {
        throw "Python 3.12 is required but was not found on PATH."
    }
    $pyVer = (& python --version 2>&1)
    if ($pyVer -notmatch "3\.12") {
        throw "Python 3.12 is required (found: $pyVer)."
    }
    Write-Host "[prereq] Python: $pyVer"
}

$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
if (-not $nodeCmd) {
    throw "Node.js is required but was not found on PATH."
}
$npmCmd = Get-Command npm -ErrorAction SilentlyContinue
if (-not $npmCmd) {
    throw "npm is required but was not found on PATH."
}
Write-Host "[prereq] Node.js: $(& node -v) | npm: $(& npm -v)"

# 3. Setup phase (measured separately from runtime execution)
$setupSw = [System.Diagnostics.Stopwatch]::StartNew()
$didInstallBackend = $false
$didInstallFrontend = $false

if (-not (Test-Path $VenvPython)) {
    Write-Host "[setup] Creating Python 3.12 virtual environment in backend\.venv..."
    if ($usePyLauncher) {
        & py -3.12 -m venv $VenvDir
    } else {
        & python -m venv $VenvDir
    }
    if ($LASTEXITCODE -ne 0) { throw "Failed to create Python 3.12 virtual environment." }
    $ForceInstall = $true
}

$needsBackendDeps = $ForceInstall
if (-not $needsBackendDeps) {
    & $VenvPython -c "import fastapi, uvicorn, pydantic" 2>$null
    if ($LASTEXITCODE -ne 0) { $needsBackendDeps = $true }
}

if ($needsBackendDeps) {
    Write-Host "[setup] Installing pinned backend dependencies..."
    & $VenvPip install -r (Join-Path $BackendDir "requirements.txt")
    if ($LASTEXITCODE -ne 0) { throw "Backend dependency installation failed." }
    $didInstallBackend = $true
} else {
    Write-Host "[setup] Backend dependencies already present in backend\.venv."
}

$nodeModulesDir = Join-Path $FrontendDir "node_modules"
if ($ForceInstall -or -not (Test-Path $nodeModulesDir)) {
    Write-Host "[setup] Installing frontend dependencies via npm ci..."
    Push-Location $FrontendDir
    try {
        & npm ci
        if ($LASTEXITCODE -ne 0) { throw "Frontend npm ci failed." }
        $didInstallFrontend = $true
    } finally {
        Pop-Location
    }
} else {
    Write-Host "[setup] Frontend node_modules already present."
}

$setupSw.Stop()
$setupSec = [Math]::Round($setupSw.Elapsed.TotalSeconds, 2)

# 4. Guard against port conflicts before launching servers
foreach ($port in @(8000, 5173)) {
    if (Test-PortInUse -Port $port) {
        throw "Port $port is already in use. Stop the existing process on port $port before running .\scripts\run_demo.ps1."
    }
}

$runSw = [System.Diagnostics.Stopwatch]::StartNew()
$backendProc = $null
$frontendProc = $null
$backendOutLog = Join-Path $env:TEMP "voxguard-demo-backend.out.log"
$backendErrLog = Join-Path $env:TEMP "voxguard-demo-backend.err.log"
$frontendOutLog = Join-Path $env:TEMP "voxguard-demo-frontend.out.log"
$frontendErrLog = Join-Path $env:TEMP "voxguard-demo-frontend.err.log"

try {
    # 5. Start FastAPI backend (port 8000) and React Vite frontend (port 5173)
    Write-Host "[start] Starting FastAPI backend on http://127.0.0.1:8000 ..."
    $backendProc = Start-Process -FilePath $VenvUvicorn `
        -ArgumentList "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
        -WorkingDirectory $BackendDir `
        -RedirectStandardOutput $backendOutLog `
        -RedirectStandardError $backendErrLog `
        -PassThru -NoNewWindow

    Write-Host "[start] Starting Vite frontend on http://localhost:5173 ..."
    $frontendProc = Start-Process -FilePath "cmd.exe" `
        -ArgumentList "/c", "npm run dev -- --port 5173" `
        -WorkingDirectory $FrontendDir `
        -RedirectStandardOutput $frontendOutLog `
        -RedirectStandardError $frontendErrLog `
        -PassThru -NoNewWindow

    # 6. Wait for both /health and frontend root
    $deadline = (Get-Date).AddSeconds(60)
    $backendReady = $false
    $frontendReady = $false

    while ((Get-Date) -lt $deadline) {
        if ($backendProc.HasExited) {
            $errDetail = if (Test-Path $backendErrLog) { Get-Content $backendErrLog -Raw } else { "" }
            throw "Backend process exited unexpectedly with code $($backendProc.ExitCode). $errDetail"
        }
        if ($frontendProc.HasExited) {
            $errDetail = if (Test-Path $frontendErrLog) { Get-Content $frontendErrLog -Raw } else { "" }
            throw "Frontend process exited unexpectedly with code $($frontendProc.ExitCode). $errDetail"
        }

        if (-not $backendReady) {
            try {
                $h = Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/health" -TimeoutSec 2
                if ($h.status -eq "ok") { $backendReady = $true }
            } catch {}
        }

        if (-not $frontendReady) {
            try {
                $f = Invoke-WebRequest -UseBasicParsing -Uri "http://localhost:5173/" -TimeoutSec 2
                if ($f.StatusCode -eq 200) { $frontendReady = $true }
            } catch {}
        }

        if ($backendReady -and $frontendReady) { break }
        Start-Sleep -Milliseconds 500
    }

    if (-not ($backendReady -and $frontendReady)) {
        throw "Timed out waiting for backend (ready=$backendReady) or frontend (ready=$frontendReady)."
    }

    Write-Host "[ready] Backend and frontend health checks passed." -ForegroundColor Green

    # 7. Submit a clearly labelled synthetic sample conversation to POST /api/v1/audits
    $sampleConvId = "conv-demo-synthetic-$(Get-Date -Format 'yyyyMMddHHmmss')"
    $samplePayload = @{
        conversation_id = $sampleConvId
        metadata = @{
            agent_id = "AGT-SYNTH-1042"
            queue = "Wealth Advisory"
            channel = "outbound_voice"
            product_type = "variable_income_fund"
            pre_authenticated_ivr = $false
        }
        turns = @(
            @{
                turn_id = "t1"
                speaker = "agent"
                timestamp = "00:08"
                text = "This synthetic sample fund guarantees a 7.4% guaranteed yield and is completely risk-free."
            },
            @{
                turn_id = "t2"
                speaker = "agent"
                timestamp = "00:22"
                text = "Synthetic test readback: card 4111 1111 1111 1111 and SSN 900-12-3456."
            }
        )
    } | ConvertTo-Json -Depth 6

    Write-Host "[demo] Submitting synthetic sample conversation ($sampleConvId) to POST /api/v1/audits..."
    $auditSw = [System.Diagnostics.Stopwatch]::StartNew()
    $auditResponse = Invoke-RestMethod -Method Post `
        -Uri "http://127.0.0.1:8000/api/v1/audits" `
        -ContentType "application/json" `
        -Body $samplePayload
    $auditSw.Stop()

    $runSw.Stop()
    $runSec = [Math]::Round($runSw.Elapsed.TotalSeconds, 2)
    $auditSec = [Math]::Round($auditSw.Elapsed.TotalSeconds, 3)

    Write-Host "`n=== Real API Audit Response (Synthetic Sample) ===" -ForegroundColor Cyan
    Write-Host ($auditResponse | ConvertTo-Json -Depth 8)

    Write-Host "`n=== Timing & Service Summary ===" -ForegroundColor Cyan
    Write-Host "Setup Time (installed backend=$didInstallBackend, frontend=$didInstallFrontend): $setupSec s"
    Write-Host "Startup + Sample Audit Time: $runSec s (sample POST latency: $auditSec s)"
    Write-Host "Total Elapsed Time: $([Math]::Round($setupSec + $runSec, 2)) s"
    Write-Host "Frontend URL: http://localhost:5173" -ForegroundColor Green
    Write-Host "Backend API Docs: http://127.0.0.1:8000/docs"
    Write-Host "Running PIDs -> Backend: $($backendProc.Id) | Frontend: $($frontendProc.Id)"

    if ($StopAfterDemo) {
        Write-Host "`n[cleanup] -StopAfterDemo specified; stopping launched backend and frontend processes..."
        Stop-ProcessTree -ProcessId $frontendProc.Id
        Stop-ProcessTree -ProcessId $backendProc.Id
        Write-Host "[cleanup] Stopped cleanly."
    } else {
        Write-Host "`nTo stop both servers later, run:" -ForegroundColor Yellow
        Write-Host "  taskkill /PID $($backendProc.Id) /T /F; taskkill /PID $($frontendProc.Id) /T /F"
    }
} catch {
    Write-Host "`n[error] Demo startup failed: $($_.Exception.Message)" -ForegroundColor Red
    if ($frontendProc) { Stop-ProcessTree -ProcessId $frontendProc.Id }
    if ($backendProc) { Stop-ProcessTree -ProcessId $backendProc.Id }
    exit 1
}
