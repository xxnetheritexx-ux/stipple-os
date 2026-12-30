using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

namespace Stipple
{
    /// <summary>Only in test builds ("-p:Lab=yes"): pictures of every page, with made-up PCs behind them.</summary>
    static class Lab
    {
        sealed class NoPc : Pc
        {
            public readonly Dictionary<string, byte[]> List = new Dictionary<string, byte[]>(); string notes;
            public static int Slow; public override void Script(string name, string plan, Action<string> line) { Thread.Sleep(Slow); }
            public override byte[] Get(string variable) { byte[] found; return List.TryGetValue(variable, out found) ? found : null; }
            public override void Set(string variable, byte[] value) { List[variable] = value; }
            public override Efi Open() { return new Efi(); }
            public override void Close() { }
            public override string Drive(string letter) { return letter; }
            public override string Volume(string guid) { return guid; }
            public override string Text(string file) { return Own.Text(file); }
            public override string Notes { get { return notes; } set { notes = value; } }
            public override void Restart() { }
        }

        const long GB = Think.GB, MB = Think.MB;
        static Part P(int n, long offset, long size, string type, string fs = "", string letter = "", string label = "", long free = 0, long min = 0, int locked = 0) { return new Part { number = n, offset = offset, size = size, type = type, guid = "{" + n + "}", fs = fs, letter = letter, label = label, free = free, min = min, locked = locked, keys = locked > 0 ? new List<string> { "426998-151723-337403-560021-684167-117359-204017-645700" } : new List<string>() }; }
        static Facts Pc(int locked = 0, bool two = false, bool stuck = false)
        {
            var size = 1000 * GB / MB * MB; var end = size - 800 * MB;
            var f = new Facts { build = 26200, windows = "Windows 11 Home", arch = "64-bit", memory = 34 * GB, secure = true, fast = true, graphics = { new Card { name = "NVIDIA GeForce RTX 4070", id = @"PCI\VEN_10DE&DEV_2786" }, new Card { name = "AMD Radeon(TM) Graphics", id = @"PCI\VEN_1002&DEV_164E" } } };
            f.disks.Add(new Disk { number = 0, name = "Samsung SSD 990 PRO 1TB", style = "GPT", bus = "NVMe", guid = "{A}", size = size, system = true, parts = { P(1, MB, 100 * MB, Think.Efi, "FAT32"), P(3, 117 * MB, end - 117 * MB, Think.Data, "NTFS", "C", "", 610 * GB, 402 * GB, locked), P(4, end, 700 * MB, "{de94bba4-06d1-4d40-a16a-bfd50179d6ac}", "NTFS") } });
            if (stuck) { var c = f.disks[0].parts[1]; c.free = 337 * GB; c.min = c.size - 98 * GB; }                  // files that Windows can't move are in the way
            if (two) f.disks.Add(new Disk { number = 1, name = "WDC WD20EZBX", style = "GPT", bus = "SATA", guid = "{B}", size = 2 * size, parts = { P(2, MB, 2 * size - 2 * MB, Think.Data, "NTFS", "D", "Games", 1200 * GB, 820 * GB) } });
            f.disks.Add(new Disk { number = 2, name = "SanDisk Ultra", style = "MBR", bus = "USB", guid = "", size = 61500162048, parts = { P(1, MB, 61000 * MB, "", "exFAT", "E", "PHOTOS", 20 * GB) } });
            return f;
        }

        public static int Pictures(string folder)
        {
            var online = new Published { size = 7950000000, tag = "x", parts = { new Piece { name = "a", size = 7950000000, sha256 = new string('a', 64) } } }; BindingFlags any = BindingFlags.NonPublic | BindingFlags.Public | BindingFlags.Instance;
            Action<string, Facts, Action<Flow, Func<string, FieldInfo>>, string, object[]> shot = (name, facts, prepare, page, words) =>
            {
                using (var window = new Window { ShowInTaskbar = false })
                {
                    var pc = new NoPc(); var flow = new Flow(window, pc, "http://127.0.0.1:1/", false); Func<string, FieldInfo> field = n => typeof(Flow).GetField(n, any); field("facts").SetValue(flow, facts); field("online").SetValue(flow, online); if (prepare != null) prepare(flow, field);
                    window.Show(); typeof(Flow).GetMethod(page, any).Invoke(flow, words); for (var i = 0; i < 12; i++) { Application.DoEvents(); Thread.Sleep(25); }
                    File.WriteAllText(Path.Combine(folder, "now.txt"), name); for (var i = 0; i < 200 && File.Exists(Path.Combine(folder, "now.txt")); i++) { Application.DoEvents(); Thread.Sleep(25); }            // the script outside takes the picture and deletes this file
                }
            };
            Action<Flow, Func<string, FieldInfo>> none = null; Func<Facts, Action<Flow, Func<string, FieldInfo>>> chosen = f => (flow, field) => { field("place").SetValue(flow, Think.Places(f)[0]); field("wanted").SetValue(flow, 300 * GB); };
            Facts plain = Pc(), locked = Pc(1), two = Pc(0, true), bad = Pc(); bad.secure = true; bad.Accepts = false; bad.disks[0].bus = "RAID"; bad.graphics[0].id = @"PCI\VEN_10DE&DEV_1184"; bad.graphics[0].name = "NVIDIA GeForce GTX 770"; bad.battery = 2; var notes = new Notes { step = "ready", disk = "{A}", part = "{3}", installer = "{9}", from = 600 * GB, end = 900 * GB };
            NoPc.Slow = 4000; shot("look", plain, none, "Look", null); NoPc.Slow = 0; shot("check", plain, none, "Check", null); shot("check-locked", locked, none, "Check", null); shot("check-bad", bad, none, "Check", null); shot("check-offline", plain, (flow, field) => { field("online").SetValue(flow, null); field("offline").SetValue(flow, "GitHub can't be reached. Check the internet connection."); }, "Check", null);
            shot("room", plain, chosen(plain), "Room", null); shot("room-two", two, chosen(two), "Room", null); shot("you", plain, chosen(plain), "You", null); shot("keys", locked, chosen(locked), "Keys", null); shot("sum", plain, chosen(plain), "Sum", null); shot("work", plain, chosen(plain), "Begin", null);
            shot("ready", plain, (flow, field) => { ((Work)field("work").GetValue(flow)).GetType(); }, "Ready", null); shot("both", plain, (flow, field) => ((Pc)field("pc").GetValue(flow)).Notes = Facts.Write(notes), "Both", null); shot("remove", plain, (flow, field) => ((Pc)field("pc").GetValue(flow)).Notes = Facts.Write(notes), "Remove", new object[] { Here.Installed }); shot("half", plain, none, "Half", null);
            Facts stuck = Pc(0, false, true), shut = Pc(1, false, true); var begun = new Notes { step = "ready", disk = "{A}", part = "{3}", installer = "{9}", from = 682 * GB, end = 999 * GB }; shot("room-stuck", stuck, chosen(stuck), "Room", null); shot("room-shut", shut, (flow, field) => { }, "Room", null); shot("sum-stuck", stuck, chosen(stuck), "Sum", null); shot("ready-stuck", stuck, (flow, field) => ((Pc)field("pc").GetValue(flow)).Notes = Facts.Write(begun), "Ready", null); shot("not", stuck, none, "Not", new object[] { "Windows is only asleep. Start it once and choose Restart there, not Shut down." });
            shot("done", plain, none, "Done", new object[] { "GOODBYE", "Stipple is gone. Windows has its room back." }); shot("failed", plain, none, "Failed", new object[] { new Trouble("Windows can't make the drive that small any more. Check again. Everything is as it was before.") }); shot("stick", plain, none, "Stick", new object[] { false });
            return 0;
        }
    }
}
