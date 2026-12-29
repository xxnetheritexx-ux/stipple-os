# Makes one drive smaller and puts a partition for the installer at the end of the new room. All numbers come from the plan. Nothing else on the disk is touched.
$disk = The-Disk $plan.disk; $n = $disk.Number
if ((Map $n) -ne $plan.map) { throw 'The disk has changed since the check. Check again.' }
if ($plan.at + $plan.installer -gt $disk.Size -or $plan.from -ge $plan.at -or $plan.at % 1MB -or $plan.installer % 1MB) { throw 'The plan does not fit this disk.' }
# whatever lies in the new room now, except the end of the drive that gets smaller, is a reason to stop
foreach ($p in Parts $n) {
    if ("$($p.Guid)" -eq $plan.part) { if ($p.Offset + $plan.to -gt $plan.from) { throw 'The plan does not fit this drive.' } }
    elseif ($p.Offset -lt $plan.at + $plan.installer -and $p.Offset + $p.Size -gt $plan.from) { throw 'Something is in the way on this disk.' }
}
if ($plan.shrink -gt 0) {
    $p = The-Part $n $plan.part
    $least = (Get-PartitionSupportedSize -DiskNumber $n -PartitionNumber $p.PartitionNumber).SizeMin
    if ($plan.to -lt $least) { throw 'Windows can''t make the drive that small any more. Check again.' }
    Resize-Partition -DiskNumber $n -PartitionNumber $p.PartitionNumber -Size ([uint64]$plan.to)
    Start-Sleep -Seconds 1
    $p = The-Part $n $plan.part
    if ($p.Offset + $p.Size -gt $plan.from) { throw 'Windows did not make the drive smaller.' }
}
Say @{ step = 'room' }
$new = $null
try { $new = Get-Disk -Number $n | New-Partition -Offset ([uint64]$plan.at) -Size ([uint64]$plan.installer) } catch { $why = $_ }
# it can be there although the command complained
$mine = @(Parts $n | Where-Object { $_.Offset -ge $plan.from -and $_.Offset -lt $plan.at + $plan.installer })
if ($mine.Count -ne 1) { if ($why) { throw $why }; throw 'The partition for the installer could not be made.' }
$guid = "$($mine[0].Guid)"
Say @{ step = 'partition'; guid = $guid.ToLower() }
if ($mine[0].Offset -ne $plan.at -or $mine[0].Size -ne $plan.installer) { throw 'The partition for the installer has the wrong size.' }
Format-Volume -Partition (The-Part $n $guid) -FileSystem FAT32 -NewFileSystemLabel 'STIPPLE' -Force -Confirm:$false | Out-Null
if (!(Letter $n $guid)) { Add-PartitionAccessPath -DiskNumber $n -PartitionNumber (The-Part $n $guid).PartitionNumber -AssignDriveLetter }
$letter = ''
for ($i = 0; $i -lt 20 -and !$letter; $i++) { $letter = Letter $n $guid; if (!$letter) { Start-Sleep -Milliseconds 500 } }
if (!$letter) { throw 'Windows gave the new partition no letter.' }
$p = The-Part $n $guid
Say @{ step = 'ready'; letter = $letter; number = [int]$p.PartitionNumber; offset = [int64]$p.Offset; size = [int64]$p.Size; sector = [int]$disk.LogicalSectorSize }
