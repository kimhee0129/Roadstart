[CmdletBinding()]
param([switch]$NoPath)
. "$PSScriptRoot/common.ps1"
if (Test-Path -LiteralPath $Runtime) {
    if (-not (Test-Path -LiteralPath $Managed)) { throw "Existing unmanaged runtime: $Runtime" }
} else {
    New-Item -ItemType Directory -Path $Runtime -Force | Out-Null
    New-Item -ItemType File -Path $Managed | Out-Null
}
if (-not (Test-Path -LiteralPath $PythonExe)) {
    if (Get-Command py -ErrorAction SilentlyContinue) { Invoke-Checked 'py' @('-3','-m','venv',$Runtime) }
    else { Invoke-Checked 'python' @('-m','venv',$Runtime) }
}
Invoke-Checked $PythonExe @('-m','pip','--disable-pip-version-check','install',$ProjectRoot)
New-Item -ItemType Directory -Force -Path $BinDir | Out-Null
if (Test-Path -LiteralPath $Launcher) {
    if (-not (Test-Path -LiteralPath $LauncherHash) -or
        (Get-FileHash -LiteralPath $Launcher).Hash -ne (Get-Content -LiteralPath $LauncherHash)) {
        throw "Existing unmanaged launcher: $Launcher"
    }
}
Copy-Item -LiteralPath (Join-Path $Runtime 'Scripts/roadstart.exe') -Destination $Launcher -Force
(Get-FileHash -LiteralPath $Launcher).Hash | Set-Content -LiteralPath $LauncherHash
Invoke-Checked $PythonExe @('-I','-m','roadstart.install','install')
if (-not $NoPath) {
    $UserPath = [string][Environment]::GetEnvironmentVariable('Path','User')
    if (($UserPath -split ';') -notcontains $BinDir) {
        [Environment]::SetEnvironmentVariable('Path', (($UserPath.TrimEnd(';') + ';' + $BinDir).TrimStart(';')), 'User')
        New-Item -ItemType File -Path (Join-Path $BinDir '.roadstart-path') -Force | Out-Null
    }
}
$InstalledVersion = & $Launcher --version
Write-Output "Installed Roadstart $InstalledVersion. Start with Scripts/start.ps1. CLI: $Launcher"
