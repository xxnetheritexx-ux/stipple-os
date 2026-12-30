using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.Serialization;
using System.Text;

namespace Stipple
{
    /// <summary>What went wrong, in words for the person in front of the PC.</summary>
    public sealed class Trouble : Exception { public Trouble(string text, Exception inner = null) : base(text, inner) { } }

    /// <summary>Windows' own start partition, opened as a folder for a moment.</summary>
    public sealed class Efi { public string Folder = ""; public int Number, Sector = 512; public long Offset, Size; public Guid Id; }

    /// <summary>The PC, as far as the work below touches it. The tests put a pretend one in its place.</summary>
    public abstract class Pc
    {
        /// <summary>Runs scripts/NAME.ps1 and hands over every line it says. Throws Trouble with the script's own words.</summary>
        public abstract void Script(string name, string plan, Action<string> line);
        public abstract byte[] Get(string variable);                         // the firmware's own list; null: not there
        public abstract void Set(string variable, byte[] value);             // null: remove
        public abstract Efi Open();
        public abstract void Close();
        public abstract string Drive(string letter);                         // "E" as a folder
        public abstract string Volume(string guid);                          // a partition without a letter as a folder
        public abstract string Notes { get; set; }                           // what this program remembers; null: nothing
        public abstract void Restart();
        public abstract string Text(string file);                            // one of the files that this program brings along
        public virtual void Log(string text) { }
    }

    /// <summary>What this program remembers about its work, so that it can go on after a restart and take everything back.</summary>
    [DataContract]
    public sealed class Notes
    {
        [DataMember] public string step = "", disk = "", part = "", installer = "";      // step: "room" while things are being made, then "ready". part: the drive that got smaller. installer: its partition
        [DataMember] public long from, end, size;                            // the room that was made, and how large the drive was before that
        [DataMember] public bool fast, utc;                                  // how it was before: "fast start", and the clock
    }

    /// <summary>For the installer in Linux: disk/answers.py reads this.</summary>
    [DataContract]
    public sealed class Answers
    {
        [DataMember] public string disk = "", partition = "", language = "", keyboard = "", timezone = "", name = "", full = "", password = "";
        [DataMember] public long freed;
        [DataMember(EmitDefaultValue = false)] public string windows;        // shrink.py reads these: the drive that has to get even smaller, before anything else happens,
        [DataMember(EmitDefaultValue = false)] public long size;             // down to this size,
        [DataMember(EmitDefaultValue = false)] public bool enough;           // and whether there is enough room for Stipple even if that is not possible
    }

    [DataContract]
    public sealed class Order
    {
        [DataMember(EmitDefaultValue = false)] public string disk, map, part, installer, what, name;
        [DataMember(EmitDefaultValue = false)] public List<string> remove;
        [DataMember(EmitDefaultValue = false)] public long from, to, size;
        [DataMember] public int number;
        [DataMember] public bool fast, utc;
    }

    [DataContract] sealed class Said { [DataMember] public string step = "", guid = "", letter = "", text = ""; }

    /// <summary>Ready: prepared, the installer starts with the next restart. Broken: something was begun and never finished.</summary>
    public enum Here { Nothing, Ready, Installed, Broken }

    /// <summary>All the work: makes room, puts the installer there, tells the PC to start it once. And takes all of it back.</summary>
    public sealed class Work
    {
        public const string Name = "Install Stipple OS", Setup = @"\EFI\StippleSetup\", System = @"\EFI\fedora\";
        static readonly string[] needed = { "EFI/BOOT/BOOTX64.EFI", "EFI/BOOT/grubx64.efi", "EFI/BOOT/mmx64.efi", "EFI/BOOT/grub.cfg", "images/install.img", "images/pxeboot/vmlinuz", "images/pxeboot/initrd.img", "osbuild.ks", "container/index.json" };
        readonly Pc pc;
        /// <summary>0: make room, 1: copy the installer, 2: prepare the start. With how much of it is done, from 0 to 1.</summary>
        public Action<int, double> Progress = delegate { };
        public Work(Pc pc) { this.pc = pc; }

        // ---- the scripts

        /// <summary>What PowerShell gets to run. Whatever goes wrong comes back as one more line.</summary>
        public static string Wrap(string common, string script)
        {
            return common + "\ntry {\n" + script + "\n} catch { Say @{ step = 'error'; text = \"$($_.Exception.Message)\"; line = $_.InvocationInfo.ScriptLineNumber }; exit 1 }\n";
        }

        void Run<T>(string script, T plan, Action<Said> each = null)
        {
            string error = null;
            try { pc.Script(script, Facts.Write(plan), line => { var said = Facts.Read<Said>(line); if (said.step == "error") error = said.text; else if (each != null) each(said); }); }
            catch (Trouble) { if (error == null) throw; }
            if (error != null) throw new Trouble(error);
        }

        // ---- notes

        public Notes Notes { get { var text = pc.Notes; return string.IsNullOrEmpty(text) ? null : Facts.Read<Notes>(text); } }
        void Save(Notes notes) { pc.Notes = notes == null ? null : Facts.Write(notes); }

        static bool Same(string a, string b) { return string.Equals(a, b, StringComparison.OrdinalIgnoreCase); }
        static string Bare(string guid) { return guid.Trim('{', '}').ToLowerInvariant(); }
        static List<Part> Inside(Facts facts, Notes notes) { var disk = notes == null ? null : facts.disks.SingleOrDefault(d => Same(d.guid, notes.disk)); return disk == null ? new List<Part>() : disk.parts.Where(p => p.offset >= notes.from && p.End <= notes.end).ToList(); }
        // the room was empty when it was made: Linux' own kinds of partitions in there are from us, and a start partition too
        static List<Part> Ours(IEnumerable<Part> inside) { return inside.Where(p => Think.Linux.Any(t => Same(t, p.type)) || Same(p.type, Think.Efi)).ToList(); }

        /// <summary>How far things are on this PC.</summary>
        public Here Where(Facts facts)
        {
            var notes = Notes; if (notes == null) return Kin(facts, true) ? Here.Installed : Here.Nothing;
            var inside = Inside(facts, notes); var installer = inside.FirstOrDefault(p => Same(p.guid, notes.installer));
            if (Ours(inside).Count > 0) return installer == null || File.Exists(Path.Combine(Path.Combine(string.IsNullOrEmpty(installer.path) ? pc.Volume(installer.guid) : installer.path, "stipple"), "done")) || Stipple(facts, notes).Any() ? Here.Installed : Here.Broken;
            return notes.step == "ready" && installer != null ? Here.Ready : Here.Broken;
        }

        /// <summary>Stipple's lines in the PC's list: they start Linux' file from Windows' start partition, or from the one in our room.</summary>
        IEnumerable<KeyValuePair<ushort, Entry>> Stipple(Facts facts, Notes notes)
        {
            var own = new HashSet<string>(Inside(facts, notes).Concat(facts.disks.Where(d => d.system).SelectMany(d => d.parts)).Where(p => Same(p.type, Think.Efi)).Select(p => Bare(p.guid)));
            return Entries().Where(e => e.Value.File.StartsWith(System, StringComparison.OrdinalIgnoreCase) && own.Contains(Bare(e.Value.Id.ToString())));
        }

        /// <summary>A Linux lies in the room that was made: it may be finished or not, but deleting it needs a clear yes.</summary>
        public bool Lives(Facts facts) { return Ours(Inside(facts, Notes)).Count > 0; }

        /// <summary>Fedora, Bazzite and Stipple all keep their start files in the same folder of the start partition, so only one of them fits next to this Windows.</summary>
        public bool Taken(Facts facts) { return Notes == null && Kin(facts, false); }

        // Stipple puts a small mark into that folder. So it is found again after Windows was installed anew and remembers nothing.
        bool Kin(Facts facts, bool own)
        {
            if (!Stipple(facts, null).Any()) return false; var efi = pc.Open();
            try { return File.Exists(efi.Folder + (System + "stipple").Replace('\\', Path.DirectorySeparatorChar)) == own; } finally { pc.Close(); }
        }

        // ---- the installer's files

        /// <summary>The image has everything that the start needs, and nothing that a FAT32 partition can't hold.</summary>
        static Iso Look(Stream image)
        {
            Iso iso;
            try { iso = new Iso(image); } catch (Exception e) when (e is InvalidDataException || e is EndOfStreamException) { throw new Trouble("The installer is damaged. " + e.Message, e); }
            var names = new HashSet<string>(iso.Files.Select(f => f.Path), StringComparer.OrdinalIgnoreCase); var missing = needed.FirstOrDefault(n => !names.Contains(n));
            if (iso.Label != "STIPPLE" || missing != null) throw new Trouble("This is not an installer of Stipple OS" + (missing == null ? "." : ": " + missing + " is missing."));
            var big = iso.Files.FirstOrDefault(f => f.Size > uint.MaxValue); if (big != null) throw new Trouble("The installer has a file that is too big: " + big.Path);
            return iso;
        }

        /// <summary>The menu at the start of the installer. The line that starts Linux is the image's own, without the long test of the disc (this is not a disc),
        /// and without the boot animation: it shows nothing here, and once in a while the start freezes on it (it reads what systemd asked the screen for. Fixed in systemd 262.2, the installer has 262).</summary>
        public static string Menu(string own, bool stick)
        {
            var lines = own.Split('\n').Select(l => l.Trim()).ToList(); Func<string, string> line = word => lines.FirstOrDefault(l => l.StartsWith(word + " ") || l.StartsWith(word + "\t"));
            string kernel = line("linux"), start = line("initrd");
            if (kernel == null || start == null || !kernel.Contains("inst.ks=")) throw new Trouble("The installer has an unknown way to start.");
            kernel = string.Join(" ", kernel.Split(new[] { ' ', '\t' }, StringSplitOptions.RemoveEmptyEntries).Where(w => w != "rd.live.check").Concat(new[] { "rd.plymouth=0", "plymouth.enable=0" }));
            return string.Join("\n", new[]
            {
                "# Made by Stipple Setup.", "insmod part_gpt", "insmod fat", "insmod all_video", "set gfxpayload=keep", "set timeout=5", "set default=0",
                "set color_normal=light-gray/black", "set color_highlight=white/red", "set menu_color_normal=light-gray/black", "set menu_color_highlight=white/red",
                "search --no-floppy --set=root --label STIPPLE --hint $root",
                "menuentry 'Install Stipple OS' {", "\t" + kernel, "\t" + start, "}",
                "menuentry 'Install Stipple OS (simple picture, if the screen stays black)' {", "\t" + kernel + " nomodeset", "\t" + start, "}",
                stick ? "menuentry 'Leave' {" : "menuentry 'Back to Windows' {", "\treboot", "}", ""
            });
        }

        /// <summary>One more step for the installer, in front of all others: it makes Windows' drive as small as the person wants it. Windows could not do all of that by itself.</summary>
        public static string First(string script)
        {
            return "# Added by Stipple Setup.\n%pre --interpreter=/usr/bin/python3 --log=/tmp/stipple-shrink.log\n" + script.Replace("\r", "").TrimEnd() + "\n%end\n\n%post --nochroot\ncp /tmp/stipple-shrink.log /mnt/sysroot/var/log/stipple-shrink.log 2>/dev/null || true\n%end\n\n";
        }

        /// <summary>Copies the installer into a folder. "extra" are files of our own, which win.</summary>
        void Fill(Iso iso, string folder, Dictionary<string, string> extra)
        {
            foreach (var name in iso.Folders) Directory.CreateDirectory(Path.Combine(folder, name.Replace('/', Path.DirectorySeparatorChar)));
            long done = 0, all = Math.Max(1, iso.Total); var buffer = new byte[4 << 20];
            foreach (var file in iso.Files.Where(f => !extra.ContainsKey(f.Path)))
                using (var to = new FileStream(Path.Combine(folder, file.Path.Replace('/', Path.DirectorySeparatorChar)), FileMode.Create, FileAccess.Write, FileShare.None, 1 << 16))
                { to.SetLength(file.Size); iso.Copy(file, to, buffer, n => { done += n; Progress(1, (double)done / all); }); to.Flush(true); }
            foreach (var pair in extra) Put(Path.Combine(folder, pair.Key.Replace('/', Path.DirectorySeparatorChar)), pair.Value);
        }

        static void Put(string file, string text)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(file));
            using (var to = new FileStream(file, FileMode.Create, FileAccess.Write, FileShare.None)) { var data = new UTF8Encoding(false).GetBytes(text); to.Write(data, 0, data.Length); to.Flush(true); }
        }

        // ---- next to Windows

        public void Prepare(Facts facts, Place place, long wanted, Answers answers, IEnumerable<string> image)
        {
            using (var pieces = new Pieces(image))
            {
                var iso = Look(pieces); var menu = Menu(iso.Text("EFI/BOOT/grub.cfg"), false);
                var plan = Think.Make(place, wanted, Think.Installer(iso.Total));
                var notes = new Notes { step = "room", disk = plan.disk, part = plan.part, from = plan.final, end = place.End, size = plan.part == "" ? 0 : place.From.size, fast = facts.fast, utc = facts.utc }; Save(notes);
                pc.Log("plan " + Facts.Write(plan));
                try
                {
                    Progress(0, 0); Run("settings", new Order { what = "before" });
                    var letter = "";
                    Run("room", plan, said => { if (said.step == "partition") { notes.installer = said.guid; Save(notes); } if (said.step == "ready") letter = said.letter; Progress(0, said.step == "room" ? .5 : said.step == "partition" ? .7 : 1); });
                    if (letter == "" || notes.installer == "") throw new Trouble("Windows made no partition for the installer.");
                    answers.disk = Bare(plan.disk); answers.partition = Bare(notes.installer); answers.freed = plan.enough ? plan.Freed : plan.at - plan.final;
                    answers.windows = plan.More ? Bare(plan.part) : null; answers.size = plan.More ? plan.final - place.From.offset : 0; answers.enough = plan.More && plan.enough;
                    var extra = new Dictionary<string, string> { { "EFI/BOOT/grub.cfg", menu }, { "stipple/answers.json", Facts.Write(answers) } };
                    if (plan.More) extra["osbuild.ks"] = First(pc.Text("shrink.py")) + iso.Text("osbuild.ks");
                    Fill(iso, pc.Drive(letter), extra);
                    Progress(2, 0); Run("hide", new Order { disk = plan.disk, part = notes.installer });
                    Start(iso, menu); Progress(2, 1);
                    notes.step = "ready"; Save(notes);
                }
                catch (Exception why)
                {
                    pc.Log("failed: " + why);
                    var words = why is Trouble ? why.Message : "Something unexpected happened: " + why.Message; string back;
                    try { Remove(null); back = " Everything is as it was before."; } catch (Exception e) { pc.Log("not undone: " + e); back = " It could not be taken back completely: " + e.Message + " Start this program again to finish that."; }
                    throw new Trouble(words + back, why);
                }
            }
        }

        /// <summary>Our start files go next to Windows' own, and the PC's list gets one more line at its end. Windows' files and its line stay as they are.</summary>
        void Start(Iso iso, string menu)
        {
            var efi = pc.Open();
            try
            {
                var folder = efi.Folder + Setup.Replace('\\', Path.DirectorySeparatorChar).TrimEnd(Path.DirectorySeparatorChar); Directory.CreateDirectory(folder);
                foreach (var pair in new[] { new[] { "BOOTX64.EFI", "shimx64.efi" }, new[] { "grubx64.efi", "grubx64.efi" }, new[] { "mmx64.efi", "mmx64.efi" } })
                {
                    var file = iso.Files.First(f => Same(f.Path, "EFI/BOOT/" + pair[0]));
                    using (var to = new FileStream(Path.Combine(folder, pair[1]), FileMode.Create, FileAccess.Write, FileShare.None)) { iso.Copy(file, to, new byte[1 << 20], null); to.Flush(true); }
                }
                Put(Path.Combine(folder, "grub.cfg"), menu);
                Add(Line(efi, Name, Setup));
            }
            finally { pc.Close(); }
        }

        // ---- the PC's own list of systems

        static string Slot(int number) { return "Boot" + number.ToString("X4"); }
        List<ushort> Listed() { return Entry.Order(pc.Get("BootOrder")); }

        IEnumerable<KeyValuePair<ushort, Entry>> Entries()
        {
            foreach (var number in Listed().Concat(Enumerable.Range(0, 48).Select(n => (ushort)n)).Distinct().ToList())
            {
                var data = pc.Get(Slot(number)); var entry = data == null ? null : Entry.Parse(data);
                if (entry != null) yield return new KeyValuePair<ushort, Entry>(number, entry);
            }
        }

        static Entry Line(Efi efi, string name, string folder) { return new Entry { Name = name, File = folder + "shimx64.efi", Partition = efi.Number, Start = (ulong)(efi.Offset / efi.Sector), Size = (ulong)(efi.Size / efi.Sector), Id = efi.Id }; }

        /// <summary>The line for a file on Windows' start partition. Some PCs forget lines, for example after an update of their BIOS: then it gets a new one.</summary>
        ushort Again(string name, string folder, string trouble)
        {
            var efi = pc.Open();
            try
            {
                var entry = Line(efi, name, folder); var found = Known(entry); if (found >= 0) return (ushort)found;
                if (!File.Exists(efi.Folder + entry.File.Replace('\\', Path.DirectorySeparatorChar))) throw new Trouble(trouble);
                pc.Log("the line \"" + name + "\" was gone"); return Add(entry);
            }
            finally { pc.Close(); }
        }

        // the same file name on another disk belongs to another system
        int Known(Entry entry) { return Entries().Where(e => Same(e.Value.File, entry.File) && e.Value.Id == entry.Id).Select(e => (int)e.Key).DefaultIfEmpty(-1).First(); }

        ushort Add(Entry entry)
        {
            var number = Known(entry);
            if (number < 0) { number = 0; while (number < 0xffff && pc.Get(Slot(number)) != null) number++; }
            pc.Set(Slot(number), entry.ToBytes());
            var back = pc.Get(Slot(number)); if (back == null || !back.SequenceEqual(entry.ToBytes())) throw new Trouble("This PC did not keep the new line in its list of systems.");
            var order = Listed(); if (!order.Contains((ushort)number)) { order.Add((ushort)number); pc.Set("BootOrder", Entry.Order(order)); }
            return (ushort)number;
        }

        void Drop(ushort number)
        {
            var order = Listed(); if (order.Remove(number)) pc.Set("BootOrder", Entry.Order(order));
            if (Entry.Order(pc.Get("BootNext")).Contains(number)) pc.Set("BootNext", null);
            pc.Set(Slot(number), null);
        }

        /// <summary>The next start goes into the installer. Only the next one: when anything goes wrong there, Windows starts again.</summary>
        public void Install()
        {
            var number = Again(Name, Setup, "The start files of the installer are gone. Undo, and prepare it again.");
            Run("settings", new Order { what = "restart" }); pc.Set("BootNext", Entry.Order(new[] { number })); pc.Restart();
        }

        /// <summary>The next start goes into Stipple.</summary>
        public void Switch(Facts facts) { pc.Set("BootNext", Entry.Order(new[] { Find(facts) })); pc.Restart(); }

        /// <summary>Stipple's number in the list.</summary>
        ushort Find(Facts facts)
        {
            var found = Stipple(facts, Notes).Select(e => (int)e.Key).DefaultIfEmpty(-1).First();
            return found >= 0 ? (ushort)found : Again("Stipple OS", System, "This PC has lost the way to Stipple. Choose it once in the PC's own start menu (often F8, F11 or F12 right after switching on).");
        }

        /// <summary>Whether the PC asks at every start (Stipple's menu comes first), or goes straight into Windows.</summary>
        public bool Asks(Facts facts) { var order = Listed(); var mine = Stipple(facts, Notes).Select(e => e.Key).ToList(); return order.Count > 0 && mine.Contains(order[0]); }
        public void Ask(Facts facts, bool yes)
        {
            var order = Listed(); var number = yes ? Find(facts) : Entries().Where(e => e.Value.File.EndsWith(@"\bootmgfw.efi", StringComparison.OrdinalIgnoreCase)).Select(e => e.Key).Cast<ushort?>().FirstOrDefault() ?? throw new Trouble("Windows is not in this PC's list of systems.");
            order.Remove(number); order.Insert(0, number); pc.Set("BootOrder", Entry.Order(order));
        }

        /// <summary>The room that was made and that Windows would get back.</summary>
        public long Made(Facts facts) { var notes = Notes; return notes.end - notes.from - Rest(facts); }
        /// <summary>How much of the room is still Windows': the installer takes it when it starts. 0 when that is done, or when there is nothing to do.</summary>
        public long Rest(Facts facts) { var notes = Notes; var part = notes == null ? null : facts.disks.Where(d => Same(d.guid, notes.disk)).SelectMany(d => d.parts).FirstOrDefault(p => Same(p.guid, notes.part)); return part == null ? 0 : Math.Max(0, part.End - notes.from) / Think.MB * Think.MB; }

        /// <summary>What the installer has left here when it went back to Windows because the room could not be made.</summary>
        public string Complaint(Facts facts)
        {
            var notes = Notes; var part = Inside(facts, notes).FirstOrDefault(p => Same(p.guid, notes.installer)); if (part == null) return "";
            try { return File.ReadAllText(Path.Combine(Path.Combine(string.IsNullOrEmpty(part.path) ? pc.Volume(part.guid) : part.path, "stipple"), "room.txt")).Trim(); } catch (Exception e) when (e is IOException || e is UnauthorizedAccessException || e is ArgumentException || e is NotSupportedException) { return ""; }
        }

        // ---- the way back

        /// <summary>Takes away what was put on this PC, and Windows gets its room back. Without facts it looks for itself.</summary>
        public void Remove(Facts facts)
        {
            var notes = Notes; if (notes == null) return;
            if (facts == null) pc.Script("look", "", line => facts = Facts.Read<Facts>(line));
            if (facts == null) throw new Trouble("The disks can't be read.");
            var disk = facts.disks.SingleOrDefault(d => Same(d.guid, notes.disk)); var inside = Inside(facts, notes); var ours = Ours(inside);
            // the start first: whatever happens afterwards, the PC doesn't try to start something that is gone
            foreach (var entry in Entries().Where(e => e.Value.File.StartsWith(Setup, StringComparison.OrdinalIgnoreCase)).Concat(ours.Count > 0 ? Stipple(facts, notes) : new List<KeyValuePair<ushort, Entry>>()).ToList()) Drop(entry.Key);
            Clean(ours.Count > 0 && !ours.Any(p => Same(p.type, Think.Efi)));
            if (disk != null)
            {
                var remove = ours.Concat(inside.Where(p => Same(p.guid, notes.installer))).OrderByDescending(p => p.offset).Select(p => p.guid).ToList();
                var part = disk.parts.Any(p => Same(p.guid, notes.part)) ? notes.part : "";
                Run("undo", new Order { disk = disk.guid, map = disk.Map, remove = remove, installer = notes.installer, part = part, from = notes.from, to = notes.end, size = part == "" ? 0 : notes.size });
            }
            Run("settings", new Order { what = "back", fast = notes.fast, utc = notes.utc });
            Save(null);
        }

        /// <summary>Windows' start partition without our files. "installed": Linux' own start files are on it as well.</summary>
        void Clean(bool installed)
        {
            var efi = pc.Open();
            try
            {
                Func<string, string> at = name => Path.Combine(efi.Folder + Path.DirectorySeparatorChar + "EFI", name);
                if (Directory.Exists(at("StippleSetup"))) Directory.Delete(at("StippleSetup"), true);
                if (!installed) return;
                if (Directory.Exists(at("fedora"))) Directory.Delete(at("fedora"), true);
                // Linux also puts itself where a PC looks when its list is empty. Windows' own file belongs there.
                var spare = Path.Combine(at("BOOT"), "BOOTX64.EFI"); var windows = Path.Combine(Path.Combine(at("Microsoft"), "Boot"), "bootmgfw.efi");
                if (File.Exists(Path.Combine(at("BOOT"), "fbx64.efi")) && File.Exists(windows)) { File.Copy(windows, spare, true); foreach (var name in new[] { "fbx64.efi", "mmx64.efi", "grubx64.efi" }) File.Delete(Path.Combine(at("BOOT"), name)); }
            }
            finally { pc.Close(); }
        }

        // ---- a USB stick, for another PC or for a whole disk

        public void Stick(Disk stick, IEnumerable<string> image)
        {
            using (var pieces = new Pieces(image))
            {
                var iso = Look(pieces); var menu = Menu(iso.Text("EFI/BOOT/grub.cfg"), true);
                if (stick.size < Think.Installer(iso.Total) + 8 * Think.MB) throw new Trouble("This stick is too small. It has to have at least " + Think.Size(Think.Installer(iso.Total) + 500 * Think.MB) + ".");
                Progress(0, 0); var letter = ""; Run("stick", new Order { number = stick.number, size = stick.size, name = stick.name }, said => { if (said.step == "ready") letter = said.letter; });
                if (letter == "") throw new Trouble("Windows can't open the stick."); Progress(0, 1);
                Fill(iso, pc.Drive(letter), new Dictionary<string, string> { { "EFI/BOOT/grub.cfg", menu } }); Progress(2, 1);
            }
        }
    }
}
