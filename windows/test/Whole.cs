using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using Stipple;

/// <summary>A pretend PC: a disk (fake.ps1), Windows' start partition (a folder) and the firmware's list (a dictionary).</summary>
sealed class PretendPc : Pc
{
    public readonly string Root; public readonly Dictionary<string, byte[]> List = new(); readonly Dictionary<string, string> folders = new();
    public int Restarts; public string? Fail; public string Broken = "";
    string? notes; public override string Notes { get => notes!; set { notes = value; if (Fail == "power" && value != null && value.Contains("installer\":\"{")) { Fail = null; throw new IOException("the power is gone"); } } }

    public PretendPc(string? root = null)
    {
        Root = root ?? Directory.CreateTempSubdirectory("pc").FullName;
        Directory.CreateDirectory(Path.Combine(Root, "esp/EFI/Microsoft/Boot")); Directory.CreateDirectory(Path.Combine(Root, "esp/EFI/Boot".Replace("Boot", "BOOT"))); File.WriteAllText(Path.Combine(Root, "esp/EFI/Microsoft/Boot/bootmgfw.efi"), "Windows"); File.WriteAllText(Path.Combine(Root, "esp/EFI/BOOT/BOOTX64.EFI"), "Windows");
        List["Boot0000"] = new Entry { Name = "Windows Boot Manager", File = @"\EFI\Microsoft\Boot\bootmgfw.efi", Partition = 1, Start = 2048, Size = 204800, Id = Start.Id }.ToBytes(); List["Boot0001"] = new byte[] { 1, 0, 0, 0, 4, 0, 85, 0, 0, 0, 127, 255, 4, 0 }; List["BootOrder"] = Entry.Order(new ushort[] { 0, 1 });
    }
    static Efi Start => new() { Number = 1, Offset = Think.MB, Size = 100 * Think.MB, Id = new Guid("aaaaaaaa-0000-0000-0000-000000000001") };
    public override void Script(string name, string plan, Action<string> line) { var r = Scripts.Run(name, plan, name != "look"); foreach (var l in r.lines) line(l); if (r.code != 0) throw new Trouble("script: " + r.error); }
    public override byte[] Get(string name) => List.TryGetValue(name, out var v) ? v : null!;
    public override void Set(string name, byte[] value) { if (Fail == "firmware") throw new Trouble("The firmware refuses."); if (value == null) List.Remove(name); else List[name] = value; }
    public override Efi Open() { if (Fail == "efi") { Fail = null; throw new Trouble("Windows' start partition can't be opened."); } var e = Start; e.Folder = Path.Combine(Root, "esp"); return e; }
    public override void Close() { }
    public override string Drive(string letter)
    {
        var part = Scripts.Look().disks.SelectMany(d => d.parts).Single(p => p.letter == letter); if (part.fs != "FAT32" || part.label != "STIPPLE") throw new Exception("this is somebody's drive!");
        var f = folders[part.guid] = Path.Combine(Root, "drive-" + part.guid.Trim('{', '}')); Directory.CreateDirectory(f); if (Fail == "copy") { Fail = null; File.WriteAllText(Path.Combine(f, "images"), "in the way"); } return f;
    }
    public override string Volume(string guid) => folders.TryGetValue(guid, out var f) ? f : "/nowhere";
    public override string Text(string file) => File.ReadAllText(Test.Find("../system_files/usr/lib/stipple/stipple/" + file));
    public override void Restart() => Restarts++;
    public string Files(string folder) => string.Join("\n", Directory.GetFiles(Path.Combine(Root, folder), "*", SearchOption.AllDirectories).OrderBy(f => f, StringComparer.Ordinal).Select(f => Path.GetRelativePath(Root, f) + "=" + File.ReadAllText(f)));
    public string Order => string.Join(",", Entry.Order(Get("BootOrder")));
    public string Everything => Files("esp") + "\n" + string.Join("\n", List.OrderBy(p => p.Key).Select(p => p.Key + "=" + Convert.ToHexString(p.Value)));
}

static class Whole
{
    static readonly Answers someone = new() { language = "de_DE.UTF-8", keyboard = "de", timezone = "Europe/Berlin", name = "alex", full = "Alex „M“", password = Crypt.Scramble("x") };

    public static void All(Action<string, object?, object?> same, int half)
    {
        void True(string what, bool ok) => same(what, ok, true); var small = Test.Find("test/small.iso");
        PretendPc pc; Work work; Facts facts; string map, before;
        void New(string fail = "", int bitlocker = 0) { Scripts.Fresh(fail, bitlocker); pc = new PretendPc(); work = new Work(pc); facts = Scripts.Look(); map = facts.disks[0].Map; before = pc.Everything; }
        void Prepare() => work.Prepare(facts, Think.Places(facts)[0], 200 * Think.GB, someone, new[] { small });
        string Said(Action act) { try { act(); return ""; } catch (Trouble t) { return t.Message; } }

        if (half == 2) { Wrong(); return; }
        Notes notes; if (half == 3) { More(); return; }
        // everything goes well
        New(bitlocker: 1); same("nothing there", work.Where(facts), Here.Nothing); var steps = new List<string>(); work.Progress = (n, p) => { if (steps.Count == 0 || steps[^1] != n.ToString()) steps.Add(n.ToString()); }; Prepare(); facts = Scripts.Look();
        same("ready", work.Where(facts), Here.Ready); same("steps", string.Join("", steps), "012"); notes = work.Notes; var part = facts.disks[0].parts.Single(p => p.guid == notes.installer); same("no letter", part.letter, "");
        var files = pc.Files("drive-" + part.guid.Trim('{', '}')); foreach (var name in new[] { "images/install.img", "container/blobs/sha256/04dd7fa12a8c9895464700a968496bcf342a44db5d569cca5a9968fe7f7fa83c", ".discinfo", "EFI/BOOT/fonts/unicode.pf2" }) True("has " + name, files.Contains(name + "=this is " + name)); True("empty file", files.Contains("images/empty="));
        var menu = pc.Files("esp").Split("grub.cfg=")[1]; True("menu", menu.Contains("linux /images/pxeboot/vmlinuz inst.stage2=hd:LABEL=STIPPLE inst.ks=hd:LABEL=STIPPLE:/osbuild.ks quiet rd.plymouth=0 plymouth.enable=0\n") && menu.Contains(" plymouth.enable=0 nomodeset\n") && menu.Contains("initrd /images/pxeboot/initrd.img") && menu.Contains("reboot") && !menu.Contains("live.check") && files.Contains(menu.Split("\nesp/")[0]));
        var answers = JsonNode.Parse(File.ReadAllText(Path.Combine(pc.Volume(notes.installer), "stipple/answers.json")))!; same("answers", $"{answers["disk"]}|{answers["partition"]}|{answers["name"]}|{answers["full"]}", $"dddddddd-0000-0000-0000-000000000000|{part.guid.Trim('{', '}')}|alex|Alex „M“"); True("freed", (long)answers["freed"]! == part.offset - facts.disks[0].parts[2].End && (long)answers["freed"]! > 190 * Think.GB);
        same("order", pc.Order, "0,1,2"); var entry = Entry.Parse(pc.List["Boot0002"]); same("entry", $"{entry.Name}|{entry.File}|{entry.Partition}|{entry.Start}|{entry.Size}|{entry.Id}", @"Install Stipple OS|\EFI\StippleSetup\shimx64.efi|1|2048|204800|aaaaaaaa-0000-0000-0000-000000000001"); True("start files", pc.Files("esp").Contains("StippleSetup/shimx64.efi=this is EFI/BOOT/BOOTX64.EFI") && pc.Files("esp").Contains("StippleSetup/grubx64.efi=this is EFI/BOOT/grubx64.efi"));
        work.Install(); True("installs", pc.Restarts == 1 && Entry.Order(pc.List["BootNext"]).Single() == 2 && Scripts.Log.EndsWith("set RealTimeIsUniversal 1; suspend C: 1"));

        // Linux installs itself: two partitions, its start files next to Windows' ones, its line in front
        void Linux(bool ownStart, bool finished = true, long size = 100000)
        {
            var s = Scripts.State; var parts = s["disks"]![0]!["Parts"]!.AsArray(); var at = notes.from;
            if (ownStart) { parts.Add(Scripts.Part(8, at, 600 * Think.MB, "{C12A7328-F81F-11D2-BA4B-00A0C93EC93B}", "FAT32")); parts[^1]!["IsSystem"] = false; at += 600 * Think.MB; }
            parts.Add(Scripts.Part(6, at, 2048 * Think.MB, "{BC13C2FF-59E6-4262-A352-B275FD6F7172}")); parts.Add(Scripts.Part(7, at + 2048 * Think.MB, size * Think.MB, "{0FC63DAF-8483-4772-8E79-3D69D8477DE4}")); File.WriteAllText(Scripts.state, s.ToJsonString()); facts = Scripts.Look(); if (!finished) return;
            if (!ownStart) { var fedora = Path.Combine(pc.Root, "esp/EFI/fedora"); Directory.CreateDirectory(fedora); File.WriteAllText(Path.Combine(fedora, "shimx64.efi"), "shim"); foreach (var n in new[] { "BOOTX64.EFI", "fbx64.efi" }) File.WriteAllText(Path.Combine(pc.Root, "esp/EFI/BOOT", n), "shim"); }
            pc.List["Boot0003"] = new Entry { Name = "Fedora", File = @"\EFI\fedora\shimx64.efi", Partition = ownStart ? 8 : 1, Id = new Guid(ownStart ? "aaaaaaaa-0000-0000-0000-000000000008" : "aaaaaaaa-0000-0000-0000-000000000001") }.ToBytes(); pc.List["BootOrder"] = Entry.Order(new ushort[] { 3, 0, 1, 2 }); pc.List.Remove("BootNext"); File.WriteAllText(Path.Combine(pc.Volume(notes.installer), "stipple/done"), "");
        }
        Linux(false); same("installed", work.Where(facts), Here.Installed); True("asks at every start", work.Asks(facts)); work.Ask(facts, false); True("no longer", !work.Asks(facts) && pc.Order == "0,3,1,2"); work.Ask(facts, true); same("again", pc.Order, "3,0,1,2"); work.Switch(facts); True("switch", pc.Restarts == 2 && Entry.Order(pc.List["BootNext"]).Single() == 3);
        pc.List.Remove("Boot0003"); pc.List["BootOrder"] = Entry.Order(new ushort[] { 0, 1, 2 }); same("the PC forgot it", work.Where(facts), Here.Installed); work.Ask(facts, true); True("found again", work.Asks(facts) && Entry.Parse(pc.List["Boot0003"]).Name == "Stipple OS");
        // the PC forgot it, and another Linux on another disk has the same file name
        { var other = new Entry { Name = "Fedora", File = @"\EFI\fedora\shimx64.efi", Partition = 1, Id = Guid.NewGuid() }.ToBytes(); pc.List["Boot0003"] = other; pc.List["BootOrder"] = Entry.Order(new ushort[] { 0, 1, 2, 3 }); True("that one is not ours", !work.Asks(facts)); work.Switch(facts); True("a line of its own", Entry.Order(pc.List["BootNext"]).Single() == 4 && Entry.Parse(pc.List["Boot0004"]).Name == "Stipple OS" && pc.List["Boot0003"].SequenceEqual(other) && pc.Restarts == 3); pc.List.Remove("Boot0003"); pc.List["BootOrder"] = Entry.Order(new ushort[] { 0, 1, 2, 4 }); }
        // Windows was installed anew and remembers nothing
        { var kept = pc.Notes; pc.Notes = null; same("without the mark it is another Linux", $"{work.Where(facts)} {work.Taken(facts)}", "Nothing True"); File.WriteAllText(Path.Combine(pc.Root, "esp/EFI/fedora/stipple"), ""); same("with it, it is Stipple", $"{work.Where(facts)} {work.Taken(facts)}", "Installed False"); work.Ask(facts, true); True("and can be asked for", work.Asks(facts)); pc.Notes = kept; }
        pc.List.Remove("BootNext"); work.Remove(facts); same("all as before", Scripts.Look().disks[0].Map, map); same("the start as before", pc.Everything, before); True("nothing to remember", work.Notes == null && work.Where(Scripts.Look()) == Here.Nothing); same("fast start is on again", (int)Scripts.State["registry"]!["HiberbootEnabled"]!, 1);

        void More()
        {
        // Windows can't give everything: the installer gets one more step, in front of its own. Then Windows' drive is as small as the person wanted it, and Linux moves in
        void Tough(long gives) { New(); var s = Scripts.State; var c = s["disks"]![0]!["Parts"]![2]!; c["Min"] = (long)c["Size"]! - gives; File.WriteAllText(Scripts.state, s.ToJsonString()); facts = Scripts.Look(); map = facts.disks[0].Map; }
        Tough(98 * Think.GB); Prepare(); notes = work.Notes; facts = Scripts.Look(); var room = pc.Volume(notes.installer); var told = JsonNode.Parse(File.ReadAllText(Path.Combine(room, "stipple/answers.json")))!; var win = facts.disks[0].parts[2]; var steps = File.ReadAllText(Path.Combine(room, "osbuild.ks"));
        same("ready, with a rest", $"{work.Where(facts)} {Think.Size(work.Rest(facts))} {Think.Size(work.Made(facts))}", "Ready 103 GB 97 GB"); True("the installer knows the drive", "{" + told["windows"] + "}" == win.guid && win.offset + (long)told["size"]! == notes.from && (bool)told["enough"]! && (long)told["freed"]! < 97 * Think.GB && (long)told["freed"]! > 80 * Think.GB);
        True("its first step is ours, the others stay", steps.StartsWith("# Added by Stipple Setup.\n%pre --interpreter=/usr/bin/python3") && steps.Contains("def smaller(") && steps.TrimEnd().EndsWith("%end\n\nthis is osbuild.ks") && steps.Split("\n%end").Length == 3 && !steps.Contains('\r')); same("no complaint", work.Complaint(facts), "");
        { var s = Scripts.State; var c = s["disks"]![0]!["Parts"]![2]!; c["Size"] = told["size"]!.DeepClone(); File.WriteAllText(Scripts.state, s.ToJsonString()); } Linux(false); same("installed there", $"{work.Where(facts)} {Think.Size(work.Rest(facts))} {Think.Size(work.Made(facts))}", "Installed 0 MB 200 GB"); work.Remove(facts); same("Windows gets all of it back", Scripts.Look().disks[0].Map + pc.Everything, map + before);
        // it was not possible there: Linux has only what Windows gave
        Tough(98 * Think.GB); Prepare(); notes = work.Notes; { var from = notes.from; notes.from = Scripts.Look().disks[0].parts[2].End; Linux(false, false, 60000); notes.from = from; } same("a smaller room", Think.Size(work.Made(facts)), "97 GB"); work.Remove(facts); same("goes back as well", Scripts.Look().disks[0].Map, map);
        // and when there is too little without it, the installer gives up and leaves a note
        Tough(20 * Think.GB); Prepare(); notes = work.Notes; facts = Scripts.Look(); told = JsonNode.Parse(File.ReadAllText(Path.Combine(pc.Volume(notes.installer), "stipple/answers.json")))!; True("everything or nothing", told["enough"] == null && (long)told["freed"]! > 190 * Think.GB); File.WriteAllText(Path.Combine(pc.Volume(notes.installer), "stipple/room.txt"), "Windows is only asleep.\n"); same("the note", $"{work.Where(facts)} {work.Complaint(facts)}", "Ready Windows is only asleep."); work.Remove(facts); same("back", Scripts.Look().disks[0].Map + pc.Everything, map + before);
        New(); Prepare(); True("nothing of that when Windows can do it", File.ReadAllText(Path.Combine(pc.Volume(work.Notes.installer), "osbuild.ks")).Trim() == "this is osbuild.ks" && !File.ReadAllText(Path.Combine(pc.Volume(work.Notes.installer), "stipple/answers.json")).Contains("\"size\"") && work.Rest(Scripts.Look()) == 0); work.Remove(Scripts.Look());

        // the PC forgot the line of the installer before it was used
        New(); Prepare(); pc.List.Remove("Boot0002"); pc.List["BootOrder"] = Entry.Order(new ushort[] { 0, 1 }); work.Install(); True("the installer is found again", pc.Restarts == 1 && Entry.Order(pc.List["BootNext"]).Single() == 2 && Entry.Parse(pc.List["Boot0002"]).Name == Work.Name); pc.List.Remove("Boot0002"); pc.List["BootOrder"] = Entry.Order(new ushort[] { 0, 1 }); Directory.Delete(Path.Combine(pc.Root, "esp/EFI/StippleSetup"), true); True("or says what to do", Said(work.Install).StartsWith("The start files of the installer are gone")); pc.List.Remove("BootNext"); work.Remove(Scripts.Look()); same("and is taken away", pc.Everything, before);

        // Linux had to make its own start partition, because Windows' one is on another disk. And one that gave up in the middle
        New(); Prepare(); notes = work.Notes; facts = Scripts.Look(); Linux(true); same("own start partition", work.Where(facts), Here.Installed); True("asks there, too", work.Asks(facts)); work.Remove(facts); same("removes that as well", Scripts.Look().disks[0].Map, map); same("leaves Windows' alone", pc.Everything, before);
        New(); Prepare(); notes = work.Notes; Linux(false, false); same("half done", $"{work.Where(facts)} {work.Lives(facts)}", "Broken True"); work.Remove(facts); same("cleans that up", Scripts.Look().disks[0].Map + pc.Everything, map + before);
        // another Linux on this PC is none of our business
        New(); pc.List["Boot0007"] = new Entry { Name = "Fedora", File = @"\EFI\fedora\shimx64.efi", Partition = 1, Id = Guid.NewGuid() }.ToBytes(); pc.List["BootOrder"] = Entry.Order(new ushort[] { 7, 0, 1 }); before = pc.Everything; Prepare(); notes = work.Notes; facts = Scripts.Look(); same("another Linux", work.Where(facts), Here.Ready); work.Remove(facts); same("stays", pc.Everything, before);
        // files of the person's own in the room that was made: not touched
        New(); Prepare(); notes = work.Notes; { var s = Scripts.State; s["disks"]![0]!["Parts"]!.AsArray().Add(Scripts.Part(9, notes.from, 50000 * Think.MB, Think.Data, "NTFS", "X", 1000, 1000)); File.WriteAllText(Scripts.state, s.ToJsonString()); } facts = Scripts.Look(); work.Remove(facts); True("somebody's drive in the room stays", Scripts.Look().disks[0].parts.Any(p => p.letter == "X") && Scripts.Look().disks[0].parts.All(p => p.guid != notes.installer));

        }

        void Wrong()
        {
            // something fails at every single step: afterwards everything is as it was
            foreach (var fail in new[] { "Resize-Partition", "New-Partition", "New-Partition-late!", "Format-Volume", "Add-PartitionAccessPath", "copy", "efi", "firmware" })
            {
                New(fail.EndsWith('!') || !fail.Contains('-') ? "" : fail); if (!fail.Contains('-')) pc.Fail = fail; if (!fail.EndsWith('!')) { var said = Said(Prepare); True($"{fail}: {said}", said.EndsWith("Everything is as it was before.")); }
                same(fail + ": disk", Scripts.Look().disks[0].Map, map); same(fail + ": start", pc.Everything, before); True(fail + ": forgotten", work.Notes == null);
            }
            New("Remove-Partition"); pc.Fail = "copy"; { var said = Said(Prepare); True("says that the way back failed: " + said, said.Contains("could not be taken back") && said.Contains("on purpose")); same("not finished", work.Where(Scripts.Look()), Here.Broken); work.Remove(Scripts.Look()); same("finished later", Scripts.Look().disks[0].Map + pc.Everything, map + before); }
            New(); pc.Fail = "power"; var lost = Said(Prepare); same("power", Scripts.Look().disks[0].Map, map);
            New(); var clean = Scripts.State.ToJsonString(); Prepare(); var notes = work.Notes; notes.step = "room"; pc.Notes = Facts.Write(notes); same("switched off in the middle", $"{work.Where(Scripts.Look())} {work.Lives(Scripts.Look())}", "Broken False"); work.Remove(Scripts.Look()); same("cleaned up", Scripts.Look().disks[0].Map + pc.Everything, map + before);

            // things that are not an installer, and too little room
            New(); True("wrong file", Said(() => work.Prepare(facts, Think.Places(facts)[0], 0, someone, new[] { Test.Find("test/fake.ps1") })).StartsWith("The installer is damaged")); same("nothing happened", Scripts.Log + pc.Notes, "");
            try { Work.Menu("nothing", false); True("menu", false); } catch (Trouble) { True("menu", true); }

            // the stick
            New(); var stick = facts.disks[2]; work.Stick(stick, new[] { small }); var on = pc.Files(Path.GetFileName(Directory.GetDirectories(pc.Root, "drive-*").Single())); True("stick", on.Contains("Leave") && !on.Contains("answers.json") && on.Contains("images/install.img=")); same("the PC itself stays", Scripts.Look().disks[0].Map + pc.Everything + pc.Notes, map + before);
        }
    }

    /// <summary>rehearse IMAGE FOLDER: does the work on a pretend PC and leaves everything for tests/bench/install.py, which makes a virtual PC of it.
    /// IMAGE can also be OWNER/REPO: then the installer comes from there, the way everybody gets it. A third word chooses the other one: stipple-gtx.
    /// And a fourth: "stuck", Windows can't give everything, and the installer has to make the rest of the room. "little": Windows gives so little that everything depends on the installer.</summary>
    public static int Rehearse(string image, string to, string name, string room)
    {
        var images = new[] { image };
        if (!File.Exists(image))
        {
            var home = $"https://github.com/{image}/releases/"; var all = Download.Look(home, name); Console.WriteLine($"{all.tag}: {Think.Size(all.size)} in {all.parts.Count} pieces, {all.image}");
            var begin = DateTime.UtcNow; var load = new Download(home, to + ".download"); long last = 0; load.Progress = (n, gone) => { if (gone || n - last >= 1000000000) { last = n; Console.WriteLine($"{Think.Size(n)} after {(DateTime.UtcNow - begin).TotalSeconds:0} s{(gone ? ", and a new connection" : "")}"); } };
            images = load.Get(all).ToArray(); Console.WriteLine($"here after {(DateTime.UtcNow - begin).TotalSeconds:0} s, and all checksums are right");
        }
        Scripts.Fresh("", room == "" ? 1 : 0, 100000, 5, room == "stuck" ? 34 : room == "little" ? 76 : 8); if (room != "") { var s = Scripts.State; s["disks"]![0]!["Stuck"] = true; File.WriteAllText(Scripts.state, s.ToJsonString()); }
        var pc = new PretendPc(to); var work = new Work(pc); var facts = Scripts.Look(); var place = Think.Places(facts)[0]; Console.WriteLine($"{place.Name}: {Think.Size(place.Least)} to {Think.Size(place.Room)}, {Think.Size(place.Now)} of it from Windows");
        work.Prepare(facts, place, place.Room, new Answers { language = "de_DE.UTF-8", keyboard = "de", timezone = "Europe/Berlin", name = "alex", full = "Alex Müller", password = Crypt.Scramble("stipple") }, images); work.Install();
        File.Copy(Scripts.state, Path.Combine(to, "state.json"), true); File.WriteAllText(Path.Combine(to, "notes.json"), pc.Notes);
        File.WriteAllText(Path.Combine(to, "vars.json"), new JsonObject { ["version"] = 2, ["variables"] = new JsonArray(pc.List.Select(v => (JsonNode)new JsonObject { ["name"] = v.Key, ["guid"] = "8be4df61-93ca-11d2-aa0d-00e098032b8c", ["attr"] = 7, ["data"] = Convert.ToHexString(v.Value).ToLower() }).ToArray()) }.ToJsonString());
        Console.WriteLine(File.ReadAllText(Path.Combine(to, "notes.json"))); return 0;
    }
}
