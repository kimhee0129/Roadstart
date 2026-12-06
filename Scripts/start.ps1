[CmdletBinding()]
param([switch]$Open)
. "$PSScriptRoot/common.ps1"
if (-not (Test-Path -LiteralPath $PythonExe)) { throw 'Run Scripts/install.ps1 first.' }
$health = Get-RoadstartHealth
if ($health) {
    if ($health.app -ne 'roadstart' -or -not (Get-OwnedProcess $health.pid)) { throw "Port $PortNumber belongs to a different service." }
} else {
    $stdout = Join-Path $Store "server-$PortNumber.out.log"
    $stderr = Join-Path $Store "server-$PortNumber.err.log"
    $proc = Start-Process -FilePath $PythonExe -ArgumentList @('-I','-m','roadstart','serve') -WorkingDirectory $ProjectRoot -PassThru -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    for ($attempt=0; $attempt -lt 50; $attempt++) {
        Start-Sleep -Milliseconds 250
        $health = Get-RoadstartHealth
        if ($health -or $proc.HasExited) { break }
    }
    if (-not $health -or $health.app -ne 'roadstart' -or -not (Get-OwnedProcess $health.pid)) { throw "Startup failed. See $stderr" }
}
$entry = Get-OwnedProcess $health.pid
@{ processId=$health.pid; created=$entry.CreationDate.ToUniversalTime().Ticks } | ConvertTo-Json | Set-Content -LiteralPath $RunFile
Write-Output $Dashboard
if ($Open) { Start-Process $Dashboard }
