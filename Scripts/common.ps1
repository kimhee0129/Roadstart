$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Store = if ($env:ROADSTART_HOME) { [IO.Path]::GetFullPath($env:ROADSTART_HOME) } else { Join-Path $env:LOCALAPPDATA 'Roadstart' }
$Runtime = Join-Path $Store 'runtime'
$PythonExe = Join-Path $Runtime 'Scripts\python.exe'
$BinDir = Join-Path $Store 'bin'
$Launcher = Join-Path $BinDir 'roadstart.exe'
$LauncherHash = Join-Path $BinDir '.roadstart-sha256'
$Managed = Join-Path $Runtime '.roadstart-owned'
$PortNumber = if ($env:ROADSTART_PORT) { [int]$env:ROADSTART_PORT } else { 47327 }
$Dashboard = "http://127.0.0.1:$PortNumber"
$RunFile = Join-Path $Store "server-$PortNumber.json"

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program exited with code $LASTEXITCODE" }
}

function Get-RoadstartHealth {
    try { return Invoke-RestMethod "$Dashboard/api/health" -TimeoutSec 2 -ErrorAction Stop }
    catch { return $null }
}
function Get-OwnedProcess([int]$ProcessId) {
    $entry = Get-CimInstance -ClassName Win32_Process -Filter "ProcessId=$ProcessId" -ErrorAction SilentlyContinue
    if ($entry -and $entry.CommandLine -and $entry.CommandLine.Contains('roadstart serve') -and
        $entry.CommandLine.IndexOf($PythonExe, [StringComparison]::OrdinalIgnoreCase) -ge 0) { return $entry }
    # A Windows venv launcher can forward to its base python executable.
    if ($entry -and $entry.CommandLine -match '(?i)-m\s+roadstart\s+serve' -and $entry.ParentProcessId) {
        $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$($entry.ParentProcessId)" -ErrorAction SilentlyContinue
        if ($parent -and $parent.ExecutablePath -eq $PythonExe) { return $entry }
    }
    return $null
}
