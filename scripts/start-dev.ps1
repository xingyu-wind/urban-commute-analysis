param(
    [ValidateSet('All', 'Backend', 'Frontend')]
    [string]$Service = 'All',
    [switch]$Check,
    [switch]$Stop
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot

try {
    if ($Stop) {
        $stopFile = Join-Path $projectRoot 'data/private/dev-launcher/stop.request'
        if (Test-Path -LiteralPath (Join-Path $projectRoot 'data/private/dev-launcher/running.json')) {
            [IO.File]::WriteAllText($stopFile, 'stop')
            Write-Host 'Stopping frontend, backend and MySQL; data is retained...'
            $stopDeadline = [DateTime]::UtcNow.AddSeconds(40)
            while ((Test-Path -LiteralPath (Join-Path $projectRoot 'data/private/dev-launcher/running.json')) -and [DateTime]::UtcNow -lt $stopDeadline) { Start-Sleep -Milliseconds 300 }
            if (Test-Path -LiteralPath (Join-Path $projectRoot 'data/private/dev-launcher/running.json')) { throw 'Stop is still pending. Check the launcher window.' }
            Write-Host 'Development services stopped.'
        } else { Write-Host 'No managed development instance is running. For manual .env mode, use Ctrl+C in both service windows.' }
        exit 0
    }
    if ($Service -eq 'All' -and -not $Check) {
        $runningFile = Join-Path $projectRoot 'data/private/dev-launcher/running.json'
        if (Test-Path -LiteralPath $runningFile) {
            try {
                $running = Get-Content -LiteralPath $runningFile -Raw | ConvertFrom-Json
                $owner = Get-CimInstance Win32_Process -Filter "ProcessId = $([int]$running.pid)"
                $expectedScript = Join-Path $PSScriptRoot 'dev-runtime.py'
                if ($running.ready -and $owner -and $owner.CommandLine.IndexOf($expectedScript, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
                    $response = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:5173/health' -TimeoutSec 3
                    if (($response.Content | ConvertFrom-Json).status -eq 'UP') {
                        Write-Host 'This development instance is already running. Opening the frontend...'
                        Start-Process 'http://127.0.0.1:5173'
                        exit 0
                    }
                }
            } catch { }
        }
    }
    # Parse literal KEY=value entries, never execute the private configuration.
    $envFile = Join-Path $projectRoot '.env'
    if (Test-Path -LiteralPath $envFile) {
        foreach ($line in Get-Content -LiteralPath $envFile -Encoding UTF8) {
            if ($line -match '^\s*(#|$)') { continue }
            if ($line -notmatch '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$') {
                throw 'Invalid .env entry. Use one KEY=value entry per line.'
            }
            $key = $Matches[1]
            $value = $Matches[2].Trim()
            if ($key -notmatch '^(DB_URL|DB_USER|DB_PASSWORD|SERVER_PORT|CITY_DATASET_FILTER|COMMUTE_[A-Z0-9_]+)$') { continue }
            if ($value.Length -ge 2 -and (($value.StartsWith('"') -and $value.EndsWith('"')) -or ($value.StartsWith("'") -and $value.EndsWith("'")))) {
                $value = $value.Substring(1, $value.Length - 2)
            }
            # Explicit process environment takes precedence over the file.
            if ($null -eq [Environment]::GetEnvironmentVariable($key, 'Process')) {
                [Environment]::SetEnvironmentVariable($key, $value, 'Process')
            }
        }
    }

    # Local demonstration route opts in explicitly; process/.env can disable it.
    if ($null -eq $env:COMMUTE_DEMO_REGISTRATION_ENABLED) { $env:COMMUTE_DEMO_REGISTRATION_ENABLED = 'true' }

    if ($Service -eq 'Backend') {
        $Host.UI.RawUI.WindowTitle = 'Urban Commute - Backend (Ctrl+C to stop)'
        & java -jar 'backend/target/urban-commute-backend-0.1.0-SNAPSHOT.jar' '--server.address=127.0.0.1'
        exit $LASTEXITCODE
    }
    if ($Service -eq 'Frontend') {
        $Host.UI.RawUI.WindowTitle = 'Urban Commute - Frontend (Ctrl+C to stop)'
        Set-Location -LiteralPath (Join-Path $projectRoot 'frontend')
        & npm.cmd run dev -- --open
        exit $LASTEXITCODE
    }

    $hasDatabaseConfig = @('DB_URL', 'DB_USER', 'DB_PASSWORD') | Where-Object {
        -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($_, 'Process'))
    }
    $localPackage = $null
    if ($hasDatabaseConfig.Count -eq 0) {
        # Only use an explicitly known, configured project demo, never an arbitrary MySQL service.
        $candidate = Join-Path $projectRoot 'dist/ui-workbench-install-03'
        if ($env:COMMUTE_DEV_PACKAGE) { $candidate = $env:COMMUTE_DEV_PACKAGE }
        if ((Test-Path -LiteralPath (Join-Path $candidate 'state/instance.json')) -and
            (Test-Path -LiteralPath (Join-Path $candidate 'runtime/python/python.exe'))) {
            $localPackage = (Resolve-Path -LiteralPath $candidate).Path
        }
    }
    foreach ($name in @('DB_URL', 'DB_USER', 'DB_PASSWORD')) {
        if ($localPackage) { break }
        $configured = [Environment]::GetEnvironmentVariable($name, 'Process')
        if ([string]::IsNullOrWhiteSpace($configured) -or $configured -eq 'EXAMPLE_ONLY_REPLACE_LOCALLY') {
            throw "Configure $name in the root .env file or process environment. Copy .env.example to .env first, then fill in your authorized MySQL connection. MySQL must already be running."
        }
    }
    foreach ($command in @('java', 'node', 'npm.cmd')) {
        if (-not (Get-Command $command -ErrorAction SilentlyContinue)) { throw "Missing $command. Install Java 21 (JDK) and Node.js 24, then retry." }
    }
    $backendPort = 8080
    if ($env:SERVER_PORT) {
        if (-not [int]::TryParse($env:SERVER_PORT, [ref]$backendPort) -or $backendPort -lt 1 -or $backendPort -gt 65535) { throw 'SERVER_PORT must be between 1 and 65535.' }
    }
    if ($backendPort -eq 5173) { throw 'SERVER_PORT cannot use the frontend port 5173.' }
    foreach ($port in @($backendPort, 5173)) {
        $probe = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, $port)
        try { $probe.Start() } catch { throw "Port $port is occupied. Stop your previous development instance or change SERVER_PORT for the backend. No existing process was stopped." }
        finally { $probe.Stop() }
    }
    $env:DEV_BACKEND_URL = "http://127.0.0.1:$backendPort"
    if ($Check) {
        if ($localPackage) { Write-Host "Using configured project MySQL runtime: $localPackage" }
        Write-Host 'Configuration, commands and ports checked. No services started; database connection not tested.'
        exit 0
    }

    if (-not (Test-Path -LiteralPath 'frontend/node_modules/vite/bin/vite.js')) {
        Write-Host 'Installing frontend dependencies...'
        Push-Location -LiteralPath (Join-Path $projectRoot 'frontend')
        try {
            & npm.cmd ci
            if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
        } finally { Pop-Location }
    }
    Write-Host 'Building current backend sources...'
    & '.\backend\mvnw.cmd' -f backend/pom.xml -B -ntp -o package -DskipTests
    if ($LASTEXITCODE -ne 0) {
        Write-Host 'Some Maven dependencies are not cached; retrying with network access...'
        & '.\backend\mvnw.cmd' -f backend/pom.xml -B -ntp package -DskipTests
    }
    if ($LASTEXITCODE -ne 0) { throw 'Backend build failed. Check the output above.' }

    if ($localPackage) {
        Write-Host 'Starting the configured project MySQL, current backend and frontend. Keep this launcher open.'
        & (Join-Path $localPackage 'runtime/python/python.exe') (Join-Path $PSScriptRoot 'dev-runtime.py') --package $localPackage --api-port $backendPort
        exit $LASTEXITCODE
    }

    $powershell = Join-Path $PSHOME 'powershell.exe'
    $scriptFile = Join-Path $PSScriptRoot 'start-dev.ps1'
    $backend = Start-Process -FilePath $powershell -ArgumentList @('-NoLogo', '-NoProfile', '-NoExit', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $scriptFile + '"'), '-Service', 'Backend') -WorkingDirectory $projectRoot -PassThru
    Write-Host 'Waiting for backend readiness (up to 120 seconds)...'
    $deadline = [DateTime]::UtcNow.AddSeconds(120)
    $ready = $false
    while ([DateTime]::UtcNow -lt $deadline) {
        if ($backend.HasExited) { break }
        try {
            $health = Invoke-RestMethod -Uri "$env:DEV_BACKEND_URL/health" -TimeoutSec 2
            if ($health.status -eq 'UP') { $ready = $true; break }
        } catch { }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) { throw 'Backend did not become ready. Check the Backend window for database or migration errors, then close that window before retrying.' }

    Start-Process -FilePath $powershell -ArgumentList @('-NoLogo', '-NoProfile', '-NoExit', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $scriptFile + '"'), '-Service', 'Frontend') -WorkingDirectory $projectRoot
    Write-Host 'Frontend starting at http://127.0.0.1:5173; Vite will open your browser.'
    Write-Host 'To stop: press Ctrl+C in BOTH the Backend and Frontend windows, then close them.'
} catch {
    Write-Host ("Startup failed: " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
