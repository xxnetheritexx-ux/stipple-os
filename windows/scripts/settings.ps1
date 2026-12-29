# Small settings of Windows that two systems on one PC need.
$clock = 'HKLM:\SYSTEM\CurrentControlSet\Control\TimeZoneInformation'; $power = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power'
if ($plan.what -eq 'before') {
    # "fast start" never really closes the drives, and then another system can't use them
    New-ItemProperty -Path $power -Name HiberbootEnabled -PropertyType DWord -Value 0 -Force | Out-Null
}
if ($plan.what -eq 'restart') {
    # both systems read the PC's clock the same way
    New-ItemProperty -Path $clock -Name RealTimeIsUniversal -PropertyType DWord -Value 1 -Force | Out-Null
    # BitLocker rests until Windows has started once: the way the PC starts is about to change
    foreach ($v in @(Get-CimInstance -Namespace 'root\cimv2\Security\MicrosoftVolumeEncryption' -ClassName Win32_EncryptableVolume -ErrorAction SilentlyContinue)) {
        if ("$($v.DriveLetter)" -eq $env:SystemDrive -and (Invoke-CimMethod -InputObject $v -MethodName GetProtectionStatus).ProtectionStatus -eq 1) { Invoke-CimMethod -InputObject $v -MethodName DisableKeyProtectors -Arguments @{ DisableCount = [uint32]1 } | Out-Null }
    }
}
if ($plan.what -eq 'back') {
    # only what was not like this before
    if (!$plan.utc) { Remove-ItemProperty -Path $clock -Name RealTimeIsUniversal -ErrorAction SilentlyContinue }
    if ($plan.fast) { New-ItemProperty -Path $power -Name HiberbootEnabled -PropertyType DWord -Value 1 -Force | Out-Null }
}
Say @{ step = 'done' }
