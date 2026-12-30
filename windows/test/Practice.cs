using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Microsoft.Win32;

namespace Stipple
{
    /// <summary>
    /// Only in test builds ("-p:Lab=yes"), and only on a Windows that gets thrown away afterwards (.github/workflows/windows.yml).
    /// "practice REPORT SMALL [OWNER/REPO]" does the whole work on this very PC, everything except the restarts, and takes it back again.
    /// SMALL is a tiny pretend installer. With OWNER/REPO the first round uses the real one from there, downloaded the way everybody gets it.
    /// </summary>
    static class Practice
    {
        /// <summary>This PC, only that it doesn't restart.</summary>
        sealed class Still : Pc
        {
            readonly RealPc real = new RealPc(); public int Restarts;
            public override void Script(string name, string plan, Action<string> line) { real.Script(name, plan, line); }
            public override byte[] Get(string variable) { return real.Get(variable); }
            public override void Set(string variable, byte[] value) { real.Set(variable, value); }
            public override Efi Open() { return real.Open(); }
            public override void Close() { real.Close(); }
            public override string Drive(string letter) { return real.Drive(letter); }
            public override string Volume(string guid) { return real.Volume(guid); }
            public override string Text(string file) { return real.Text(file); }
            public override string Notes { get { return real.Notes; } set { real.Notes = value; } }
            public override void Log(string text) { real.Log(text); }
            public override void Restart() { Restarts++; }
        }

        static string report; static int bad; static readonly Still pc = new Still(); static readonly Work work = new Work(pc); static readonly Stopwatch clock = Stopwatch.StartNew();
        static void Say(string text) { File.AppendAllText(report, clock.Elapsed.TotalSeconds.ToString("0").PadLeft(4) + "  " + text + Environment.NewLine); }
        static void Ok(string what, bool yes, string more = "") { if (!yes) bad++; Say((yes ? "good  " : "BAD   ") + what + (more == "" ? "" : ": " + more)); }
        static void Same(string what, string now, string want) { Ok(what, now == want, now == want ? "" : Environment.NewLine + "--- it should be" + Environment.NewLine + want + Environment.NewLine + "--- it is" + Environment.NewLine + now); }

        public static int Run(string to, string small, string project)
        {
            report = to;
            try { All(small, project); } catch (Exception e) { bad++; Say("BAD   " + e); }
            Say(bad == 0 ? "ALL GOOD" : bad + " BAD"); return bad;
        }

        static Facts Look() { Facts f = null; pc.Script("look", "", line => f = Facts.Read<Facts>(line)); f.Uefi = RealPc.Uefi; f.Accepts = RealPc.Accepts; return f; }
        static string Maps(Facts f) { return string.Join(Environment.NewLine, f.disks.OrderBy(d => d.number).Select(d => d.number + " " + d.Map)); }
        static string Sum(Stream from) { using (var sha = SHA256.Create()) return string.Concat(sha.ComputeHash(from).Select(b => b.ToString("x2"))); }
        static string Sum(string file) { using (var from = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete, 1 << 20)) return Sum(from); }

        /// <summary>Every file on Windows' start partition. Windows writes into its own "BCD" files whenever it likes, so these only count as being there.</summary>
        static SortedDictionary<string, string> Files()
        {
            var all = new SortedDictionary<string, string>(StringComparer.OrdinalIgnoreCase); var efi = pc.Open();
            try { foreach (var file in Directory.GetFiles(efi.Folder + @"\EFI", "*", SearchOption.AllDirectories)) all[file.Substring(2)] = Path.GetFileName(file).StartsWith("BCD", StringComparison.OrdinalIgnoreCase) ? "" : Sum(file); } finally { pc.Close(); }
            return all;
        }

        static string List() { return "order " + string.Join(",", Entry.Order(pc.Get("BootOrder"))) + " next " + string.Join(",", Entry.Order(pc.Get("BootNext"))) + string.Concat(Enumerable.Range(0, 64).Select(n => "Boot" + n.ToString("X4")).Where(n => pc.Get(n) != null).Select(n => Environment.NewLine + n + " " + BitConverter.ToString(pc.Get(n)).Replace("-", ""))); }

        static string Settings()
        {
            using (var all = RegistryKey.OpenBaseKey(RegistryHive.LocalMachine, RegistryView.Registry64)) using (var power = all.OpenSubKey(@"SYSTEM\CurrentControlSet\Control\Session Manager\Power")) using (var time = all.OpenSubKey(@"SYSTEM\CurrentControlSet\Control\TimeZoneInformation"))
                return "fast start " + (power.GetValue("HiberbootEnabled") ?? "not set") + ", clock " + (time.GetValue("RealTimeIsUniversal") ?? "not set");
        }

        static void Shell(string text)
        {
            var info = new ProcessStartInfo("powershell.exe", "-NoProfile -NonInteractive -Command \"$ErrorActionPreference = 'Stop'; " + text + "\"") { UseShellExecute = false, CreateNoWindow = true, RedirectStandardError = true }; info.EnvironmentVariables.Remove("PSModulePath");
            using (var p = Process.Start(info)) { var said = p.StandardError.ReadToEnd(); p.WaitForExit(); if (p.ExitCode != 0) throw new Exception(text + ": " + said); }
        }

        static void All(string small, string project)
        {
            Style.Load(); Say("      fonts: " + Style.Fonts);
            // these machines are rather full, and Windows' own drive matters most
            Think.Smallest = 25 * Think.GB; Ok("Windows starts with UEFI", RealPc.Uefi); var facts = Look(); Say("the look at the PC took until now"); Say(Facts.Write(facts).Replace("\"keys\":[", "\"keys\":[…"));
            foreach (var v in Think.Check(facts, 7 * Think.GB)) Say("      " + v.Level + ": " + v.Title + " | " + v.Text);
            foreach (var p in Think.Places(facts)) Say("      place: " + p.Name + " on " + p.Disk.name + ", " + Think.Size(p.Least) + " to " + Think.Size(p.Room) + (p.Later > 0 ? ", " + Think.Size(p.Later) + " of it from the installer" : ""));
            Say("      in front of it: " + RealPc.Person + ", keyboard " + RealPc.Keyboard);
            Ok("there is a place for Stipple", Think.Places(facts).Count > 0); Ok("nothing is there yet", work.Where(facts) == Here.Nothing);
            string said; Ok("the download gets along with connections that go quiet or only trickle", Quiet.Survived(out said), said);
            var all = Think.Places(facts); if (!all.Any(p => p.From != null && p.From.letter == "C")) Say("      drive C: can't get smaller here, so that part is not tried on this machine"); for (var i = 0; i < all.Count; i++) Round(i, small, i == all.Count - 1 ? project : null);
        }

        /// <summary>The second round begins with the settings of a usual PC at home, whatever they are on this one.</summary>
        static void Usual()
        {
            using (var all = RegistryKey.OpenBaseKey(RegistryHive.LocalMachine, RegistryView.Registry64)) using (var power = all.OpenSubKey(@"SYSTEM\CurrentControlSet\Control\Session Manager\Power", true)) using (var time = all.OpenSubKey(@"SYSTEM\CurrentControlSet\Control\TimeZoneInformation", true))
            { power.SetValue("HiberbootEnabled", 1, RegistryValueKind.DWord); time.DeleteValue("RealTimeIsUniversal", false); }
        }

        static void Round(int which, string small, string project)
        {
            if (which == 1) Usual();
            var facts = Look(); string maps = Maps(facts), list = List(), settings = Settings(); var files = Files(); var images = new List<string> { small }; string folder = null;
            Say("==== " + Think.Places(facts)[which].Name + ", " + settings); Say(list);
            if (project != null)
            {
                var home = "https://github.com/" + project + "/releases/"; var all = Download.Look(home, "stipple" + Think.Variant(facts)); var store = Think.Store(facts, all.size); Say(all.tag + ": " + Think.Size(all.size) + ", " + all.parts.Count + " pieces, " + all.image + ", to drive " + store.letter);
                folder = RealPc.Closed(store.letter + @":\Stipple Setup"); images = new Download(home, folder).Get(all); Say("downloaded, and all checksums are right"); facts = Look();
            }

            // everything up to the restart
            var place = Think.Places(facts)[which]; var name = place.Name; var wanted = place.Least + (place.Now - place.Least) / 2; var steps = ""; work.Progress = (step, part) => { if (!steps.EndsWith(step.ToString())) { steps += step; Say("      step " + step); } };
            work.Prepare(facts, place, wanted, new Answers { language = "de_DE.UTF-8", keyboard = "de", timezone = "Europe/Berlin", name = "alex", full = "Alex Müller", password = Crypt.Scramble("stipple") }, images); RealPc.Me = File.ReadAllBytes(System.Reflection.Assembly.GetExecutingAssembly().Location); RealPc.Stay();
            facts = Look(); var notes = work.Notes; var mine = facts.disks.SelectMany(d => d.parts).Single(p => p.guid == notes.installer); Ok("steps", steps == "012", steps); Ok("ready", work.Where(facts) == Here.Ready); Ok("the installer's partition", mine.fs == "FAT32" && mine.label == "STIPPLE" && mine.letter == "" && mine.path != "", mine.fs + " " + mine.label + " '" + mine.letter + "' " + Think.Size(mine.size) + " " + mine.path);
            Ok("the room", notes.end - notes.from >= wanted - Think.MB * 2, Think.Size(notes.end - notes.from) + " of " + Think.Size(wanted));
            using (var pieces = new Pieces(images))
            {
                var iso = new Iso(pieces); var wrong = new List<string>(); var buffer = new byte[4 << 20];
                foreach (var file in iso.Files.Where(f => f.Path != "EFI/BOOT/grub.cfg")) { using (var sha = SHA256.Create()) { using (var into = new CryptoStream(Stream.Null, sha, CryptoStreamMode.Write)) iso.Copy(file, into, buffer, null); if (string.Concat(sha.Hash.Select(b => b.ToString("x2"))) != Sum(pc.Volume(notes.installer) + file.Path.Replace('/', '\\'))) wrong.Add(file.Path); } }
                Ok("all " + iso.Files.Count + " files arrived, " + Think.Size(iso.Total), wrong.Count == 0, string.Join(", ", wrong.Take(5)));
            }
            var answers = File.ReadAllText(pc.Volume(notes.installer) + @"stipple\answers.json"); Ok("the answers", answers.Contains("\"name\":\"alex\"") && answers.Contains(notes.installer.Trim('{', '}')));
            var note = pc.Volume(notes.installer) + @"stipple\room.txt"; Ok("no complaint from the installer", work.Complaint(facts) == ""); File.WriteAllText(note, "a reason\n"); Ok("finds it when there is one", work.Complaint(facts) == "a reason", work.Complaint(facts)); File.Delete(note);
            var more = Files(); Ok("Windows' own start files are the same", files.All(f => more.ContainsKey(f.Key) && more[f.Key] == f.Value)); Ok("ours are next to them", more.Keys.Except(files.Keys).Count() == 4 && more.Keys.Except(files.Keys).All(f => f.StartsWith(Work.Setup, StringComparison.OrdinalIgnoreCase)), string.Join(" ", more.Keys.Except(files.Keys)));
            var order = Entry.Order(pc.Get("BootOrder")); var line = Entry.Parse(pc.Get("Boot" + order.Last().ToString("X4"))); Ok("one more line at the end of the PC's list", line != null && line.Name == Work.Name && line.File == Work.Setup + "shimx64.efi", List()); Ok("fast start is off", Settings().StartsWith("fast start 0"), Settings());
            work.Install(); Ok("the next start goes into the installer", pc.Restarts == 1 && Entry.Order(pc.Get("BootNext")).SequenceEqual(new[] { order.Last() }), Settings());

            // Linux moves in: two partitions, its start files, its line in front
            var disk = facts.disks.Single(d => d.guid == notes.disk); Shell("New-Partition -DiskNumber " + disk.number + " -Offset " + notes.from + " -Size 2147483648 -GptType '{bc13c2ff-59e6-4262-a352-b275fd6f7172}' | Out-Null; New-Partition -DiskNumber " + disk.number + " -Offset " + (notes.from + (2L << 30)) + " -Size 21474836480 -GptType '{0fc63daf-8483-4772-8e79-3d69d8477de4}' | Out-Null");
            var efi = pc.Open(); try { Directory.CreateDirectory(efi.Folder + @"\EFI\fedora"); File.Copy(efi.Folder + Work.Setup + "shimx64.efi", efi.Folder + @"\EFI\fedora\shimx64.efi"); File.WriteAllText(efi.Folder + @"\EFI\fedora\stipple", ""); foreach (var file in new[] { "BOOTX64.EFI", "fbx64.efi" }) File.Copy(efi.Folder + Work.Setup + "shimx64.efi", efi.Folder + @"\EFI\BOOT\" + file, true); } finally { pc.Close(); }
            var free = Enumerable.Range(0, 64).First(n => pc.Get("Boot" + n.ToString("X4")) == null); pc.Set("Boot" + free.ToString("X4"), new Entry { Name = "Fedora", File = Work.System + "shimx64.efi", Partition = efi.Number, Start = (ulong)(efi.Offset / efi.Sector), Size = (ulong)(efi.Size / efi.Sector), Id = efi.Id }.ToBytes()); order.Insert(0, (ushort)free); pc.Set("BootOrder", Entry.Order(order)); pc.Set("BootNext", null);
            facts = Look(); Ok("installed", work.Where(facts) == Here.Installed, work.Where(facts).ToString()); Ok("asks at every start", work.Asks(facts)); work.Ask(facts, false); Ok("goes straight into Windows", !work.Asks(facts), List().Split('\r')[0]); work.Ask(facts, true); Ok("asks again", work.Asks(facts)); work.Switch(facts); Ok("switches", pc.Restarts == 2 && Entry.Order(pc.Get("BootNext")).SequenceEqual(new[] { (ushort)free }));
            Ok("is in the list of installed programs", Registered() && File.Exists(Path.Combine(RealPc.Home, "StippleSetup.exe")));

            // and all of it back
            work.Remove(facts); RealPc.Leave(); pc.Restarts = 0; if (folder != null) Directory.Delete(folder, true); facts = Look(); Same("the disks are as before", Maps(facts), maps); Same("the PC's list is as before", List(), list); Same("the settings are as before", Settings(), settings.Contains("fast start 1") ? settings : settings.Replace("fast start not set", "fast start 0")); Ok("nothing is remembered", work.Notes == null && work.Where(facts) == Here.Nothing && !Registered());
            // what a PC starts when its list is empty has to be Windows again
            more = Files(); string spare = @"\EFI\BOOT\BOOTX64.EFI", windows = @"\EFI\Microsoft\Boot\bootmgfw.efi"; if (files.ContainsKey(spare) && files[spare] != files[windows]) Say("      note: Windows had an older copy of itself in " + spare); files[spare] = files[windows]; Same("the start files are as before", string.Join(Environment.NewLine, more), string.Join(Environment.NewLine, files));
        }

        static bool Registered() { using (var all = RegistryKey.OpenBaseKey(RegistryHive.LocalMachine, RegistryView.Registry64)) using (var key = all.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\Stipple")) return key != null; }
    }
}
