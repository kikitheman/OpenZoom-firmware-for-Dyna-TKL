# Read-only: read the BLE Device Information Service (0x180A) of a paired device via WinRT.
# usage: powershell -File ble_dis.ps1 -Address 40fdce7b1451
param([Parameter(Mandatory)] [string]$Address)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Devices.Bluetooth.BluetoothLEDevice, Windows.Devices.Bluetooth, ContentType = WindowsRuntime]
$null = [Windows.Devices.Bluetooth.GenericAttributeProfile.GattDeviceService, Windows.Devices.Bluetooth, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$t) { $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op)); $task.Wait(10000) | Out-Null; $task.Result }

$addr = [Convert]::ToUInt64($Address.Replace(':', ''), 16)
$dev = Await ([Windows.Devices.Bluetooth.BluetoothLEDevice]::FromBluetoothAddressAsync($addr)) ([Windows.Devices.Bluetooth.BluetoothLEDevice])
if (-not $dev) { Write-Output 'device not found'; exit 1 }
Write-Output ("Name={0} AddressType={1} Connection={2}" -f $dev.Name, $dev.BluetoothAddressType, $dev.ConnectionStatus)
$svcs = Await ($dev.GetGattServicesAsync([Windows.Devices.Bluetooth.BluetoothCacheMode]::Uncached)) ([Windows.Devices.Bluetooth.GenericAttributeProfile.GattDeviceServicesResult])
Write-Output ("GATT status={0}" -f $svcs.Status)
foreach ($s in $svcs.Services) { Write-Output ("service {0}" -f $s.Uuid) }
$names = @{ '2a29' = 'Manufacturer'; '2a24' = 'Model'; '2a25' = 'Serial'; '2a27' = 'HardwareRev'; '2a26' = 'FirmwareRev'; '2a28' = 'SoftwareRev'; '2a23' = 'SystemID'; '2a50' = 'PnPID' }
$dis = $svcs.Services | Where-Object { $_.Uuid.ToString().StartsWith('0000180a') }
if (-not $dis) { Write-Output 'no DIS'; exit 0 }
$chars = Await ($dis.GetCharacteristicsAsync([Windows.Devices.Bluetooth.BluetoothCacheMode]::Uncached)) ([Windows.Devices.Bluetooth.GenericAttributeProfile.GattCharacteristicsResult])
foreach ($c in $chars.Characteristics) {
    $short = $c.Uuid.ToString().Substring(4, 4)
    $r = Await ($c.ReadValueAsync([Windows.Devices.Bluetooth.BluetoothCacheMode]::Uncached)) ([Windows.Devices.Bluetooth.GenericAttributeProfile.GattReadResult])
    if ($r.Status -ne 'Success') { Write-Output ("{0} {1}: read {2}" -f $short, $names[$short], $r.Status); continue }
    $toArray = [System.Runtime.InteropServices.WindowsRuntime.WindowsRuntimeBufferExtensions].GetMethod('ToArray', [Type[]]@([Windows.Storage.Streams.IBuffer]))
    $bytes = [byte[]]$toArray.Invoke($null, @($r.Value))
    $hex = ($bytes | ForEach-Object { $_.ToString('x2') }) -join ' '
    $txt = -join ($bytes | ForEach-Object { if ($_ -ge 32 -and $_ -lt 127) { [char]$_ } else { '.' } })
    Write-Output ("{0} {1,-12}: {2}   |{3}|" -f $short, $names[$short], $hex, $txt)
}
$dev.Dispose()
