$ErrorActionPreference = 'Continue'
Get-CimInstance Win32_BaseBoard | Select-Object Manufacturer, Product
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, OSArchitecture
Get-NetAdapter -Physical | Select-Object Name, InterfaceDescription, MacAddress, Status
Get-NetAdapterPowerManagement -ErrorAction SilentlyContinue | Select-Object Name, WakeOnMagicPacket, WakeOnPattern
Get-NetAdapterAdvancedProperty -ErrorAction SilentlyContinue | Where-Object { $_.RegistryKeyword -match 'Wake|Wol|Shutdown' } | Select-Object Name, DisplayName, DisplayValue, RegistryKeyword
Get-ItemProperty -LiteralPath 'HKCU:\Keyboard Layout\Preload'
[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
powercfg /a
powercfg /devicequery wake_armed
