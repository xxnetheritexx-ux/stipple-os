using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Stipple;

static class Test
{
    static int good, bad;
    static void Same<T>(string what, T got, T want) { if (Equals(got, want)) good++; else { bad++; Console.WriteLine($"BAD  {what}\n     got  {got}\n     want {want}"); } }
    static void True(string what, bool ok) { Same(what, ok, true); }
    static void Throws(string what, Action act) { try { act(); } catch (Exception e) when (e is InvalidOperationException || e is InvalidDataException || e is EndOfStreamException) { good++; return; } bad++; Console.WriteLine("BAD  " + what + ": nothing happened"); }

    const long GB = Think.GB, MB = Think.MB;
    static string Id(int n) => $"{{00000000-0000-0000-0000-{n:000000000000}}}";
    static Part P(int n, long offset, long size, string type, string fs = "", string letter = "", long free = 0, long min = 0, int locked = 0) => new Part { number = n, offset = offset, size = size, type = type, guid = Id(n), fs = fs, letter = letter, free = free, min = min, locked = locked, label = letter == "D" ? "Games" : "" };
    const string Msr = "{e3c9e316-0b5c-4db8-817d-f92df00215ae}", Re = "{de94bba4-06d1-4d40-a16a-bfd50179d6ac}";

    /// <summary>The usual Windows disk: start partition, a reserved one, C:, the rescue system at the end.</summary>
    static Disk Usual(long size = 1000 * GB, long free = 600 * GB, long min = 350 * GB, string bus = "NVMe", int number = 0, int locked = 0)
    {
        size = size / MB * MB; var rescue = 800 * MB; var c = 117 * MB; var end = size - MB - rescue;
        return new Disk { number = number, name = "Samsung SSD 990 PRO 1TB", style = "GPT", bus = bus, guid = Id(100 + number), size = size, system = number == 0, parts = {
            P(1, MB, 100 * MB, Think.Efi, "FAT32"), P(2, 101 * MB, 16 * MB, Msr), P(3, c, end - c, Think.Data, "NTFS", "C", free, min, locked), P(4, end, rescue, Re, "NTFS") } };
    }
    static Facts Pc(params Disk[] disks) => new Facts { build = 26100, windows = "Windows 11 Pro", arch = "64-bit", memory = 32 * GB, secure = true, graphics = { new Card { name = "NVIDIA GeForce RTX 4070", id = @"PCI\VEN_10DE&DEV_2786&SUBSYS_00000000&REV_A1\4&1" } }, disks = disks.ToList() };

    static int Main(string[] args)
    {
        if (args.Length > 0 && args[0] == "iso") return Iso(args[1], args.Skip(2).ToArray());
        if (args.Length > 0 && args[0] == "entry") { File.WriteAllBytes(args[1], new Entry { Name = "Install Stipple OS", File = args[6], Partition = int.Parse(args[2]), Start = ulong.Parse(args[3]), Size = ulong.Parse(args[4]), Id = new Guid(args[5]) }.ToBytes()); return 0; }
        if (args.Length > 0 && args[0] == "rehearse") return Whole.Rehearse(args[1], args[2], args.Length > 3 ? args[3] : "stipple", args.Length > 4 ? args[4] : "");
        Passwords(); Entries(); Names(); Rooms(); Checks(); Json(); Broken(); Loading.All((what, got, want) => Same(what, got, want));
        if (Scripts.Shell == null) Console.WriteLine("no PowerShell here: the scripts are not tested");
        else { if (args.Length == 0 || args[0] == "scripts") Scripts.All((what, got, want) => Same(what, got, want)); if (args.Length == 0 || args[0] == "good") Whole.All((what, got, want) => Same(what, got, want), 1); if (args.Length == 0 || args[0] == "more") Whole.All((what, got, want) => Same(what, got, want), 3); if (args.Length == 0 || args[0] == "bad") Whole.All((what, got, want) => Same(what, got, want), 2); }
        Console.WriteLine($"{good} good, {bad} bad"); return bad == 0 ? 0 : 1;
    }

    static void Passwords()
    {
        foreach (var (password, salt) in new[] { ("a", "abcdefgh"), ("Hello world!", "saltstring"), ("", "x"), ("pässwörd €", "Zz./0189abcdEFGH"), (new string('q', 64), "abcdefgh12345678"), (new string('w', 65), "abcdefgh12345678"), (new string('e', 200), "abcdefgh1234567") })
        {
            var p = Process.Start(new ProcessStartInfo("openssl") { ArgumentList = { "passwd", "-6", "-salt", salt, "-stdin" }, RedirectStandardInput = true, RedirectStandardOutput = true });
            if (password == "") { p!.Kill(); Same("empty password", Crypt.Scramble("", "abcdefgh").Length, 3 + 8 + 1 + 86); continue; }
            p!.StandardInput.Write(password + "\n"); p.StandardInput.Close(); Same("password of " + password.Length, Crypt.Scramble(password, salt), p.StandardOutput.ReadToEnd().Trim());
        }
        True("salt is random", Crypt.Scramble("x") != Crypt.Scramble("x")); True("form", System.Text.RegularExpressions.Regex.IsMatch(Crypt.Scramble("x"), @"^\$6\$[./A-Za-z0-9]{16}\$[./A-Za-z0-9]{86}$"));
    }

    static void Entries()
    {
        var e = new Entry { Name = "Install Stipple OS", File = @"\EFI\StippleSetup\BOOTX64.EFI", Partition = 1, Start = 2048, Size = 204800, Id = new Guid("c12a7328-f81f-11d2-ba4b-00a0c93ec93b") };
        var back = Entry.Parse(e.ToBytes()); Same("name", back.Name, e.Name); Same("file", back.File, e.File); Same("partition", back.Partition, 1); Same("start", back.Start, 2048ul); Same("size", back.Size, 204800ul); Same("id", back.Id, e.Id); True("active", back.Active);
        True("nonsense", Entry.Parse(new byte[] { 1, 0, 0 }) == null && Entry.Parse(new byte[40]) == null);
        Same("order", string.Join(",", Entry.Order(Entry.Order(new ushort[] { 3, 0, 0x5711 }))), "3,0,22289"); Same("no order", Entry.Order((byte[])null).Count, 0);
    }

    static void Names()
    {
        var p = new Places(File.ReadAllText(Find("data/places.txt")));
        foreach (var (w, l) in new[] { ("de-DE", "de_DE"), ("de-CH", "de_CH"), ("en-US", "en_US"), ("en-DE", "en_US"), ("en-GB", "en_GB"), ("es-419", "es_ES"), ("pt-BR", "pt_BR"), ("pt", "pt_BR"), ("zh-Hans-CN", "zh_CN"), ("zh-Hant-TW", "zh_TW"), ("zh-Hant", "zh_TW"), ("nb-NO", "nb_NO"), ("no", "nb_NO"), ("fr", "fr_FR"), ("tr-TR", "tr_TR"), ("xx-YY", "en_US"), ("", "en_US"), ("sr-Latn-RS", "sr_RS"), ("ja", "ja_JP") }) Same("language " + w, p.Language(w), l + ".UTF-8");
        foreach (var (w, l) in new[] { ("00000407", "de"), ("00000409", "us"), ("00020409", "us (intl)"), ("0000040C", "fr"), ("00000419", "us,ru"), ("a0000407", "de"), ("00050407", "de"), ("zzz", "us"), ("0000040d", "us,il") }) Same("keyboard " + w, p.Keyboard(w), l);
        foreach (var (w, r, l) in new[] { ("W. Europe Standard Time", "DE", "Europe/Berlin"), ("W. Europe Standard Time", "AT", "Europe/Vienna"), ("Eastern Standard Time", "US", "America/New_York"), ("GMT Standard Time", "PT", "Europe/Lisbon"), ("Turkey Standard Time", "TR", "Europe/Istanbul"), ("Nonsense", "DE", "Etc/UTC") }) Same("zone " + w + r, p.Zone(w, r), l);
        foreach (var (full, name) in new[] { ("Alex Müller", "alex"), ("Zoë", "zoe"), ("Łukasz K", "lukasz"), ("Mail", "mail1"), ("张伟", ""), ("  Jean-Luc P", "jean-luc"), ("123abc", "abc"), ("root", "root1"), ("O'Neil", "oneil") }) { Same("account " + full, p.Account(full), name); if (name != "") Same("fine " + name, p.Wrong(name), null); }
        foreach (var name in new[] { "", "Alex", "1a", "a b", "root", "games", new string('a', 32), "-a", "a;b" }) True("refused " + name, p.Wrong(name) != null);
    }

    static void Rooms()
    {
        var pc = Pc(Usual()); var place = Think.Places(pc).Single(); var installer = Think.Installer(7 * GB);
        Same("place", place.Name, "Windows (C:)".Replace("Windows (C:)", "Drive C:")); True("room", place.Room > 575 * GB && place.Room <= 580 * GB); Same("least", place.Least, Think.Smallest); Same("empty", place.Empty, 0L);
        var c = pc.disks[0].parts[2]; var rescue = pc.disks[0].parts[3];
        foreach (var wanted in new[] { 1L, 64 * GB, 200 * GB, 333333333333, 5000 * GB })
        {
            var plan = Think.Make(place, wanted, installer);
            True($"{wanted}: aligned", plan.from % MB == 0 && plan.at % MB == 0 && plan.installer % MB == 0 && (c.offset + plan.to) % MB == 0);
            True($"{wanted}: order", c.offset + plan.to == plan.from && plan.from < plan.at && plan.at + plan.installer <= rescue.offset); True($"{wanted}: size", plan.shrink == c.size - plan.to && plan.shrink > 0);
            True($"{wanted}: Windows keeps enough", c.free - plan.shrink >= 20 * GB && plan.to >= c.min); True($"{wanted}: amount", plan.at + plan.installer - plan.from >= Math.Min(place.Room, Math.Max(wanted, place.Least)) - 2 * MB); True($"{wanted}: enough", plan.Freed >= 40 * GB);
        }
        Same("too full", Think.Places(Pc(Usual(free: 60 * GB))).Count, 0); Same("files in the way", Think.Places(Pc(Usual(min: 998 * GB))).Count, 0); Same("too many for Windows alone", Think.Places(Pc(Usual(min: 940 * GB))).Single().Now / GB, 58L); Same("RAID", Think.Places(Pc(Usual(bus: "RAID"))).Count, 0); Same("BitLocker is busy", Think.Places(Pc(Usual(locked: 3))).Count, 0); Same("locked is fine", Think.Places(Pc(Usual(locked: 1))).Count, 1);
        var old = Usual(); old.style = "MBR"; Same("old way", Think.Places(Pc(old)).Count, 0); var dyn = Usual(); dyn.parts[2].type = "{AF9B60A0-1431-4F62-BC68-3311714A69AD}"; Same("dynamic", Think.Places(Pc(dyn)).Count, 0);
        // 337 GB are free, but files that Windows can't move let it give only 97. Everything except 20 GB is possible all the same: the installer takes the rest
        var stuck = Pc(Usual(free: 337 * GB, min: 1000 * GB / MB * MB - 917 * MB - 98 * GB)); var tough = Think.Places(stuck).Single(); True("all but 20 GB", tough.Room > 316 * GB && tough.Room <= 317 * GB); True("Windows gives 97", tough.Now > 96 * GB && tough.Now <= 97 * GB); True("the page says it", Think.Check(stuck, 7 * GB).Any(v => v.Title == "Room for Stipple: up to 317 GB"));
        foreach (var (wanted, later) in new[] { (64 * GB, false), (90 * GB, false), (100 * GB, true), (250 * GB, true), (5000 * GB, true) })
        {
            var plan = Think.Make(tough, wanted, installer); var mine = tough.From; Same($"{wanted}: more comes later", plan.More, later); True($"{wanted}: Windows only does what it can", plan.to >= mine.min + GB / 2 && plan.from == mine.offset + plan.to && plan.enough); True($"{wanted}: in the end", plan.final <= plan.from && plan.final % MB == 0 && tough.End - plan.final >= Math.Min(tough.Room, wanted) - 2 * MB && tough.End - plan.final <= Math.Min(tough.Room, wanted) + 2 * MB);
            True($"{wanted}: 20 GB stay free", mine.free - (mine.End - plan.final) >= 20 * GB - MB); True($"{wanted}: what counts", plan.Freed >= 40 * GB);
        }
        // the download lies on the drive for a while: Windows can give less then, but in the end it is the same
        var store = Think.Store(stuck, 8 * GB); var soon = Think.Places(stuck, store, 8 * GB).Single(); True("before the download", Math.Abs(soon.Room - tough.Room) < 2 * MB && soon.Now < tough.Now - 7 * GB); store.free -= 8 * GB; var there = Think.Places(stuck, store, 8 * GB, true).Single(); True("and after it", Math.Abs(there.Room - tough.Room) < 2 * MB && there.Now == tough.Now); store.free += 8 * GB;
        // Windows gives hardly anything: enough to start the installer from, but not for Stipple. Then it all depends on the installer
        var little = Think.Places(Pc(Usual(free: 337 * GB, min: 1000 * GB / MB * MB - 917 * MB - 15 * GB)), null, 7 * GB).Single(); var risky = Think.Make(little, 200 * GB, installer); True("a little is enough to begin", little.Room > 316 * GB && risky.More && !risky.enough && risky.Freed > 5 * GB); Same("too little to begin", Think.Places(Pc(Usual(free: 337 * GB, min: 1000 * GB / MB * MB - 917 * MB - 8 * GB)), null, 7 * GB).Count, 0);
        // a locked drive can't be read by anybody else
        var shut = Pc(Usual(free: 337 * GB, min: 1000 * GB / MB * MB - 917 * MB - 98 * GB, locked: 1)); True("BitLocker: only what Windows gives", Think.Places(shut).Single().Room <= 97 * GB); True("and what there could be", Think.Shut(shut, 7 * GB) > 316 * GB && Think.Shut(shut, 7 * GB, Think.Places(shut)[0]) > 316 * GB && shut.disks[0].parts[2].locked == 1); Same("nothing to say about it", Think.Shut(stuck) + Think.Shut(Pc(Usual(locked: 1))), 0L);
        shut.disks[0].parts[2].min = shut.disks[0].parts[2].size - 30 * GB; Same("it says why", Think.Check(shut, 7 * GB).Single(v => v.Level == Level.Stop).Title, "BitLocker keeps the room");
        // a second disk with games, and one stick that nobody may touch
        var second = new Disk { number = 1, name = "WDC WD20", style = "GPT", bus = "SATA", guid = Id(101), size = 2000 * GB / MB * MB, parts = { P(1, MB, 16 * MB, Msr), P(2, 17 * MB, 1900 * GB / MB * MB, Think.Data, "NTFS", "D", 900 * GB, 1000 * GB) } };
        var stick = Usual(bus: "USB", number: 2); stick.system = false; var both = Think.Places(Pc(second, Usual(), stick)); Same("two places", string.Join("|", both.Select(p => p.Name)), "Drive C:|Games (D:)");
        // on the second disk 100 GB are empty already: they are the least, and the drive in front can add to them
        var games = both[1]; True("empty room counts", games.Empty > 99 * GB && games.Least == games.Empty); var all = Think.Make(games, 1, installer); True("uses only the empty room", all.shrink == 0 && all.part == "" && all.from >= second.parts[1].End); var more = Think.Make(games, 300 * GB, installer); True("and more", more.shrink > 195 * GB && more.part == Id(2));
        Func<Facts, string> about = f => Think.Check(f, 7 * GB).Single(v => v.Glyph == "folder").Text; Same("one place has a name", about(Pc(Usual())), "Taken from the free room of Drive C:. No files are deleted."); Same("two places have both names", about(Pc(second, Usual(), stick)), "Drive C: or Games (D:): you choose. No files are deleted.");
        // 65 GB on drive C:, and the download goes to the second disk: that could be too little in an hour. When everything is here, it is enough
        var tight = Pc(second, Usual(free: 85 * GB)); Same("just enough is not offered", string.Join("|", Think.Places(tight, Think.Store(tight, 7 * GB), 7 * GB).Select(p => p.Name)), "Games (D:)"); Same("but fine after the download", string.Join("|", Think.Places(tight).Select(p => p.Name)), "Drive C:|Games (D:)");
        var enough = Pc(second, Usual(free: 88 * GB)); Same("a little more is offered", string.Join("|", Think.Places(enough, Think.Store(enough, 7 * GB), 7 * GB).Select(p => p.Name)), "Drive C:|Games (D:)");
        // the largest empty stretch is somewhere else: the installer would take that one
        var hole = Usual(); hole.parts[2].size -= 200 * GB / MB * MB; hole.parts[2].free -= 200 * GB; hole.parts.Insert(3, P(5, hole.parts[2].End + 200 * GB / MB * MB - 50 * GB / MB * MB, 50 * GB / MB * MB, Think.Data, "NTFS", "E", 45 * GB, 2 * GB)); var some = Think.Places(Pc(hole));
        Same("only after C:", some.Count, 1); True("not smaller than the hole", some[0].Least >= 149 * GB && some[0].From.letter == "C");
        var far = Usual(); far.parts.RemoveAt(3); far.parts[2].size = 300 * GB / MB * MB; far.parts[2].free = 200 * GB; far.parts[2].min = 120 * GB; far.parts.Add(P(5, 400 * GB / MB * MB, 100 * GB / MB * MB, Think.Data, "NTFS", "E", 90 * GB, 6 * GB)); var one = Think.Places(Pc(far)); True("behind the last drive", one.Count >= 1 && one[0].Empty > 499 * GB && one.All(p => p.Least >= 100 * GB));
        True("after C: only if it gets the largest", one.All(p => p.From == null || p.From.letter != "C"));
        Throws("no room", () => Think.Make(new Place { Disk = pc.disks[0], Start = MB, End = 30 * GB, Least = 0 }, 30 * GB, installer));
        Same("sizes", string.Join(" ", new[] { 999 * GB / 1000, 5 * GB, 64 * GB, 999 * GB, 1000 * GB, 1024 * GB, 1500 * GB, 2000 * GB }.Select(Think.Size)), "999 MB 5.0 GB 64 GB 999 GB 1 TB 1 TB 1.5 TB 2 TB");
    }

    static void Checks()
    {
        Func<Facts, string> stops = f => string.Join("|", Think.Check(f).Where(v => v.Level == Level.Stop).Select(v => v.Title)); Func<Facts, string> notes = f => string.Join("|", Think.Check(f).Where(v => v.Level == Level.Note).Select(v => v.Title));
        Same("all fine", stops(Pc(Usual())) + notes(Pc(Usual())), ""); Same("rows", Think.Check(Pc(Usual())).Count, 4);
        var f = Pc(Usual()); f.arch = "ARM 64-bit Processor"; Same("ARM", stops(f), "This PC has an ARM processor"); f = Pc(Usual()); f.build = 10240; Same("old Windows", stops(f), "This Windows is too old"); f = Pc(Usual()); f.Uefi = false; Same("BIOS", stops(f), "This PC starts the old way (BIOS)");
        Func<string[], bool> knows = names => Think.Knows(names.SelectMany(n => new byte[] { 0x30, 0x82, 0xff, 0x0c }.Concat(System.Text.Encoding.ASCII.GetBytes(n))).ToArray()); Same("Secure Boot with the old key", knows(new[] { "Microsoft Windows Production PCA 2011", "Microsoft Corporation UEFI CA 2011" }), true);
        Same("with the new key", knows(new[] { "Windows UEFI CA 2023", "Microsoft UEFI CA 2023" }), true); Same("with keys for Windows and for graphics cards", knows(new[] { "Microsoft Windows Production PCA 2011", "Windows UEFI CA 2023", "Microsoft Option ROM UEFI CA 2023" }), false);
        f = Pc(Usual()); f.Accepts = false; Same("Secure Boot only for Windows", stops(f), "Secure Boot lets only Windows start"); f.secure = false; Same("off", notes(f), "Secure Boot is off"); f = Pc(Usual(locked: 1)); Same("BitLocker", notes(f), "BitLocker is on"); f = Pc(Usual(locked: 3)); True("busy", notes(f).StartsWith("BitLocker is working") && stops(f) == "Not enough room"); f = Pc(Usual(bus: "RAID")); Same("RAID", stops(f), "The disk with Windows can't be used"); f = Pc(Usual()); f.battery = 2; f.memory = 4 * GB; Same("small things", notes(f), "4.0 GB of memory|Running on battery");
        foreach (var (id, want) in new[] { ("2786", ""), ("1E04", ""), ("1F82", ""), ("2C05", ""), ("1B80", "-gtx"), ("1D01", "-gtx"), ("13C2", "-gtx"), ("1381", "-gtx"), ("1184", null), ("0FC6", null) }) { f = Pc(Usual()); f.graphics[0].id = @"PCI\VEN_10DE&DEV_" + id + "&SUBSYS_1"; Same("card " + id, Think.Variant(f), want); }
        f = Pc(Usual()); f.graphics[0].id = @"PCI\VEN_1002&DEV_73BF&SUBSYS_1"; Same("AMD", Think.Variant(f), ""); f.graphics.Add(new Card { name = "NVIDIA GeForce GTX 1060", id = @"PCI\VEN_10DE&DEV_1C03" }); Same("both", Think.Variant(f), "-gtx"); f.graphics.Clear(); Same("none", Think.Variant(f), "");
    }

    static void Json()
    {
        var f = Facts.Read<Facts>("{\"disks\":[{\"number\":0,\"size\":1000204886016,\"parts\":[{\"letter\":\"C\",\"size\":5,\"keys\":[\"1-2\"],\"later\":null}],\"system\":true}],\"windows\":\"Windows 11 „Pro“\",\"build\":26100,\"unknown\":{\"a\":1}}");
        True("reads", f.build == 26100 && f.windows == "Windows 11 „Pro“" && f.disks[0].size == 1000204886016 && f.disks[0].ok && f.disks[0].parts[0].keys[0] == "1-2" && f.disks[0].parts[0].fs == "" && f.graphics.Count == 0 && f.Uefi);
        var p = Think.Make(Think.Places(Pc(Usual()))[0], 100 * GB, Think.Installer(7 * GB)); var back = Facts.Read<Plan>(Facts.Write(p)); True("plan", back.at == p.at && back.map == p.map && back.Freed == p.Freed && p.map.Split(',').Length == 4);
    }

    static void Broken()
    {
        Throws("no image", () => new Iso(new MemoryStream(new byte[100000]))); Throws("empty", () => new Iso(new MemoryStream()));
    }

    /// <summary>iso IMAGE...: prints checksum and name of every file inside, to compare with other tools.</summary>
    static int Iso(string first, string[] more)
    {
        using var pieces = new Pieces(new[] { first }.Concat(more)); var iso = new Iso(pieces); Console.WriteLine($"# {iso.Label} {iso.Files.Count} files {iso.Folders.Count} folders {iso.Total}"); var buffer = new byte[1 << 20];
        foreach (var file in iso.Files.OrderBy(x => x.Path, StringComparer.Ordinal)) { using var sha = SHA256.Create(); using (var hash = new CryptoStream(Stream.Null, sha, CryptoStreamMode.Write)) iso.Copy(file, hash, buffer, null); Console.WriteLine(Convert.ToHexString(sha.Hash!).ToLower() + "  " + file.Path); }
        return 0;
    }

    public static string Find(string name) { for (var d = new DirectoryInfo(AppContext.BaseDirectory); d != null; d = d.Parent) { var f = Path.Combine(d.FullName, "windows", name); if (File.Exists(f)) return f; } throw new FileNotFoundException(name); }
}
