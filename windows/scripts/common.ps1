# Goes in front of every script below. The plan comes from the program, in a variable of this process.
$global:ErrorActionPreference = 'Stop'; $global:ProgressPreference = 'SilentlyContinue'; $WarningPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
function Say($what) { [Console]::Out.WriteLine(($what | ConvertTo-Json -Compress -Depth 4)); [Console]::Out.Flush() }
function Parts($n) { @(Get-Partition -DiskNumber $n -ErrorAction SilentlyContinue | Where-Object { $_ } | Sort-Object Offset) }
function Map($n) { @(Parts $n | ForEach-Object { "$($_.Offset):$($_.Size):$($_.Guid)" }) -join ',' }
function The-Disk($guid) {
    $found = @(Get-Disk | Where-Object { "$($_.Guid)" -eq $guid })
    if (!$guid -or $found.Count -ne 1) { throw 'The disk is not there any more.' }
    $found[0]
}
function The-Part($n, $guid) {
    $found = @(Parts $n | Where-Object { "$($_.Guid)" -eq $guid })
    if (!$guid -or $found.Count -ne 1) { throw 'A partition is not there any more.' }
    $found[0]
}
function Letter($n, $guid) { $l = [int][char](The-Part $n $guid).DriveLetter; if ($l -gt 32) { [string][char]$l } else { '' } }
$plan = $env:STIPPLE_PLAN | ConvertFrom-Json
