#Requires -RunAsAdministrator
param(
    [Parameter(Mandatory)][string]$PythonExe,
    [Parameter(Mandatory)][string]$ConfigFile,
    [Parameter(Mandatory)][string]$EspAddress
)
$ErrorActionPreference = 'Stop'
$pythonPath = (Resolve-Path -LiteralPath $PythonExe).Path
# Validate before creating installation files, so failure leaves no partial install.
$programFilesRoot = [IO.Path]::GetFullPath($env:ProgramFiles).TrimEnd('\') + '\'
if (-not $pythonPath.StartsWith($programFilesRoot, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Use system-wide Python under Program Files; a user-writable interpreter cannot run safely as SYSTEM'
}
if ($pythonPath.Contains('"')) { throw 'Invalid Python path' }
$configPath = (Resolve-Path -LiteralPath $ConfigFile).Path
$address = [System.Net.IPAddress]::Parse($EspAddress)
if ($address.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork) { throw 'Use reserved ESP IPv4' }
$installDir = Join-Path $env:ProgramData 'EspRemotePc'
if (Test-Path -LiteralPath $installDir) { throw 'Installation exists; uninstall or back up and rotate explicitly first' }
$config = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
$serverCert = (Resolve-Path -LiteralPath $config.certificate).Path
$serverKey = (Resolve-Path -LiteralPath $config.private_key).Path
New-Item -ItemType Directory -Path $installDir | Out-Null
& icacls $installDir /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Failed to restrict directory ACL' }
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'agent.py') -Destination (Join-Path $installDir 'agent.py')
Copy-Item -LiteralPath $serverCert -Destination (Join-Path $installDir 'server.pem')
Copy-Item -LiteralPath $serverKey -Destination (Join-Path $installDir 'server.key')
$config.certificate = Join-Path $installDir 'server.pem'
$config.private_key = Join-Path $installDir 'server.key'
$config | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $installDir 'agent.json') -Encoding UTF8
# Python must be a trusted, system-wide installation outside user-writable locations.
$arguments = '-I "' + (Join-Path $installDir 'agent.py') + '" --config "' + (Join-Path $installDir 'agent.json') + '"'
$action = New-ScheduledTaskAction -Execute $pythonPath -Argument $arguments -WorkingDirectory $installDir
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 100 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName 'EspRemotePcAgent' -Action $action -Trigger $trigger -Principal $principal -Settings $settings | Out-Null
New-NetFirewallRule -Name 'EspRemotePcAgent' -DisplayName 'ESP Remote PC Agent (ESP only)' -Direction Inbound -Action Allow -Protocol TCP -LocalPort $config.port -RemoteAddress $address.IPAddressToString -Profile Private -Program $pythonPath | Out-Null
Start-ScheduledTask -TaskName 'EspRemotePcAgent'
Write-Host 'Installed startup task under SYSTEM; verify HTTPS status before shutting down.'
