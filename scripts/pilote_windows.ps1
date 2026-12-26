# Retire (ou remet) le filtre AppleUsbFilter de l'interface de transfert de l'iPod touch 2G.
# Les autres appareils Apple (iPhone, iPad) ne sont pas touches.
# Lance par l'installateur en administrateur. Sans accents : Windows PowerShell 5.1.
param([switch]$Retirer, [switch]$Remettre)
$ErrorActionPreference = 'Stop'
if ($Retirer -eq $Remettre) { throw 'Indiquez -Retirer ou -Remettre.' }

$base = 'HKLM:\SYSTEM\CurrentControlSet\Enum\USB'
$presents = @(Get-PnpDevice -PresentOnly | ForEach-Object InstanceId)
$traites = 0
foreach ($materiel in Get-ChildItem $base | Where-Object PSChildName -match '^VID_05AC&PID_1293&MI_[0-9A-F]{2}$') {
    foreach ($instance in Get-ChildItem $materiel.PSPath) {
        $pilote = Get-ItemProperty $instance.PSPath
        $wudf = Get-ItemProperty (Join-Path $instance.PSPath 'Device Parameters\WUDF') -ErrorAction SilentlyContinue
        if ($pilote.Service -ne 'WINUSB' -or $wudf.DriverList -notcontains 'AppleUsbFilter') { continue }
        $traites++
        $filtres = @($pilote.UpperFilters | Where-Object { $_ -and $_ -ne 'WUDFRd' })
        if ($Remettre) { $filtres = @('WUDFRd') + $filtres }
        if (($filtres -join ',') -eq (@($pilote.UpperFilters) -join ',')) { continue }
        if ($filtres) { Set-ItemProperty $instance.PSPath -Name UpperFilters -Type MultiString -Value $filtres }
        else { Remove-ItemProperty $instance.PSPath -Name UpperFilters }
        $id = "USB\$($materiel.PSChildName)\$($instance.PSChildName)"
        if ($presents -contains $id) { pnputil /restart-device "$id" | Out-Null }
    }
}
if ($Retirer -and -not $traites) { exit 2 }
exit 0
