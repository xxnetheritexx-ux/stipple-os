using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Windows.Forms;

namespace Stipple
{
    /// <summary>The files inside this program.</summary>
    static class Own
    {
        public static byte[] Bytes(string name)
        {
            using (var from = Assembly.GetExecutingAssembly().GetManifestResourceStream(name)) using (var to = new MemoryStream()) { if (from == null) throw new FileNotFoundException(name); from.CopyTo(to); return to.ToArray(); }
        }
        public static string Text(string name) { return Encoding.UTF8.GetString(Bytes(name)).TrimStart('\ufeff'); }
    }

    /// <summary>Colours, fonts and dot letters: the same ones that Stipple uses (kit/Theme.qml, kit/Glyphs.js).</summary>
    static class Style
    {
        static Color Rgb(int c) { return Color.FromArgb(255, c >> 16, c >> 8 & 255, c & 255); }
        public static readonly Color Bg = Rgb(0), Card = Rgb(0x161618), CardHi = Rgb(0x212124), CardPress = Rgb(0x2b2b2f), Over = Rgb(0x303035), Line = Rgb(0x28282c), Text = Rgb(0xf2f1ee), Dim = Rgb(0x96959a), Faint = Rgb(0x57565c), Off = Rgb(0x2c2c30),
            Red = Rgb(0xe01b24), RedHi = Rgb(0xf23a42), Paper = Rgb(0xeceae5), PaperHi = Rgb(0xffffff), Ink = Rgb(0x0b0b0c), InkDim = Rgb(0x6a6863), Good = Rgb(0x8fd19e), Warn = Rgb(0xf2b84b);
        /// <summary>From our measures (96 dots per inch) to this screen's.</summary>
        public static float Scale = 1;
        public static int S(double n) { return (int)Math.Round(n * Scale); }

        /// <summary>Every font in a collection of its own: Windows has its own idea of which ones belong together, and what they are called then.</summary>
        static readonly Dictionary<string, PrivateFontCollection> fonts = new Dictionary<string, PrivateFontCollection>();
        static readonly Dictionary<string, Font> made = new Dictionary<string, Font>();
        static readonly Dictionary<string, string[]> letters = new Dictionary<string, string[]>(), glyphs = new Dictionary<string, string[]>();
        [DllImport("gdi32.dll")] static extern IntPtr AddFontMemResourceEx(IntPtr data, uint size, IntPtr zero, out uint count);

        public static void Load()
        {
            foreach (var name in new[] { "sans", "sans-bold", "mono" })
            {
                var data = Own.Bytes(name + ".ttf"); var memory = Marshal.AllocCoTaskMem(data.Length); Marshal.Copy(data, 0, memory, data.Length);        // Windows reads it for as long as the program runs
                uint count; AddFontMemResourceEx(memory, (uint)data.Length, IntPtr.Zero, out count); fonts[name] = new PrivateFontCollection(); fonts[name].AddMemoryFont(memory, data.Length);
            }
            foreach (var line in Own.Text("dots.txt").Split('\n').Select(l => l.TrimEnd('\r').Split('\t')).Where(l => l.Length == 3)) (line[0] == "F" ? letters : glyphs)[line[1]] = line[2].Split('/');
        }

        static Font Get(string name, double size)
        {
            Font font; var key = name + size; if (made.TryGetValue(key, out font)) return font;
            var own = fonts[name].Families.FirstOrDefault(); var bold = name.EndsWith("bold"); var style = own == null ? bold ? FontStyle.Bold : FontStyle.Regular : new[] { FontStyle.Regular, FontStyle.Bold, FontStyle.Italic }.FirstOrDefault(own.IsStyleAvailable);
            return made[key] = own != null ? new Font(own, (float)(size * Scale), style, GraphicsUnit.Pixel) : new Font("Segoe UI", (float)(size * Scale), style, GraphicsUnit.Pixel);
        }
        public static Font Sans(double size) { return Get("sans", size); }
        public static Font Bold(double size) { return Get("sans-bold", size); }
        public static Font Mono(double size) { return Get("mono", size); }
#if LAB
        /// <summary>For the practice's report.</summary>
        public static string Fonts { get { return string.Join(", ", fonts.Select(f => f.Key + ": " + string.Join(" and ", f.Value.Families.Select(o => o.Name + " " + string.Join("/", new[] { FontStyle.Regular, FontStyle.Bold }.Where(o.IsStyleAvailable)))))); } }
#endif

        static StringFormat Format(bool wrap, StringAlignment across, StringAlignment down) { return new StringFormat(StringFormat.GenericTypographic) { FormatFlags = StringFormatFlags.NoClip | (wrap ? 0 : StringFormatFlags.NoWrap), Trimming = wrap ? StringTrimming.Word : StringTrimming.EllipsisCharacter, Alignment = across, LineAlignment = down }; }
        public static SizeF Measure(string text, Font font, float width = 100000) { using (var b = new Bitmap(1, 1)) using (var g = Graphics.FromImage(b)) using (var f = Format(width < 100000, StringAlignment.Near, StringAlignment.Near)) { g.TextRenderingHint = TextRenderingHint.AntiAlias; var size = g.MeasureString(text, font, new SizeF(width, 100000), f); return new SizeF((float)Math.Ceiling(size.Width) + 1, (float)Math.Ceiling(size.Height)); } }
        public static void Write(Graphics g, string text, Font font, Color color, RectangleF where, bool wrap = false, StringAlignment across = StringAlignment.Near, StringAlignment down = StringAlignment.Near) { using (var brush = new SolidBrush(color)) using (var f = Format(wrap, across, down)) g.DrawString(text, font, brush, where, f); }

        /// <summary>Small wide capitals.</summary>
        public static float Caps(Graphics g, string text, float x, float y, Color color, double size = 10.5)
        {
            var font = Mono(size); var step = Measure("M", font).Width - 1 + (float)(1.1 * Scale);
            foreach (var c in text.ToUpperInvariant()) { if (c != ' ') Write(g, c.ToString(), font, color, new RectangleF(x, y, step * 3, 100)); x += step; }
            return x;
        }

        public static string[] Spell(string text)
        {
            var rows = Enumerable.Repeat("", 7).ToArray(); var first = true;
            foreach (var c in text.ToUpperInvariant()) { string[] shape; if (c == ' ') shape = Enumerable.Repeat("...", 7).ToArray(); else if (!letters.TryGetValue(c.ToString(), out shape)) shape = letters["?"]; for (var r = 0; r < 7; r++) rows[r] += (first ? "" : ".") + shape[r]; first = false; }
            return rows;
        }
        public static string[] Glyph(string name) { string[] found; return glyphs.TryGetValue(name ?? "", out found) ? found : new string[0]; }

        /// <summary>"#" is a dot, "r" a red one, "o" a weak one. Whole pixels, or the dots get uneven.</summary>
        public static SizeF Dots(Graphics g, string[] rows, float x, float y, double pitch, Color color, bool draw = true)
        {
            if (rows.Length == 0) return SizeF.Empty;
            var step = Math.Max(1f, (float)Math.Round(pitch * Scale)); var dot = step * .8f; x = (float)Math.Round(x); y = (float)Math.Round(y);
            if (draw) using (Brush on = new SolidBrush(color), red = new SolidBrush(Red), weak = new SolidBrush(Color.FromArgb(115, color)))
                for (var r = 0; r < rows.Length; r++) for (var c = 0; c < rows[r].Length; c++)
                {
                    var kind = rows[r][c]; if (kind == '.') continue; var brush = kind == 'r' ? red : kind == 'o' ? weak : on;
                    if (step < 2) g.FillRectangle(brush, x + c * step, y + r * step, step, step); else g.FillEllipse(brush, x + c * step, y + r * step, dot, dot);
                }
            return new SizeF(rows[0].Length * step - (step - dot), rows.Length * step - (step - dot));
        }
        public static void Middle(Graphics g, string[] rows, RectangleF where, double pitch, Color color) { var size = Dots(g, rows, 0, 0, pitch, color, false); Dots(g, rows, where.X + (where.Width - size.Width) / 2, where.Y + (where.Height - size.Height) / 2, pitch, color); }

        public static GraphicsPath Round(RectangleF r, float radius)
        {
            var d = Math.Min(radius * 2, Math.Min(r.Width, r.Height)); var path = new GraphicsPath(); if (d <= 0) { path.AddRectangle(r); return path; }
            path.AddArc(r.X, r.Y, d, d, 180, 90); path.AddArc(r.Right - d, r.Y, d, d, 270, 90); path.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90); path.AddArc(r.X, r.Bottom - d, d, d, 90, 90); path.CloseFigure(); return path;
        }
        public static void Fill(Graphics g, RectangleF r, double radius, Color color) { using (var path = Round(r, (float)(radius * Scale))) using (var brush = new SolidBrush(color)) g.FillPath(brush, path); }
        public static void Edge(Graphics g, RectangleF r, double radius, Color color, double width = 1.5) { var w = (float)(width * Scale); r.Inflate(-w / 2, -w / 2); using (var path = Round(r, (float)(radius * Scale))) using (var pen = new Pen(color, w)) g.DrawPath(pen, path); }
        public static void Ready(Graphics g) { g.SmoothingMode = SmoothingMode.AntiAlias; g.PixelOffsetMode = PixelOffsetMode.HighQuality; g.TextRenderingHint = TextRenderingHint.AntiAlias; g.InterpolationMode = InterpolationMode.HighQualityBicubic; }
    }

    /// <summary>Something that is only looked at.</summary>
    abstract class Seen : Control
    {
        /// <summary>What a screen reader says. Some look for the one, some for the other.</summary>
        protected string Said { set { AccessibleName = value; Text = value; } }
        protected Seen() { SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true); SetStyle(ControlStyles.Selectable, false); TabStop = false; AccessibleRole = AccessibleRole.StaticText; }
        protected override void OnPaintBackground(PaintEventArgs e) { }
        protected override void OnPaint(PaintEventArgs e) { e.Graphics.Clear(Parent == null ? Style.Bg : Parent.BackColor); Style.Ready(e.Graphics); Draw(e.Graphics); }
        protected abstract void Draw(Graphics g);
    }

    sealed class Words : Seen
    {
        string text; readonly Font font; Color color;
        public Words(string text, double size = 13.5, Color? color = null, bool bold = false, bool mono = false) { this.text = text; font = mono ? Style.Mono(size) : bold ? Style.Bold(size) : Style.Sans(size); this.color = color ?? Style.Text; Said = text; }
        public void Change(string t) { if (text == t) return; text = t; Said = t; Invalidate(); }
        protected override void Draw(Graphics g) { Style.Write(g, text, font, color, new RectangleF(0, 0, Width, Height + 100), true); }
    }

    sealed class Heading : Seen
    {
        readonly string text; readonly double pitch;
        public Heading(string text, double pitch = 5) { this.text = text; this.pitch = pitch; Said = text; AccessibleRole = AccessibleRole.TitleBar; }
        protected override void Draw(Graphics g) { Style.Dots(g, Style.Spell(text), 0, 0, pitch, Style.Text); }
    }

    sealed class Caps : Seen { readonly string text; public Caps(string text) { this.text = text; Said = text; } protected override void Draw(Graphics g) { Style.Caps(g, text, 0, 0, Style.Dim); } }

    sealed class Glyph : Seen { readonly string name; readonly double pitch; readonly Color color; public Glyph(string name, double pitch, Color color) { this.name = name; this.pitch = pitch; this.color = color; AccessibleRole = AccessibleRole.Graphic; } protected override void Draw(Graphics g) { Style.Middle(g, Style.Glyph(name), new RectangleF(0, 0, Width, Height), pitch, color); } }

    sealed class Picture : Seen
    {
        static Image image; public Picture() { if (image == null) image = Image.FromStream(new MemoryStream(Own.Bytes("planet.png"))); AccessibleRole = AccessibleRole.Graphic; }
        protected override void Draw(Graphics g) { g.DrawImage(image, 0, 0, Width, Width * image.Height / image.Width); }
    }

    /// <summary>A rounded box with other things inside.</summary>
    class Box : Panel
    {
        public Box() { SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true); BackColor = Style.Card; }
        protected override void OnPaintBackground(PaintEventArgs e) { e.Graphics.Clear(Parent == null ? Style.Bg : Parent.BackColor); Style.Ready(e.Graphics); Style.Fill(e.Graphics, new RectangleF(0, 0, Width, Height), 20, BackColor); }
        protected override void OnPaint(PaintEventArgs e) { }
    }

    /// <summary>One result of the check, or one step: picture, title, text, and a mark at the end.</summary>
    sealed class Row : Seen
    {
        readonly string glyph, title, text; public string Mark = ""; public Color MarkColor = Style.Good; public string End = "";
        public Row(string glyph, string title, string text) { this.glyph = glyph; this.title = title; this.text = text; Said = title + ". " + text; }
        protected override void Draw(Graphics g)
        {
            Style.Fill(g, new RectangleF(0, 0, Width, Height), 16, Style.Card); float left = Style.S(68), stop = Style.S(Mark == "" && End == "" ? 24 : End == "" ? 56 : 130), h = Height;
            Style.Middle(g, Style.Glyph(glyph), new RectangleF(0, 0, Style.S(68), h), 2, Style.Dim);
            float a = Style.S(19), b = Style.S(17), top = (h - a - (text == "" ? 0 : b)) / 2;
            Style.Write(g, title, Style.Bold(13.5), Style.Text, new RectangleF(left, top, Width - left - stop, a)); if (text != "") Style.Write(g, text, Style.Sans(12.5), Style.Dim, new RectangleF(left, top + a, Width - left - stop, b + 2));
            if (Mark != "") Style.Middle(g, Style.Glyph(Mark), new RectangleF(Width - Style.S(56), 0, Style.S(56), h), 2, MarkColor);
            if (End != "") Style.Write(g, End, Style.Mono(12), Style.Text, new RectangleF(Width - Style.S(130), 0, Style.S(110), h), false, StringAlignment.Far, StringAlignment.Center);
        }
    }

    /// <summary>A round button. Kinds: plain, paper (white), red.</summary>
    sealed class Press : Button
    {
        readonly string glyph, kind; bool over, down;
        public Press(string text, string kind = "plain", string glyph = "") { Text = text; this.kind = kind; this.glyph = glyph; SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true); FlatStyle = FlatStyle.Flat; FlatAppearance.BorderSize = 0; Cursor = Cursors.Hand; AccessibleName = text; }
        const int size = 13;
        public int Wide() { var icon = glyph == "" ? 0 : Style.Dots(null, Style.Glyph(glyph), 0, 0, size / 8.0, Color.Black, false).Width + Style.S(size * .65); return (int)(icon + Style.Measure(Text, Style.Bold(size)).Width + Style.S(size * 2.6)); }
        protected override void OnMouseEnter(EventArgs e) { over = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { over = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnMouseDown(MouseEventArgs e) { down = true; Invalidate(); base.OnMouseDown(e); }
        protected override void OnMouseUp(MouseEventArgs e) { down = false; Invalidate(); base.OnMouseUp(e); }
        protected override void OnEnabledChanged(EventArgs e) { Invalidate(); base.OnEnabledChanged(e); }
        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics; g.Clear(Parent == null ? Style.Bg : Parent.BackColor); Style.Ready(g); var all = new RectangleF(0, 0, Width, Height);
            var fill = kind == "red" ? (over ? Style.RedHi : Style.Red) : kind == "paper" ? (over ? Style.PaperHi : Style.Paper) : down ? Style.CardPress : over ? Style.Over : Style.CardHi; var ink = kind == "paper" ? Style.Ink : Style.Text;
            if (!Enabled) { fill = Style.Card; ink = Style.Faint; }
            Style.Fill(g, all, Height, fill); if (Focused && ShowFocusCues) Style.Edge(g, all, Height, kind == "plain" ? Style.Red : Style.Text, 2);
            var icon = Style.Glyph(glyph); float wide = icon.Length == 0 ? 0 : Style.Dots(g, icon, 0, 0, size / 8.0, ink, false).Width + Style.S(size * .65), text = Style.Measure(Text, Style.Bold(size)).Width, x = (Width - wide - text) / 2;
            if (icon.Length > 0) { var tall = Style.Dots(g, icon, 0, 0, size / 8.0, ink, false).Height; Style.Dots(g, icon, x, (Height - tall) / 2, size / 8.0, ink); }
            Style.Write(g, Text, Style.Bold(size), ink, new RectangleF(x + wide, 0, text + 10, Height), false, StringAlignment.Near, StringAlignment.Center);
        }
    }

    /// <summary>A switch with its words. Words may run over several lines.</summary>
    sealed class Tick : CheckBox
    {
        public Tick(string text) { Text = text; SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true); Cursor = Cursors.Hand; AutoSize = false; AccessibleName = text; }
        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics; g.Clear(Parent == null ? Style.Bg : Parent.BackColor); Style.Ready(g); float w = Style.S(44), h = Style.S(24), y = (Height - h) / 2f; var r = new RectangleF(0, y, w, h);
            Style.Fill(g, r, 30, Checked ? Style.Paper : Style.CardHi); if (!Checked) Style.Edge(g, r, 30, Style.Faint, 1); if (Focused && ShowFocusCues) Style.Edge(g, r, 30, Style.Red, 2);
            float d = Style.S(16), pad = Style.S(4); using (var brush = new SolidBrush(Checked ? Style.Red : Style.Dim)) g.FillEllipse(brush, Checked ? w - d - pad : pad, y + pad, d, d);
            Style.Write(g, Text, Style.Sans(13.5), Enabled ? Style.Text : Style.Faint, new RectangleF(w + Style.S(14), 0, Width - w - Style.S(14), Height), true, StringAlignment.Near, StringAlignment.Center);
        }
    }

    /// <summary>One of several cards to choose from.</summary>
    sealed class Choice : RadioButton
    {
        readonly string glyph, more;
        public Choice(string glyph, string text, string more) { Text = text; this.glyph = glyph; this.more = more; SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true); Cursor = Cursors.Hand; AutoSize = false; AccessibleName = text + ". " + more; }
        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics; g.Clear(Parent == null ? Style.Bg : Parent.BackColor); Style.Ready(g); var all = new RectangleF(0, 0, Width, Height); float left = Style.S(62), a = Style.S(19), b = Style.S(17), top = (Height - a - b) / 2f;
            Style.Fill(g, all, 16, Checked ? Style.Paper : Style.Card); if (Focused && ShowFocusCues) Style.Edge(g, all, 16, Style.Red, 2); Style.Middle(g, Style.Glyph(glyph), new RectangleF(0, 0, left, Height), 2, Checked ? Style.Ink : Style.Dim);
            Style.Write(g, Text, Style.Bold(13.5), Checked ? Style.Ink : Style.Text, new RectangleF(left, top, Width - left - Style.S(16), a)); Style.Write(g, more, Style.Sans(12.5), Checked ? Style.InkDim : Style.Dim, new RectangleF(left, top + a, Width - left - Style.S(16), b + 2));
        }
    }

    /// <summary>A line to type into, with its name above.</summary>
    sealed class Field : Panel
    {
        public readonly TextBox Input = new TextBox(); readonly string title; string wrong = "";
        public Field(string title, bool secret = false)
        {
            this.title = title; SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true); BackColor = Style.Card;
            Input.BorderStyle = BorderStyle.None; Input.BackColor = Style.CardHi; Input.ForeColor = Style.Text; Input.Font = new Font("Segoe UI", 14.5f * Style.Scale, FontStyle.Regular, GraphicsUnit.Pixel); Input.UseSystemPasswordChar = secret; Input.AccessibleName = title; Input.MaxLength = 100;
            Input.GotFocus += delegate { Invalidate(); }; Input.LostFocus += delegate { Invalidate(); }; Controls.Add(Input);
        }
        public string Wrong { get { return wrong; } set { value = value ?? ""; if (wrong == value) return; wrong = value; Input.AccessibleDescription = value; Invalidate(); } }
        protected override void OnClick(EventArgs e) { Input.Focus(); }
        protected override void OnLayout(LayoutEventArgs e) { base.OnLayout(e); Input.SetBounds(Style.S(14), Style.S(20) + (Style.S(42) - Input.PreferredHeight) / 2, Width - Style.S(28), Input.PreferredHeight); }
        protected override void OnPaintBackground(PaintEventArgs e) { }
        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics; g.Clear(Parent == null ? Style.Card : Parent.BackColor); Style.Ready(g); Style.Caps(g, title, 0, 0, Style.Dim); var box = new RectangleF(0, Style.S(20), Width, Style.S(42));
            Style.Fill(g, box, 12, Style.CardHi); if (Input.Focused || wrong != "") Style.Edge(g, box, 12, wrong != "" ? Style.Red : Style.Faint);
            if (wrong != "") Style.Write(g, wrong, Style.Sans(12), Style.RedHi, new RectangleF(0, Style.S(66), Width, Style.S(16)));
        }
    }

    /// <summary>Four rows of dots that show who gets how much. The red point can be moved, with the mouse or the arrow keys.</summary>
    sealed class Share : Control
    {
        public long All, Used, Least, Most; long given; public event Action Changed = delegate { }; bool moving;
        public Share() { SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw | ControlStyles.Selectable, true); TabStop = true; Cursor = Cursors.SizeWE; AccessibleRole = AccessibleRole.Slider; AccessibleName = Text = "Room for Stipple"; }
        public long Given { get { return given; } set { value = Math.Max(Least, Math.Min(Most, value)); if (value == given) return; given = value; AccessibleDescription = Think.Size(given); Invalidate(); Changed(); } }
        float Pad { get { return Style.S(12); } }
        protected override bool IsInputKey(Keys key) { return key == Keys.Left || key == Keys.Right || key == Keys.Home || key == Keys.End || base.IsInputKey(key); }
        protected override void OnKeyDown(KeyEventArgs e) { var step = 10 * Think.GB; if (e.KeyCode == Keys.Left) Given = (given + step) / step * step; else if (e.KeyCode == Keys.Right) Given = (given - 1) / step * step; else if (e.KeyCode == Keys.Home) Given = Most; else if (e.KeyCode == Keys.End) Given = Least; else base.OnKeyDown(e); }
        void To(int x) { var part = Math.Max(0, Math.Min(1, (x - Pad) / (Width - 2 * Pad))); var gb = 5 * Think.GB; Given = (long)Math.Round((1 - part) * All / gb) * gb; }
        protected override void OnMouseDown(MouseEventArgs e) { Focus(); moving = true; To(e.X); }
        protected override void OnMouseMove(MouseEventArgs e) { if (moving) To(e.X); }
        protected override void OnMouseUp(MouseEventArgs e) { moving = false; }
        protected override void OnGotFocus(EventArgs e) { Invalidate(); } protected override void OnLostFocus(EventArgs e) { Invalidate(); }
        protected override void OnPaintBackground(PaintEventArgs e) { }
        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics; g.Clear(Parent == null ? Style.Card : Parent.BackColor); Style.Ready(g); float step = Style.S(9), dot = step * .72f, top = Style.S(10); var columns = (int)((Width - 2 * Pad) / step); if (All <= 0 || columns < 1) return;
            using (Brush files = new SolidBrush(Style.Dim), free = new SolidBrush(Color.FromArgb(0x3a, 0x3a, 0x3f)), mine = new SolidBrush(Style.Text))
                for (var c = 0; c < columns; c++) { var at = (c + .5) / columns * All; var brush = at > All - given ? mine : at < Used ? files : free; for (var r = 0; r < 4; r++) g.FillEllipse(brush, Pad + c * step, top + r * step, dot, dot); }
            float x = Pad + (float)(1 - (double)given / All) * columns * step - (step - dot) / 2, d = Style.S(20), y = top + 2 * step - (step - dot) / 2; using (var back = new SolidBrush(Parent.BackColor)) g.FillEllipse(back, x - d / 2 - 3, y - d / 2 - 3, d + 6, d + 6); using (var red = new SolidBrush(Style.Red)) g.FillEllipse(red, x - d / 2, y - d / 2, d, d);
            if (Focused) using (var pen = new Pen(Style.Text, Style.S(2))) g.DrawEllipse(pen, x - d / 2, y - d / 2, d, d);
        }
    }

    /// <summary>A line of dots that fills up. Below zero: something is going on, nobody knows for how long.</summary>
    sealed class Progress : Seen
    {
        double part; int tick; readonly Timer timer = new Timer { Interval = 90 };
        public Progress() { AccessibleRole = AccessibleRole.ProgressBar; timer.Tick += delegate { tick++; if (part < 0) Invalidate(); }; timer.Start(); }
        public double Part { get { return part; } set { part = value; AccessibleDescription = part < 0 ? "" : (int)(part * 100) + " %"; Invalidate(); } }
        protected override void Dispose(bool disposing) { if (disposing) timer.Dispose(); base.Dispose(disposing); }
        protected override void Draw(Graphics g)
        {
            float step = Style.S(9), dot = step * .72f; var columns = Math.Max(1, (int)(Width / step));
            using (Brush off = new SolidBrush(Style.Off), on = new SolidBrush(Style.Text), red = new SolidBrush(Style.Red))
                for (var c = 0; c < columns; c++) { var lit = part < 0 ? (c - tick % (columns + 12) + 12) is var d && d >= 0 && d < 8 : c < part * columns; g.FillEllipse(lit ? (part < 0 || (c + 1) >= part * columns ? red : on) : off, c * step, (Height - dot) / 2, dot, dot); }
        }
    }
}
