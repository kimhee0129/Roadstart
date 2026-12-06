[CmdletBinding()]
param()
. "$PSScriptRoot/common.ps1"
if (-not (Test-Path -LiteralPath $RunFile)) { Write-Output 'Roadstart is stopped.'; return }
$record = Get-Content -LiteralPath $RunFile -Raw | ConvertFrom-Json
$entry = Get-OwnedProcess $record.processId
if ($entry -and $entry.CreationDate.ToUniversalTime().Ticks -eq $record.created) {
    Stop-Process -Id $record.processId -ErrorAction Stop
    Wait-Process -Id $record.processId -Timeout 10 -ErrorAction SilentlyContinue
}
Remove-Item -LiteralPath $RunFile
Write-Output 'Roadstart is stopped.'
