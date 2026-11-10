param([string]$Ssid, [switch]$HideToken)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Create .venv and install tools/requirements.txt first' }
$candidates = @(Get-NetIPConfiguration | Where-Object {
    $_.IPv4DefaultGateway -and $_.NetAdapter.HardwareInterface -and $_.NetAdapter.InterfaceType -eq 6
})
if ($candidates.Count -ne 1) { throw 'Expected one active wired physical adapter; use prepare.py with explicit host/MAC/SID' }
$adapter = $candidates[0]
$hostAddress = @($adapter.IPv4Address.IPAddress)[0]
$macAddress = $adapter.NetAdapter.MacAddress.Replace('-', ':')
$targetSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
Write-Host 'Prepare your BotFather token and numeric Windows PIN. Enter secrets only in this terminal.'
if (-not $HideToken) { Write-Host 'Bot token entry is visible in this window. Wi-Fi password and Windows PIN remain hidden.' }
Write-Host 'This prepares protected local files only. It does not provision/flash credentials or install a SYSTEM task.'
Push-Location -LiteralPath $projectRoot
try {
    $setupArguments = @((Join-Path $PSScriptRoot 'prepare.py'), '--host', $hostAddress, '--mac', $macAddress, '--target-sid', $targetSid, '--pair-telegram')
    if (-not $HideToken) { $setupArguments += '--visible-token' }
    if ($Ssid) { $setupArguments += @('--ssid', $Ssid) }
    & $pythonPath @setupArguments
    if ($LASTEXITCODE -ne 0) { throw 'Setup did not complete' }
} finally {
    Pop-Location
}
