#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$task = Get-ScheduledTask -TaskName 'EspRemotePcAgent' -ErrorAction SilentlyContinue
if ($task) {
    Stop-ScheduledTask -TaskName 'EspRemotePcAgent'
    Unregister-ScheduledTask -TaskName 'EspRemotePcAgent' -Confirm:$false
}
Get-NetFirewallRule -Name 'EspRemotePcAgent' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
Write-Host 'Task and firewall rule removed. Protected files remain in ProgramData\EspRemotePc for manual review/removal.'
