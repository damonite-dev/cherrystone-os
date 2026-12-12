// Cherrystone USB Maker: the window. Flat and square, white with a cherry accent, Stony in the corner.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("Cherrystone USB Maker")]
[assembly: AssemblyProduct("Cherrystone")]
[assembly: AssemblyDescription("Puts Cherrystone on a USB stick")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: AssemblyFileVersion("1.0.0.0")]

namespace Cherrystone
{
    static class Program
    {
        [STAThread]
        static void Main(string[] args)
        {
            System.Net.ServicePointManager.SecurityProtocol = (System.Net.SecurityProtocolType)3072; // TLS 1.2
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm(args));
        }
    }

    static class Look
    {
        public static readonly Color Cherry = Color.FromArgb(0xd8, 0x1e, 0x3c);
        public static readonly Color CherryDark = Color.FromArgb(0xb3, 0x14, 0x2f);
        public static readonly Color Pink = Color.FromArgb(0xfd, 0xe4, 0xe8);
        public static readonly Color Ink = Color.FromArgb(0x1a, 0x1a, 0x1a);
        public static readonly Color Dim = Color.FromArgb(0x5f, 0x63, 0x68);
        public static readonly Color Line = Color.FromArgb(0xe8, 0xea, 0xed);
        public static readonly Color Soft = Color.FromArgb(0xf1, 0xf3, 0xf4);
        public static readonly Color Green = Color.FromArgb(0x2e, 0x9b, 0x4f);
        public static readonly Color Amber = Color.FromArgb(0xb0, 0x6a, 0x00);
        public static float K = 1f;
        public static int S(int px) { return (int)Math.Round(px * K); }
        public static Font F(float pt) { return new Font("Segoe UI", pt); }
        public static Font F(float pt, FontStyle st) { return new Font("Segoe UI", pt, st); }
        public static Font Light(float pt) { return new Font("Segoe UI Light", pt); }
        public static Font Semi(float pt) { return new Font("Segoe UI Semibold", pt); }
    }

    class FlatButton : Control
    {
        public bool Primary;
        bool hover, down;
        public FlatButton(string text, bool primary)
        {
            Text = text; Primary = primary;
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw | ControlStyles.Selectable, true);
            Font = Look.Semi(11);
            Cursor = Cursors.Hand;
            TabStop = true;
            Size = new Size(TextRenderer.MeasureText(Text, Font).Width + Look.S(48), Look.S(44));
        }
        protected override void OnMouseEnter(EventArgs e) { hover = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { hover = down = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnMouseDown(MouseEventArgs e) { down = true; Focus(); Invalidate(); base.OnMouseDown(e); }
        protected override void OnMouseUp(MouseEventArgs e) { down = false; Invalidate(); base.OnMouseUp(e); }
        protected override void OnEnabledChanged(EventArgs e) { Cursor = Enabled ? Cursors.Hand : Cursors.Default; Invalidate(); base.OnEnabledChanged(e); }
        protected override void OnGotFocus(EventArgs e) { Invalidate(); base.OnGotFocus(e); }
        protected override void OnLostFocus(EventArgs e) { Invalidate(); base.OnLostFocus(e); }
        protected override bool IsInputKey(Keys k) { return k == Keys.Enter || k == Keys.Space || base.IsInputKey(k); }
        protected override void OnKeyDown(KeyEventArgs e) { if (e.KeyCode == Keys.Enter || e.KeyCode == Keys.Space) OnClick(EventArgs.Empty); base.OnKeyDown(e); }
        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            Color bg, fg;
            if (!Enabled) { bg = Look.Line; fg = Color.FromArgb(0x9a, 0xa0, 0xa6); }
            else if (Primary) { bg = down ? Look.CherryDark : hover ? Color.FromArgb(0xc4, 0x19, 0x35) : Look.Cherry; fg = Color.White; }
            else { bg = down ? Look.Pink : hover ? Color.FromArgb(0xfe, 0xf0, 0xf2) : Color.White; fg = Look.Cherry; }
            g.Clear(bg);
            if (Enabled && !Primary)
                using (var p = new Pen(Look.Cherry, Look.S(2))) g.DrawRectangle(p, Look.S(1), Look.S(1), Width - Look.S(2), Height - Look.S(2));
            if (Focused && Enabled)
                using (var p = new Pen(Primary ? Color.White : Look.Cherry, 1) { DashStyle = DashStyle.Dot })
                    g.DrawRectangle(p, Look.S(4), Look.S(4), Width - Look.S(9), Height - Look.S(9));
            TextRenderer.DrawText(g, Text, Font, ClientRectangle, fg, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix);
        }
    }

    class TextLink : Label
    {
        public TextLink(string text)
        {
            Text = text; AutoSize = true; UseMnemonic = false;
            Font = Look.F(10.5f); ForeColor = Look.Cherry; Cursor = Cursors.Hand; BackColor = Color.Transparent;
        }
        protected override void OnMouseEnter(EventArgs e) { Font = Look.F(10.5f, FontStyle.Underline); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { Font = Look.F(10.5f); base.OnMouseLeave(e); }
    }

    class TickBox : Control
    {
        bool on;
        public event EventHandler Changed;
        public bool Checked { get { return on; } set { on = value; Invalidate(); if (Changed != null) Changed(this, EventArgs.Empty); } }
        public TickBox(string text, int width)
        {
            Text = text; Font = Look.F(10.5f); Cursor = Cursors.Hand; TabStop = true;
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.Selectable | ControlStyles.SupportsTransparentBackColor, true);
            BackColor = Color.Transparent;
            int h = TextRenderer.MeasureText(text, Font, new Size(width - Look.S(34), 0), TextFormatFlags.WordBreak).Height;
            Size = new Size(width, Math.Max(Look.S(24), h + Look.S(2)));
        }
        protected override void OnClick(EventArgs e) { if (Enabled) { Focus(); Checked = !Checked; } base.OnClick(e); }
        protected override bool IsInputKey(Keys k) { return k == Keys.Space || base.IsInputKey(k); }
        protected override void OnKeyDown(KeyEventArgs e) { if (e.KeyCode == Keys.Space && Enabled) Checked = !Checked; base.OnKeyDown(e); }
        protected override void OnEnabledChanged(EventArgs e) { Invalidate(); base.OnEnabledChanged(e); }
        protected override void OnGotFocus(EventArgs e) { Invalidate(); base.OnGotFocus(e); }
        protected override void OnLostFocus(EventArgs e) { Invalidate(); base.OnLostFocus(e); }
        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            int b = Look.S(20), y = Look.S(2);
            var box = new Rectangle(0, y, b, b);
            Color edge = Enabled ? Look.Ink : Look.Line;
            if (on && Enabled) { using (var br = new SolidBrush(Look.Cherry)) g.FillRectangle(br, box); }
            else using (var p = new Pen(edge, Look.S(2))) g.DrawRectangle(p, Look.S(1), y + Look.S(1), b - Look.S(2), b - Look.S(2));
            if (on && Enabled)
                using (var p = new Pen(Color.White, Look.S(2) + 1))
                    g.DrawLines(p, new[] { new Point(Look.S(4), y + Look.S(10)), new Point(Look.S(8), y + Look.S(14)), new Point(Look.S(16), y + Look.S(6)) });
            var r = new Rectangle(Look.S(32), 0, Width - Look.S(32), Height);
            TextRenderer.DrawText(g, Text, Font, r, Enabled ? Look.Ink : Color.FromArgb(0x9a, 0xa0, 0xa6), TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix);
            if (Focused) using (var p = new Pen(Look.Dim, 1) { DashStyle = DashStyle.Dot }) g.DrawRectangle(p, r.X - 2, 0, TextRenderer.MeasureText(Text, Font, new Size(r.Width, 0), TextFormatFlags.WordBreak).Width + 3, Height - 1);
        }
    }

    class Bar : Control
    {
        double v;
        public double Value { get { return v; } set { v = Math.Max(0, Math.Min(1, value)); Invalidate(); } }
        public Bar() { SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer, true); }
        protected override void OnPaint(PaintEventArgs e)
        {
            e.Graphics.Clear(Look.Line);
            using (var b = new SolidBrush(Look.Cherry)) e.Graphics.FillRectangle(b, 0, 0, (int)(Width * v), Height);
        }
    }

    class DiskTile : Control
    {
        public Disk Disk;
        public bool TooSmall;
        bool sel, hover;
        public bool Selected { get { return sel; } set { sel = value; Invalidate(); } }
        public DiskTile(Disk d, bool tooSmall, int width)
        {
            Disk = d; TooSmall = tooSmall;
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw | ControlStyles.Selectable, true);
            Cursor = tooSmall ? Cursors.Default : Cursors.Hand;
            TabStop = !tooSmall;
            Size = new Size(width, Look.S(Note != null ? 84 : 62));
        }
        string Note
        {
            get
            {
                if (TooSmall) return "Too small. It needs to be at least 1 GB.";
                if (Disk.LooksLikeHardDrive) return "This looks like a big drive, not a stick. Make sure it's not one you keep files on.";
                return null;
            }
        }
        string Details
        {
            get
            {
                string s = MainForm.Gb(Disk.Size);
                for (int i = 0; i < Disk.Letters.Count; i++)
                    s += "  ·  " + Disk.Letters[i] + (i < Disk.Labels.Count ? " " + Disk.Labels[i] : "");
                return s;
            }
        }
        protected override void OnMouseEnter(EventArgs e) { hover = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { hover = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnGotFocus(EventArgs e) { Invalidate(); base.OnGotFocus(e); }
        protected override void OnLostFocus(EventArgs e) { Invalidate(); base.OnLostFocus(e); }
        protected override bool IsInputKey(Keys k) { return k == Keys.Space || k == Keys.Enter || base.IsInputKey(k); }
        protected override void OnKeyDown(KeyEventArgs e) { if (e.KeyCode == Keys.Space || e.KeyCode == Keys.Enter) OnClick(EventArgs.Empty); base.OnKeyDown(e); }
        protected override void OnMouseDown(MouseEventArgs e) { if (!TooSmall) Focus(); base.OnMouseDown(e); }
        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics;
            g.Clear(sel ? Look.Pink : hover && !TooSmall ? Look.Soft : Color.White);
            using (var p = new Pen(sel ? Look.Cherry : Look.Line, 1)) g.DrawRectangle(p, 0, 0, Width - 1, Height - 1);
            if (sel) using (var b = new SolidBrush(Look.Cherry)) g.FillRectangle(b, 0, 0, Look.S(5), Height);
            int x = Look.S(20), w = Width - x - Look.S(12);
            Color main = TooSmall ? Color.FromArgb(0x9a, 0xa0, 0xa6) : Look.Ink;
            TextRenderer.DrawText(g, Disk.Model, Look.Semi(11.5f), new Rectangle(x, Look.S(10), w, Look.S(24)), main, TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
            TextRenderer.DrawText(g, Details, Look.F(10), new Rectangle(x, Look.S(34), w, Look.S(20)), Look.Dim, TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
            if (Note != null)
                TextRenderer.DrawText(g, Note, Look.F(9.5f), new Rectangle(x, Look.S(56), w, Look.S(20)), TooSmall ? Look.Dim : Look.Amber, TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
            if (Focused) using (var p = new Pen(Look.Dim, 1) { DashStyle = DashStyle.Dot }) g.DrawRectangle(p, Look.S(3) + (sel ? Look.S(4) : 0), Look.S(3), Width - Look.S(7) - (sel ? Look.S(4) : 0), Height - Look.S(7));
        }
    }

    class MainForm : Form
    {
        const int W = 760, H = 600, Left0 = 44, TextW = 520;
        readonly Panel page;
        readonly PictureBox stony;
        int y;
        bool want64 = Environment.Is64BitOperatingSystem;
        Release release;
        Disk chosen;
        string isoArg, testFile;
        bool busy, cancel, keepCache;
        string shotDir;      // --shots DIR: save each page as a PNG and quit (for checking the look)
        string fw;           // forced firmware for --shots: "sb", "uefi", "bios"
        Thread worker;

        public MainForm(string[] args)
        {
            for (int i = 0; i < args.Length; i++)
            {
                if (args[i] == "--iso" && i + 1 < args.Length) isoArg = args[++i];
                else if (args[i] == "--test-file" && i + 1 < args.Length) testFile = args[++i];
                else if (args[i] == "--keep-download") keepCache = true;
                else if (args[i] == "--32") want64 = false;
                else if (args[i] == "--shots" && i + 1 < args.Length) shotDir = args[++i];
            }
            using (var g = CreateGraphics()) Look.K = g.DpiX / 96f;
            Text = "Cherrystone USB Maker";
            Font = Look.F(10.5f);
            BackColor = Color.White;
            ForeColor = Look.Ink;
            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(Look.S(W), Look.S(H));
            var ico = Assembly.GetExecutingAssembly().GetManifestResourceStream("cherrystone.ico");
            if (ico != null) Icon = new Icon(ico);

            stony = new PictureBox { SizeMode = PictureBoxSizeMode.Normal, Size = new Size(Look.S(128), Look.S(104)), Location = new Point(Look.S(W - 96 - 44), Look.S(36)), BackColor = Color.Transparent };
            page = new Panel { Dock = DockStyle.Fill, BackColor = Color.White };
            page.Controls.Add(stony);
            Controls.Add(page);
            ShowWelcome();
            if (shotDir != null) Shown += delegate { Shots(); };
        }

        void Shot(string name)
        {
            Application.DoEvents();
            using (var b = new Bitmap(ClientSize.Width, ClientSize.Height))
            {
                page.DrawToBitmap(b, new Rectangle(Point.Empty, ClientSize));
                b.Save(Path.Combine(shotDir, name + ".png"));
            }
        }

        void Shots()
        {
            Directory.CreateDirectory(shotDir);
            ShowWelcome(); Shot("1-welcome");
            want64 = false; ShowWelcome(); Shot("1b-welcome-32"); want64 = true;
            ShowPick(); Shot("2-pick");
            if (tiles.Count > 0) { Choose(tiles[0]); erase.Checked = true; Shot("2b-pick-chosen"); }
            chosen = new Disk { Number = 999, Model = "SanDisk Ultra", Size = 32000000000L };
            ShowWorking(); Stage(1); bar.Value = 0.42; detail.Text = "Writing: 275 MB of 654 MB  ·  about 2 minutes left"; Shot("3-working");
            ShowError("Something is using the USB stick (E:). Close any windows showing it, then try again."); Shot("5-error");
            fw = "sb"; ShowStart(true); Shot("4-ready-secureboot");
            fw = "uefi"; ShowStart(true); Shot("4b-ready-uefi");
            fw = "bios"; ShowStart(false); Shot("4c-start-bios");
            fw = "uefi"; ShowStart(false); Shot("4d-start-uefi");
            Close();
        }

        // ---------- page building ----------

        void NewPage(string face, string step, string title)
        {
            page.SuspendLayout();
            for (int i = page.Controls.Count - 1; i >= 0; i--)
                if (page.Controls[i] != stony) { var c = page.Controls[i]; page.Controls.RemoveAt(i); c.Dispose(); }
            SetFace(face);
            y = Look.S(36);
            if (step != null) AddText(step, Look.Semi(9.5f), Look.Cherry, 6);
            else y += Look.S(4);
            AddText(title, Look.Light(24), Look.Ink, 18);
            page.ResumeLayout();
        }

        void SetFace(string face)
        {
            var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("stony-" + face + ".png");
            if (s == null) { stony.Image = null; return; }
            var src = Image.FromStream(s);
            // Stony is pixel art: scale with nearest neighbour so he stays crisp. Some faces are wider
            // (the thinking dots, the heart on the right): keep their shape, same spot for Stony himself.
            var bmp = new Bitmap(stony.Width, stony.Height);
            using (var g = Graphics.FromImage(bmp))
            {
                g.InterpolationMode = InterpolationMode.NearestNeighbor;
                g.PixelOffsetMode = PixelOffsetMode.Half;
                int w = src.Width * bmp.Height / src.Height;
                g.DrawImage(src, new Rectangle(0, 0, Math.Min(w, bmp.Width), bmp.Height),
                            new Rectangle(0, 0, Math.Min(src.Width, bmp.Width * src.Height / bmp.Height), src.Height), GraphicsUnit.Pixel);
            }
            var old = stony.Image;
            stony.Image = bmp;
            if (old != null) old.Dispose();
        }

        Label AddText(string text, Font f, Color c, int gapAfter, int width = TextW, int indent = 0)
        {
            var l = new Label { Text = text, Font = f, ForeColor = c, UseMnemonic = false, AutoSize = false, BackColor = Color.Transparent };
            var sz = TextRenderer.MeasureText(text, f, new Size(Look.S(width - indent), 0), TextFormatFlags.WordBreak);
            l.Location = new Point(Look.S(Left0 + indent), y);
            l.Size = new Size(Look.S(width - indent), sz.Height + Look.S(2));
            page.Controls.Add(l);
            y += l.Height + Look.S(gapAfter);
            return l;
        }

        Label Body(string text, int gap = 12) { return AddText(text, Look.F(11), Look.Ink, gap); }
        Label Small(string text, int gap = 8) { return AddText(text, Look.F(10), Look.Dim, gap); }

        // Numbered step: a cherry number square, then the words.
        void Numbered(int n, string text)
        {
            var sq = new Label { Text = n.ToString(), Font = Look.Semi(10), ForeColor = Color.White, BackColor = Look.Cherry, TextAlign = ContentAlignment.MiddleCenter, Size = new Size(Look.S(24), Look.S(24)), Location = new Point(Look.S(Left0), y - Look.S(1)) };
            page.Controls.Add(sq);
            int top = y;
            AddText(text, Look.F(11), Look.Ink, 10, TextW + 40, 38);
            if (y < top + Look.S(34)) y = top + Look.S(34);
        }

        FlatButton MainButton(string text, EventHandler click)
        {
            var b = new FlatButton(text, true);
            b.Location = new Point(Look.S(W - 44) - b.Width, Look.S(H - 36) - b.Height);
            b.Click += click;
            page.Controls.Add(b);
            return b;
        }

        FlatButton SecondButton(string text, EventHandler click, FlatButton nextTo)
        {
            var b = new FlatButton(text, false);
            b.Location = new Point(nextTo.Left - Look.S(12) - b.Width, nextTo.Top);
            b.Click += click;
            page.Controls.Add(b);
            return b;
        }

        TextLink BottomLink(string text, EventHandler click)
        {
            var l = new TextLink(text);
            page.Controls.Add(l);
            l.Location = new Point(Look.S(Left0), Look.S(H - 36 - 22) - l.Height / 2);
            l.Click += click;
            return l;
        }

        TextLink InlineLink(string text, EventHandler click, int gap = 12)
        {
            var l = new TextLink(text) { Location = new Point(Look.S(Left0), y) };
            l.Click += click;
            page.Controls.Add(l);
            y += l.Height + Look.S(gap);
            return l;
        }

        public static string Gb(long bytes)
        {
            double gb = bytes / 1e9;
            return gb >= 10 ? Math.Round(gb) + " GB" : gb.ToString("0.0") + " GB";
        }
        static string Mb(long bytes) { return Math.Round(bytes / 1e6) + " MB"; }

        // ---------- pages ----------

        void ShowWelcome()
        {
            NewPage("happy", null, "Put Cherrystone on a USB stick");
            Body("This makes a USB stick that starts Cherrystone. You can try it on this computer without changing anything on it.", 18);
            AddText("You'll need", Look.Semi(11), Look.Ink, 6);
            Body("•  A USB stick of 1 GB or more. Everything on it will be erased.", 4);
            Body("•  An internet connection. The download is about " + (want64 ? "650" : "550") + " MB.", 22);
            if (want64)
            {
                Small(Environment.Is64BitOperatingSystem ? "You'll get the 64-bit version, which is right for this computer." : "You'll get the 64-bit version.", 4);
                InlineLink("Making it for a very old computer? Get the 32-bit version", delegate { want64 = false; ShowWelcome(); });
            }
            else
            {
                Small(Environment.Is64BitOperatingSystem ? "You'll get the 32-bit version, for older computers." : "You'll get the 32-bit version, which is right for this computer.", 4);
                InlineLink("Get the 64-bit version instead", delegate { want64 = true; ShowWelcome(); });
            }
            var next = MainButton("Next", delegate { ShowPick(); });
            BottomLink("I already made a stick", delegate { ShowStart(false); });
            next.Focus();
        }

        List<DiskTile> tiles = new List<DiskTile>();
        TickBox erase;
        FlatButton make;
        Panel tileBox;

        void ShowPick()
        {
            NewPage("thinking", "STEP 1 OF 3", "Choose your USB stick");
            Body("Plug in the USB stick you want to use. Everything on it will be erased, so copy off anything you want to keep first.", 14);
            tileBox = new Panel { Location = new Point(Look.S(Left0), y), Size = new Size(Look.S(W - 88), Look.S(190)), AutoScroll = true, BackColor = Color.White };
            page.Controls.Add(tileBox);
            y += tileBox.Height + Look.S(14);
            erase = new TickBox("I understand that everything on this USB stick will be erased.", Look.S(W - 88)) { Location = new Point(Look.S(Left0), y) };
            erase.Changed += delegate { UpdateMake(); };
            page.Controls.Add(erase);
            make = MainButton("Make the stick", delegate { ShowWorking(); });
            SecondButton("Back", delegate { ShowWelcome(); }, make);
            FillTiles();
        }

        void FillTiles()
        {
            if (tileBox == null || tileBox.IsDisposed) return;
            int keep = chosen != null ? chosen.Number : -1;
            tileBox.SuspendLayout();
            tileBox.Controls.Clear();
            tiles.Clear();
            var disks = Engine.ListUsbDisks();
            if (testFile != null) disks.Add(new Disk { Number = 999, Model = "Test file (" + Path.GetFileName(testFile) + ")", Size = 8000L * 1000 * 1000 });
            long need = Math.Max(release != null ? release.Size : 0, 1000L * 1000 * 1000 - 64L * 1000 * 1000); // "1 GB" sticks hold a bit less
            int ty = 0;
            chosen = null;
            int w = tileBox.Width - (disks.Count > 2 ? SystemInformation.VerticalScrollBarWidth + Look.S(4) : 0);
            foreach (var d in disks)
            {
                var t = new DiskTile(d, d.Size < need, w) { Location = new Point(0, ty) };
                var tile = t;
                t.Click += delegate { if (!tile.TooSmall) Choose(tile); };
                tileBox.Controls.Add(t);
                tiles.Add(t);
                ty += t.Height + Look.S(8);
                if (d.Number == keep && !t.TooSmall) { t.Selected = true; chosen = d; }
            }
            if (disks.Count == 0)
            {
                var none = new Label
                {
                    Text = "No USB stick found yet. Plug one in and it shows up here.",
                    Font = Look.F(11), ForeColor = Look.Dim, BackColor = Look.Soft, TextAlign = ContentAlignment.MiddleCenter,
                    Size = new Size(tileBox.Width, Look.S(84)), Location = Point.Empty, UseMnemonic = false,
                };
                tileBox.Controls.Add(none);
            }
            tileBox.ResumeLayout();
            if (chosen == null && erase != null) erase.Checked = false;
            UpdateMake();
        }

        void Choose(DiskTile t)
        {
            foreach (var x in tiles) x.Selected = x == t;
            if (chosen == null || chosen.Number != t.Disk.Number) erase.Checked = false;
            chosen = t.Disk;
            UpdateMake();
        }

        void UpdateMake()
        {
            if (make == null || make.IsDisposed) return;
            erase.Enabled = chosen != null;
            make.Enabled = chosen != null && erase.Checked;
        }

        // Re-list sticks when something is plugged in or out.
        protected override void WndProc(ref Message m)
        {
            base.WndProc(ref m);
            if (m.Msg == 0x0219 && !busy && tileBox != null && !tileBox.IsDisposed) // WM_DEVICECHANGE
            {
                var t = new System.Windows.Forms.Timer { Interval = 800 };
                t.Tick += delegate { t.Stop(); t.Dispose(); if (!busy && tileBox != null && !tileBox.IsDisposed) FillTiles(); };
                t.Start();
            }
        }

        Label[] stageLabels;
        Bar bar;
        Label detail;

        void ShowWorking()
        {
            if (chosen == null) return;
            NewPage("excited", "STEP 2 OF 3", "Making your stick");
            Body("This takes a few minutes. Don't unplug the stick until it's done.", 22);
            string[] names = { "Download Cherrystone", "Write it to the stick", "Check the stick" };
            stageLabels = new Label[3];
            for (int i = 0; i < 3; i++) stageLabels[i] = AddText("○   " + names[i], Look.F(11.5f), Look.Dim, 8);
            y += Look.S(14);
            bar = new Bar { Location = new Point(Look.S(Left0), y), Size = new Size(Look.S(W - 88), Look.S(6)) };
            page.Controls.Add(bar);
            y += Look.S(14);
            detail = Small(" ");
            var stop = MainButton("Cancel", delegate { AskCancel(); });
            stop.Primary = false;

            busy = true; cancel = false;
            var disk = chosen;
            if (shotDir != null) { busy = false; return; }
            worker = new Thread(() => Work(disk)) { IsBackground = true };
            worker.Start();
        }

        void Stage(int i)
        {
            string[] names = { "Download Cherrystone", "Write it to the stick", "Check the stick" };
            for (int j = 0; j < 3; j++)
            {
                stageLabels[j].Text = (j < i ? "✓   " : j == i ? "●   " : "○   ") + names[j];
                stageLabels[j].ForeColor = j < i ? Look.Green : j == i ? Look.Ink : Look.Dim;
                stageLabels[j].Font = j == i ? Look.Semi(11.5f) : Look.F(11.5f);
            }
            bar.Value = 0;
        }

        void Work(Disk disk)
        {
            DateTime started = DateTime.Now, lastUi = DateTime.MinValue;
            long startedAt = -1;
            string lastKind = null;
            Action<string, long, long> progress = (kind, done, total) =>
            {
                if (kind != lastKind) { lastKind = kind; started = DateTime.Now; startedAt = done; }
                if ((DateTime.Now - lastUi).TotalMilliseconds < 150 && done < total) return;
                lastUi = DateTime.Now;
                string text;
                double secs = (DateTime.Now - started).TotalSeconds;
                string left = "";
                if (secs > 3 && done > startedAt)
                {
                    double rest = (total - done) / ((done - startedAt) / secs);
                    left = rest < 60 ? "  ·  less than a minute left" : "  ·  about " + Math.Ceiling(rest / 60) + " minutes left";
                    if (rest >= 60 && rest < 120) left = "  ·  about a minute left";
                }
                if (kind == "download") text = Mb(done) + " of " + Mb(total) + left;
                else if (kind == "hash") text = "Making sure the download isn't damaged";
                else if (kind == "write") text = "Writing: " + Mb(done) + " of " + Mb(total) + left;
                else text = "Checking: " + Mb(done) + " of " + Mb(total) + left;
                double v = total > 0 ? (double)done / total : 0;
                Ui(() => { bar.Value = v; detail.Text = text; });
            };
            Func<bool> cancelled = () => cancel;
            try
            {
                Ui(() => Stage(0));
                string iso = isoArg;
                if (iso == null)
                {
                    Ui(() => detail.Text = "Finding the newest version");
                    release = Engine.FindRelease(want64);
                    Ui(() => detail.Text = release.Name);
                    iso = Engine.Download(release, progress, cancelled);
                }
                if (disk.Size < new FileInfo(iso).Length) throw new Exception("This USB stick is too small for Cherrystone. Use one of at least 1 GB.");
                Ui(() => Stage(1));
                Engine.Write(iso, disk, testFile, (kind, done, total) =>
                {
                    if (kind == "verify" && lastKind == "write") Ui(() => Stage(2));
                    progress(kind, done, total);
                }, cancelled);
                busy = false;
                Ui(() => ShowStart(true));
            }
            catch (UserCancelled)
            {
                busy = false;
                Ui(() => { if (lastKind == "write" || lastKind == "verify") ShowError("Stopped. The stick won't start Cherrystone as it is now. You can make it again, or format it in Windows to use it for files."); else ShowPick(); });
            }
            catch (Exception ex)
            {
                busy = false;
                string msg = ex is System.Net.WebException ? "Couldn't download Cherrystone. Check the internet connection and try again." : ex.Message;
                Ui(() => ShowError(msg));
            }
        }

        void Ui(Action a)
        {
            if (IsDisposed) return;
            try { BeginInvoke(a); } catch (InvalidOperationException) { }
        }

        void AskCancel()
        {
            if (!busy) return;
            var r = MessageBox.Show(this, "Stop making the stick?", "Cherrystone USB Maker", MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2);
            if (r == DialogResult.Yes) { cancel = true; if (detail != null) detail.Text = "Stopping…"; }
        }

        void ShowError(string message)
        {
            NewPage("sad", null, "That didn't work");
            Body(message, 14);
            var again = MainButton("Try again", delegate { ShowPick(); });
            SecondButton("Close", delegate { Close(); }, again);
        }

        void ShowStart(bool justMade)
        {
            bool uefi = fw != null ? fw != "bios" : Engine.IsUefi, sb = fw != null ? fw == "sb" : uefi && Engine.SecureBootOn;
            NewPage(justMade ? "love" : "cool", justMade ? "STEP 3 OF 3" : null, justMade ? "Your stick is ready" : "Start from your stick");
            if (justMade) Body("Leave it plugged in. Cherrystone runs from the stick and doesn't change anything on this computer. To get back to Windows, restart without the stick.", 18);
            else Body("Plug in your Cherrystone stick, then follow these steps.", 18);

            if (sb)
            {
                AddText("First, turn off Secure Boot", Look.Semi(12), Look.Ink, 6);
                Body("This computer has Secure Boot on, and it won't start Cherrystone while it's on. Turning it off doesn't harm Windows.", 12);
                bool bl = fw == "sb" || Engine.BitLockerOn;
                if (bl) Small("Your drive is protected with BitLocker. We'll pause it for the next three restarts, so Windows doesn't ask for your recovery key.", 12);
                Numbered(1, "Click Open setup. The computer restarts into its setup screen.");
                Numbered(2, "Find Secure Boot. It's often under Security, Boot or Authentication. Set it to Disabled.");
                Numbered(3, "Save and exit, usually with F10. When Windows is back, open this program again and choose “I already made a stick”.");
                var go = MainButton("Open setup", delegate
                {
                    if (!ConfirmRestart()) return;
                    if (bl && !Engine.PauseBitLocker())
                    {
                        MessageBox.Show(this, "BitLocker couldn't be paused. Before you change Secure Boot, find your recovery key at aka.ms/myrecoverykey, in case Windows asks for it.", "Cherrystone USB Maker", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                        return;
                    }
                    Engine.Restart("/fw");
                });
                SecondButton("Close", delegate { Close(); }, go);
            }
            else if (uefi)
            {
                Numbered(1, "Click Restart. Windows shows a blue screen with a few choices.");
                Numbered(2, "Choose Use a device, then your USB stick. It may be called EFI USB Device or by its brand name.");
                Numbered(3, "Cherrystone starts. If there's no Use a device, choose Continue, then turn the computer off and on again while tapping F12, F11 or Esc.");
                // Turning Secure Boot back on later makes BitLocker ask for the recovery key too, unless it's paused first.
                if (!justMade && (fw == "uefi" || Engine.BitLockerOn))
                {
                    y += Look.S(6);
                    InlineLink("Done with Cherrystone? Turn Secure Boot back on", delegate
                    {
                        if (MessageBox.Show(this, "We'll pause BitLocker for the next three restarts, then restart into the computer's setup screen. Find Secure Boot, set it to Enabled, then save and exit (usually F10).\n\nSave your work first. Go ahead?", "Turn Secure Boot back on", MessageBoxButtons.OKCancel, MessageBoxIcon.Information) != DialogResult.OK) return;
                        if (!Engine.PauseBitLocker())
                        {
                            MessageBox.Show(this, "BitLocker couldn't be paused. Before you change Secure Boot, find your recovery key at aka.ms/myrecoverykey, in case Windows asks for it.", "Cherrystone USB Maker", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                            return;
                        }
                        Engine.Restart("/fw");
                    });
                }
                var go = MainButton("Restart", delegate { if (ConfirmRestart()) Engine.Restart("/o"); });
                SecondButton("Close", delegate { Close(); }, go);
            }
            else
            {
                Numbered(1, "Click Restart.");
                Numbered(2, "As soon as the screen lights up, tap F12 again and again. On some computers it's F11, F9 or Esc.");
                Numbered(3, "A menu shows. Choose the USB stick, and Cherrystone starts.");
                var go = MainButton("Restart", delegate { if (ConfirmRestart()) Engine.Restart(""); });
                SecondButton("Close", delegate { Close(); }, go);
            }
            if (justMade)
                BottomLink("Using it on another computer?", delegate
                {
                    MessageBox.Show(this, "Plug the stick in, turn that computer on and tap F12 again and again (on some computers F11, F9 or Esc) until a menu shows. Choose the USB stick.\n\nIf it still starts Windows, Secure Boot may be on. It can be turned off in that computer's setup screen.", "Using the stick on another computer", MessageBoxButtons.OK, MessageBoxIcon.Information);
                });
            else
                BottomLink("Back", delegate { ShowWelcome(); });
        }

        bool ConfirmRestart()
        {
            return MessageBox.Show(this, "Save your work and close other programs first. Restart now?", "Cherrystone USB Maker", MessageBoxButtons.OKCancel, MessageBoxIcon.Information) == DialogResult.OK;
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (busy)
            {
                if (MessageBox.Show(this, "The stick isn't finished. Stop and close?", "Cherrystone USB Maker", MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) != DialogResult.Yes)
                { e.Cancel = true; return; }
                cancel = true;
                if (worker != null) worker.Join(15000);
            }
            base.OnFormClosing(e);
        }

        protected override void OnFormClosed(FormClosedEventArgs e)
        {
            if (!keepCache) Engine.ClearCache();
            base.OnFormClosed(e);
        }
    }
}
