#!/bin/sh
# Cherrystone extras, part 3 (sourced by rootfs-config.sh, same $tmp and
# helpers): the browser's "can't reach this page" and history pages, the
# Notes and Calculator apps, and the update check.

mkdir -p "$tmp"/usr/share/cherrystone

# Stony, the Cherrystone mascot (named after the stone in a cherry): pixel pictures of
# its moods, drawn by branding/stony/make-stony.py. Used by Welcome, the tour,
# "not found" messages, empty lists, the offline bar and Cherry Run.
mkdir -p "$tmp"/usr/share/cherrystone/stony
cp "$BRAND"/stony/stony-*.png "$tmp"/usr/share/cherrystone/stony/
chmod 0644 "$tmp"/usr/share/cherrystone/stony/*.png

# Cherry Run, the little pixel-art runner (games/cherry-run.js), is a secret
# on the "This page didn't load" page below: click the sad grey cherry (or
# press Space) and it turns into the game. Nothing links to it.
# (games/cherry-run.html is only for trying the game out while working on it.)

# ------------------------------------------------- browser: page didn't load
# Shown by Cherrystone's Badwolf in place of WebKit's own error. @URL@ is
# the address that failed. The page shows its own address (not a file), so
# it can't load other files: the game's code is copied right into it.
{
cat <<'EOF'
<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Can't reach this page</title>
<style>
body { background: #ffffff; color: #202124; font-family: Cantarell, "DejaVu Sans", sans-serif; margin: 0; }
.box { max-width: 640px; margin: 0 auto; padding: 18px 20px; }
.box { margin-top: 50px; }
#game { display: none; justify-content: center; margin-top: 12px; }
/* Playing: the game gets the space, the message shrinks to a line */
body.playing .box { margin-top: 4px; padding-top: 6px; }
body.playing #sad, body.playing .url, body.playing p { display: none; }
body.playing h1 { font-size: 16px; margin-top: 4px; display: inline-block; margin-right: 10px; }
body.playing .b { margin-top: 4px; padding: 6px 14px; }
canvas { display: block; touch-action: none; image-rendering: -webkit-optimize-contrast;
         image-rendering: pixelated; image-rendering: crisp-edges; }
#sad { width: 48px; height: 52px; }
h1 { font-size: 22px; font-weight: normal; margin: 16px 0 2px; }
.url { color: #5f6368; word-break: break-all; font-size: 14px; }
p { color: #3c4043; margin: 8px 0 0; font-size: 14px; }
.b { display: inline-block; margin: 12px 8px 0 0; padding: 8px 16px; border-radius: 4px;
     text-decoration: none; font-size: 14px; cursor: pointer; border: none; font-family: inherit; }
.main { background: #d81e3c; color: #ffffff; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.24); }
.other { background: #f1f3f4; color: #202124; }
</style></head>
<body><div id="game"><canvas id="c" width="320" height="160" data-room="70"></canvas></div>
<div class="box">
<canvas id="sad" width="12" height="13"></canvas>
<h1>This page didn't load</h1>
<div class="url">@URL@</div>
<p>Check that you're online and the address is right. The site might also be down for a minute.</p>
<button class="b main" onclick="location.reload()">Try again</button>
<a class="b other" href="cherrystone:wifi">Connect to Wi-Fi</a>
</div>
<script>
if (!navigator.onLine)
  document.querySelector("h1").textContent = "You're offline";
// The secret: a sad grey cherry. Click it (or press Space) and it turns
// into Cherry Run. Until then the game is hidden and doesn't run.
window.CHERRY_HIDDEN = true;
(function () {
  var rows = [".......ggll.", "......g.lll.", ".....g......", "...rrrrrr...", "..rhhrrrrr..",
              ".rhhrrrrrrr.", ".rrrkrrrkrr.", ".rrrkrrrkrr.", ".rrrrrrrrrr.", ".rrrrkkkrrr.",
              "..drkrrrkrd.", "..ddrrrrrdd.", "...dddddd..."];
  var col = { g: "#5f6368", l: "#9aa0a6", r: "#bdc1c6", h: "#e8eaed", d: "#80868b", k: "#3c4043" };
  var sg = document.getElementById("sad").getContext("2d");
  for (var y = 0; y < rows.length; y++)
    for (var x = 0; x < 12; x++)
      if (rows[y][x] !== ".") { sg.fillStyle = col[rows[y][x]]; sg.fillRect(x, y, 1, 1); }
})();
// @CHERRY-RUN@
EOF
cat "$BRAND"/../games/cherry-run.js
cat <<'EOF'

(function () {
  var sad = document.getElementById("sad"), box = document.getElementById("game");
  function reveal() {
    if (started) return;
    document.body.className = "playing";
    box.style.display = "flex";
    cherryStart();
    press();                         // off it goes
  }
  sad.addEventListener("click", reveal);
  window.addEventListener("keydown", function (e) {
    if (!started && (e.key === " " || e.key === "ArrowUp")) { e.preventDefault(); e.stopPropagation(); reveal(); }
  }, true);
})();
</script>
</body></html>
EOF
} > "$tmp"/usr/share/cherrystone/error-bloom.html
# Plain Cherrystone: the same page without Cherry Run. At start-up
# cherrystone-edition.start points /run/cherrystone-error.html at one of them.
awk '{ print } /^\/\/ @CHERRY-RUN@/ { exit }' "$tmp"/usr/share/cherrystone/error-bloom.html \
	> "$tmp"/usr/share/cherrystone/error-plain.html
printf '</script>\n</body></html>\n' >> "$tmp"/usr/share/cherrystone/error-plain.html
chmod 0644 "$tmp"/usr/share/cherrystone/error-bloom.html "$tmp"/usr/share/cherrystone/error-plain.html
ln -sf /run/cherrystone-error.html "$tmp"/usr/share/cherrystone/error.html
mkdir -p "$tmp"/etc/local.d
makefile root:root 0755 "$tmp"/etc/local.d/cherrystone-edition.start <<'EOF'
#!/bin/sh
ln -sf "/usr/share/cherrystone/error-$(/usr/local/bin/cherrystone-edition).html" /run/cherrystone-error.html
EOF

# ------------------------------------------------------- browser: history
# Ctrl+H. The browser adds each page you visit to history.js next to this
# page (in ~/.local/share/cherrystone); cherrystone-browser copies it there.
makefile root:root 0644 "$tmp"/usr/share/cherrystone/history.html <<'EOF'
<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>History</title>
<style>
body { background: #ffffff; color: #202124; font-family: Cantarell, "DejaVu Sans", sans-serif; margin: 0; }
.wrap { max-width: 760px; margin: 0 auto; padding: 24px 16px; }
h1 { font-size: 24px; font-weight: normal; margin: 0 0 16px; }
.bar { display: flex; gap: 10px; margin-bottom: 18px; }
input { flex: 1; border: none; background: #f1f3f4; border-radius: 4px; padding: 9px 16px;
        font-size: 14px; font-family: inherit; outline: none; }
input:focus { background: #fff; box-shadow: 0 0 0 2px #d81e3c; }
.clear { background: #f1f3f4; color: #202124; border-radius: 4px; padding: 9px 16px;
         text-decoration: none; font-size: 14px; white-space: nowrap; }
h2 { font-size: 13px; color: #5f6368; font-weight: bold; margin: 22px 0 6px; }
a.row { display: flex; gap: 14px; padding: 7px 10px; border-radius: 4px; text-decoration: none; color: #202124; }
a.row:hover { background: #fde4e8; }
.t { color: #5f6368; font-size: 13px; width: 44px; flex: none; }
.n { flex: 1; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.d { color: #80868b; font-size: 13px; max-width: 220px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.empty { color: #5f6368; margin-top: 30px; text-align: center; }
</style></head>
<body><div class="wrap">
<h1>History</h1>
<div class="bar"><input id="q" placeholder="Search history" autofocus>
<a class="clear" href="cherrystone:clear-history" onclick="setTimeout(function () { location.reload(); }, 800)">Clear history</a></div>
<div id="list"></div>
</div>
<script>
var all = [];
function dec(s) {
  try { return new TextDecoder().decode(Uint8Array.from(atob(s), function (c) { return c.charCodeAt(0); })); }
  catch (e) { return ""; }
}
function H(u, t, when) { all.push({ u: dec(u), t: dec(t), w: when }); }
</script>
<script src="history.js"></script>
<script>
var list = document.getElementById("list"), q = document.getElementById("q");
function esc(s) { return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;"); }
function show() {
  var f = q.value.toLowerCase(), html = "", day = "", n = 0, seen = {};
  for (var i = all.length - 1; i >= 0 && n < 400; i--) {
    var e = all[i];
    if (f && (e.u + " " + e.t).toLowerCase().indexOf(f) < 0) continue;
    var d = new Date(e.w * 1000), ds = d.toDateString();
    if (seen[ds + e.u]) continue;
    seen[ds + e.u] = 1;
    if (ds !== day) { day = ds; html += "<h2>" + d.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" }) + "</h2>"; }
    var host = e.u.replace(/^https?:\/\//, "").split("/")[0];
    html += '<a class="row" href="' + esc(e.u) + '"><span class="t">' +
      ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2) + '</span><span class="n">' +
      esc(e.t || e.u) + '</span><span class="d">' + esc(host) + "</span></a>";
    n++;
  }
  list.innerHTML = html || '<p class="empty"><img src="file:///usr/share/cherrystone/stony/stony-sleepy-small.png" alt="" ' +
    'style="display:block;margin:0 auto 10px;image-rendering:pixelated">' + (f ? "Nothing matches." : "No history yet.") + "</p>";
}
q.oninput = show;
show();
</script>
</body></html>
EOF

# ------------------------------------------------------------------ Notes
# Notes are plain text files in Documents/Notes, saved as you type.
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-notes <<'EOF'
#!/usr/bin/env python3
import os, sys, time
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Pango
sys.path.insert(0, "/usr/lib/cherrystone")
import clockstyle
import touch

DIR = os.path.expanduser("~/Documents/Notes")
os.makedirs(DIR, exist_ok=True)
CSS = b"""
window { background: #ffffff; }
.side { background: #f1f3f4; }
.side row { padding: 8px 12px; border-radius: 4px; margin: 2px 6px; }
.side row:selected { background: #d81e3c; color: #ffffff; }
.side row:selected label { color: #ffffff; }
.when { font-size: 9px; color: #5f6368; }
button.new { background: #d81e3c; background-image: none; color: #ffffff; border: none;
             border-radius: 4px; padding: 6px 14px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.24); margin: 10px; }
button.new label { color: #ffffff; }
button.del { background: none; background-image: none; border: none; box-shadow: none; color: #5f6368; }
textview, textview text { background: #ffffff; color: #202124; font-size: 13px; }
"""


def title_of(path):
    try:
        with open(path) as f:
            line = next((l.strip() for l in f if l.strip()), "")
        return line[:40] or "Empty note"
    except OSError:
        return "Empty note"


class Notes(Gtk.Window):
    def __init__(self):
        super().__init__(title="Notes")
        self.set_icon_name("accessories-text-editor")
        self.set_default_size(760, 480)
        self.current, self.pending, self.loading = None, None, False
        paned = Gtk.Box()
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        side.get_style_context().add_class("side")
        side.set_size_request(220, -1)
        new = Gtk.Button(label="+  New note")
        new.get_style_context().add_class("new")
        new.connect("clicked", lambda *_: self.new_note())
        side.pack_start(new, False, False, 0)
        self.find = Gtk.SearchEntry(placeholder_text="Find a note")
        self.find.set_margin_start(10)
        self.find.set_margin_end(10)
        self.find.set_margin_bottom(6)
        self.find.connect("search-changed", lambda *_: self.refresh(select=self.current))
        side.pack_start(self.find, False, False, 0)
        self.connect("key-press-event", self.keys)
        self.list = Gtk.ListBox()
        self.list.get_style_context().add_class("side")
        self.list.connect("row-selected", self.pick)
        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sc.add(self.list)
        side.pack_start(sc, True, True, 0)
        delete = Gtk.Button(label="Delete this note")
        delete.get_style_context().add_class("del")
        delete.connect("clicked", lambda *_: self.delete())
        side.pack_end(delete, False, False, 6)
        paned.pack_start(side, False, False, 0)
        self.text = Gtk.TextView()
        self.text.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        for m in ("left", "right", "top", "bottom"):
            getattr(self.text, "set_%s_margin" % m)(22)
        self.text.get_buffer().connect("changed", self.changed)
        tsc = Gtk.ScrolledWindow()
        tsc.add(self.text)
        paned.pack_start(tsc, True, True, 0)
        self.add(paned)
        touch.fit(self, back=False)            # tablet mode: bigger words and buttons
        self.connect("delete-event", lambda *_: self.save() or False)
        self.connect("destroy", Gtk.main_quit)
        self.refresh()
        if not self.files():
            self.new_note()
        else:
            self.list.select_row(self.list.get_row_at_index(0))

    def keys(self, _w, e):
        if e.state & Gdk.ModifierType.CONTROL_MASK:
            if e.keyval in (Gdk.KEY_n, Gdk.KEY_N):
                self.new_note()
                return True
            if e.keyval in (Gdk.KEY_f, Gdk.KEY_F):
                self.find.grab_focus()
                return True
        return False

    def matches(self, path):
        words = self.find.get_text().lower().split()
        if not words:
            return True
        try:
            with open(path) as f:
                text = f.read().lower()
        except (OSError, UnicodeDecodeError):
            return False
        return all(w in text for w in words)

    def files(self):
        fs = [os.path.join(DIR, f) for f in os.listdir(DIR) if f.endswith(".txt")]
        return sorted(fs, key=os.path.getmtime, reverse=True)

    def refresh(self, select=None):
        self.loading = True
        for r in self.list.get_children():
            self.list.remove(r)
        for path in self.files():
            if not self.matches(path):
                continue
            row = Gtk.ListBoxRow()
            row.path = path
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            name = Gtk.Label(label=title_of(path), xalign=0)
            name.set_ellipsize(Pango.EllipsizeMode.END)
            when = Gtk.Label(label=time.strftime("%-d %b, ", time.localtime(os.path.getmtime(path))) +
                             clockstyle.hm(os.path.getmtime(path)), xalign=0)
            when.get_style_context().add_class("when")
            box.pack_start(name, False, False, 0)
            box.pack_start(when, False, False, 0)
            row.add(box)
            self.list.add(row)
            if path == select:
                self.list.select_row(row)
        self.list.show_all()
        self.loading = False

    def pick(self, lb, row):
        if self.loading or row is None or row.path == self.current:
            return
        path = row.path
        self.save()                            # this can fill the list again, so
        self.current = path                    # `row` may not be in it anymore
        try:
            data = open(path).read()
        except (OSError, UnicodeDecodeError):
            data = ""
        self.loading = True
        self.text.get_buffer().set_text(data)
        self.loading = False
        for r in self.list.get_children():     # keep the open one lit up
            if r.path == path and r is not self.list.get_selected_row():
                self.loading = True
                self.list.select_row(r)
                self.loading = False
        if not self.find.has_focus():
            self.text.grab_focus()

    def new_note(self):
        self.save()
        self.find.set_text("")
        for old in self.files():               # an empty one is already waiting: use that
            if os.path.getsize(old) == 0:
                self.refresh(select=old)
                if old != self.current:
                    self.pick(self.list, self.list.get_selected_row())
                self.text.grab_focus()
                return
        path = os.path.join(DIR, time.strftime("note-%Y%m%d-%H%M%S.txt"))
        open(path, "w").close()
        self.current = None
        self.refresh(select=path)
        row = self.list.get_selected_row()
        if row:
            self.pick(self.list, row)

    def changed(self, buf):
        if self.loading or not self.current:
            return
        if self.pending:
            GLib.source_remove(self.pending)
        self.pending = GLib.timeout_add(800, self.save)

    def save(self):
        if self.pending:
            GLib.source_remove(self.pending)
            self.pending = None
        if self.current:
            b = self.text.get_buffer()
            data = b.get_text(b.get_start_iter(), b.get_end_iter(), False)
            try:
                old = open(self.current).read()
            except OSError:
                old = None
            if data != old:
                with open(self.current, "w") as f:
                    f.write(data)
                self.refresh(select=self.current)
        return False

    def delete(self):
        if not self.current:
            return
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.NONE, text="Delete this note?")
        d.add_buttons("Cancel", 0, "Delete", 1)
        r = d.run()
        d.destroy()
        if r != 1:
            return
        os.remove(self.current)
        self.current = None
        self.loading = True
        self.text.get_buffer().set_text("")
        self.loading = False
        self.refresh()
        if self.files():
            self.list.select_row(self.list.get_row_at_index(0))
        else:
            self.new_note()


# Dark mode (Settings > Personalize): the same colour swap as the rest of Cherrystone
import re
_DARK = [('#ffffff', '#18181a'), ('#f8f9fa', '#1e1e21'), ('#f1f3f4', '#26262a'), ('#e8eaed', '#303035'), ('#dadce0', '#3c3c42'), ('#d7d9dc', '#303035'), ('#c4c7cc', '#3c3c42'), ('#fde4e8', '#4a1a26'), ('#fbe3e8', '#4a1a26'), ('#f9c9d2', '#5c1f2e'), ('#202124', '#ececef'), ('#3c4043', '#c8c8cc'), ('#5f6368', '#a0a0a6'), ('#80868b', '#8a8a90'), ('#9aa0a6', '#76767c'), ('#bdc1c6', '#5a5a60')]


try:                                       # Personalize > Accent colour
    import sys as _sys
    _sys.path.insert(0, "/usr/lib/cherrystone")
    from accent import accent as _accent
except Exception:
    def _accent(css):
        return css


def _darken(css):
    if open(os.path.expanduser("~/.config/cherrystone/theme")).read().strip() != "dark":
        return css
    s = css.decode()
    s = re.sub(r"(?<![-.\w])color: #ffffff", "color: @KEEPWHITE@", s)
    for i, (a, _) in enumerate(_DARK):
        s = re.sub(a, "@C%d@" % i, s, flags=re.I)
    for i, (_, b) in enumerate(_DARK):
        s = s.replace("@C%d@" % i, b)
    return s.replace("@KEEPWHITE@", "#ffffff").encode()


p = Gtk.CssProvider()
try:
    p.load_from_data(_accent(_darken(CSS)))
except Exception:
    p.load_from_data(_accent(CSS))
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
Notes().show_all()
Gtk.main()
EOF

# ------------------------------------------------------------- Calculator
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-calculator <<'EOF'
#!/usr/bin/env python3
import ast, operator, os, re
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, Pango

CSS = b"""
window { background: #ffffff; }
.screen { font-size: 30px; color: #202124; padding: 10px 6px; }
.prev { font-size: 12px; color: #5f6368; }
button { background: #f1f3f4; background-image: none; border: none; border-radius: 4px;
         font-size: 17px; min-height: 46px; box-shadow: 0 1px 2px rgba(0, 0, 0, 0.22); color: #202124; }
button:hover { background: #fde4e8; }
button.op { background: #fde4e8; color: #b3122f; }
button.eq { background: #d81e3c; color: #ffffff; }
button.eq label { color: #ffffff; }
"""
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow}


def calc(node):
    if isinstance(node, ast.Expression):
        return calc(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        a, b = calc(node.left), calc(node.right)
        if isinstance(node.op, ast.Pow) and (abs(b) > 1000 or abs(a) > 1e15):
            a = float(a)                   # not thousands of digits
        return OPS[type(node.op)](a, b)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = calc(node.operand)
        return -v if isinstance(node.op, ast.USub) else v
    raise ValueError


def ready(text):
    """What's typed, as Python: 50% is 0.5, 007 is 7, 2(3) is 2*3."""
    t = text.replace("^", "**").replace(",", ".")
    t = re.sub(r"(?<![\d.])0+(?=\d)", "", t)
    t = re.sub(r"(\d+\.?\d*(?:e[+-]?\d+)?|\.\d+|\))%", r"\1/100", t)
    t = re.sub(r"(?<=[\d.)])\(|(?<=\))(?=[\d.])", lambda m: "*" + m.group(), t)
    return t + ")" * (t.count("(") - t.count(")"))


def nice(v):
    if isinstance(v, complex) or v != v or v in (float("inf"), float("-inf")):
        raise ValueError
    if isinstance(v, int) and abs(v) >= 10 ** 15:
        v = float(v)                       # 1e+20, so it fits
    if isinstance(v, float):
        if v.is_integer() and abs(v) < 1e15:
            return str(int(v))
        return ("%.10g" % v)
    return str(v)


win = Gtk.Window(title="Calculator")
win.set_icon_name("accessories-calculator")
win.set_resizable(False)
win.connect("destroy", Gtk.main_quit)
box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
box.set_border_width(14)
prev = Gtk.Label(xalign=1)
prev.get_style_context().add_class("prev")
screen = Gtk.Label(label="0", xalign=1)
screen.get_style_context().add_class("screen")
screen.set_selectable(True)
for lb in (prev, screen):                  # a long sum doesn't stretch the window: you see its end
    lb.set_ellipsize(Pango.EllipsizeMode.START)
    lb.set_max_width_chars(1)
    lb.set_hexpand(True)
box.pack_start(prev, False, False, 0)
box.pack_start(screen, False, False, 0)
expr = [""]
done = [False]                             # the screen shows an answer: a digit starts a new sum


def update():
    screen.set_text(expr[0].replace("*", "×").replace("/", "÷") or "0")


def press(k):
    answer, done[0] = done[0], False
    if k == "C":
        expr[0] = ""
        prev.set_text("")
    elif k == "⌫":
        expr[0] = "" if answer else expr[0][:-1]
    elif k == "=":
        if not expr[0]:
            return
        try:
            r = nice(calc(ast.parse(ready(expr[0]), mode="eval")))
            prev.set_text(screen.get_text() + " =")
            expr[0] = r
            done[0] = True
        except ZeroDivisionError:
            prev.set_text("Can't divide by zero")
        except OverflowError:
            prev.set_text("That's too big")
        except Exception:
            prev.set_text("That doesn't add up")
    else:
        if answer and (k.isdigit() or k in ".("):
            expr[0] = ""
        expr[0] += {"×": "*", "÷": "/", "−": "-", ",": "."}.get(k, k)
    update()


grid = Gtk.Grid(row_spacing=8, column_spacing=8, column_homogeneous=True)
keys = ["C", "(", ")", "÷",
        "7", "8", "9", "×",
        "4", "5", "6", "−",
        "1", "2", "3", "+",
        "0", ".", "⌫", "="]
for i, k in enumerate(keys):
    b = Gtk.Button(label=k)
    b.set_size_request(64, -1)
    if k in "÷×−+":
        b.get_style_context().add_class("op")
    if k == "=":
        b.get_style_context().add_class("eq")
    b.connect("clicked", lambda _b, k=k: press(k))
    b.set_can_focus(False)
    grid.attach(b, i % 4, i // 4, 1, 1)
box.pack_start(grid, False, False, 0)


clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)


def key(w, e):
    ch = e.string
    if e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) or ch == "=":
        press("=")
    elif e.keyval == Gdk.KEY_BackSpace:
        press("⌫")
    elif e.keyval == Gdk.KEY_Escape or ch in ("c", "C"):
        press("C")
    elif e.state & Gdk.ModifierType.CONTROL_MASK and e.keyval in (Gdk.KEY_c, Gdk.KEY_C):
        clip.set_text(expr[0] or "0", -1)
    elif e.state & Gdk.ModifierType.CONTROL_MASK and e.keyval in (Gdk.KEY_v, Gdk.KEY_V):
        for c in (clip.wait_for_text() or "").strip()[:60].replace("×", "*").replace("÷", "/"):
            if c in "0123456789.+-*/()%^":
                press(c)
    elif ch and ch in "0123456789.,+-*/()%^":
        press(ch)
    else:
        return False
    return True


win.connect("key-press-event", key)
# Dark mode (Settings > Personalize): the same colour swap as the rest of Cherrystone
import re
_DARK = [('#ffffff', '#18181a'), ('#f8f9fa', '#1e1e21'), ('#f1f3f4', '#26262a'), ('#e8eaed', '#303035'), ('#dadce0', '#3c3c42'), ('#d7d9dc', '#303035'), ('#c4c7cc', '#3c3c42'), ('#fde4e8', '#4a1a26'), ('#fbe3e8', '#4a1a26'), ('#f9c9d2', '#5c1f2e'), ('#202124', '#ececef'), ('#3c4043', '#c8c8cc'), ('#5f6368', '#a0a0a6'), ('#80868b', '#8a8a90'), ('#9aa0a6', '#76767c'), ('#bdc1c6', '#5a5a60')]


try:                                       # Personalize > Accent colour
    import sys as _sys
    _sys.path.insert(0, "/usr/lib/cherrystone")
    from accent import accent as _accent
except Exception:
    def _accent(css):
        return css


def _darken(css):
    if open(os.path.expanduser("~/.config/cherrystone/theme")).read().strip() != "dark":
        return css
    s = css.decode()
    s = re.sub(r"(?<![-.\w])color: #ffffff", "color: @KEEPWHITE@", s)
    for i, (a, _) in enumerate(_DARK):
        s = re.sub(a, "@C%d@" % i, s, flags=re.I)
    for i, (_, b) in enumerate(_DARK):
        s = s.replace("@C%d@" % i, b)
    return s.replace("@KEEPWHITE@", "#ffffff").encode()


p = Gtk.CssProvider()
try:
    p.load_from_data(_accent(_darken(CSS)))
except Exception:
    p.load_from_data(_accent(CSS))
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
win.add(box)
# tablet mode: the keys fill the screen
_sys.path.insert(0, "/usr/lib/cherrystone")
import touch
if touch.fit(win, fill=True):
    win.get_style_context().add_class("calc")
    box.set_child_packing(grid, True, True, 0, Gtk.PackType.START)
    grid.set_row_homogeneous(True)
win.show_all()
screen.select_region(0, 0)          # don't open with the number highlighted
win.set_focus(None)
Gtk.main()
EOF

# ----------------------------------------------------------- update check
# Settings > About > Check for updates, and once per start-up (quietly).
# New versions are GitHub releases, named like v0.4-beta. Each build knows
# its version (/etc/cherrystone-release, from VERSION in the source), and a
# release with a higher number is newer. (Builds from before 0.3 don't have
# that file: for them, a release published more than 3 days after the build
# date counts as newer.)
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-update <<'EOF'
#!/bin/sh
# cherrystone-update [--quiet]: is there a newer Cherrystone?
REPO=damonite-dev/cherrystone-os
PAGE="https://github.com/$REPO/releases"
mine="$(head -n1 /etc/cherrystone-release 2>/dev/null)"
built="$(cat /etc/cherrystone-version 2>/dev/null | tr -dc 0-9)"
json="$(wget -q -T 15 -U cherrystone-update -O - "https://api.github.com/repos/$REPO/releases?per_page=1" 2>/dev/null)"
tag="$(printf '%s' "$json" | grep -o '"tag_name": *"[^"]*' | head -n1 | sed 's/.*"//')"
pub="$(printf '%s' "$json" | grep -o '"published_at": *"[0-9-]*' | head -n1 | grep -o '[0-9]\{4\}-[0-9][0-9]-[0-9][0-9]')"
name="$(printf '%s' "$json" | grep -o '"name": *"[^"]*' | head -n1 | sed 's/.*"//')"
if [ -z "$tag" ]; then
	[ "$1" = --quiet ] || notify-send -i cherrystone "Updates" "Couldn't check. Are you online?"
	exit 0
fi

# is version $1 newer than $2? (like 0.4-beta, 1.0, 1.0.2; a leading v is fine)
newer_than() {
	a="${1#v}"; b="${2#v}"
	an="${a%%-*}"; bn="${b%%-*}"
	set -f
	old_ifs="$IFS"; IFS=.
	set -- $an; a1="$(echo "${1:-0}" | tr -cd 0-9)"; a2="$(echo "${2:-0}" | tr -cd 0-9)"; a3="$(echo "${3:-0}" | tr -cd 0-9)"
	set -- $bn; b1="$(echo "${1:-0}" | tr -cd 0-9)"; b2="$(echo "${2:-0}" | tr -cd 0-9)"; b3="$(echo "${3:-0}" | tr -cd 0-9)"
	IFS="$old_ifs"; set +f
	for p in 1 2 3; do
		eval "x=\${a$p:-0}; y=\${b$p:-0}"
		[ "$x" -gt "$y" ] && return 0
		[ "$x" -lt "$y" ] && return 1
	done
	# the same numbers: a finished release beats a beta of it
	[ "$a" = "$an" ] && [ "$b" != "$bn" ] && return 0
	return 1
}

newer=no
if [ -n "$mine" ]; then
	newer_than "$tag" "$mine" && newer=yes
elif [ -n "$built" ] && [ -n "$pub" ]; then
	a="$(date -d "$(echo "$built" | sed 's/\(....\)\(..\)\(..\)/\1-\2-\3/')" +%s 2>/dev/null)"
	b="$(date -d "$pub" +%s 2>/dev/null)"
	[ -n "$a" ] && [ -n "$b" ] && [ $((b - a)) -gt $((3 * 86400)) ] && newer=yes
fi
if [ "$newer" = yes ]; then
	( act="$(notify-send -i cherrystone -t 0 "${name:-A new Cherrystone} is out" \
		"Write it to a USB stick and start from it. On an installed computer, choose Recovery > Fix Cherrystone: your settings and files stay." \
		-A get="Download")"
	  [ "$act" = get ] && cherrystone-browser "$PAGE" ) &
else
	[ "$1" = --quiet ] || notify-send -i cherrystone "Updates" "You have the newest Cherrystone${mine:+ ($mine)}."
fi
EOF

# ================================================================ the clock
# Secure websites (https) check the date. An old computer whose clock
# battery has died starts up in 2009 or so, and then every site says its
# certificate is wrong. So a clock that's older than this Cherrystone is
# moved up to the day it was made, and the real time comes from the
# internet as soon as you're online.
makefile root:root 0755 "$tmp"/etc/local.d/cherrystone-clock.start <<'EOF'
#!/bin/sh
built="$(cat /etc/cherrystone-version 2>/dev/null)"
case "$built" in [0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]) ;; *) exit 0 ;; esac
if [ "$(date +%Y%m%d)" -lt "$built" ]; then
	date -s "$(echo "$built" | sed 's/\(....\)\(..\)\(..\)/\1-\2-\3/') 12:00:00" >/dev/null 2>&1
fi
exit 0
EOF
mkdir -p "$tmp"/etc/NetworkManager/dispatcher.d
makefile root:root 0755 "$tmp"/etc/NetworkManager/dispatcher.d/50-cherrystone-time <<'EOF'
#!/bin/sh
# Just got online: set the clock from the internet
case "$2" in
up|connectivity-change)
	(ntpd -n -q -p pool.ntp.org >/dev/null 2>&1 ||
	 ntpd -n -q -p time.cloudflare.com >/dev/null 2>&1) & ;;
esac
exit 0
EOF

# Wi-Fi with a sign-in page (hotels, libraries, schools). NetworkManager
# asks a tiny test page now and then whether the internet works (once at
# connecting, then every 5 minutes; it's a few bytes). If the answer is a
# sign-in page instead, the browser opens on it, once per network. When the
# internet works it's left alone.
mkdir -p "$tmp"/etc/NetworkManager/conf.d
makefile root:root 0644 "$tmp"/etc/NetworkManager/conf.d/cherrystone-portal.conf <<'EOF'
[connectivity]
enabled=true
uri=http://nmcheck.gnome.org/check_network_status.txt
response=NetworkManager is online
interval=300
EOF
# A DNS cache: every page loads from a dozen or so sites, and without one
# each name is looked up over the network again on every visit. NetworkManager
# runs dnsmasq for it (a megabyte or two of memory).
makefile root:root 0644 "$tmp"/etc/NetworkManager/conf.d/cherrystone-dns.conf <<'EOF'
[main]
dns=dnsmasq
EOF
makefile root:root 0755 "$tmp"/etc/NetworkManager/dispatcher.d/60-cherrystone-portal <<'EOF'
#!/bin/sh
[ "$2" = connectivity-change ] || exit 0
shown=/run/cherrystone-portal-shown
case "$CONNECTIVITY_STATE" in
FULL|NONE) rm -f "$shown"; exit 0 ;;
PORTAL) ;;
*) exit 0 ;;
esac
[ -f "$shown" ] && exit 0
# whoever is using the screen (cherrystone-session gives them tty1)
user="$(stat -c %U /dev/tty1 2>/dev/null)"
case "$user" in ""|root|UNKNOWN) exit 0 ;; esac
touch "$shown"
# a plain http address: the network sends it on to its sign-in page
su -l "$user" -s /bin/sh -c 'DISPLAY=:0 XAUTHORITY=$HOME/.Xauthority cherrystone-browser http://nmcheck.gnome.org/check_network_status.txt' >/dev/null 2>&1 &
exit 0
EOF

# ======================================================= Chromebook keyboard
# On a Chromebook (also with MrChromebox's firmware) the top row sends
# F1-F10 and there's no Home, End, Page Up/Down or Delete. This makes them
# work like on ChromeOS: the top row does what its pictures say, and
# Search+arrows / Search+Backspace give the missing keys (Search+top row:
# the real F1-F10). A quick tap on Search still opens the apps.
# Other computers: nothing happens.
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-chromebook-keys <<'EOF'
#!/bin/sh
[ "$(cat /sys/class/dmi/id/sys_vendor 2>/dev/null)" = Google ] || exit 0
command -v keyd >/dev/null 2>&1 || exit 0

# What each top-row key is, left to right. Newer Chromebooks say so
# themselves; older ones all have the classic row.
map=""
for f in /sys/bus/serio/devices/*/function_row_physmap /sys/devices/platform/i8042/serio*/function_row_physmap; do
	[ -r "$f" ] && { map="$(cat "$f")"; break; }
done
what() {
	c="$(echo "$1" | tr a-f A-F)"
	[ ${#c} -eq 4 ] && c="${c#E0}"
	case "$c" in
	EA) echo A-left ;;          # back (in the browser)
	E9) echo A-right ;;         # forward
	E7) echo f5 ;;              # refresh
	91) echo f11 ;;             # full screen
	92) echo leftmeta ;;        # overview: the apps
	93) echo sysrq ;;           # screenshot
	94) echo brightnessdown ;;
	95) echo brightnessup ;;
	97) echo kbdillumdown ;;
	98) echo kbdillumup ;;
	9A) echo playpause ;;
	9B) echo micmute ;;
	A0) echo mute ;;
	AE) echo volumedown ;;
	B0) echo volumeup ;;
	esac
}
mkdir -p /etc/keyd
{
	echo "# Written by cherrystone-chromebook-keys at startup"
	echo "[ids]"
	echo "0001:0001"
	echo
	echo "[main]"
	i=1
	if [ -n "$map" ]; then
		for code in $map; do
			k="$(what "$code")"
			[ -n "$k" ] && echo "f$i = $k"
			i=$((i + 1))
		done
	else
		for k in A-left A-right f5 f11 leftmeta brightnessdown brightnessup mute volumedown volumeup; do
			echo "f$i = $k"
			i=$((i + 1))
		done
	fi
	echo "leftmeta = overload(search, leftmeta)"
	echo
	echo "[search:M]"
	echo "up = pageup"
	echo "down = pagedown"
	echo "left = home"
	echo "right = end"
	echo "backspace = delete"
	i=1
	while [ $i -le 10 ]; do echo "f$i = f$i"; i=$((i + 1)); done
} > /etc/keyd/default.conf
rc-service keyd start >/dev/null 2>&1 || keyd >/dev/null 2>&1 &
exit 0
EOF
makefile root:root 0755 "$tmp"/etc/local.d/chromebook-keys.start <<'EOF'
#!/bin/sh
exec /usr/local/sbin/cherrystone-chromebook-keys
EOF
