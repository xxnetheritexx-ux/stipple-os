using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;

namespace Stipple
{
    /// <summary>One page: a heading in dots, a sentence, the content, and buttons at the bottom.</summary>
    sealed class Page : Panel
    {
        public readonly int Step; public Press Next, Back; int right = 960, left = 40;
        public Page(string heading, string text, int step = 0)
        {
            Step = step; BackColor = Style.Bg; DoubleBuffered = true; Put(new Heading(heading), 40, 84, 920, 36);
            if (text != "") { var words = new Words(text, 14.5, Style.Dim); Put(words, 40, 138, 860, 44); }
        }
        public T Put<T>(T thing, double x, double y, double wide, double high, Control into = null) where T : Control { thing.SetBounds(Style.S(x), Style.S(y), Style.S(wide), Style.S(high)); (into ?? this).Controls.Add(thing); return thing; }
        /// <summary>From right to left, or with "atLeft" from the left.</summary>
        public Press Button(string text, string kind, string glyph, Action act, bool atLeft = false)
        {
            var button = new Press(text, kind, glyph); var wide = (int)Math.Ceiling(button.Wide() / Style.Scale); Put(button, atLeft ? left : right - wide, 632, wide, 38); if (atLeft) left += wide + 10; else right -= wide + 10;
            button.Click += delegate { act(); }; return button;
        }
    }

    sealed class Window : Form
    {
        [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr window, int what, ref int value, int size);
        Page page; public Func<bool> MayClose = () => true;

        public Window()
        {
            Text = "Stipple Setup"; Icon = new Icon(new MemoryStream(Own.Bytes("stipple.ico"))); BackColor = Style.Bg; FormBorderStyle = FormBorderStyle.FixedSingle; MaximizeBox = false; AutoScaleMode = AutoScaleMode.None; ClientSize = new Size(Style.S(1000), Style.S(700)); StartPosition = FormStartPosition.CenterScreen; DoubleBuffered = true; KeyPreview = true;
        }
        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e); int yes = 1, black = 0;
            try { DwmSetWindowAttribute(Handle, 20, ref yes, 4); DwmSetWindowAttribute(Handle, 35, ref black, 4); } catch (Exception x) when (x is DllNotFoundException || x is EntryPointNotFoundException) { }      // a dark title bar, where Windows can
        }
        protected override void OnFormClosing(FormClosingEventArgs e) { if (e.CloseReason == CloseReason.UserClosing && !MayClose()) e.Cancel = true; base.OnFormClosing(e); }

        public void Show(Page next)
        {
            SuspendLayout(); var old = page; page = next; next.Dock = DockStyle.Fill; var top = next.Put(new Bar(next.Step), 40, 28, 920, 26); top.SendToBack(); Controls.Add(next); next.BringToFront();
            if (old != null) { Controls.Remove(old); old.Dispose(); }
            AcceptButton = next.Next; CancelButton = next.Back; ResumeLayout(); var first = next.Controls.OfType<Field>().FirstOrDefault(); if (first != null) first.Input.Select(); else if (next.Next != null) next.Next.Select();
        }

        sealed class Bar : Seen
        {
            readonly int step; public Bar(int step) { this.step = step; Said = "Stipple Setup"; }
            protected override void Draw(Graphics g)
            {
                var size = Style.Dots(g, Style.Glyph("logo"), 0, Style.S(4), 2, Style.Text); Style.Caps(g, "Stipple Setup", size.Width + Style.S(14), Style.S(5), Style.Dim);
                if (step > 0) for (var i = 1; i <= 5; i++) using (var brush = new SolidBrush(i == step ? Style.Red : i < step ? Style.Text : Style.Off)) g.FillEllipse(brush, Width - Style.S((6 - i) * 18), Style.S(8), Style.S(8), Style.S(8));
            }
        }

        /// <summary>Does something slow beside the window, then goes on in the window.</summary>
        public void Slow(Action slow, Action done, Action<Exception> failed)
        {
            new Thread(() =>
            {
                Exception why = null; try { slow(); } catch (Exception e) { why = e; }
                try { BeginInvoke((Action)(() => { if (why == null) done(); else failed(why); })); } catch (InvalidOperationException) { }                       // the window is closed already
            }) { IsBackground = true }.Start();
        }
    }

    /// <summary>What happens when: all pages, and what their buttons do.</summary>
    sealed class Flow
    {
        readonly Window window; readonly Pc pc; readonly Work work; readonly string source; readonly Stipple.Places places = new Stipple.Places(Own.Text("places.txt")); readonly bool leaving;
        Facts facts; Published online; string offline = "", variant = ""; Place place; long wanted; readonly Answers answers = new Answers(); string password = ""; bool keySafe, saved; volatile bool stop;
        public Flow(Window window, Pc pc, string source, bool leaving) { this.window = window; this.pc = pc; this.source = source; this.leaving = leaving; work = new Work(pc); }

        // ---- looking around

        public void Look()
        {
            var page = new Page("HELLO", "Looking at your PC. This changes nothing."); page.Put(new Progress { Part = -1 }, 40, 196, 480, 14); page.Put(new Picture(), 470, 150, 620, 620); window.Show(page); offline = ""; online = null; place = null;
            window.Slow(See, Decide, Failed);
        }

        void See()
        {
            pc.Script("look", "", line => facts = Facts.Read<Facts>(line)); if (facts == null) throw new Trouble("Windows does not say which disks there are."); var real = pc is RealPc;
            if (real) { facts.Uefi = RealPc.Uefi; facts.Accepts = RealPc.Accepts; }
            variant = Think.Variant(facts); try { online = Download.Look(source, "stipple" + variant); } catch (Trouble t) { offline = t.Message; }
        }

        void Decide()
        {
            var here = facts.Uefi ? work.Where(facts) : Here.Nothing;
            if (leaving && work.Notes != null) Remove(here); else if (here == Here.Ready) Ready(); else if (here == Here.Installed) Both(); else if (here == Here.Broken) Half(); else Check();
        }

        long Size { get { return online == null ? 8 * Think.GB : online.size; } }

        void Check()
        {
            var all = Think.Check(facts, Size); if (online == null) all.Insert(0, new Verdict { Level = Level.Stop, Glyph = "cloud", Title = "The installer can't be downloaded", Text = offline });
            else if (facts.Uefi && work.Taken(facts)) all.Insert(0, new Verdict { Level = Level.Stop, Glyph = "logo", Title = "Another Linux is in the same place", Text = "Fedora or Bazzite is on this PC already. It and Stipple would overwrite each other's start files." });
            else if (all.All(v => v.Level != Level.Stop)) all.Add(new Verdict { Level = Level.Good, Glyph = "download", Title = "Download: " + Think.Size(online.size), Text = "From GitHub, and checked when it is here." + Already() });
            var blocked = all.Any(v => v.Level == Level.Stop); var page = new Page(blocked ? "NOT YET" : "GOOD TO GO", blocked ? "Something is in the way. Nothing was changed." : "Stipple fits next to Windows. Both stay, and at every start you choose one.", 1);
            var y = 188.0; var high = Math.Min(58, (430 - 8.0 * (all.Count - 1)) / all.Count);
            foreach (var v in all.OrderByDescending(v => v.Level)) { page.Put(new Row(v.Glyph, v.Title, v.Text) { Mark = v.Level == Level.Good ? "check" : v.Level == Level.Note ? "info" : "cross", MarkColor = v.Level == Level.Good ? Style.Good : v.Level == Level.Note ? Style.Warn : Style.RedHi }, 40, y, 920, high); y += high + 8; }
            if (!blocked) page.Next = page.Button("Next", "red", "arrow-right", Room); else page.Next = page.Button("Check again", "paper", "restart", Look);
            if (online != null) page.Button("Make a USB stick instead", "plain", "usb", () => Stick(false), true); window.Show(page);
        }

        /// <summary>A download that was stopped goes on where it was. The person may also delete it.</summary>
        string Already() { var store = Think.Store(facts, Size); var there = store == null || !Directory.Exists(Folder(store)) ? 0 : Download.There(Folder(store), online); return there < 50 * Think.MB ? "" : " " + Think.Size(there) + " of it are in " + Folder(store) + " already."; }

        // ---- the questions

        void Room()
        {
            var all = Think.Places(facts, Think.Store(facts, Size), Size); if (all.Count == 0) { Look(); return; }
            if (place == null) place = all[0]; else place = all.FirstOrDefault(p => p.Disk.guid == place.Disk.guid && p.Start == place.Start) ?? all[0];
            if (wanted < place.Least || wanted > place.Room) wanted = Math.Max(place.Least, Math.Min(500 * Think.GB, place.Room / 2 / (10 * Think.GB) * (10 * Think.GB)));
            var page = new Page("HOW MUCH ROOM?", "Stipple, its games and its files live here. Windows keeps the rest.", 2); var y = 184;
            if (all.Count > 1)
            {
                var wide = (920 - 12 * (Math.Min(all.Count, 3) - 1)) / Math.Min(all.Count, 3); var x = 40;
                foreach (var p in all.Take(3)) { var one = p; var card = page.Put(new Choice(p.From == null ? "plus" : p.Disk.system ? "windows" : "folder", p.Name, p.Disk.name + ", up to " + Think.Size(p.Room)) { Checked = p == place }, x, y, wide, 64); card.CheckedChanged += delegate { if (card.Checked && place != one) { place = one; window.BeginInvoke((Action)Room); } }; x += wide + 12; }
                y += 80;
            }
            var box = page.Put(new Box(), 40, y, 920, 300); page.Put(new Caps("Stipple gets"), 32, 28, 300, 18, box); var number = page.Put(new Number(), 32, 54, 500, 40, box); var note = page.Put(new Words("", 13.5, Style.Dim), 32, 104, 600, 22, box);
            long whole = place.Empty + (place.From == null ? 0 : place.From.size), files = place.From == null ? 0 : place.From.size - place.From.free;
            var share = page.Put(new Share { All = whole, Used = files, Least = place.Least, Most = place.Room }, 20, 142, 880, 58, box); var legend = page.Put(new Legend(), 32, 214, 860, 22, box); page.Put(new Words("Move the red point, or use the arrow keys. This can't be changed easily later.", 12.5, Style.Faint), 32, 252, 860, 20, box);
            Action show = () => { wanted = share.Given; var games = (wanted - 45 * Think.GB) / (90 * Think.GB); number.Say(Think.Size(wanted)); note.Change(games >= 2 ? "Enough for the system and about " + games + " big games." : games == 1 ? "Enough for the system and one big game." : "Enough for the system and some smaller games."); legend.Set(place.From == null ? null : "Files in " + (place.From.letter == "" ? "Windows" : place.From.letter + ":"), files, whole - files - wanted, wanted); };
            share.Changed += show; share.Given = wanted; show();
            var shut = Think.Shut(facts, Size, place); if (shut > 0) page.Put(new Row("lock", "BitLocker locks this drive, so there is only what Windows gives", "For up to " + Think.Size(shut) + ": turn “Device encryption” or BitLocker off in Windows' settings, wait until that is done, and open this again."), 40, y + 312, 920, 62);
            page.Next = page.Button("Next", "red", "arrow-right", You); page.Back = page.Button("Back", "plain", "", Check); window.Show(page); share.Select();
        }

        void You()
        {
            var land = "US"; try { land = RegionInfo.CurrentRegion.TwoLetterISORegionName; } catch (ArgumentException) { } var tongue = CultureInfo.CurrentUICulture; answers.language = places.Language(tongue.Name); answers.keyboard = places.Keyboard(RealPc.Keyboard); answers.timezone = places.Zone(TimeZoneInfo.Local.Id, land);
            var page = new Page("ABOUT YOU", "With this name and password you sign in to Stipple.", 3); var box = page.Put(new Box(), 40, 184, 920, 232);
            var full = page.Put(new Field("Your name"), 32, 28, 412, 86, box); var name = page.Put(new Field("Short name to sign in"), 476, 28, 412, 86, box); var first = page.Put(new Field("Password", true), 32, 126, 412, 86, box); var second = page.Put(new Field("The same password again", true), 476, 126, 412, 86, box);
            var own = answers.name != ""; full.Input.Text = answers.full != "" ? answers.full : RealPc.Person; name.Input.Text = own ? answers.name : places.Account(full.Input.Text); first.Input.Text = second.Input.Text = password;
            full.Input.TextChanged += delegate { if (!own) { name.Input.Text = places.Account(full.Input.Text); own = false; } }; name.Input.KeyPress += delegate { own = true; };
            page.Put(new Row("globe", "Language, keyboard and time come from Windows", tongue.NativeName + "  ·  " + answers.keyboard + "  ·  " + answers.timezone.Replace('_', ' ')), 40, 428, 920, 62);
            page.Put(new Row("info", "Keep this password in mind", "Nobody can look it up for you. It is stored on this PC only, and scrambled."), 40, 498, 920, 62);
            Action keep = () => { answers.full = full.Input.Text.Trim(); answers.name = own || name.Input.Text != "" ? name.Input.Text.Trim() : ""; password = first.Input.Text; };
            page.Next = page.Button("Next", "red", "arrow-right", () =>
            {
                keep(); name.Wrong = places.Wrong(answers.name); first.Wrong = password.Length < 6 ? "At least 6 characters. Longer is safer." : ""; second.Wrong = first.Wrong == "" && password != second.Input.Text ? "These two are not the same." : "";
                var bad = new[] { name, first, second }.FirstOrDefault(f => f.Wrong != ""); if (bad != null) { bad.Input.Focus(); return; }
                answers.password = Crypt.Scramble(password); Keys();
            });
            page.Back = page.Button("Back", "plain", "", () => { keep(); Room(); }); window.Show(page);
        }

        List<Part> Locked { get { return facts.disks.SelectMany(d => d.parts).Where(p => p.locked == 1 || p.locked == 2).ToList(); } }

        void Keys()
        {
            var all = Locked; if (all.Count == 0) { Sum(); return; }
            var page = new Page("KEEP THIS KEY", "BitLocker protects your drives. If Windows ever asks for a recovery key, these 48 digits are the only way in. Take a photo with your phone.", 4); var y = 200;
            foreach (var part in all.Take(3))
            {
                var box = page.Put(new Box(), 40, y, 920, 88); page.Put(new Glyph("key", 2, Style.Dim), 20, 20, 40, 48, box); page.Put(new Caps("Drive " + part.letter + ":" + (part.label == "" ? "" : " " + part.label)), 72, 20, 800, 18, box);
                page.Put(new Words(part.keys.Count > 0 ? part.keys[0] : "Windows has no recovery key for this drive. Search for “BitLocker” in Windows and back it up first.", part.keys.Count > 0 ? 17 : 13.5, null, false, part.keys.Count > 0), 72, 42, 830, 30, box); y += 100;
            }
            var safe = page.Put(new Tick("I have this key somewhere else, not only on this PC.") { Checked = keySafe }, 40, y + 8, 900, 40);
            page.Next = page.Button("Next", "red", "arrow-right", () => { keySafe = true; Sum(); }); page.Next.Enabled = keySafe; safe.CheckedChanged += delegate { page.Next.Enabled = safe.Checked; }; page.Back = page.Button("Back", "plain", "", You);
            page.Button("Save as a file", "plain", "download", () =>
            {
                using (var ask = new SaveFileDialog { FileName = "BitLocker keys.txt", Filter = "Text|*.txt", Title = "Best on a USB stick, not on this PC" })
                    if (ask.ShowDialog(window) == DialogResult.OK) File.WriteAllText(ask.FileName, "BitLocker recovery keys of this PC (" + Environment.MachineName + ")\r\n\r\n" + string.Join("\r\n", all.Select(p => "Drive " + p.letter + ":  " + string.Join(" or ", p.keys))) + "\r\n");
            }, true); window.Show(page); if (!keySafe) safe.Select();
        }

        void Sum()
        {
            var page = new Page("LAST LOOK", "This is what happens. Until step 2 nothing on this PC is changed, and everything can be undone.", 5); var from = place.From; var y = 190; var later = wanted > place.Now;
            foreach (var row in new[]
            {
                new Row("download", "1.  Download Stipple", Think.Size(Size) + ". You can go on using the PC. It takes as long as your internet needs."),
                from == null ? new Row("folder", "2.  Use the empty room", Think.Size(wanted) + " on " + place.Disk.name + ".") : new Row("windows", "2.  " + (from.letter == "" ? "Windows' drive" : "Drive " + from.letter + ":") + " gets smaller", "From " + Think.Size(from.size) + " to " + (later ? Think.Size(from.size - place.Give) + " now, and to " + Think.Size(from.size + place.Empty - wanted) + " after the restart, because Windows can't do all of it. No file is deleted." : Think.Size(from.size + place.Empty - wanted) + ". None of your files is deleted.")),
                new Row("package", "3.  Put the installer there", "In a small part of the new room. Stipple can use it later."),
                new Row("restart", "4.  Restart", (later ? "The rest of the room is made, and Stipple installs itself." : "Stipple installs itself.") + " After that the PC asks at every start: Stipple or Windows.")
            }) { page.Put(row, 40, y, 920, 66); y += 74; }
            var tick = page.Put(new Tick("My important files are also saved somewhere else. Changing the size of a drive almost always goes well, but a power cut at the wrong moment can damage it.") { Checked = saved }, 40, y + 14, 900, 56);
            page.Next = page.Button("Start", "red", "arrow-right", () => { saved = true; Begin(); }); page.Next.Enabled = saved; tick.CheckedChanged += delegate { page.Next.Enabled = tick.Checked; }; page.Back = page.Button("Back", "plain", "", () => { if (Locked.Count > 0) Keys(); else You(); }); window.Show(page); if (!saved) tick.Select();
        }

        // ---- the work

        /// <summary>A page with steps, one after the other. The first one is always the download.</summary>
        sealed class Steps
        {
            public readonly Page Page; readonly List<Row> rows = new List<Row>(); readonly Progress bar; readonly Words note; readonly Window window; int now = -1; DateTime last;
            public Steps(Window window, string heading, string text, params string[][] steps)
            {
                this.window = window; Page = new Page(heading, text); var y = 184; foreach (var s in steps) { rows.Add(Page.Put(new Row(s[0], s[1], s[2]), 40, y, 920, 62)); y += 70; }
                bar = Page.Put(new Progress { Part = -1 }, 40, y + 22, 920, 14); note = Page.Put(new Words("", 13, Style.Dim), 40, y + 48, 920, 22);
            }
            /// <summary>From any thread. part below 0: nobody knows how long.</summary>
            public void At(int step, double part, string words)
            {
                var time = DateTime.UtcNow; if (step == now && (time - last).TotalMilliseconds < 120 && part < 1) return; last = time; now = step;
                try { window.BeginInvoke((Action)(() => { if (bar.IsDisposed) return; for (var i = 0; i < rows.Count; i++) { rows[i].Mark = i < step ? "check" : i == step ? "arrow-right" : ""; rows[i].MarkColor = i < step ? Style.Good : Style.Red; rows[i].Invalidate(); } bar.Part = part; note.Change(words); })); } catch (InvalidOperationException) { }
            }
        }

        static string Folder(Part store) { return Path.Combine(store.letter + @":\", "Stipple Setup"); }

        /// <summary>The download, for the dual boot and for the stick.</summary>
        List<string> Load(Steps steps, Part store)
        {
            var folder = pc is RealPc ? RealPc.Closed(Folder(store)) : Folder(store); var load = new Download(source, folder) { Stop = () => stop }; var begin = DateTime.UtcNow; var before = Download.There(folder, online);
            load.Progress = (n, gone) =>
            {
                var seconds = (DateTime.UtcNow - begin).TotalSeconds; var speed = seconds > 5 ? (n - before) / seconds : 0; var left = speed > 10000 ? (online.size - n) / speed / 60 : -1;
                steps.At(0, (double)n / online.size, gone ? "The connection is gone. Trying again…" : Think.Size(n) + " of " + Think.Size(online.size) + (left < 0 ? "" : left < 1.5 ? ", about a minute left" : left < 90 ? ", about " + Math.Round(left) + " minutes left" : ", about " + Math.Round(left / 60) + " hours left"));
            };
            return load.Get(online);
        }

        /// <summary>Something after the real work is done: when it fails, that is no reason to call the whole thing broken.</summary>
        void Nice(Action extra) { try { extra(); } catch (Exception e) { pc.Log("left out: " + e); } }

        void Begin()
        {
            var steps = new Steps(window, "WORKING", "You can go on using the PC during the download. After that, please leave it alone for a few minutes.", new[] { "download", "Download Stipple", "It goes on where it was when the connection breaks." }, new[] { "windows", "Make room", "Windows does this itself. It can take some minutes." }, new[] { "package", "Put the installer there", "" }, new[] { "bolt", "Prepare the start", "" });
            stop = false; var changing = false; window.MayClose = () => { if (!changing) { stop = true; return true; } return false; }; var back = steps.Page.Button("Stop", "plain", "", () => { stop = true; }); window.Show(steps.Page); var store = Think.Store(facts, Size);
            window.Slow(() =>
            {
                if (pc is RealPc) RealPc.Awake(true);
                var files = Load(steps, store); if (stop) throw new OperationCanceledException();
                changing = true; window.BeginInvoke((Action)(() => back.Enabled = false)); steps.At(1, -1, "Looking at the disk once more…");
                // the download made a drive fuller: count again
                pc.Script("look", "", line => facts = Facts.Read<Facts>(line)); var now = Think.Places(facts, store, Size, true).FirstOrDefault(p => p.Disk.guid == place.Disk.guid && (p.From == null ? place.From == null : place.From != null && p.From.guid == place.From.guid)); if (now == null) throw new Trouble("There is not enough room any more. Nothing was changed.");
                work.Progress = (step, part) => steps.At(step + 1, step == 1 ? part : -1, step == 0 ? "Windows makes room. This can take some minutes…" : step == 1 ? Math.Round(part * 100) + " %" : "Almost done…");
                work.Prepare(facts, now, wanted, answers, files); if (pc is RealPc) Nice(RealPc.Stay); Nice(() => Directory.Delete(Folder(store), true));
                Nice(() => pc.Script("look", "", line => facts = Facts.Read<Facts>(line)));             // how it is now, for the last page and for the way back
            }, () => { Free(); password = ""; Ready(); }, e => { Free(); if (e is OperationCanceledException) Check(); else Failed(e); });
        }

        void Free() { if (pc is RealPc) RealPc.Awake(false); window.MayClose = () => true; }

        void Ready()
        {
            var no = work.Complaint(facts); if (no != "") { Not(no); return; }
            var page = new Page("READY", "With the next restart, Stipple " + (work.Rest(facts) > 0 ? "makes the rest of its room and installs itself. You see how far it is." : "installs itself and asks nothing.") + " After that, the PC may restart by itself once or twice more.");
            // the blue screen comes with Secure Boot and without it. Once the PC knows the key, Secure Boot can be turned on at any time
            var box = page.Put(new Box(), 40, 184, 920, 274); page.Put(new Caps("Take a photo of this page"), 32, 26, 500, 18, box); page.Put(new Words("Once, a blue screen asks whether you trust Stipple. It speaks English and waits for you. Choose these, one after the other.", 13.5, Style.Dim), 32, 50, 850, 22, box); var n = 0;
            foreach (var step in new[] { "Enroll MOK", "Continue", "Yes", "universalblue", "Reboot" }) { int column = n % 3, line = n / 3; page.Put(new Numbered(n + 1, step, n == 3 ? "type this password, it stays invisible" : "arrow keys, then Enter"), 32 + column * 288, 92 + line * 84, 276, 74, box); n++; }
            page.Put(new Row("windows", "If Windows starts instead", "Open “Stipple” in the start menu again, or press F8, F11 or F12 right after switching on and choose “Install Stipple OS”."), 40, 470, 920, 62);
            page.Put(new Row("monitor", "If nothing changes on the screen for 20 minutes (before that, it may still be installing)", "Switch the PC off and on. In Windows, open “Stipple” again and restart. Then choose the line with “simple picture”."), 40, 540, 920, 62);
            page.Next = page.Button("Restart and install", "red", "restart", () => Then(work.Install)); page.Button("Later", "plain", "", window.Close); page.Button("Undo everything", "plain", "undo", () => Remove(Here.Ready), true); window.Show(page);
        }

        /// <summary>The installer went back to Windows, because it could not make the rest of the room and there was too little without it.</summary>
        void Not(string why)
        {
            var page = new Page("NO ROOM YET", "The installer could not make the rest of the room, so it stopped. Your files are where they were."); page.Put(new Row("info", "It said", why), 40, 196, 920, 66);
            page.Next = page.Button("Restart and try again", "red", "restart", () => Then(work.Install)); page.Button("Later", "plain", "", window.Close); page.Button("Undo everything", "plain", "undo", () => Remove(Here.Ready), true); window.Show(page);
        }

        void Then(Action act) { window.Slow(act, delegate { }, Failed); }

        // ---- both are here

        void Both()
        {
            var page = new Page("BOTH ARE HERE", "Stipple and Windows share this PC."); var asks = false; try { asks = work.Asks(facts); } catch (Trouble) { }
            var left = page.Put(new Box { BackColor = Style.Paper }, 40, 184, 454, 190); page.Put(new Glyph("windows", 3, Style.Ink), 28, 24, 44, 44, left); page.Put(new Words("Windows", 22, Style.Ink, true), 28, 80, 380, 34, left); page.Put(new Words("Running now", 13.5, Style.InkDim), 28, 134, 380, 22, left);
            var other = page.Put(new Box(), 506, 184, 454, 190); page.Put(new Glyph("logo", 3, Style.Text), 28, 24, 44, 44, other); page.Put(new Words("Stipple", 22, null, true), 28, 80, 380, 34, other); var go = new Press("Restart into Stipple", "red", "restart"); page.Put(go, 28, 126, go.Wide() / Style.Scale, 38, other); go.Click += delegate { Then(() => work.Switch(facts)); };
            var box = page.Put(new Box(), 40, 386, 920, 118); page.Put(new Caps("When the PC starts"), 32, 24, 500, 18, box); var ask = page.Put(new Tick("Ask which system to start") { Checked = asks }, 32, 52, 850, 40, box);
            page.Put(new Words("Updates of Windows sometimes turn this off. Then turn it on again here.", 12.5, Style.Dim), 40, 516, 900, 22);
            ask.Click += delegate { var yes = ask.Checked; window.Slow(() => work.Ask(facts, yes), delegate { }, Failed); }; page.Button("Close", "plain", "", window.Close); if (work.Notes != null) page.Button("Remove Stipple", "plain", "trash", () => Remove(Here.Installed), true); page.Next = go; window.Show(page);
        }

        void Remove(Here here)
        {
            var room = Think.Size(work.Made(facts)); var whole = here == Here.Installed || work.Lives(facts); var page = new Page(whole ? "REMOVE STIPPLE?" : "TAKE IT BACK?", whole ? "Windows gets its room back, and the PC starts only Windows again." : "The installer goes away, and Windows gets its room back.");
            if (whole) { page.Put(new Row("trash", "Everything in Stipple is deleted", "Its games, its files and its settings. Copy what you want to keep first."), 40, 184, 920, 66); page.Put(new Row("windows", room + " go back to Windows", "Your files in Windows stay as they are."), 40, 258, 920, 66); } else page.Put(new Row("windows", room + " go back to Windows", "Your files in Windows stay as they are."), 40, 184, 920, 66);
            page.Next = page.Button(whole ? "Remove Stipple" : "Undo everything", "red", whole ? "trash" : "undo", () =>
            {
                var steps = new Steps(window, "WORKING", "Please leave the PC alone for a moment.", new[] { "undo", whole ? "Remove Stipple" : "Remove the installer", "And give the room back to Windows." }); window.MayClose = () => false; window.Show(steps.Page); steps.At(0, -1, "");
                window.Slow(() => { pc.Script("look", "", line => facts = Facts.Read<Facts>(line)); work.Remove(facts); if (pc is RealPc) RealPc.Leave(); }, () => { Free(); Done(whole ? "GOODBYE" : "AS BEFORE", whole ? "Stipple is gone. Windows has its room back." : "The installer is gone. Windows has its room back."); }, e => { Free(); Failed(e); });
            }); if (whole) page.Next.Enabled = false; page.Back = page.Button("Back", "plain", "", Decide2);
            if (whole) { var sure = page.Put(new Tick("Yes, delete everything in Stipple."), 40, 344, 900, 40); sure.CheckedChanged += delegate { page.Next.Enabled = sure.Checked; }; } window.Show(page);
        }
        void Decide2() { if (leaving) window.Close(); else Decide(); }

        void Half()
        {
            var page = new Page("HALF DONE", "Something was begun and never finished. Maybe the PC was switched off, or the installation was stopped."); page.Put(new Row("undo", "Clean up first", "This removes what is half there, and Windows gets its room back. After that you can start again."), 40, 196, 920, 66);
            page.Next = page.Button("Clean up", "red", "undo", () => Remove(Here.Broken)); page.Back = page.Button("Close", "plain", "", window.Close); if (File.Exists(RealPc.LogFile)) page.Button("Show the log", "plain", "terminal", Log, true); window.Show(page);
        }

        void Done(string heading, string text) { var page = new Page(heading, text); page.Put(new Picture(), 470, 150, 620, 620); page.Next = page.Button("Close", "paper", "", window.Close); window.Show(page); }
        static void Log() { System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo("notepad.exe", "\"" + RealPc.LogFile + "\"") { UseShellExecute = false }); }

        void Failed(Exception e)
        {
            pc.Log("failed: " + e); var page = new Page("THAT DID NOT WORK", ""); var words = new Words(e is Trouble ? e.Message : "Something unexpected happened: " + e.Message, 15); page.Put(words, 40, 144, 860, 400); page.Next = page.Button("Check again", "paper", "restart", Look); page.Button("Close", "plain", "", window.Close);
            if (File.Exists(RealPc.LogFile)) page.Button("Show the log", "plain", "terminal", Log, true); window.Show(page);
        }

        // ---- a USB stick

        void Stick(bool again)
        {
            if (again) { var wait = new Page("A USB STICK", "Looking for sticks…"); wait.Put(new Progress { Part = -1 }, 40, 196, 480, 14); window.Show(wait); window.Slow(See, () => Stick(false), Failed); return; }
            var need = Think.Installer(Size) + 200 * Think.MB; var all = facts.disks.Where(d => d.bus.Equals("USB", StringComparison.OrdinalIgnoreCase) && !d.system && d.size > need).ToList(); var page = new Page("A USB STICK", all.Count == 0 ? "Plug in a stick with at least " + Think.Size(Math.Max(need, 15 * Think.GB)) + ", then look again." : "To install Stipple on another PC, or on a whole disk. Which stick?"); Disk stick = null; var y = 184; Tick sure = null;
            foreach (var disk in all.Take(4)) { var one = disk; var names = string.Join(", ", disk.parts.Where(p => p.letter != "").Select(p => (p.label == "" ? "Drive" : p.label) + " (" + p.letter + ":)")); var card = page.Put(new Choice("usb", disk.name + ", " + Think.Size(disk.size), names == "" ? "Empty" : names), 40, y, 920, 64); card.CheckedChanged += delegate { if (card.Checked) stick = one; page.Next.Enabled = sure.Checked && stick != null; }; y += 72; }
            if (all.Count > 0) { sure = page.Put(new Tick("Delete everything on this stick."), 40, y + 10, 900, 40); page.Next = page.Button("Make the stick", "red", "usb", () => Write(stick)); page.Next.Enabled = false; sure.CheckedChanged += delegate { page.Next.Enabled = sure.Checked && stick != null; }; }
            var look = page.Button("Look again", all.Count == 0 ? "paper" : "plain", "restart", () => Stick(true)); if (all.Count == 0) page.Next = look; page.Back = page.Button("Back", "plain", "", Check); window.Show(page);
        }

        void Write(Disk stick)
        {
            var store = Think.Store(facts, Size); if (store == null) { Failed(new Trouble("There is not enough room for the download on this PC.")); return; }
            var steps = new Steps(window, "WORKING", "You can go on using the PC. Leave the stick where it is.", new[] { "download", "Download Stipple", "It goes on where it was when the connection breaks." }, new[] { "usb", "Erase the stick", "" }, new[] { "package", "Copy the installer", "" }); stop = false; var changing = false; window.MayClose = () => { if (!changing) { stop = true; return true; } return false; }; var back = steps.Page.Button("Stop", "plain", "", () => { stop = true; }); window.Show(steps.Page);
            window.Slow(() =>
            {
                if (pc is RealPc) RealPc.Awake(true); var files = Load(steps, store); if (stop) throw new OperationCanceledException(); changing = true; window.BeginInvoke((Action)(() => back.Enabled = false));
                work.Progress = (step, part) => steps.At(Math.Min(step, 1) + 1, step == 0 ? -1 : part, step == 0 ? "Erasing…" : Math.Round(part * 100) + " %"); work.Stick(stick, files); Nice(() => Directory.Delete(Folder(store), true));
            }, () => { Free(); Done("THE STICK IS DONE", "Plug it into the other PC. Switch that on, press F8, F11, F12 or Esc right away, and choose the stick."); }, e => { Free(); if (e is OperationCanceledException) Stick(false); else Failed(e); });
        }
    }

    /// <summary>A size in big dots.</summary>
    sealed class Number : Seen { string text = ""; public void Say(string t) { text = t; Said = t; Invalidate(); } protected override void Draw(Graphics g) { Style.Dots(g, Style.Spell(text), 0, 0, 5, Style.Text); } }

    /// <summary>What the colours of the dots mean.</summary>
    sealed class Legend : Seen
    {
        KeyValuePair<string, long>[] all = new KeyValuePair<string, long>[0];
        public void Set(string files, long used, long free, long mine) { all = (files == null ? new KeyValuePair<string, long>[0] : new[] { new KeyValuePair<string, long>(files, used), new KeyValuePair<string, long>("Free for Windows", Math.Max(0, free)) }).Concat(new[] { new KeyValuePair<string, long>("Stipple", mine) }).ToArray(); Said = string.Join(", ", all.Select(p => p.Key + " " + Think.Size(p.Value))); Invalidate(); }
        protected override void Draw(Graphics g)
        {
            float x = 0; foreach (var pair in all) { using (var brush = new SolidBrush(pair.Key == "Stipple" ? Style.Text : pair.Key.StartsWith("Free") ? Color.FromArgb(0x3a, 0x3a, 0x3f) : Style.Dim)) g.FillEllipse(brush, x, Style.S(6), Style.S(9), Style.S(9)); x += Style.S(17); foreach (var part in new[] { new { t = pair.Key, c = Style.Text }, new { t = Think.Size(pair.Value), c = Style.Dim } }) { Style.Write(g, part.t, Style.Sans(12.5), part.c, new RectangleF(x, Style.S(2), 1000, 100)); x += Style.Measure(part.t, Style.Sans(12.5)).Width + Style.S(8); } x += Style.S(18); }
        }
    }

    /// <summary>One of the numbered steps on the blue screen.</summary>
    sealed class Numbered : Seen
    {
        readonly int number; readonly string title, text; public Numbered(int number, string title, string text) { this.number = number; this.title = title; this.text = text; Said = number + ". " + title + ", " + text; }
        protected override void Draw(Graphics g) { Style.Fill(g, new RectangleF(0, 0, Width, Height), 14, Style.CardHi); Style.Dots(g, Style.Spell(number.ToString()), Style.S(18), Style.S(26), 3, Style.Red); Style.Write(g, title, title.StartsWith("uni") ? Style.Mono(14.5) : Style.Bold(14), Style.Text, new RectangleF(Style.S(52), Style.S(17), Width - Style.S(56), 100)); Style.Write(g, text, Style.Sans(12), Style.Dim, new RectangleF(Style.S(52), Style.S(39), Width - Style.S(56), 100)); }
    }
}
