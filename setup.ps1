param([switch]$Rebuild, [switch]$Evaluate, [switch]$NoLaunch)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) {
    & py -3.13 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.13 x64, then rerun setup.ps1.' }
}
& $projectPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
$setupArguments = @('-m', 'scripts.setup_project')
if ($Rebuild) { $setupArguments += '--rebuild' }
if ($Evaluate) { $setupArguments += '--evaluate' }
& $projectPython @setupArguments
if ($LASTEXITCODE -ne 0) { throw 'Project setup or verification failed. See the error above.' }
if (-not $NoLaunch) {
    & (Join-Path $PSScriptRoot 'start.ps1')
}
