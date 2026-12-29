using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;
using Stipple;

/// <summary>The PowerShell scripts, run with PowerShell against a pretend disk (fake.ps1). The plans come from the same code that the program uses.</summary>
static class Scripts
{
    const long GB = Think.GB, MB = Think.MB, G = 1L << 30;
    public static string dir = "", state = "";
    public static string? Shell => new[] { Environment.GetEnvironmentVariable("PWSH"), "/opt/pwsh/pwsh", "/usr/bin/pwsh" }.FirstOrDefault(p => p != null && File.Exists(p));

    public static (int code, string[] lines, string error) Run(string script, object? plan = null, bool common = true)
    {
        var own = File.ReadAllText(Test.Find($"scripts/{script}.ps1")); var text = File.ReadAllText(Test.Find("test/fake.ps1")) + "\n" + (common ? Work.Wrap(File.ReadAllText(Test.Find("scripts/common.ps1")), own) : own);
        var file = Path.Combine(dir, script + ".ps1"); File.WriteAllText(file, text);
        var info = new ProcessStartInfo(Shell!) { ArgumentList = { "-NoProfile", "-NonInteractive", "-File", file }, RedirectStandardOutput = true, RedirectStandardError = true };
        info.Environment["FAKE"] = state; if (plan != null) info.Environment["STIPPLE_PLAN"] = plan as string ?? JsonSerializer.Serialize(plan);
        using var p = Process.Start(info)!; var error = p.StandardError.ReadToEndAsync(); var lines = p.StandardOutput.ReadToEnd().Split('\n', StringSplitOptions.RemoveEmptyEntries); p.WaitForExit();
        // an error comes as the last line; the tests here want to see it apart
        var words = error.Result; if (common && p.ExitCode != 0 && lines.Length > 0 && (string?)JsonNode.Parse(lines[^1])!["step"] == "error") words += (string)JsonNode.Parse(lines[^1])!["text"]!;
        return (p.ExitCode, lines, words);
    }
    public static JsonNode Part(int n, long offset, long size, string type, string fs = "", string letter = "", long free = 0, long min = 0) => new JsonObject { ["PartitionNumber"] = n, ["Offset"] = offset, ["Size"] = size, ["GptType"] = type, ["Guid"] = $"{{AAAAAAAA-0000-0000-0000-{n:000000000000}}}", ["DriveLetter"] = letter, ["FileSystem"] = fs, ["Label"] = "", ["Free"] = free, ["Min"] = min, ["IsSystem"] = type == Think.Efi, ["IsBoot"] = letter == "C" };
    static JsonNode Disk(int n, string name, string bus, long size, params JsonNode[] parts) => new JsonObject { ["Number"] = n, ["FriendlyName"] = name, ["SerialNumber"] = " S1 ", ["Size"] = size, ["PartitionStyle"] = "GPT", ["BusType"] = bus, ["Guid"] = $"{{DDDDDDDD-0000-0000-0000-{n:000000000000}}}", ["LogicalSectorSize"] = 512, ["IsOffline"] = false, ["IsReadOnly"] = false, ["IsSystem"] = n == 0, ["IsBoot"] = n == 0, ["Parts"] = new JsonArray(parts) };

    public static void Fresh(string fail = "", int bitlocker = 0, long megabytes = 953869, long used = 0, long least = 0)
    {
        dir = Directory.CreateTempSubdirectory("stipple").FullName; state = Path.Combine(dir, "state.json"); var size = megabytes * MB; var end = size - 800 * MB;
        JsonNode lockC = new JsonObject { ["DriveLetter"] = "C:", ["GetProtectionStatus"] = new JsonObject { ["ProtectionStatus"] = bitlocker > 0 ? 1 : 0 }, ["GetConversionStatus"] = new JsonObject { ["ConversionStatus"] = bitlocker }, ["GetKeyProtectors"] = new JsonObject { ["VolumeKeyProtectorID"] = new JsonArray("{K1}") }, ["GetKeyProtectorNumericalPassword"] = new JsonObject { ["NumericalPassword"] = "111111-222222-333333-444444-555555-666666-777777-888888" }, ["DisableKeyProtectors"] = new JsonObject { ["ReturnValue"] = 0 } };
        File.WriteAllText(state, new JsonObject
        {
            ["fail"] = fail, ["log"] = new JsonArray(), ["registry"] = new JsonObject { ["HiberbootEnabled"] = 1, ["UEFISecureBootEnabled"] = 1 },
            ["cim"] = new JsonObject { ["Win32_OperatingSystem"] = new JsonObject { ["Caption"] = "Microsoft Windows 11 Home ", ["BuildNumber"] = "26200", ["OSArchitecture"] = "64-bit" }, ["Win32_ComputerSystem"] = new JsonObject { ["TotalPhysicalMemory"] = 34280828928 }, ["Win32_Battery"] = new JsonArray(), ["Win32_Tpm"] = new JsonObject { ["SpecVersion"] = "2.0, 0, 1.59" }, ["Win32_VideoController"] = new JsonArray(new JsonObject { ["Name"] = "NVIDIA GeForce RTX 3060", ["PNPDeviceID"] = @"PCI\VEN_10DE&DEV_2504&SUBSYS_1" }, new JsonObject { ["Name"] = "AMD Radeon(TM) Graphics", ["PNPDeviceID"] = @"PCI\VEN_1002&DEV_164E&SUBSYS_1" }), ["Win32_EncryptableVolume"] = new JsonArray(lockC) },
            ["disks"] = new JsonArray(Disk(0, "Samsung SSD 990 PRO 1TB ", "NVMe", size, Part(1, MB, 100 * MB, Think.Efi, "FAT32", "", 60 * MB), Part(2, 101 * MB, 16 * MB, "{e3c9e316-0b5c-4db8-817d-f92df00215ae}"), Part(3, 117 * MB, end - 117 * MB, Think.Data, "NTFS", "C", used > 0 ? end - 117 * MB - used * G : 500 * G, used > 0 ? least * G : 380 * G), Part(4, end, 700 * MB, "{de94bba4-06d1-4d40-a16a-bfd50179d6ac}", "NTFS", "", 100 * MB)),
                Disk(1, "WDC WD20EZBX", "SATA", 1907729L * MB, Part(1, MB, 1907727L * MB, Think.Data, "NTFS", "D", 1000 * G, 900 * G)), Disk(2, "SanDisk Ultra ", "USB", 61500162048, Part(1, MB, 58000L * MB, Think.Data, "exFAT", "E", 50 * G)))
        }.ToJsonString());
    }
    public static JsonNode State => JsonNode.Parse(File.ReadAllText(state))!;
    public static string Log => string.Join("; ", State["log"]!.AsArray().Select(l => (string)l!));
    public static Facts Look() { var r = Run("look", null, false); if (r.code != 0) throw new Exception(r.error); return Facts.Read<Facts>(r.lines.Single()); }

    public static void All(Action<string, object?, object?> same)
    {
        void True(string what, bool ok) => same(what, ok, true);
        Fresh(bitlocker: 1); var f = Look(); var c = f.disks[0].parts[2];
        same("look", $"{f.windows}|{f.build}|{f.arch}|{f.memory}|{f.fast}|{f.secure}|{f.battery}|{f.tpm}|{f.graphics.Count}|{f.disks.Count}|{f.disks[0].name}|{f.disks[0].system}{f.disks[1].system}", "Windows 11 Home|26200|64-bit|34280828928|True|True|0|2.0, 0, 1.59|2|3|Samsung SSD 990 PRO 1TB|TrueFalse");
        same("look at C:", $"{c.letter}|{c.fs}|{c.locked}|{c.keys.Single()}|{c.min}|{c.guid}", $"C|NTFS|1|111111-222222-333333-444444-555555-666666-777777-888888|{380 * G}|{{aaaaaaaa-0000-0000-0000-000000000003}}"); True("others are open", f.disks.SelectMany(d => d.parts).Count(p => p.locked > 0) == 1 && f.disks[2].parts[0].min == 0); same("log stays empty", Log, "");

        // the normal way: 300 GB from C:
        var place = Think.Places(f)[0]; var plan = Think.Make(place, 300 * GB, Think.Installer(7 * GB)); var before = f.disks[0].parts.ToDictionary(p => p.guid, p => (p.offset, p.size));
        var r = Run("room", Facts.Write(plan)); same("room works", r.code + r.error, "0"); same("steps", string.Join(",", r.lines.Select(l => (string)JsonNode.Parse(l)!["step"]!)), "room,partition,ready");
        var ready = JsonNode.Parse(r.lines[2])!; same("where", $"{ready["letter"]}|{ready["number"]}|{ready["offset"]}|{ready["size"]}", $"F|5|{plan.at}|{plan.installer}"); same("done to the disk", Log, $"resize 0/3 {plan.to}; new 0/5 {plan.at} {plan.installer}; format 0/5 FAT32 STIPPLE; letter 0/5 F");
        var after = Look(); True("everything else as before", after.disks[0].parts.Where(p => p.guid != c.guid && before.ContainsKey(p.guid)).All(p => before[p.guid] == (p.offset, p.size)) && after.disks[0].parts.Count == 5 && after.disks[1].Map == f.disks[1].Map && after.disks[2].Map == f.disks[2].Map);
        var mine = (string)JsonNode.Parse(r.lines[1])!["guid"]!; True("the empty room is where the installer looks", after.disks[0].parts.Single(p => p.guid == mine).offset - after.disks[0].parts[2].End >= plan.Freed);
        r = Run("hide", new { disk = plan.disk, part = mine }); same("hide", r.code + r.error + Look().disks[0].parts.Single(p => p.guid == mine).letter, "0"); r = Run("room", Facts.Write(plan)); True("not twice", r.code != 0 && r.error.Contains("The disk has changed since the check"));

        // take it back before the installation, and after it
        r = Run("undo", new { disk = plan.disk, map = Look().disks[0].Map, remove = new[] { mine }, installer = mine, part = plan.part, from = plan.from, to = place.End }); same("undo", r.code + r.error, "0"); same("as before", Look().disks[0].Map, f.disks[0].Map);
        r = Run("room", Facts.Write(plan)); mine = (string)JsonNode.Parse(r.lines[1])!["guid"]!; var s = State; var parts = s["disks"]![0]!["Parts"]!.AsArray(); parts.Add(Part(6, plan.from, 2 * GB / MB * MB, "{BC13C2FF-59E6-4262-A352-B275FD6F7172}")); parts.Add(Part(7, plan.from + 2 * GB / MB * MB, plan.at - plan.from - 2 * GB / MB * MB, "{0FC63DAF-8483-4772-8E79-3D69D8477DE4}")); File.WriteAllText(state, s.ToJsonString());
        string Id(int n) => $"{{aaaaaaaa-0000-0000-0000-{n:000000000000}}}"; var all = new[] { mine, Id(6), Id(7) }; object Undo(string[] what, long? from = null, long? to = null) => new { disk = plan.disk, map = Look().disks[0].Map, remove = what, installer = mine, part = plan.part, from = from ?? plan.from, to = to ?? place.End };
        var full = Look().disks[0].Map; foreach (var (what, bad, why) in new[] { ("Windows itself", Undo([Id(3)]), "outside"), ("the rescue system", Undo([Id(4)]), "outside"), ("Windows, with wrong limits", Undo([Id(3)], 0, 1L << 50), "Windows uses"), ("the rescue system, with wrong limits", Undo([Id(4)], 0, 1L << 50), "does not look like"), ("start partition", Undo([Id(1)], 0, 1L << 50), "Windows uses"), ("one that is gone", Undo([Id(9)]), "not there") }) { r = Run("undo", bad); True("refuses " + what, r.code != 0 && r.error.Contains(why) && Look().disks[0].Map == full); }
        r = Run("undo", Undo(all)); same("remove Stipple", r.code + r.error, "0"); same("all room is back", Look().disks[0].Map, f.disks[0].Map);

        // things go wrong
        foreach (var (what, left) in new[] { ("Resize-Partition", 4), ("New-Partition", 4), ("Format-Volume", 5), ("Add-PartitionAccessPath", 5) }) { Fresh(what); r = Run("room", Facts.Write(plan)); True("stops when " + what + " fails", r.code != 0 && r.error.Contains("on purpose") && Look().disks[0].parts.Count == left); }
        Fresh("New-Partition-late"); r = Run("room", Facts.Write(plan)); same("made, but the command complained", r.code + r.error, "0"); Fresh("Get-PartitionSupportedSize"); f = Look(); True("says why", f.disks[0].parts[2].why.Contains("on purpose") && Think.Check(f).Any(v => v.Level == Level.Stop && v.Text.Contains("Windows says")) == (Think.Places(f).Count == 0));
        foreach (var (what, change) in new (string, Action<Plan>)[] { ("crooked", p => p.at += 5), ("over the end", p => p.installer += 900 * GB), ("over the rescue system", p => p.at += 100 * MB), ("too small for Windows", p => { p.to = 300 * GB / MB * MB; p.shrink = 1; }), ("another disk", p => p.disk = "{X}"), ("nothing before the installer", p => p.from = p.at) }) { Fresh(); var bad = Facts.Read<Plan>(Facts.Write(plan)); change(bad); r = Run("room", Facts.Write(bad)); True("refuses a plan that is " + what, r.code != 0 && Log == ""); }

        // the drive ends somewhere in the middle of a megabyte, like on some PCs where Windows made it as large as possible
        foreach (var (tail, known) in new[] { (1031680L, true), (1031680L, false), (0L, true) })
        {
            Fresh(); var odd = JsonNode.Parse(File.ReadAllText(state))!; var last = odd["disks"]![1]!["Parts"]![0]!; last["Size"] = (long)last["Size"]! + tail; File.WriteAllText(state, odd.ToJsonString()); f = Look(); place = Think.Places(f).Single(p => p.From?.letter == "D"); plan = Think.Make(place, 300 * GB, Think.Installer(7 * GB)); var was = f.disks[1].Map;
            r = Run("room", Facts.Write(plan)); same("room on D:", r.code + r.error, "0"); mine = (string)JsonNode.Parse(r.lines[1])!["guid"]!; r = Run("undo", new { disk = plan.disk, map = Look().disks[1].Map, remove = new[] { mine }, installer = mine, part = plan.part, from = plan.from, to = place.End, size = known ? place.From!.size : 0 }); same("undo on D:", r.code + r.error, "0");
            var now = Look().disks[1]; if (known || tail == 0) same("to the byte as before", now.Map, was); else True("notes of an older program: at most a megabyte less", place.From!.size - now.parts[0].size is >= 0 and < MB);
        }

        // USB stick, settings
        Fresh(); r = Run("stick", new { number = 2, size = 61500162048, name = "SanDisk Ultra" }); same("stick", r.code + r.error, "0"); same("stick steps", Log.Split("; ")[0] + "|" + Log.Split("; ")[1], "clear 2|initialize 2 GPT"); True("stick is ready", Look().disks[2].parts.Last() is { fs: "FAT32", label: "STIPPLE" } p2 && p2.size < 33 * GB && Look().disks[0].Map == f.disks[0].Map);
        foreach (var bad in new[] { new { number = 0, size = 953869L * MB, name = "Samsung SSD 990 PRO 1TB" }, new { number = 1, size = 1907729L * MB, name = "WDC WD20EZBX" }, new { number = 2, size = 1L, name = "SanDisk Ultra" }, new { number = 2, size = 61500162048, name = "Other" } }) { Fresh(); r = Run("stick", bad); True("never touches disk " + bad.number, r.code != 0 && Log == ""); }
        Fresh(bitlocker: 1); r = Run("settings", new { what = "before" }); same("settings", r.code + r.error + Log, "0set HiberbootEnabled 0"); r = Run("settings", new { what = "restart" }); True("before the restart", r.code == 0 && Log.EndsWith("set RealTimeIsUniversal 1; suspend C: 1")); r = Run("settings", new { what = "back", fast = true }); True("and back", r.code == 0 && Log.EndsWith("unset RealTimeIsUniversal; set HiberbootEnabled 1"));
        Fresh(); True("the clock is the usual one", !Look().utc); r = Run("settings", new { what = "restart" }); True("no BitLocker, nothing to suspend", r.code == 0 && !Log.Contains("suspend")); True("the clock is for two systems now", Look().utc);
        r = Run("settings", new { what = "back", fast = false, utc = true }); True("it was like that before, so it stays", r.code == 0 && Look().utc && !Log.Contains("unset")); r = Run("settings", new { what = "back", fast = false, utc = false }); True("it was not, so it goes", r.code == 0 && !Look().utc && Log.EndsWith("unset RealTimeIsUniversal"));
    }
}
