[CmdletBinding()]
param()
. "$PSScriptRoot/common.ps1"
& "$PSScriptRoot/stop.ps1"
if (Test-Path -LiteralPath $PythonExe) { Invoke-Checked $PythonExe @('-I','-m','roadstart.install','uninstall') }
$PathMarker = Join-Path $BinDir '.roadstart-path'
if (Test-Path -LiteralPath $PathMarker) {
    $UserPath = [Environment]::GetEnvironmentVariable('Path','User')
    [Environment]::SetEnvironmentVariable('Path',(($UserPath -split ';' | Where-Object { $_ -ne $BinDir }) -join ';'),'User')
    Remove-Item -LiteralPath $PathMarker
}
if ((Test-Path -LiteralPath $LauncherHash) -and (Test-Path -LiteralPath $Launcher) -and
    (Get-FileHash -LiteralPath $Launcher).Hash -eq (Get-Content -LiteralPath $LauncherHash)) {
    Remove-Item -LiteralPath $Launcher
    Remove-Item -LiteralPath $LauncherHash
}
if (Test-Path -LiteralPath $Managed) {
    $ResolvedRuntime = (Resolve-Path -LiteralPath $Runtime).Path
    $Expected = [IO.Path]::Combine((Resolve-Path -LiteralPath $Store).Path,'runtime')
    $Item = Get-Item -LiteralPath $ResolvedRuntime
    if ($ResolvedRuntime -ne $Expected -or ($Item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Unexpected runtime directory.' }
    Remove-Item -LiteralPath $ResolvedRuntime -Recurse -Force
}
Write-Output "Uninstalled Roadstart. Local catalog and experiences are preserved at $Store."
