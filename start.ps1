param([ValidateRange(1024, 65535)][int]$Port = 8501, [switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) {
    & (Join-Path $PSScriptRoot 'setup.ps1') -NoLaunch
}
$listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
$url = "http://127.0.0.1:$Port"
if ($listener) {
    $runningProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
    $command = $runningProcess.CommandLine
    if ($command -and $command.Contains($projectPython) -and $command.Contains('streamlit')) {
        $health = Invoke-WebRequest -Uri "$url/_stcore/health" -UseBasicParsing -TimeoutSec 10
        if ($health.StatusCode -ne 200) { throw 'The existing project server is not healthy.' }
        Write-Output "String Atlas is already running: $url"
        if (-not $NoBrowser) { Start-Process $url }
        exit 0
    }
    throw "Port $Port is used by another application. Run .\start.ps1 -Port 8502."
}
if (-not $NoBrowser) {
    $env:STREAMLIT_SERVER_HEADLESS = 'false'
} else {
    $env:STREAMLIT_SERVER_HEADLESS = 'true'
}
& $projectPython -m scripts.launch_streamlit run app.py --server.port $Port --server.address 127.0.0.1
if ($LASTEXITCODE -ne 0) { throw 'Streamlit could not start.' }
