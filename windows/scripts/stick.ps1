# Erases one USB stick and makes one FAT32 partition on it. Never anything that is built in.
$found = @(Get-Disk | Where-Object { "$($_.BusType)" -eq 'USB' -and $_.Number -eq $plan.number -and [int64]$_.Size -eq $plan.size -and "$($_.FriendlyName)".Trim() -eq $plan.name -and !$_.IsSystem -and !$_.IsBoot })
if ($found.Count -ne 1) { throw 'This stick is not there any more.' }
$n = $found[0].Number
if ("$($found[0].PartitionStyle)" -ne 'RAW') { Clear-Disk -Number $n -RemoveData -RemoveOEM -Confirm:$false }
if ("$((Get-Disk -Number $n).PartitionStyle)" -eq 'RAW') { Initialize-Disk -Number $n -PartitionStyle GPT }
Say @{ step = 'room' }
$size = [Math]::Min([int64](Get-Disk -Number $n).LargestFreeExtent - 2MB, [int64]30GB); $size -= $size % 1MB          # Windows makes no FAT32 above 32 GB
Get-Disk -Number $n | New-Partition -Size ([uint64]$size) | Out-Null
$p = @(Parts $n | Sort-Object Size -Descending)[0]
Format-Volume -Partition $p -FileSystem FAT32 -NewFileSystemLabel 'STIPPLE' -Force -Confirm:$false | Out-Null
$letter = ''
for ($i = 0; $i -lt 20 -and !$letter; $i++) {
    $p = @(Parts $n | Sort-Object Size -Descending)[0]
    if ([int][char]$p.DriveLetter -gt 32) { $letter = [string]$p.DriveLetter; break }
    if ($i -eq 0) { Add-PartitionAccessPath -DiskNumber $n -PartitionNumber $p.PartitionNumber -AssignDriveLetter }
    Start-Sleep -Milliseconds 500
}
if (!$letter) { throw 'Windows gave the stick no letter.' }
Say @{ step = 'ready'; letter = $letter; number = [int]$p.PartitionNumber; offset = [int64]$p.Offset; size = [int64]$p.Size; sector = 512 }
