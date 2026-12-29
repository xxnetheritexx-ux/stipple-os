# window.ps1 PROGRAM FOLDER: goes through Stipple Setup the way a person does, up to the restart, and undoes everything again. Takes a picture of every page.
# It finds its way like a screen reader does, by the names of things. Only for a Windows that gets thrown away afterwards (.github/workflows/windows.yml).
param([Parameter(Mandatory)][string]$Program, [Parameter(Mandatory)][string]$Folder, [int]$Minutes = 40)
$ErrorActionPreference = 'Stop'; $begin = Get-Date
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Windows.Forms, System.Drawing
$ui = [Windows.Automation.AutomationElement]; New-Item -ItemType Directory -Force $Folder | Out-Null; $script:count = 0

function Say($text) { '{0,5:0} s  {1}' -f ((Get-Date) - $begin).TotalSeconds, $text | Out-Host }
function Open-It($file) {
    $script:p = Start-Process $file -PassThru; $null = $p.Handle
    for ($i = 0; $i -lt 60 -and $p.MainWindowHandle -eq 0; $i++) { Start-Sleep -Milliseconds 500; $p.Refresh(); if ($p.HasExited) { throw "The program ended by itself, with $($p.ExitCode)." } }
}
function Things {
    $p.Refresh(); if ($p.HasExited) { throw "The program is gone, with $($p.ExitCode)." }
    foreach ($it in $ui::FromHandle($p.MainWindowHandle).FindAll([Windows.Automation.TreeScope]::Descendants, [Windows.Automation.Condition]::TrueCondition)) {
        try { [pscustomobject]@{ it = $it; name = $it.Current.Name; kind = $it.Current.ControlType.ProgrammaticName; on = $it.Current.IsEnabled } } catch [Windows.Automation.ElementNotAvailableException] { }       # the page changed in between
    }
}
function Picture($name) {
    $script:count++; Start-Sleep -Milliseconds 800; $r = $ui::FromHandle($p.MainWindowHandle).Current.BoundingRectangle
    $image = New-Object Drawing.Bitmap ([int]$r.Width), ([int]$r.Height); [Drawing.Graphics]::FromImage($image).CopyFromScreen([int]$r.X, [int]$r.Y, 0, 0, $image.Size)
    $image.Save((Join-Path $Folder ('{0:00} {1}.png' -f $count, ($name -replace '[^\w ]', '')).ToLower()))
}
function Page($heading, $seconds = 60) {
    $end = (Get-Date).AddSeconds($seconds)
    do {
        $names = @((Things).name)
        if ($names -contains $heading) { Say $heading; Picture $heading; return }
        if ($names -contains 'THAT DID NOT WORK' -or ($names -contains 'NOT YET' -and $heading -ne 'NOT YET')) { Picture 'wrong'; throw "Instead of '$heading': $($names -join ' | ')" }
        Start-Sleep 1
    } until ((Get-Date) -gt $end)
    Picture 'late'; throw "'$heading' did not come. There is: $($names -join ' | ')"
}
# only our own things have a window handle: the title bar has a "Close", too
function One($name, $kind) { $found = @(Things | Where-Object { $_.name -like $name -and $_.kind -eq "ControlType.$kind" -and $_.it.Current.NativeWindowHandle -ne 0 }); if ($found.Count -ne 1) { throw "$($found.Count) times '$name' ($kind). There is: $((Things | ForEach-Object { "$($_.kind) $($_.name)" }) -join ' | ')" }; $found[0] }
function Press($name) { $b = One $name 'Button'; if (!$b.on) { throw "'$name' can't be pressed." }; $b.it.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke() }
function Map { @(Get-Partition | Sort-Object DiskNumber, Offset | ForEach-Object { "$($_.DiskNumber) $($_.Offset) $($_.Size) $($_.Guid) $($_.DriveLetter)" }) -join "`n" }

$before = Map; $list = (bcdedit /enum firmware) -join "`n"
Open-It $Program; Page 'GOOD TO GO' 180; Say ((Things).name -join ' | ')
Press 'Next'; Page 'HOW MUCH ROOM?'; Say ((Things).name -join ' | ')
Press 'Next'; Page 'ABOUT YOU'
$fields = @(Things | Where-Object { $_.kind -eq 'ControlType.Edit' }); if ($fields.Count -ne 4) { throw "$($fields.Count) fields instead of 4" }
$words = 'Alex Practice', 'alex', 'only for practice', 'only for practice'
for ($i = 0; $i -lt 4; $i++) { $fields[$i].it.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).SetValue($words[$i]) }
Picture 'about you filled in'; Press 'Next'; Page 'LAST LOOK'
(One 'My important files*' 'CheckBox').it.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern).Toggle(); Start-Sleep 1; Press 'Start'
Page 'WORKING'; Start-Sleep 25; Picture 'working download'; Page 'READY' ($Minutes * 60)

Say 'Windows sees it like this:'; $now = (bcdedit /enum firmware) -join "`n"; $now | Out-Host; if ($now -notmatch 'Install Stipple OS') { throw "The installer is not in the PC's list." }
Get-Partition | Format-Table DiskNumber, PartitionNumber, DriveLetter, Offset, Size, GptType | Out-String -Width 160 | Out-Host
if ((Map) -eq $before) { throw 'The disk did not change.' }
Press 'Later'; if (!$p.WaitForExit(20000)) { throw "'Later' does not close it." }

# the copy that stays on the PC knows where things are, and takes them back
Open-It "$env:ProgramFiles\Stipple\StippleSetup.exe"; Page 'READY' 180; Press 'Undo everything'; Page 'TAKE IT BACK?'; Press 'Undo everything'; Page 'AS BEFORE' 300; Press 'Close'; $null = $p.WaitForExit(20000)
if ((Map) -ne $before) { Map | Out-Host; throw "The disks are not as before. It was:`n$before" }
if (((bcdedit /enum firmware) -join "`n") -ne $list) { throw "The PC's list is not as before." }
Say 'Everything is as it was before.'
