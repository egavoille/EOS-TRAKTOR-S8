# Redemarre l'interface ecrans du S8 (MI_06) pour charger le pilote WinUSB.
# Lance par Redemarrer_interface_ecrans_Windows.bat (droits administrateur).
$log = Join-Path $PSScriptRoot 'redemarrage_ecrans.txt'
Start-Transcript -Path $log -Force | Out-Null
try {
    Write-Host ''
    Write-Host 'Arret de l''agent Native Instruments...'
    foreach ($n in 'NIHardwareAgent', 'NIHostIntegrationAgent') {
        Get-Process -Name $n -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 2

    $d = Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like '*VID_17CC&PID_1370&MI_06*' }
    if (-not $d) {
        Write-Host 'Interface S8 BD introuvable : le S8 est-il branche et allume ?' -ForegroundColor Yellow
    }
    foreach ($x in $d) {
        Write-Host ('Interface : ' + $x.FriendlyName + '  [' + $x.InstanceId + ']')
        Write-Host 'Desactivation...'
        Disable-PnpDevice -InstanceId $x.InstanceId -Confirm:$false -ErrorAction Continue
        Start-Sleep -Seconds 2
        Write-Host 'Reactivation...'
        Enable-PnpDevice -InstanceId $x.InstanceId -Confirm:$false -ErrorAction Continue
        Start-Sleep -Seconds 3
        $svc = (Get-PnpDeviceProperty -InstanceId $x.InstanceId -KeyName 'DEVPKEY_Device_Service').Data
        $st = (Get-PnpDevice -InstanceId $x.InstanceId).Status
        Write-Host ('Service : ' + $svc + '   Etat : ' + $st)
    }

    $ok = Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceClasses' -ErrorAction SilentlyContinue |
          Get-ChildItem -ErrorAction SilentlyContinue |
          Where-Object { $_.PSChildName -like '*VID_17CC&PID_1370&MI_06*' }
    Write-Host ''
    if ($ok) {
        foreach ($k in $ok) { Write-Host ('Point d''acces : ' + $k.PSChildName) }
        Write-Host 'OK : interface ecrans prete. Lance le diagnostic puis le pont.' -ForegroundColor Green
    } else {
        Write-Host 'Toujours aucun point d''acces : redemarre le PC (S8 branche sur le meme port).' -ForegroundColor Yellow
    }
} catch {
    Write-Host ('ERREUR : ' + $_) -ForegroundColor Red
}
Stop-Transcript | Out-Null
Write-Host ''
Write-Host ('Journal enregistre dans : ' + $log)
Read-Host 'Appuie sur Entree pour fermer'
