# Looks at the PC and says what it found, as JSON. Changes nothing.
$global:ErrorActionPreference = 'Stop'; $global:ProgressPreference = 'SilentlyContinue'; $WarningPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
function Try-It([scriptblock]$what, $else = $null) { try { & $what } catch { $else } }
function Text($what) { if ($null -eq $what) { '' } else { ([string]$what).Trim([char]0, ' ') } }

# BitLocker. This way in exists in every edition of Windows, also where the BitLocker commands are missing.
$locks = @{}
Try-It {
    foreach ($v in @(Get-CimInstance -Namespace 'root\cimv2\Security\MicrosoftVolumeEncryption' -ClassName Win32_EncryptableVolume)) {
        $letter = (Text $v.DriveLetter).TrimEnd(':'); if (!$letter) { continue }
        $on = Try-It { (Invoke-CimMethod -InputObject $v -MethodName GetProtectionStatus).ProtectionStatus } 0
        $state = Try-It { (Invoke-CimMethod -InputObject $v -MethodName GetConversionStatus).ConversionStatus } 0       # 0 open, 1 encrypted, 2-5 on the way
        $keys = @()
        if ($state -ne 0) {
            foreach ($id in @(Try-It { (Invoke-CimMethod -InputObject $v -MethodName GetKeyProtectors -Arguments @{ KeyProtectorType = [uint32]3 }).VolumeKeyProtectorID } @())) {
                if ($id) { $keys += Text (Try-It { (Invoke-CimMethod -InputObject $v -MethodName GetKeyProtectorNumericalPassword -Arguments @{ VolumeKeyProtectorID = $id }).NumericalPassword } '') }
            }
        }
        $locks[$letter] = @{ locked = $(if ($state -eq 0) { 0 } elseif ($state -ge 2) { 3 } elseif ($on -eq 1) { 1 } else { 2 }); keys = @($keys | Where-Object { $_ }) }
    }
}

$systemLetter = $env:SystemDrive.Substring(0, 1)
$disks = @(foreach ($d in @(Get-Disk)) {
    $parts = @(foreach ($p in @(Try-It { Get-Partition -DiskNumber $d.Number } @()) | Where-Object { $_ }) {
        $letter = if ([int][char]$p.DriveLetter -gt 32) { [string]$p.DriveLetter } else { '' }
        $volume = Try-It { $p | Get-Volume }
        # how small Windows could make this drive. That takes a while, so only where it matters.
        $min = 0; $why = ''
        if ($letter -and $volume -and "$($volume.FileSystem)" -eq 'NTFS' -and $p.Size -gt 60GB -and "$($d.BusType)" -ne 'USB') {
            try { $min = (Get-PartitionSupportedSize -DiskNumber $d.Number -PartitionNumber $p.PartitionNumber).SizeMin } catch { $why = Text $_.Exception.Message }
        }
        $lock = if ($letter -and $locks.ContainsKey($letter)) { $locks[$letter] } else { @{ locked = 0; keys = @() } }
        @{ number = [int]$p.PartitionNumber; offset = [int64]$p.Offset; size = [int64]$p.Size; type = (Text $p.GptType).ToLower(); guid = (Text $p.Guid).ToLower(); letter = $letter
           label = Text $volume.FileSystemLabel; fs = Text $volume.FileSystem; free = [int64]$(if ($volume) { $volume.SizeRemaining } else { 0 }); min = [int64]$min; locked = [int]$lock.locked; keys = @($lock.keys); why = $why
           path = Text (@($p.AccessPaths) | Where-Object { "$_" -like '\\?\Volume*' } | Select-Object -First 1) }
    })
    @{ number = [int]$d.Number; name = Text $d.FriendlyName; serial = Text $d.SerialNumber; size = [int64]$d.Size; style = Text $d.PartitionStyle; bus = Text $d.BusType; guid = (Text $d.Guid).ToLower(); sector = [int]$d.LogicalSectorSize
       ok = !($d.IsOffline -or $d.IsReadOnly); system = @($parts | Where-Object { $_.letter -eq $systemLetter }).Count -gt 0; parts = $parts }
})

$os = Get-CimInstance Win32_OperatingSystem
$power = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power'
$battery = Try-It { @(Get-CimInstance Win32_Battery)[0] }
@{
    windows = (Text $os.Caption) -replace '^Microsoft ', ''; build = [int]$os.BuildNumber; arch = Text $os.OSArchitecture
    memory = [int64](Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory
    fast = [bool](Try-It { (Get-ItemProperty $power -Name HiberbootEnabled).HiberbootEnabled } 0)
    utc = [bool](Try-It { (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\TimeZoneInformation' -Name RealTimeIsUniversal).RealTimeIsUniversal } 0)
    secure = [bool](Try-It { (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\SecureBoot\State' -Name UEFISecureBootEnabled).UEFISecureBootEnabled } 0)
    tpm = Text (Try-It { @(Get-CimInstance -Namespace 'root\cimv2\Security\MicrosoftTpm' -ClassName Win32_Tpm)[0].SpecVersion } '')
    battery = $(if (!$battery) { 0 } elseif ($battery.BatteryStatus -eq 1) { 2 } else { 1 })
    graphics = @(foreach ($g in @(Get-CimInstance Win32_VideoController)) { @{ name = Text $g.Name; id = Text $g.PNPDeviceID } })
    disks = $disks
} | ConvertTo-Json -Compress -Depth 6
