# Makes a pretend drive for the practice on GitHub's Windows: a file that Windows takes for a disk. Never used by Stipple Setup itself.
# Windows' own service behind diskpart sometimes crashes there ("error starting the disk management services"). Then it gets another try.
param([string]$Letter, [string]$File, [int]$Size, [string]$Style, [string]$Format, [string]$Label)
$ErrorActionPreference = 'Continue'; $words = [IO.Path]::GetTempFileName()
foreach ($try in 1..5) {
    "create vdisk file=$File maximum=$Size type=expandable", 'attach vdisk', "convert $Style noerr", 'create partition primary', "format fs=$Format quick label=$Label", "assign letter=$Letter" | Set-Content $words -Encoding ascii
    diskpart /s $words | Select-Object -Last 3
    foreach ($second in 1..10) { $made = Get-Volume -DriveLetter $Letter -ErrorAction SilentlyContinue; if ("$($made.FileSystemLabel)" -eq $Label) { "${Letter}: is there"; exit 0 }; Start-Sleep -Seconds 1 }
    "Try $try did not work."; Start-Sleep -Seconds (5 * $try)
    "select vdisk file=$File", 'detach vdisk noerr' | Set-Content $words -Encoding ascii; diskpart /s $words | Out-Null; Remove-Item $File -Force -ErrorAction SilentlyContinue
}
"Windows could not make the drive ${Letter}:"; exit 1
