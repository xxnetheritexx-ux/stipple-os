# A drive that Windows made, for system_files/usr/lib/stipple/stipple/shrink.py, which makes it smaller from Linux. Only for the practice on GitHub's machines (.github/workflows/windows.yml).
#   shrink.ps1 make FOLDER    a disk in a file (drive.vhd), full of what Windows can't move by itself and of what other systems find hard. And a list of everything on it
#   shrink.ps1 look FOLDER    afterwards: what does Windows say about it?
param([Parameter(Mandatory)][string]$What, [Parameter(Mandatory)][string]$Folder)
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'; $Folder = (New-Item -ItemType Directory -Force $Folder).FullName; $file = "$Folder\drive.vhd"; $list = "$Folder\list.txt"; $begin = Get-Date; $script:bad = 0
function Say($text) { '{0,4:0} s  {1}' -f ((Get-Date) - $begin).TotalSeconds, $text | Out-Host }
function Ok($what, $yes, $more = '') { if (!$yes) { $script:bad++ }; Say "$(if ($yes) { 'good ' } else { 'BAD  ' }) $what $more" }
function Disks([string[]]$lines) { $words = [IO.Path]::GetTempFileName(); $lines | Set-Content $words -Encoding ascii; foreach ($try in 1..4) { $said = diskpart.exe /s $words; if (!$LASTEXITCODE) { return }; $said | Out-Host; Start-Sleep (4 * $try) }; throw 'diskpart can''t do it.' }
function Free { "{0:0.00} GB" -f ((Get-Volume -DriveLetter W).SizeRemaining / 1e9) }
function Everything {
    $all = [ordered]@{}; $sha = [Security.Cryptography.SHA256]::Create()
    foreach ($f in Get-ChildItem W:\ -Recurse -File -Force -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notlike 'W:\System Volume Information*' } | Sort-Object FullName) {
        $from = [IO.File]::Open($f.FullName, 'Open', 'Read', 'ReadWrite'); try { $sum = [BitConverter]::ToString($sha.ComputeHash($from)).Replace('-', '') } finally { $from.Dispose() }
        $all[$f.FullName] = "$($f.Length) $([int]$f.Attributes) $($f.LastWriteTimeUtc.Ticks) $sum"
    }
    foreach ($name in $all.Keys | Where-Object { $_ -like 'W:\odd\*' }) { $all[$name] += ' ' + (@(Get-Item -LiteralPath $name -Stream * | ForEach-Object { "$($_.Stream)=$($_.Length)" }) -join ',') + ' ' + @(fsutil hardlink list $name).Count }
    $all
}
function Check($more) { $said = cmd /c "chkdsk W: $more 2>&1 <nul"; $code = $LASTEXITCODE; $said | Where-Object { $_ -match '\S' -and $_ -notmatch 'percent|Stage:|Progress' } | Select-Object -Last 14 | ForEach-Object { Say "      $_" }; $code }
function Shadows { @(Get-CimInstance Win32_ShadowCopy | Where-Object { $_.VolumeName -eq (Get-Volume -DriveLetter W).Path }).Count }
function Shadow { $made = Invoke-CimMethod -ClassName Win32_ShadowCopy -MethodName Create -Arguments @{ Volume = 'W:\'; Context = 'ClientAccessible' }; if ($made.ReturnValue) { throw "no picture of the drive: $($made.ReturnValue)" } }

if ($What -eq 'make') {
    Disks "create vdisk file=$file maximum=6000 type=fixed", 'attach vdisk', 'convert gpt', 'create partition primary size=5400', 'format fs=ntfs quick label=Windows', 'assign letter=W', 'create partition primary size=300', 'format fs=ntfs quick label=Rescue'
    Say "empty, $(Free) free"
    # something large lies in front of everything else, and goes away in the end
    cmd /c 'fsutil file createnew W:\front.bin 3000000000' | Out-Null; if ($LASTEXITCODE) { throw 'no large file' }
    foreach ($pair in ("$env:windir\System32\drivers", 'drivers'), ("$env:windir\INF", 'inf'), ("$env:windir\Fonts", 'fonts'), ("$env:windir\System32\WindowsPowerShell", 'shell')) { robocopy $pair[0] "W:\Windows\$($pair[1])" /e /r:0 /w:0 /mt:8 /copy:DAT /nfl /ndl /njh /njs /np | Out-Null }
    New-Item -ItemType Directory W:\Users\alex\many, W:\odd, W:\small, W:\lzx -Force | Out-Null; $random = New-Object Random 7
    foreach ($n in 1..15000) { [IO.File]::WriteAllText("W:\Users\alex\many\$n.txt", ('a file of the person''s own, number ' + $n + ' ') * ($n % 40)) }
    Say "files, $(Free) free"
    $a = [IO.File]::Create('W:\odd\pieces a.bin'); $b = [IO.File]::Create('W:\odd\pieces b.bin'); $some = New-Object byte[] 4096; foreach ($n in 1..3000) { $random.NextBytes($some); $a.Write($some, 0, 4096); $a.Flush($true); $b.Write($some, 0, 4096); $b.Flush($true) }; $a.Dispose(); $b.Dispose()      # in thousands of pieces
    Copy-Item W:\Windows\inf\*.inf W:\small -ErrorAction SilentlyContinue; compact /c /s:W:\small /i /q | Out-Null; Copy-Item "$env:windir\System32\*.exe" W:\lzx -ErrorAction SilentlyContinue; compact /c /s:W:\lzx /i /q /exe:lzx | Out-Null
    [IO.File]::Create('W:\odd\holes.bin').Dispose(); fsutil sparse setflag 'W:\odd\holes.bin' | Out-Null; $s = [IO.File]::OpenWrite('W:\odd\holes.bin'); foreach ($n in 0..9) { $s.Position = $n * 50000000; $random.NextBytes($some); $s.Write($some, 0, 4096) }; $s.Dispose()
    Set-Content 'W:\odd\two in one.txt' 'the usual part'; Set-Content 'W:\odd\two in one.txt' -Stream other ('the hidden part ' * 5000); New-Item -ItemType HardLink 'W:\odd\second name.txt' -Value 'W:\odd\two in one.txt' | Out-Null
    $long = 'W:\odd\' + ('ä long nãme ' * 15).Trim() + '.txt'; Set-Content -LiteralPath $long 'long'; fsutil usn createjournal m=33554432 a=4194304 W: | Out-Null
    # restore points: pictures of the drive as it was, while files change and go away after that
    Shadow; foreach ($n in 1..3000) { [IO.File]::WriteAllText("W:\Users\alex\many\$n.txt", 'changed ' * 700) }; Remove-Item W:\Windows\shell -Recurse -Force; Shadow; foreach ($n in 3001..5000) { [IO.File]::Delete("W:\Users\alex\many\$n.txt") }
    [IO.File]::Delete('W:\front.bin'); Say "ready, $(Free) free, $(Shadows) restore points"
    $all = Everything; [IO.File]::WriteAllLines($list, [string[]]@($all.Keys | ForEach-Object { "$_`t$($all[$_])" })); Say "$($all.Count) files"
    $p = Get-Partition -DriveLetter W; $size = Get-PartitionSupportedSize -DriveLetter W; $v = Get-Volume -DriveLetter W
    Say ('Windows can make this drive of {0:0.0} GB as small as {1:0.0} GB, although only {2:0.0} GB of it are in use' -f ($p.Size / 1e9), ($size.SizeMin / 1e9), (($v.Size - $v.SizeRemaining) / 1e9)); Ok 'it is a hard one' ($size.SizeMin -gt 1.5 * ($v.Size - $v.SizeRemaining))
    # nearly as small as it gets. A new restore point needs some room, too
    $answers = @{ disk = "$((Get-Disk -Number $p.DiskNumber).Guid)".Trim('{', '}'); windows = "$($p.Guid)".Trim('{', '}'); size = [int64]([Math]::Ceiling(($v.Size - $v.SizeRemaining + 900MB) / 1MB) * 1MB); enough = $true } | ConvertTo-Json; $answers | Out-Host; [IO.File]::WriteAllText("$Folder\answers.json", $answers)
    # let go of it properly, as a restart does
    $null = Invoke-CimMethod -InputObject (Get-CimInstance Win32_Volume -Filter "DriveLetter='W:'") -MethodName Dismount -Arguments @{ Force = $true; Permanent = $false }
    Disks "select vdisk file=$file", 'detach vdisk'
} else {
    Disks "select vdisk file=$file", 'attach vdisk'; $want = Get-Content "$Folder\answers.json" -Raw | ConvertFrom-Json; $p = $null
    for ($i = 0; $i -lt 30 -and !$p; $i++) { Start-Sleep 1; $p = Get-Disk | Where-Object { "$($_.Guid)".Trim('{', '}') -eq $want.disk } | Get-Partition | Where-Object { "$($_.Guid)".Trim('{', '}') -eq $want.windows } }
    if (!$p) { throw 'The drive is not there.' }; if ($p.DriveLetter -ne 'W') { $p | Set-Partition -NewDriveLetter W }; Start-Sleep 2
    Ok 'it has the size that was asked for' ($p.Size -eq $want.size) ('{0:0.00} GB' -f ($p.Size / 1e9)); Say "      $(fsutil dirty query W:), $(Free) free, $(Shadows) restore points"
    $code = Check ''; Say "      only looking: $code"; $code = Check '/f /x'; Ok 'Windows checks it once, as it does at its next start' ($code -in 0, 1) $code; $code = Check ''; Ok 'after that there is nothing to find' ($code -eq 0) $code
    $was = @{}; foreach ($line in [IO.File]::ReadAllLines($list)) { $name, $rest = $line.Split("`t"); $was[$name] = $rest }; $names = @($was.Keys)
    $now = Everything; $other = @($names | Where-Object { $now[$_] -ne $was[$_] }); $new = @($now.Keys | Where-Object { !$was.ContainsKey($_) })
    Ok "all $($names.Count) files are the same" (!$other.Count -and !$new.Count -and $names.Count -gt 10000) (@($other + $new | Select-Object -First 6 | ForEach-Object { "$_ ($($was[$_]) -> $($now[$_]))" }) -join '; ')
    # and it goes on living: new files, new restore points
    Say "      $(Free) free, $(Shadows) restore points"; vssadmin list shadowstorage /for=W: | Where-Object { $_ -match ':' } | Select-Object -Skip 1 | ForEach-Object { Say "      $_" }
    foreach ($n in 1..40) { $some = New-Object byte[] 1000000; (New-Object Random $n).NextBytes($some); [IO.File]::WriteAllBytes("W:\new $n.bin", $some) }; Shadow; Remove-Item 'W:\new 1*.bin'; Ok 'new restore points work' ((Shadows) -ge 1) (Shadows); $code = Check ''; Ok 'still in order' ($code -eq 0) $code
    $now = Everything; $other = @($names | Where-Object { $now[$_] -ne $was[$_] }); Ok 'and the old files are still the same' (!$other.Count) ($other | Select-Object -First 5)
    try { Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'volsnap', 'Ntfs', 'Microsoft-Windows-Ntfs'; StartTime = $begin } -ErrorAction SilentlyContinue | Select-Object -First 12 | ForEach-Object { Say "      $($_.ProviderName) $($_.Id): $("$($_.Message)".Split("`n")[0])" } } catch { Say "      no events: $_" }
    Disks "select vdisk file=$file", 'detach vdisk'
}
if ($bad) { "$bad BAD"; exit 1 }; 'ALL GOOD'; exit 0                  # without the 0, GitHub takes the last number of any program, and robocopy says 1 when all is well
