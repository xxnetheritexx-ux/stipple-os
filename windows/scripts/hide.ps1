# The installer's partition is filled: take its letter away, so that it doesn't show up as a drive.
$disk = The-Disk $plan.disk; $letter = Letter $disk.Number $plan.part
$p = The-Part $disk.Number $plan.part
if ($letter) { Remove-PartitionAccessPath -DiskNumber $disk.Number -PartitionNumber $p.PartitionNumber -AccessPath "${letter}:\" }
Set-Partition -DiskNumber $disk.Number -PartitionNumber $p.PartitionNumber -NoDefaultDriveLetter $true
Say @{ step = 'hidden' }
