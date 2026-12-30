using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Text;

namespace Stipple
{
    // What scripts/look.ps1 says about this PC. The names are the ones in its JSON.
    [DataContract] public sealed class Card { [DataMember] public string name = "", id = ""; }

    [DataContract]
    public sealed class Part
    {
        [DataMember] public int number;
        [DataMember] public long offset, size, free, min;                    // min: the smallest size that Windows can make it
        [DataMember] public string type = "", guid = "", letter = "", label = "", fs = "", why = "", path = "";     // why: what Windows says when it can't make it smaller. path: where its files are, also without a letter
        [DataMember] public int locked;                                      // BitLocker: 0 no, 1 yes, 2 encrypted but open, 3 busy right now
        [DataMember] public List<string> keys = new List<string>();          // its recovery keys
        public long End { get { return offset + size; } }
        [OnDeserializing] void Start(StreamingContext c) { keys = new List<string>(); type = guid = letter = label = fs = why = path = ""; }
    }

    [DataContract]
    public sealed class Disk
    {
        [DataMember] public int number, sector = 512;
        [DataMember] public string name = "", style = "", bus = "", guid = "", serial = "";
        [DataMember] public long size;
        [DataMember] public bool system, ok = true;
        [DataMember] public List<Part> parts = new List<Part>();
        [OnDeserializing] void Start(StreamingContext c) { parts = new List<Part>(); name = style = bus = guid = serial = ""; sector = 512; ok = true; }
        /// <summary>Written down now and compared later: the script does nothing if the disk has changed in between.</summary>
        public string Map { get { return string.Join(",", parts.OrderBy(p => p.offset).Select(p => p.offset + ":" + p.size + ":" + p.guid)); } }
    }

    [DataContract]
    public sealed class Facts
    {
        [DataMember] public int build, battery;                              // battery: 0 none, 1 plugged in, 2 running on it
        [DataMember] public string windows = "", arch = "", tpm = "";
        [DataMember] public long memory;
        [DataMember] public bool fast, secure, utc;                          // utc: Windows already reads the PC's clock the way Linux does
        [DataMember] public List<Card> graphics = new List<Card>();
        [DataMember] public List<Disk> disks = new List<Disk>();
        public bool Uefi = true, Accepts = true;                             // Accepts: Secure Boot lets our start file through
        [OnDeserializing] void Start(StreamingContext c) { graphics = new List<Card>(); disks = new List<Disk>(); windows = arch = tpm = ""; Uefi = Accepts = true; }

        public static T Read<T>(string json) { using (var s = new MemoryStream(Encoding.UTF8.GetBytes(json))) return (T)new DataContractJsonSerializer(typeof(T)).ReadObject(s); }
        public static string Write<T>(T value) { using (var s = new MemoryStream()) { new DataContractJsonSerializer(typeof(T)).WriteObject(s, value); return Encoding.UTF8.GetString(s.ToArray()); } }
    }

    public enum Level { Good, Note, Stop }
    public sealed class Verdict { public Level Level; public string Glyph, Title, Text; }

    /// <summary>A stretch of a disk that Stipple could live in: what is empty there, plus what the drive in front of it can give.
    /// Windows can't move all of its own files while it runs, so it often gives far less than what is free. The rest comes later: the installer takes it, before it starts with its own work.</summary>
    public sealed class Place
    {
        public Disk Disk;
        public Part From;                                                    // the drive that gets smaller, or null
        public long Start, End, Give, Later, Least;                          // Give: from Windows, now. Later: from the installer
        public long Empty { get { return Math.Max(0, End - Start); } }
        public long Now { get { return Empty + Give; } }
        public long Room { get { return Now + Later; } }
        public string Name { get { return From == null ? "Empty room" : From.letter == "" ? "Windows" : From.label == "" ? "Drive " + From.letter + ":" : From.label + " (" + From.letter + ":)"; } }
    }

    [DataContract]
    public sealed class Plan
    {
        [DataMember] public string disk = "", map = "", part = "";
        [DataMember] public long shrink, to, from, at, installer;            // the drive's new size; then the new room starts at "from", and the installer lies at "at"
        [DataMember] public long final;                                      // where the room starts in the end. Before "from": the installer has to make the drive even smaller
        [DataMember] public bool enough;                                     // what Windows makes is enough for Stipple, even if the rest can't be had
        public long Freed { get { return at - from; } }
        public bool More { get { return final < from; } }
    }

    public static class Think
    {
        public const long MB = 1L << 20, GB = 1000L * 1000 * 1000;
        public static long Smallest = 64 * GB;                              // only the practice on GitHub's full machines takes less
        public const string Efi = "{c12a7328-f81f-11d2-ba4b-00a0c93ec93b}", Data = "{ebd0a0a2-b9e5-4433-87c0-68b6b72699c7}";
        static readonly string[] dynamic = { "{5808c8aa-7e8f-42e0-85d2-e1e90434cfb3}", "{af9b60a0-1431-4f62-bc68-3311714a69ad}" };
        public static readonly string[] Linux = { "{0fc63daf-8483-4772-8e79-3d69d8477de4}", "{4f68bce3-e8cd-4db1-96e7-fbcaf984b709}", "{bc13c2ff-59e6-4262-a352-b275fd6f7172}", "{0657fd6d-a4ab-43c4-84e5-0933c84b4f4f}", "{ca7d7ccb-63ed-4c53-861c-1742536059cc}", "{e6d6d379-f507-44c2-a23c-238f2a3df928}", "{933ac7e1-2eb4-4f13-b844-0e14e2aef915}", "{4d21b016-b534-45c2-a9fb-5c16e091fd2d}" };

        public static string Size(long bytes)
        {
            if (bytes >= 1000 * GB) return (bytes / 1e12).ToString(bytes % (1000 * GB) < 50 * GB ? "0" : "0.0", CultureInfo.InvariantCulture) + " TB";
            return bytes >= 10 * GB ? Math.Round(bytes / 1e9).ToString(CultureInfo.InvariantCulture) + " GB" : bytes >= GB ? (bytes / 1e9).ToString("0.0", CultureInfo.InvariantCulture) + " GB" : bytes / 1000000 + " MB";
        }

        static bool Same(string a, string b) { return string.Equals(a, b, StringComparison.OrdinalIgnoreCase); }
        static bool Usable(Disk d) { return Trouble(d) == null; }

        static string Trouble(Disk d)
        {
            if (Same(d.bus, "USB") || Same(d.bus, "SD") || Same(d.bus, "MMC") && !d.system) return "is not built in";
            if (Same(d.bus, "RAID")) return "is run by a RAID driver, and Linux can't see it. Look for “RAID”, “RST” or “VMD” in the BIOS";
            if (Same(d.bus, "Spaces") || Same(d.bus, "Storage Spaces")) return "is part of Windows' Storage Spaces";
            if (!Same(d.style, "GPT")) return "is set up the old way (MBR)";
            if (d.parts.Any(p => dynamic.Any(t => Same(t, p.type)))) return "is a “dynamic disk”, which only Windows understands";
            return d.ok ? null : "is switched off or write-protected";
        }

        /// <summary>The drive with the most room for the download, or null when none has enough.</summary>
        public static Part Store(Facts facts, long size) { return facts.disks.Where(d => !Same(d.bus, "USB") && d.ok).SelectMany(d => d.parts).Where(p => p.letter != "" && Same(p.fs, "NTFS") && p.locked != 3 && p.free > size + 5 * GB).OrderByDescending(p => p.free).FirstOrDefault(); }

        /// <summary>Everywhere Stipple could go, the best first. "store" is the drive for the download of this size: it lies there while Windows makes room, and is deleted after that ("there": it is there already).
        /// Until the download is there, Windows may fill its drives a little, too: a place that only just fits would be gone then.</summary>
        public static List<Place> Places(Facts facts, Part store = null, long size = 0, bool there = false)
        {
            var found = new List<Place>();
            foreach (var disk in facts.disks.Where(Usable))
            {
                var parts = disk.parts.OrderBy(p => p.offset).ToList(); var here = new List<Place>();
                for (var i = -1; i < parts.Count; i++)
                {
                    var before = i < 0 ? null : parts[i];
                    var place = new Place { Disk = disk, Start = Up(before == null ? MB : before.End), End = Down(i + 1 < parts.Count ? parts[i + 1].offset : disk.size - MB) };
                    if (before != null && Same(before.fs, "NTFS") && before.min > 0 && before.locked != 3 && before.letter != "")
                    {
                        // Windows needs some air: for its updates on its own drive, a little on others. And it can rarely reach the smallest size it promises.
                        var air = disk.system && Same(before.letter, "C") ? 20 * GB : 5 * GB; var more = store != null && Same(store.guid, before.guid) ? size : 0;
                        place.Give = Math.Max(0, Down(Math.Min(before.size - before.min - GB, before.free - air) - (there ? 0 : more)));
                        // everything else down to that air. Only Windows can read a drive that BitLocker has locked. And the installer needs a place to start from
                        if (before.locked == 0 && place.Now >= Installer(size) + 2 * GB) place.Later = Math.Max(0, Down(before.free + (there ? more : 0) - air) - place.Give);
                        if (place.Give + place.Later > 0) place.From = before;
                    }
                    here.Add(place);
                }
                foreach (var place in here)
                {
                    // the installer takes the largest empty stretch of the disk, so it has to be this one
                    var other = here.Where(p => p != place).Select(p => p.Empty).DefaultIfEmpty(0).Max();
                    place.Least = Math.Max(Smallest, Math.Max(place.Empty, other > 0 ? Up(other + GB) : 0));
                    if (place.Empty < MB * 8 && place.Give == 0) continue;
                    if (place.Room >= place.Least + (store != null && !there && place.Empty < place.Least ? 3 * GB : 0)) found.Add(place);
                }
            }
            return found.OrderByDescending(p => p.Disk.system).ThenByDescending(p => p.Room).ToList();
        }

        /// <summary>How much there would be without BitLocker, or 0 when that makes no difference. Nobody but Windows can read a locked drive, so there is only what Windows can give.</summary>
        public static long Shut(Facts facts, long size = 0, Place place = null)
        {
            var locks = facts.disks.SelectMany(d => d.parts).Where(p => (p.locked == 1 || p.locked == 2) && (place == null || place.From == p)).Select(p => new { part = p, was = p.locked }).ToList(); if (locks.Count == 0) return 0;
            try { foreach (var l in locks) l.part.locked = 0; var open = Places(facts, Store(facts, size), size).Where(p => locks.Any(l => l.part == p.From) && p.Later > 3 * GB).ToList(); return open.Count == 0 ? 0 : open.Max(p => p.Room); }
            finally { foreach (var l in locks) l.part.locked = l.was; }
        }

        static long Down(long n) { return n / MB * MB; }
        static long Up(long n) { return (n + MB - 1) / MB * MB; }

        /// <summary>How big the installer's partition has to be for an image of this size.</summary>
        public static long Installer(long image) { return Up(image + image / 50 + 600 * MB); }

        /// <summary>Exact numbers for the script. "wanted" is everything Stipple gets; the installer's part is at the end of it and can be given back later.</summary>
        public static Plan Make(Place place, long wanted, long installer)
        {
            wanted = Math.Max(place.Least, Math.Min(place.Room, wanted));
            var plan = new Plan { disk = place.Disk.guid, map = place.Disk.Map, installer = installer, from = place.Start, final = place.Start };
            if (place.From != null && wanted > place.Empty)
            {
                plan.final = Math.Max(Down(place.End - wanted), Up(place.From.End - place.Give - place.Later)); plan.from = Math.Max(plan.final, Up(place.From.End - place.Give));
                plan.part = place.From.guid; plan.to = plan.from - place.From.offset; plan.shrink = Math.Max(0, place.From.size - plan.to);
                if (plan.shrink == 0 && !plan.More) { plan.part = ""; plan.to = 0; plan.from = plan.final = place.Start; }
            }
            plan.at = Down(place.End - installer); plan.enough = plan.Freed >= 40 * GB && (!plan.More || plan.at + installer - plan.from >= place.Least - 2 * MB);
            if (plan.at - plan.final < 40 * GB || plan.Freed < 0) throw new InvalidOperationException("There is not enough room for Stipple.");
            return plan;
        }

        /// <summary>Whether Secure Boot's list of keys has one that Linux' start file is signed with. ("Windows UEFI CA" and "Option ROM UEFI CA" are others.)</summary>
        public static bool Knows(byte[] keys) { var text = Encoding.GetEncoding(28591).GetString(keys); return text.Contains("Microsoft Corporation UEFI CA 2011") || text.Contains("Microsoft UEFI CA 2023"); }

        /// <summary>Which of the two systems fits. "" for current cards (and for AMD and Intel), "-gtx" for the GTX 900 and 1000 series, null: too old.</summary>
        public static string Variant(Facts facts)
        {
            var ids = facts.graphics.Select(Device).Where(d => d > 0).ToList();
            if (ids.Count == 0 || ids.Max() >= 0x1e00) return "";
            return ids.Max() >= 0x1340 ? "-gtx" : null;
        }

        static int Device(Card card)
        {
            var id = (card.id ?? "").ToUpperInvariant(); var at = id.IndexOf("DEV_", StringComparison.Ordinal); int number;
            return id.Contains("VEN_10DE") && at >= 0 && at + 8 <= id.Length && int.TryParse(id.Substring(at + 4, 4), NumberStyles.HexNumber, CultureInfo.InvariantCulture, out number) ? number : 0;
        }

        public static List<Verdict> Check(Facts f, long download = 0)
        {
            var all = new List<Verdict>(); Action<Level, string, string, string> say = (level, glyph, title, text) => all.Add(new Verdict { Level = level, Glyph = glyph, Title = title, Text = text });
            var arm = f.arch.IndexOf("ARM", StringComparison.OrdinalIgnoreCase) >= 0; var windows = f.disks.FirstOrDefault(d => d.system);

            if (arm) say(Level.Stop, "windows", "This PC has an ARM processor", "Stipple is made for AMD and Intel processors.");
            else if (f.arch.IndexOf("64", StringComparison.Ordinal) < 0) say(Level.Stop, "windows", "This is a 32-bit Windows", "Stipple needs a 64-bit PC.");
            else if (f.build < 17763) say(Level.Stop, "windows", "This Windows is too old", "Update Windows first. Windows 10 (1809) or newer is needed.");
            else if (!f.Uefi) say(Level.Stop, "windows", "This PC starts the old way (BIOS)", "Stipple needs UEFI. Windows can be moved to it with its own tool MBR2GPT, if the PC supports it.");
            else say(Level.Good, "windows", f.windows == "" ? "Windows" : f.windows, "Stays as it is. Your apps and files are not touched.");

            var variant = Variant(f); var names = string.Join(", ", f.graphics.Where(c => c.name != "" && c.name.IndexOf("Basic", StringComparison.OrdinalIgnoreCase) < 0).Select(c => c.name).Distinct());
            var nvidia = f.graphics.Any(c => Device(c) > 0);
            if (variant == null) say(Level.Stop, "monitor", names, "NVIDIA stopped making drivers for this card. Games would not run on Linux.");
            else say(Level.Good, "monitor", names == "" ? "Graphics card" : names, !nvidia ? "Works right away." : variant == "" ? "Works right away. The NVIDIA driver is included." : "Works right away, with NVIDIA's driver for older cards.");

            if (f.Uefi && f.secure && !f.Accepts) say(Level.Stop, "shield", "Secure Boot lets only Windows start", "Look for “Allow Microsoft 3rd Party UEFI CA” in the BIOS and turn it on. Then check again.");
            else if (f.Uefi && f.secure) say(Level.Good, "shield-check", "Secure Boot is on", "Stays on. The first start asks one question about it, and you'll get the answer here.");
            else if (f.Uefi) say(Level.Note, "shield", "Secure Boot is off", "That works. Only Fortnite wants it on later.");

            if (f.memory > 0 && f.memory < 7 * GB) say(Level.Note, "cpu", Size(f.memory) + " of memory", "That is little for games. 16 GB would be good.");

            var store = Store(f, download); var places = Places(f, store, download);
            if (places.Count > 0 && store == null) say(Level.Stop, "folder", "Not enough room for the download", "It needs " + Size(download + 5 * GB) + " for a moment. Delete or move some big files, and check again.");
            else if (places.Count > 0) say(Level.Good, "folder", "Room for Stipple: up to " + Size(places.Max(p => p.Room)), places.Count > 1 ? string.Join(" or ", places.Take(3).Select(p => p.Name)) + ": you choose. No files are deleted." : places[0].From == null ? "This room is empty already." : "Taken from the free room of " + places[0].Name + ". No files are deleted.");
            else if (windows != null && Trouble(windows) != null) say(Level.Stop, "folder", "The disk with Windows can't be used", "It " + Trouble(windows) + ".");
            else
            {
                var why = windows == null ? "" : windows.parts.Select(p => p.why ?? "").FirstOrDefault(w => w != "") ?? "";
                if (Shut(f, download) > 0) say(Level.Stop, "folder", "BitLocker keeps the room", "Turn “Device encryption” or BitLocker off in Windows' settings, wait until that is done, and check again. Then there are up to " + Size(Shut(f, download)) + ".");
                else say(Level.Stop, "folder", "Not enough room", "Stipple needs at least " + Size(Smallest) + ". Delete or move some big files, empty the bin, restart, and check again." + (why == "" ? "" : " Windows says: " + why));
            }

            var busy = f.disks.SelectMany(d => d.parts).FirstOrDefault(p => p.locked == 3);
            if (busy != null) say(Level.Note, "lock", "BitLocker is working on drive " + busy.letter + ":", "Let it finish first. This drive can't be used until then.");
            else if (f.disks.SelectMany(d => d.parts).Any(p => p.locked == 1 || p.locked == 2)) say(Level.Note, "lock", "BitLocker is on", "Fine. You'll save the recovery key before anything changes.");
            if (f.battery == 2) say(Level.Note, "battery", "Running on battery", "Plug in the charger before you start.");
            return all;
        }
    }
}
