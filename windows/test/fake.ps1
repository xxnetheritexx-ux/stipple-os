# A pretend Windows with pretend disks (a JSON file, $env:FAKE), for testing the scripts. It refuses what the real commands refuse.
$script:state = Get-Content $env:FAKE -Raw | ConvertFrom-Json
function Keep { $script:state | ConvertTo-Json -Depth 8 | Set-Content $env:FAKE }
function Log($what) { $script:state.log += @($what); Keep }
function Disk-Of($n) { @($script:state.disks | Where-Object { $_.Number -eq $n })[0] }
function Part-Of($n, $p) { $x = @((Disk-Of $n).Parts | Where-Object { $_.PartitionNumber -eq $p })[0]; if (!$x) { throw 'No MSFT_Partition objects found' }; $x }
function Fail($command) { if ($script:state.fail -eq $command) { $script:state.fail = ''; Keep; throw "$command failed on purpose" } }
function Get-Disk([int]$Number = -1) { foreach ($d in $script:state.disks | Where-Object { $Number -lt 0 -or $_.Number -eq $Number }) { $d | Add-Member LargestFreeExtent ([uint64][Math]::Max(0L, [int64]$d.Size - 1MB - (End-Of $d))) -Force; $d } }
function End-Of($d) { $end = 1MB; foreach ($o in $d.Parts) { if ($o -and $o.Offset + $o.Size -gt $end) { $end = $o.Offset + $o.Size } }; $end }
function Get-Partition([int]$DiskNumber, $ErrorAction) { $d = Disk-Of $DiskNumber; if (!@($d.Parts).Count) { throw 'No MSFT_Partition objects found' }; foreach ($p in $d.Parts) { $c = $p.PSObject.Copy(); $c | Add-Member DiskNumber $DiskNumber -Force; $c.DriveLetter = if ($p.DriveLetter) { [char]$p.DriveLetter } else { [char]0 }; $c.Offset = [uint64]$p.Offset; $c.Size = [uint64]$p.Size; $c } }
function Get-Volume([Parameter(ValueFromPipeline)]$Partition) { process { $p = Part-Of $Partition.DiskNumber $Partition.PartitionNumber; if ($p.FileSystem) { [pscustomobject]@{ FileSystem = $p.FileSystem; FileSystemLabel = $p.Label; SizeRemaining = [uint64]$p.Free } } } }
function Room-After($n, $p) { $d = Disk-Of $n; $next = [int64]$d.Size - 33 * 512; foreach ($o in $d.Parts) { if ($o.Offset -gt $p.Offset -and $o.Offset -lt $next) { $next = $o.Offset } }; $next }
function Get-PartitionSupportedSize([int]$DiskNumber, [int]$PartitionNumber) { Fail 'Get-PartitionSupportedSize'; $p = Part-Of $DiskNumber $PartitionNumber; if ($p.FileSystem -ne 'NTFS') { throw 'The specified object is not managed by the Storage service' }; [pscustomobject]@{ SizeMin = [uint64]$p.Min; SizeMax = [uint64]((Room-After $DiskNumber $p) - $p.Offset) } }
function Resize-Partition([int]$DiskNumber, [int]$PartitionNumber, [uint64]$Size) {
    Fail 'Resize-Partition'; $p = Part-Of $DiskNumber $PartitionNumber
    if ($Size -lt $p.Min) { throw 'Size Not Supported: too small' }; if ($p.Offset + $Size -gt (Room-After $DiskNumber $p)) { throw 'Size Not Supported: too large' }
    $p.Free = [int64]$p.Free + [int64]$Size - [int64]$p.Size; if ($p.Free -lt 0) { throw 'files would be lost' }; $p.Size = [int64]$Size; Log "resize $DiskNumber/$PartitionNumber $Size"
}
function New-Partition([Parameter(ValueFromPipeline)]$Disk, [uint64]$Offset, [uint64]$Size) {
    process {
        Fail 'New-Partition'; $d = Disk-Of $Disk.Number; if ($d.PartitionStyle -eq 'RAW') { throw 'The disk has not been initialized.' }; if (!$Offset) { $Offset = End-Of $d }
        if ($Offset % 1MB) { throw 'not aligned' }; if ($Offset + $Size -gt $d.Size - 34 * 512) { throw 'Not enough available capacity' }
        foreach ($o in $d.Parts) { if ($Offset -lt $o.Offset + $o.Size -and $o.Offset -lt $Offset + $Size) { throw 'Not enough available capacity' } }
        $used = @($d.Parts | ForEach-Object PartitionNumber); $number = 1; while ($used -contains $number) { $number++ }
        $new = [pscustomobject]@{ PartitionNumber = $number; Offset = [int64]$Offset; Size = [int64]$Size; GptType = '{ebd0a0a2-b9e5-4433-87c0-68b6b72699c7}'; Guid = '{' + [guid]::NewGuid() + '}'; DriveLetter = ''; FileSystem = ''; Label = ''; Free = 0; Min = 0; IsSystem = $false; IsBoot = $false }
        $d.Parts = @($d.Parts | Where-Object { $_ }) + $new; Log "new $($d.Number)/$number $Offset $Size"; Fail 'New-Partition-late'; $new
    }
}
function Format-Volume($Partition, $FileSystem, $NewFileSystemLabel, [switch]$Force, [switch]$Confirm) { Fail 'Format-Volume'; $n = @($script:state.disks | Where-Object { @($_.Parts | Where-Object { $_.Guid -eq $Partition.Guid }).Count })[0].Number; $p = Part-Of $n $Partition.PartitionNumber; if ($p.Guid -ne $Partition.Guid) { throw 'another partition' }; if ($FileSystem -eq 'FAT32' -and $p.Size -gt 32GB) { throw 'The volume is too big for FAT32' }; $p.FileSystem = $FileSystem; $p.Label = $NewFileSystemLabel; $p.Free = $p.Size; Log "format $n/$($p.PartitionNumber) $FileSystem $NewFileSystemLabel"; 'an object nobody wants to see' }
function Add-PartitionAccessPath([int]$DiskNumber, [int]$PartitionNumber, [switch]$AssignDriveLetter) { Fail 'Add-PartitionAccessPath'; $p = Part-Of $DiskNumber $PartitionNumber; $used = @($script:state.disks.Parts | ForEach-Object DriveLetter); $p.DriveLetter = [string]@('E', 'F', 'G', 'H' | Where-Object { $used -notcontains $_ })[0]; Log "letter $DiskNumber/$PartitionNumber $($p.DriveLetter)" }
function Remove-PartitionAccessPath([int]$DiskNumber, [int]$PartitionNumber, $AccessPath) { $p = Part-Of $DiskNumber $PartitionNumber; if ($AccessPath -ne "$($p.DriveLetter):\") { throw 'The access path is not valid.' }; $p.DriveLetter = ''; Log "no letter $DiskNumber/$PartitionNumber" }
function Set-Partition([int]$DiskNumber, [int]$PartitionNumber, $NoDefaultDriveLetter) { Part-Of $DiskNumber $PartitionNumber | Out-Null; Log "hide $DiskNumber/$PartitionNumber" }
function Remove-Partition([int]$DiskNumber, [int]$PartitionNumber, [switch]$Confirm) { Fail 'Remove-Partition'; $x = Part-Of $DiskNumber $PartitionNumber; $d = Disk-Of $DiskNumber; $d.Parts = @($d.Parts | Where-Object { $_.Guid -ne $x.Guid }); Log "remove $DiskNumber/$PartitionNumber" }
function Clear-Disk([int]$Number, [switch]$RemoveData, [switch]$RemoveOEM, [switch]$Confirm) { $d = Disk-Of $Number; if ($d.BusType -ne 'USB') { throw 'NEVER' }; $d.Parts = @(); $d.PartitionStyle = 'RAW'; Log "clear $Number" }
function Initialize-Disk([int]$Number, $PartitionStyle) { $d = Disk-Of $Number; if ($d.PartitionStyle -ne 'RAW') { throw 'The disk has already been initialized.' }; $d.PartitionStyle = $PartitionStyle; $d.Parts = @([pscustomobject]@{ PartitionNumber = 1; Offset = 1MB; Size = 16MB; GptType = '{e3c9e316-0b5c-4db8-817d-f92df00215ae}'; Guid = '{' + [guid]::NewGuid() + '}'; DriveLetter = ''; FileSystem = ''; Label = ''; Free = 0; Min = 0; IsSystem = $false; IsBoot = $false }); Log "initialize $Number $PartitionStyle" }
function Start-Sleep { }
function Get-ItemProperty($Path, $Name) { $v = $script:state.registry.$Name; if ($null -eq $v) { throw 'Property does not exist' }; [pscustomobject]@{ $Name = $v } }
function New-ItemProperty($Path, $Name, $PropertyType, $Value, [switch]$Force) { $script:state.registry | Add-Member $Name $Value -Force; Log "set $Name $Value" }
function Remove-ItemProperty($Path, $Name, $ErrorAction) { $script:state.registry.PSObject.Properties.Remove($Name); Log "unset $Name" }
function Get-CimInstance($ClassName, $Namespace, $ErrorAction) { $all = $script:state.cim.$ClassName; if ($null -eq $all) { throw "Invalid class $ClassName" }; $all }
function Invoke-CimMethod($InputObject, $MethodName, $Arguments) { $a = $InputObject.$MethodName; if ($null -eq $a) { throw "no $MethodName" }; if ($MethodName -eq 'GetKeyProtectorNumericalPassword' -and $Arguments.VolumeKeyProtectorID -ne '{K1}') { throw 'wrong key' }; if ($MethodName -eq 'DisableKeyProtectors') { Log "suspend $($InputObject.DriveLetter) $($Arguments.DisableCount)" }; $a }
$env:SystemDrive = 'C:'
