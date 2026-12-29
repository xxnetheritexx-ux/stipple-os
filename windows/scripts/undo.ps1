# Removes what Stipple put on this disk and gives the room back. Only partitions that the plan names, only inside the room that was made for Stipple.
$linux = '{0fc63daf-8483-4772-8e79-3d69d8477de4}', '{4f68bce3-e8cd-4db1-96e7-fbcaf984b709}', '{bc13c2ff-59e6-4262-a352-b275fd6f7172}', '{0657fd6d-a4ab-43c4-84e5-0933c84b4f4f}', '{ca7d7ccb-63ed-4c53-861c-1742536059cc}', '{e6d6d379-f507-44c2-a23c-238f2a3df928}', '{933ac7e1-2eb4-4f13-b844-0e14e2aef915}', '{4d21b016-b534-45c2-a9fb-5c16e091fd2d}', '{c12a7328-f81f-11d2-ba4b-00a0c93ec93b}'      # the last one: a start partition, when Linux had to make its own
$disk = The-Disk $plan.disk; $n = $disk.Number
if ((Map $n) -ne $plan.map) { throw 'The disk has changed since the check. Check again.' }
$go = @(foreach ($guid in @($plan.remove)) {
    $p = The-Part $n $guid; $mine = $guid -eq $plan.installer
    if ($p.Offset -lt $plan.from -or $p.Offset + $p.Size -gt $plan.to) { throw 'A partition lies outside of the room for Stipple.' }
    if ($p.IsSystem -or $p.IsBoot -or ([int][char]$p.DriveLetter -gt 32 -and !$mine)) { throw 'Windows uses one of these partitions.' }
    if (!$mine -and "$($p.GptType)" -notin $linux) { throw 'A partition does not look like a part of Linux.' }
    $guid
})
foreach ($guid in $go) { Remove-Partition -DiskNumber $n -PartitionNumber (The-Part $n $guid).PartitionNumber -Confirm:$false; Say @{ step = 'removed'; guid = $guid } }
if ($plan.part) {
    # the drive may grow up to the end of the room, if nothing else is in between. It can have ended a bit later than a full megabyte: then up to there.
    $p = The-Part $n $plan.part; $end = [Math]::Max([int64]$plan.to, [int64]$p.Offset + [int64]$plan.size)
    foreach ($other in Parts $n) { if ($other.Offset -ge $p.Offset + $p.Size -and $other.Offset -lt $end) { $end = [int64]$other.Offset } }
    $most = [int64](Get-PartitionSupportedSize -DiskNumber $n -PartitionNumber $p.PartitionNumber).SizeMax
    $size = [Math]::Min($most, [int64]($end - $p.Offset)); if ($size -ne [int64]$plan.size) { $size -= $size % 1MB }
    if ($size -gt $p.Size) { Resize-Partition -DiskNumber $n -PartitionNumber $p.PartitionNumber -Size ([uint64]$size) }
}
Say @{ step = 'done' }
