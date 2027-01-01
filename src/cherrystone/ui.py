#!/usr/bin/env python3
# Cherrystone's small screens, all in the same look as Settings and the
# sign-in screen. Installed as /usr/local/bin/cherrystone-ui:
#   wifi | power | slider volume|brightness | password | notifications |
#   profile | wallpaper | display | touchpad | tablet | about | update | shortcuts | tiles |
#   message TITLE HEADING TEXT
import atexit, json, os, re, shutil, signal, subprocess, sys, threading, time
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, Pango

sys.path.insert(0, "/usr/lib/cherrystone")
import clockstyle
import touch

HOME = os.path.expanduser("~")
CONF = os.path.join(HOME, ".config", "cherrystone")
GUEST = os.environ.get("USER") == "guest"

CSS = b"""
window.cherry { background: #ffffff; }
window.floating { border-radius: 8px; }
.title { font-size: 18pt; font-weight: 300; color: #202124; }
.big { font-size: 22.5pt; font-weight: 300; color: #202124; }
.sub { color: #5f6368; }
.small { font-size: 8.5pt; color: #5f6368; }
.error { color: #c5221f; }
.bold { font-weight: bold; color: #202124; }
.kbd { background: #f1f3f4; border-radius: 4px; padding: 2px 8px; color: #202124; font-weight: bold; }
.card { background: #f1f3f4; border-radius: 8px; padding: 10px 14px; margin: 1px 3px 4px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.24); }
button.main { background: #d81e3c; background-image: none; color: #ffffff; border: none;
              border-radius: 4px; padding: 7px 18px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.24); text-shadow: none; }
button.main label { color: #ffffff; }
button.main:hover { background: #b3122f; box-shadow: 0 2px 6px rgba(0, 0, 0, 0.30); }
button.main:disabled { background: #e8a3ae; box-shadow: none; }
button.plain { background: #f1f3f4; background-image: none; border: none; border-radius: 4px;
               padding: 7px 18px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.24); color: #202124; text-shadow: none; }
button.plain:hover { background: #fde4e8; }
button.plain:disabled { box-shadow: none; }
button.plain:disabled label { color: #9aa0a6; }
button.link { background: none; background-image: none; border: none; box-shadow: none;
              color: #d81e3c; padding: 4px 6px; }
button.link label { color: #d81e3c; }
button.round { background: #f1f3f4; background-image: none; border: none; border-radius: 24px;
               min-width: 46px; min-height: 46px; padding: 0; box-shadow: none; }
button.round:hover { background: #fde4e8; }
button.icon { background: none; background-image: none; border: none; box-shadow: none;
              border-radius: 4px; padding: 4px; }
button.icon:hover { background: #fde4e8; }
radiobutton.seg, button.seg { background: #f1f3f4; background-image: none; border: none; box-shadow: none;
              border-radius: 4px; padding: 6px 14px; color: #202124; }
button.seg:checked { background: #d81e3c; color: #ffffff; }
button.seg:checked label { color: #ffffff; }
list.cherry, list.cherry row { background: #ffffff; }
list.cherry row { padding: 8px 10px; border-radius: 4px; }
list.cherry row:hover { background: #f8eef0; }
list.cherry row:selected { background: #fde4e8; color: #202124; }
entry { border-radius: 4px 4px 0 0; padding: 6px 14px; }
entry:focus { border-color: #d81e3c; box-shadow: inset 0 0 0 1px #d81e3c; }
scale trough, scale highlight { min-height: 4px; border: none; border-radius: 100px; }
scale highlight { background: #d81e3c; }
scale slider { background: #d81e3c; background-image: none; border: none; border-radius: 100px;
               min-width: 16px; min-height: 16px; margin: -6px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.24); }
switch { background: #ffffff; border: 2px solid #202124; border-radius: 100px; }
switch slider { background: #202124; border: none; border-radius: 100px; min-width: 18px; min-height: 18px; margin: 1px; }
switch:checked { background: #d81e3c; border-color: #d81e3c; }
switch:checked slider { background: #ffffff; }
flowbox flowboxchild { padding: 6px; border-radius: 4px; }
flowbox flowboxchild:hover { background: #f8eef0; }
flowbox flowboxchild:selected { background: #fde4e8; }
progressbar trough { min-height: 8px; border-radius: 100px; background: #f1f3f4; border: none; }
progressbar progress { min-height: 8px; border-radius: 100px; background: #d81e3c; border: none; }
/* smooth hover and a darker press, like a real button */
button, list.cherry row, flowbox flowboxchild { transition: background-color 150ms ease-out, color 150ms ease-out; }
button label, button image { transition: none; -gtk-icon-transform: none; }
button.main:active { background: #8e0f26; }
button.plain:active, button.round:active, button.icon:active, list.cherry row:active { background: #f9c9d2; }
/* setup: a big card in the middle of a dark screen, like the first-start setup
   (welcome.py), with Stony on the left */
window.setup { background: #1d0a10; }
.setup .setupcard { background: #ffffff; box-shadow: 0 8px 32px rgba(0, 0, 0, 0.45); }
.setup .side { background: alpha(#d81e3c, 0.1); }
.setup .side .brand { color: #d81e3c; font-size: 13pt; font-weight: 300; }
.setup .title { font-size: 25.5pt; }
.setup.tiny .title { font-size: 16pt; }
.setup .setupcard .sub { font-size: 10.5pt; }
/* the installer: step bars, Stony's speech, the "will be erased" box */
.dot { min-height: 4px; border-radius: 100px; background: #dadce0; }
.dot.on { background: #d81e3c; }
.code { font-family: "DejaVu Sans Mono", monospace; font-size: 13pt; color: #202124; }
.stepno { font-size: 8.5pt; color: #d81e3c; font-weight: bold; }
.bubble { background: #f1f3f4; border-radius: 8px; padding: 8px 12px; color: #202124; }
button.pick { background: #f1f3f4; background-image: none; border: 2px solid transparent; border-radius: 8px;
              box-shadow: none; padding: 5px 8px; }
button.pick:hover { background: #fde4e8; }
button.pick.on { border-color: #d81e3c; background: #ffffff; }
button.mini { padding: 0 6px; min-height: 0; }
.danger { background: #fde4e8; border-left: 4px solid #c5221f; border-radius: 4px; padding: 10px 14px; }
"""


# ------------------------------------------------------------------ helpers

def run(cmd):
    """Start something and don't wait (a shell command, or an argv list)."""
    subprocess.Popen(cmd, shell=isinstance(cmd, str), start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def out(cmd, timeout=10):
    try:
        return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True,
                              text=True, timeout=timeout).stdout.strip()
    except Exception:
        return ""


def ok(cmd, **kw):
    try:
        return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw).returncode == 0
    except Exception:
        return False


def notify(title, body="", icon="cherrystone"):
    run(["notify-send", "-i", icon, title, body])


def read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(data)


def icon(names, size):
    theme = Gtk.IconTheme.get_default()
    names = names.split()
    pick = next((n for n in names if theme.has_icon(n)), names[-1])
    img = Gtk.Image.new_from_icon_name(pick, Gtk.IconSize.DIALOG)
    img.set_pixel_size(size)
    return img


def label(text, *classes, xalign=0, wrap=False, markup=False):
    lab = Gtk.Label(xalign=xalign)
    lab.set_markup(text) if markup else lab.set_text(text)
    for c in classes:
        lab.get_style_context().add_class(c)
    if wrap:
        lab.set_line_wrap(True)
        lab.set_max_width_chars(48)
    return lab


def button(text, kind="plain", action=None):
    b = Gtk.Button(label=text)
    b.get_style_context().add_class(kind)
    if action:
        b.connect("clicked", lambda *_: action())
    return b


def picture(path, size):
    try:
        return Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, True))
    except Exception:
        return icon("avatar-default", size)


def face_path():
    p = os.path.join(HOME, ".face")
    return p if os.path.isfile(p) else "/usr/share/cherrystone/avatar-default.png"


def window(title, icon_name="cherrystone", width=440, heading=None):
    """A normal window: white, a big title, Esc closes it."""
    win = Gtk.Window(title=title)
    win.set_icon_name(icon_name)
    win.set_position(Gtk.WindowPosition.CENTER)
    win.set_resizable(False)
    win.get_style_context().add_class("cherry")
    win.connect("destroy", Gtk.main_quit)
    # Esc closes it (not while it can't be closed, like halfway through installing)
    win.connect("key-press-event", lambda w, e: e.keyval == Gdk.KEY_Escape and w.get_deletable() and w.destroy())
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    box.set_border_width(22)
    box.set_size_request(width, -1)
    box.pack_start(label(heading or title, "title"), False, False, 0)
    win.add(box)
    touch.fit(win)                                 # tablet mode: fills the screen
    return win, box


def setup_window(title, width):
    """For installing: a big card that has the whole screen to itself, with
    Stony on its left. Returns the window, the box for what goes in it (the
    title is in there already, like in window()), and mood(name), which
    changes Stony's face. In tablet mode it's a normal window and mood is
    None: the on-screen keyboard needs its part of the screen."""
    if touch.mode() != "off":
        return window(title, "cherrystone", width) + (None,)
    win = Gtk.Window(title=title)
    win.set_icon_name("cherrystone")
    win.get_style_context().add_class("setup")
    win.connect("destroy", Gtk.main_quit)
    d = Gdk.Display.get_default()
    g = (d.get_primary_monitor() or d.get_monitor(0)).get_geometry()
    # as big as fits, up to 980 x 600; on a small screen Stony gets less room,
    # and on a 640 x 480 one the card is the whole screen, without Stony
    tiny = g.width < 760
    cw, ch = (g.width, g.height) if tiny else (min(g.width - 64, 980), min(g.height - 48, 600))
    sw = cw * 34 // 100 if cw > 800 else 150

    class Card(Gtk.Box):
        # exactly this size, however big a page would like to be
        def do_get_preferred_width(self):
            return cw, cw

        def do_get_preferred_height(self):
            return ch, ch

        def do_get_preferred_height_for_width(self, _width):
            return ch, ch
    card = Card(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
    card.get_style_context().add_class("setupcard")
    side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    side.get_style_context().add_class("side")
    side.set_size_request(sw, -1)
    face = Gtk.Image()
    side.pack_start(face, True, True, 0)
    brand = label("Cherrystone", "brand", xalign=0.5)
    brand.set_margin_bottom(24)
    side.pack_end(brand, False, False, 0)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    box.set_border_width(28 if ch > 560 else 20)
    box.pack_start(label(title, "title", wrap=True), False, False, 0)
    if tiny:
        win.get_style_context().add_class("tiny")
    else:
        card.pack_start(side, False, False, 0)
    card.pack_start(box, True, True, 0)
    win.add(card)
    win.set_default_size(g.width, g.height)
    win.fullscreen()

    def mood(name):
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file((STONY % name).replace("-small", ""))
            n = 2 if sw > 200 else 1                  # whole steps, so the pixels stay square
            face.set_from_pixbuf(pb.scale_simple(pb.get_width() * n, pb.get_height() * n,
                                                 GdkPixbuf.InterpType.NEAREST))
        except GLib.Error:
            pass
    return win, box, mood


def buttons(box, *items):
    """A row of buttons at the bottom right; items are Gtk.Buttons."""
    row = Gtk.Box(spacing=8)
    for b in reversed(items):
        row.pack_end(b, False, False, 0)
    box.pack_end(row, False, False, 0)
    return row


def single(name):
    """Only one of these at a time: a second click on the same thing closes it."""
    pidf = "/tmp/cherrystone-%s.%d" % (name, os.getuid())
    try:
        pid = int(open(pidf).read())
        if "cherrystone-ui" in read("/proc/%d/cmdline" % pid).replace("\0", " "):
            os.kill(pid, signal.SIGTERM)
            os.remove(pidf)
            sys.exit(0)
    except (OSError, ValueError):
        pass
    write(pidf, str(os.getpid()))
    atexit.register(lambda: os.path.exists(pidf) and os.remove(pidf))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))


def popup(name, width=320):
    """A little panel next to the side bar, at the bottom; clicking elsewhere closes it."""
    single(name)
    win = Gtk.Window(title=name)
    win.set_wmclass("CherryQuick", "CherryQuick")
    screen = win.get_screen()
    if screen.is_composited() and screen.get_rgba_visual():   # round corners need see-through ones
        win.set_visual(screen.get_rgba_visual())
        win.get_style_context().add_class("floating")
    win.set_decorated(False)
    win.set_skip_taskbar_hint(True)
    win.set_keep_above(True)
    win.set_resizable(False)
    for c in ("cherry", "pop"):
        win.get_style_context().add_class(c)
    win.connect("destroy", Gtk.main_quit)
    win.connect("focus-out-event", lambda *_: win.destroy())
    win.connect("key-press-event", lambda w, e: e.keyval == Gdk.KEY_Escape and w.destroy())
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    box.set_border_width(18)
    box.set_size_request(width, -1)
    win.add(box)

    def place():
        win.show_all()
        w, h = win.get_size()
        d = Gdk.Display.get_default()
        g = (d.get_primary_monitor() or d.get_monitor(0)).get_geometry()
        try:
            bar = int(60 * float(os.environ.get("CHERRYSTONE_SCALE", "1")) + 0.5)
        except ValueError:
            bar = 60
        gap = bar * 8 // 60                       # a small gap, so it floats like a card
        win.move(g.x + bar + gap, g.y + g.height - h - gap)   # next to the side bar
        win.present()
    return win, box, place


def round_button(text, icons, action, close=None):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    b = Gtk.Button()
    b.get_style_context().add_class("round")
    b.add(icon(icons, 20))
    b.set_halign(Gtk.Align.CENTER)
    b.set_tooltip_text(text)

    def go(*_):
        if close:
            close()
        action() if callable(action) else run(action)
    b.connect("clicked", go)
    box.pack_start(b, False, False, 0)
    box.pack_start(label(text, "small", xalign=0.5), False, False, 0)
    return box


def in_thread(work, done):
    """Run work() in the background, then done(result) back in the window."""
    def go():
        r = work()
        GLib.idle_add(lambda: done(r) and False)
    threading.Thread(target=go, daemon=True).start()


def mixer():
    for ctl in ("Master", "PCM"):
        if ok(["amixer", "sget", ctl]):
            return ctl
    return None


def has_backlight():
    return "backlight" in out("brightnessctl -l -c backlight")


def brightness():
    m, c = out("brightnessctl -c backlight max"), out("brightnessctl -c backlight get")
    return int(c) * 100 // int(m) if m.isdigit() and c.isdigit() and int(m) > 0 else 100


def scale_row(icons, value, minimum, on_change):
    row = Gtk.Box(spacing=10)
    row.pack_start(icon(icons, 22), False, False, 0)
    sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, minimum, 100, 5)
    sc.set_draw_value(False)
    sc.set_value(value)
    pending = {}

    def changed(s):
        if "id" in pending:
            GLib.source_remove(pending.pop("id"))

        def apply():
            pending.pop("id", None)
            on_change(int(s.get_value()))
            return False
        pending["id"] = GLib.timeout_add(120, apply)
    sc.connect("value-changed", changed)
    row.pack_start(sc, True, True, 0)
    return row


# ------------------------------------------------------------------ message

STONY = "/usr/share/cherrystone/stony/stony-%s-small.png"   # Stony, the mascot: happy, excited, sad, sleepy


def stony(mood):
    img = Gtk.Image.new_from_file(STONY % mood)
    img.set_halign(Gtk.Align.START)
    return img


def message(title, heading, text, extra=None, mood="sad"):
    win, box = window(title, heading=heading, width=380)
    face = stony(mood)
    box.pack_start(face, False, False, 0)
    box.reorder_child(face, 0)         # Stony above the heading (sad, unless it's good news)
    box.pack_start(label(text, "sub", wrap=True), False, False, 0)
    items = []
    if extra:
        items.append(button(extra[0], "plain", lambda: (run(extra[1]), win.destroy())))
    items.append(button("Close", "main", win.destroy))
    buttons(box, *items)
    win.show_all()


# --------------------------------------------------------------------- Wi-Fi

def signal_icon(strength):
    s = int(strength or 0)
    n = "excellent" if s >= 75 else "good" if s >= 50 else "ok" if s >= 25 else "weak"
    return "network-wireless-signal-%s-symbolic" % n


def wifi():
    if "wifi" not in out("nmcli -t -f type dev").split():
        return message("Wi-Fi", "No Wi-Fi adapter found",
                       "Your Wi-Fi chip may need firmware Cherrystone doesn't include. "
                       "A small USB Wi-Fi adapter usually works.",
                       ("Network settings", "nm-connection-editor"))
    single("wifi")
    win, box = window("Wi-Fi", "network-wireless", 420)
    status = label("Looking for networks...", "sub", wrap=True)
    spin = Gtk.Spinner()
    top = Gtk.Box(spacing=8)
    top.pack_start(spin, False, False, 0)
    top.pack_start(status, True, True, 0)
    box.pack_start(top, False, False, 0)
    lb = Gtk.ListBox()
    lb.get_style_context().add_class("cherry")
    lb.set_selection_mode(Gtk.SelectionMode.NONE)
    sc = Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sc.set_size_request(-1, 300)
    sc.add(lb)
    box.pack_start(sc, True, True, 0)
    state = {"busy": False}

    def networks():
        known = set(out(["nmcli", "-t", "--escape", "no", "-f", "NAME", "con", "show"]).splitlines())
        nets, seen = [], set()
        for line in out(["nmcli", "-t", "--escape", "no", "-f", "IN-USE,SIGNAL,SECURITY,SSID",
                         "dev", "wifi", "list"]).splitlines():
            parts = line.split(":", 3)
            if len(parts) < 4 or not parts[3] or parts[3] in seen:
                continue
            seen.add(parts[3])
            nets.append({"on": parts[0] == "*", "signal": parts[1], "secure": parts[2] not in ("", "--"),
                         "ssid": parts[3], "known": parts[3] in known})
        nets.sort(key=lambda n: (not n["on"], -int(n["signal"] or 0)))
        return nets

    def busy(on):
        spin.set_visible(on)
        spin.start() if on else spin.stop()

    def fill(nets, final=True):
        for r in lb.get_children():
            lb.remove(r)
        if final:
            busy(False)
        on = next((n["ssid"] for n in nets if n["on"]), None)
        status.get_style_context().remove_class("error")
        status.set_text(("Connected to %s." % on) if on else "Pick a network." if nets else
                        "Looking for networks..." if not final else "No networks found nearby.")
        if not nets:
            # Nothing (yet): thinking Stony while it looks, sleepy Stony if there's nothing
            row = Gtk.ListBoxRow()
            row.set_activatable(False)
            row.net = None
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            v.set_margin_top(40)
            p = stony("sleepy" if final else "thinking")
            p.set_halign(Gtk.Align.CENTER)
            v.pack_start(p, False, False, 0)
            v.pack_start(label("Stony couldn't find any Wi-Fi. Move closer to the router, "
                               "then press Refresh." if final else "Stony is looking around...",
                               "sub", xalign=0.5, wrap=True), False, False, 0)
            row.add(v)
            lb.add(row)
        for n in nets:
            row = Gtk.ListBoxRow()
            row.net = n
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            h = Gtk.Box(spacing=12)
            h.pack_start(icon(signal_icon(n["signal"]), 20), False, False, 0)
            names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            nm = label(n["ssid"], "bold")
            nm.set_ellipsize(Pango.EllipsizeMode.END)
            names.pack_start(nm, False, False, 0)
            names.pack_start(label("Connected" if n["on"] else "Saved" if n["known"]
                                   else "Secured" if n["secure"] else "Open", "small"), False, False, 0)
            h.pack_start(names, True, True, 0)
            if n["secure"]:
                h.pack_end(icon("changes-prevent-symbolic system-lock-screen-symbolic", 16), False, False, 0)
            v.pack_start(h, False, False, 0)
            rev = Gtk.Revealer()
            pw_row = Gtk.Box(spacing=8)
            entry = Gtk.Entry()
            entry.set_visibility(False)
            entry.set_placeholder_text("Password")
            go = button("Connect", "main")
            pw_row.pack_start(entry, True, True, 0)
            pw_row.pack_start(go, False, False, 0)
            rev.add(pw_row)
            v.pack_start(rev, False, False, 0)
            row.add(v)
            row.rev, row.entry = rev, entry
            entry.connect("activate", lambda e, n=n: connect(n, e.get_text()))
            go.connect("clicked", lambda b, n=n, e=entry: connect(n, e.get_text()))
            lb.add(row)
        lb.show_all()

    def activated(lb, row):
        n = row.net
        if n is None or state["busy"] or n["on"]:
            return
        if n["secure"] and not n["known"]:
            for r in lb.get_children():
                if r is not row:
                    r.rev.set_reveal_child(False)
            row.rev.set_reveal_child(True)
            row.entry.grab_focus()
        else:
            connect(n, None)
    lb.set_activate_on_single_click(True)
    lb.connect("row-activated", activated)

    def connect(n, pw):
        if state["busy"] or (n["secure"] and not n["known"] and not pw):
            return
        state["busy"] = True
        status.get_style_context().remove_class("error")
        status.set_text("Connecting to %s..." % n["ssid"])

        def work():
            if n["known"]:
                return ok(["nmcli", "con", "up", "id", n["ssid"]], timeout=60)
            cmd = ["nmcli", "dev", "wifi", "connect", n["ssid"]] + (["password", pw] if pw else [])
            if ok(cmd, timeout=60):
                return True
            ok(["nmcli", "con", "delete", "id", n["ssid"]])
            return False

        busy(True)

        def done(good):
            state["busy"] = False
            busy(False)
            if good:
                notify("Wi-Fi", "Connected to %s" % n["ssid"], "network-wireless")
                win.destroy()
            else:
                status.set_text("Couldn't connect to %s. Check the password and try again." % n["ssid"])
                status.get_style_context().add_class("error")
                n["known"] = False
            return False
        in_thread(work, done)

    def refresh(rescan=True):
        if rescan:
            status.set_text("Looking for networks...")
            busy(True)
            if not [r for r in lb.get_children() if getattr(r, "net", None)]:
                fill([], final=False)      # thinking Stony while it looks

        def work():
            if rescan:
                ok(["nmcli", "dev", "wifi", "rescan"], timeout=15)
                time.sleep(2)
            return networks()
        in_thread(work, fill)

    adv = button("Hidden network or advanced...", "link", lambda: run("nm-connection-editor"))
    row = buttons(box, button("Refresh", "plain", refresh), button("Done", "main", win.destroy))
    row.pack_start(adv, False, False, 0)
    win.show_all()
    fill(networks(), final=False)
    refresh()


# --------------------------------------------------------------------- power

def power():
    win, box, place = popup("power", 300)
    top = Gtk.Box(spacing=12)
    top.pack_start(picture(face_path(), 48), False, False, 0)
    names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    names.set_valign(Gtk.Align.CENTER)
    names.pack_start(label("Guest" if GUEST else (read(CONF + "/name") or "Cherrystone"), "bold"), False, False, 0)
    names.pack_start(label("Browsing as a guest" if GUEST else "Signed in", "small"), False, False, 0)
    top.pack_start(names, True, True, 0)
    box.pack_start(top, False, False, 0)
    grid = Gtk.Grid(column_spacing=8, column_homogeneous=True)
    items = [] if GUEST else [("Lock", "system-lock-screen-symbolic", "cherrystone-lock")]
    items += [("Sign out", "system-log-out-symbolic", "openbox --exit"),
              ("Restart", "system-reboot-symbolic", "cherrystone-power restart"),
              ("Shut down", "system-shutdown-symbolic", "cherrystone-power off")]
    for i, (t, ic, cmd) in enumerate(items):
        grid.attach(round_button(t, ic, cmd, win.destroy), i, 0, 1, 1)
    box.pack_start(grid, False, False, 0)
    box.pack_start(label("Anything not saved to a USB stick or online is lost when it turns off."
                         if not (os.path.isdir("/persist") or os.path.ismount("/media/.save"))
                         else "Your stuff is kept when it turns off.",
                         "small", wrap=True), False, False, 0)
    place()


# ------------------------------------------------------------------- sliders

def slider(kind):
    if kind == "volume":
        ctl = mixer()
        if not ctl:
            return notify("Volume", "No sound card found", "audio-volume-muted")
        m = re.search(r"\[(\d+)%\]", out(["amixer", "sget", ctl]))
        value, minimum, icons, title = int(m.group(1)) if m else 50, 0, "audio-volume-high-symbolic", "Volume"
        apply = lambda v: run(["amixer", "-q", "sset", ctl, "%d%%" % v, "unmute"])
    else:
        if not has_backlight():
            return notify("Brightness", "This screen's brightness can't be changed from here", "display-brightness")
        value, minimum, icons, title = brightness(), 5, "display-brightness-symbolic", "Brightness"
        apply = lambda v: run(["doas", "/usr/bin/brightnessctl", "-c", "backlight", "-q", "set", "%d%%" % v])
    win, box, place = popup("slider", 320)
    box.pack_start(label(title, "bold"), False, False, 0)
    box.pack_start(scale_row(icons, value, minimum, apply), False, False, 0)
    place()
    return True


# ------------------------------------------------------------------ password

def password():
    win, box = window("Password", "dialog-password", 400)
    box.pack_start(label("For signing in, unlocking the screen and the rescue console. " +
                         ("Your files are encrypted, so it opens them too, every time this computer starts. "
                          "If you forget it, they're gone for good." if os.path.exists("/dev/mapper/cherrystone-files")
                          else "Leave both empty to remove it (then Enter is enough)."), "sub", wrap=True), False, False, 0)
    a, b = Gtk.Entry(), Gtk.Entry()
    for e, hint in ((a, "New password"), (b, "Type it again")):
        e.set_visibility(False)
        e.set_placeholder_text(hint)
        box.pack_start(e, False, False, 0)
    err = label("", "error", wrap=True)
    box.pack_start(err, False, False, 0)

    def save(*_):
        if a.get_text() != b.get_text():
            err.set_text("The two passwords don't match.")
            return
        r = subprocess.run(["doas", "/usr/local/sbin/cherrystone-setpass"], input=(a.get_text() + "\n").encode(),
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        if r.returncode != 0:
            why = [l[7:] for l in r.stderr.decode(errors="replace").splitlines() if l.startswith("ERROR: ")]
            err.set_text(why[0] + "." if why else "Couldn't change the password.")
            return
        notify("Password", "Password set." if a.get_text() else "Password removed.", "dialog-password")
        win.destroy()
    b.connect("activate", save)
    a.connect("activate", lambda *_: b.grab_focus())
    buttons(box, button("Cancel", "plain", win.destroy), button("Save", "main", save))
    win.show_all()


# ------------------------------------------------------------- notifications

def notifications():
    single("notifications")
    win, box = window("Notifications", "preferences-system-notifications", 420)
    dnd = Gtk.Box(spacing=10)
    dnd.pack_start(label("Do not disturb", "bold"), True, True, 0)
    sw = Gtk.Switch()
    sw.set_active(out("dunstctl is-paused") == "true")
    sw.connect("notify::active", lambda s, *_: run(["dunstctl", "set-paused", "true" if s.get_active() else "false"]))
    dnd.pack_end(sw, False, False, 0)
    box.pack_start(dnd, False, False, 0)
    lst = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    sc = Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sc.set_size_request(-1, 280)
    sc.add(lst)
    box.pack_start(sc, True, True, 0)

    def fill():
        for c in lst.get_children():
            lst.remove(c)
        try:
            items = json.loads(out("dunstctl history"))["data"][0]
        except Exception:
            items = []
        items = [i for i in items if i.get("appname", {}).get("data") != "osd"]
        if not items:
            zz = stony("sleepy")
            zz.set_halign(Gtk.Align.CENTER)
            lst.pack_start(zz, False, False, 24)
            lst.pack_start(label("No notifications. Stony is taking a nap.", "sub", xalign=0.5), False, False, 0)
        for i in items:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            card.get_style_context().add_class("card")
            card.pack_start(label(i.get("appname", {}).get("data", ""), "small"), False, False, 0)
            card.pack_start(label(i.get("summary", {}).get("data", ""), "bold", wrap=True), False, False, 0)
            body = re.sub(r"<[^>]*>", "", i.get("body", {}).get("data", ""))
            if body.strip():
                card.pack_start(label(body, "sub", wrap=True), False, False, 0)
            lst.pack_start(card, False, False, 0)
        lst.show_all()

    buttons(box, button("Clear all", "plain", lambda: (ok(["dunstctl", "history-clear"]), fill())),
            button("Close", "main", win.destroy))
    fill()
    win.show_all()


# ------------------------------------------------------------------- profile

def profile():
    win, box = window("Your name and picture", "avatar-default", 400)
    box.pack_start(label("Shown on the sign-in screen, the lock screen and the shelf.", "sub", wrap=True),
                   False, False, 0)
    state = {"pic": None}
    row = Gtk.Box(spacing=16)
    img = Gtk.Image()
    img.set_from_pixbuf(picture(face_path(), 96).get_pixbuf() or None)
    holder = Gtk.Box()
    holder.pack_start(img, False, False, 0)
    row.pack_start(holder, False, False, 0)
    right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    right.set_valign(Gtk.Align.CENTER)
    name = Gtk.Entry()
    name.set_text(read(CONF + "/name") or "Cherrystone")
    name.set_max_length(40)
    right.pack_start(name, False, False, 0)

    def choose():
        f = pick_picture(win)
        if f:
            try:
                img.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(f, 96, 96, True))
                state["pic"] = f
            except GLib.Error:
                notify("Your picture", "That file isn't a picture Cherrystone can read.")
    right.pack_start(button("Change picture...", "plain", choose), False, False, 0)
    row.pack_start(right, True, True, 0)
    box.pack_start(row, False, False, 0)

    def save(*_):
        write(CONF + "/name", name.get_text().strip()[:40] + "\n")
        if state["pic"]:
            try:
                p = GdkPixbuf.Pixbuf.new_from_file_at_scale(state["pic"], 112, 112, True)
                p.savev(os.path.join(HOME, ".face"), "png", [], [])
            except GLib.Error:
                pass
        run("cherrystone-shelf")
        notify("Your name and picture", "Saved.")
        win.destroy()
    name.connect("activate", save)
    buttons(box, button("Cancel", "plain", win.destroy), button("Save", "main", save))
    win.show_all()


def pick_picture(parent):
    d = Gtk.FileChooserDialog(title="Choose a picture", transient_for=parent, action=Gtk.FileChooserAction.OPEN)
    d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Choose", Gtk.ResponseType.OK)
    f = Gtk.FileFilter()
    f.set_name("Pictures")
    for p in ("*.png", "*.jpg", "*.jpeg", "*.PNG", "*.JPG", "*.JPEG", "*.webp", "*.gif"):
        f.add_pattern(p)
    d.add_filter(f)
    pics = os.path.join(HOME, "Pictures")
    if os.path.isdir(pics):
        d.set_current_folder(pics)
    prev = Gtk.Image()
    d.set_preview_widget(prev)

    def update(chooser):
        fn = chooser.get_preview_filename()
        try:
            prev.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(fn, 180, 180, True))
            chooser.set_preview_widget_active(True)
        except Exception:
            chooser.set_preview_widget_active(False)
    d.connect("update-preview", update)
    r = d.run()
    fn = d.get_filename() if r == Gtk.ResponseType.OK else None
    d.destroy()
    return fn


# ----------------------------------------------------------------- wallpaper

def wallpaper():
    W = "/usr/share/backgrounds/cherrystone"
    # Personalize: how Cherrystone looks (dark mode, wallpaper)
    win, box = window("Personalize", "preferences-desktop-wallpaper", 460)
    row = Gtk.Box(spacing=12)
    t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    t.pack_start(label("Dark mode", "bold"), False, False, 0)
    t.pack_start(label("Dark windows, menus and home page. Apps that are open change when you "
                       "open them again.", "small", wrap=True), False, False, 0)
    row.pack_start(t, True, True, 0)
    dk = Gtk.Switch()
    dk.set_valign(Gtk.Align.CENTER)
    dk.set_active(read(CONF + "/theme", "light").strip() == "dark")
    dk.connect("notify::active", lambda s, *_: run(["cherrystone-theme", "dark" if s.get_active() else "light"]))
    row.pack_end(dk, False, False, 0)
    box.pack_start(row, False, False, 0)
    # Accent colour: the colour of buttons, switches, highlights and the
    # home page band (cherry unless you pick another)
    box.pack_start(label("Accent colour", "bold"), False, False, 0)
    accents = Gtk.Box(spacing=8)
    cur_acc = {"v": read(CONF + "/accent", "cherry").strip() or "cherry"}
    chips = {}
    for name, hexc in ACCENTS:
        b = Gtk.Button()
        b.set_tooltip_text(name.capitalize())
        b.set_size_request(34, 34)
        b.get_style_context().add_class("accent-chip")
        cp = Gtk.CssProvider()
        cp.load_from_data(("button { background: %s; background-image: none; border-radius: 100px; "
                           "border: 3px solid transparent; box-shadow: none; min-width: 28px; min-height: 28px; }"
                           "button.picked { border-color: #202124; }" % hexc).encode())
        b.get_style_context().add_provider(cp, Gtk.STYLE_PROVIDER_PRIORITY_USER + 3)
        chips[name] = b

        def pick_acc(_b, name=name):
            cur_acc["v"] = name
            for n, c in chips.items():
                (c.get_style_context().add_class if n == name else c.get_style_context().remove_class)("picked")
            run(["cherrystone-theme", "accent", name])
        b.connect("clicked", pick_acc)
        accents.pack_start(b, False, False, 0)
    chips.get(cur_acc["v"], chips["cherry"]).get_style_context().add_class("picked")
    box.pack_start(accents, False, False, 0)
    box.pack_start(label("Open apps change when you open them again.", "small", wrap=True), False, False, 0)

    box.pack_start(label("Wallpaper", "bold"), False, False, 0)
    box.pack_start(label("Shows behind the sign-in screen, the lock screen and the home page.", "sub", wrap=True),
                   False, False, 0)
    fb = Gtk.FlowBox()
    fb.set_max_children_per_line(3)
    fb.set_min_children_per_line(3)
    fb.set_selection_mode(Gtk.SelectionMode.SINGLE)
    fb.set_homogeneous(True)
    current = read(CONF + "/wallpaper")
    choices = []
    for f in sorted(os.listdir(W)) if os.path.isdir(W) else []:
        if f.endswith(".png") and not f.startswith("."):
            n = f[:-4]
            choices.append((n.replace("-", " ").capitalize(), os.path.join(W, f), os.path.join(W, "." + n + "-thumb.png")))
    choices.append(("Plain", "none", None))
    changed = {"yes": False}
    for name, path, thumb in choices:
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        try:
            src = thumb if thumb and os.path.isfile(thumb) else path
            if path == "none":
                pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 120, 68)
                pb.fill(0xf1f3f4ff)
            else:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(src, 120, 68, False)
            v.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
        except GLib.Error:
            v.pack_start(icon("image-x-generic", 48), False, False, 0)
        v.pack_start(label(name, "small", xalign=0.5), False, False, 0)
        child = Gtk.FlowBoxChild()
        child.add(v)
        child.path = path
        fb.add(child)
        if path == current or (path == "none" and current == "none") or (not current and path.endswith("/arc.png")):
            fb.select_child(child)

    def use(path):
        if path == "none":
            write(CONF + "/wallpaper", "none\n")
            if os.path.exists(os.path.join(HOME, ".fehbg")):
                os.remove(os.path.join(HOME, ".fehbg"))
            run(["feh", "--no-fehbg", "--bg-fill", "/usr/share/backgrounds/cherrystone-plain.png"])
        else:
            write(CONF + "/wallpaper", path + "\n")
            run(["feh", "--bg-fill", path])
        changed["yes"] = True
    fb.connect("child-activated", lambda f, c: use(c.path))
    # two rows show; scroll for the rest (it fits on a 600-pixel netbook screen)
    sw = Gtk.ScrolledWindow()
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sw.set_min_content_height(190)
    sw.set_max_content_height(190)
    sw.add(fb)
    box.pack_start(sw, False, False, 0)

    def own():
        f = pick_picture(win)
        if f:
            use(f)
            fb.unselect_all()

    def close(*_):
        if changed["yes"]:
            run("cherrystone-home")
            notify("Wallpaper", "Changed. Reload the home page to see it there.")
        win.destroy()
    win.connect("delete-event", lambda *_: (close(), True)[1])
    row = buttons(box, button("Done", "main", close))
    row.pack_start(button("Your own picture...", "plain", own), False, False, 0)
    win.show_all()


# ------------------------------------------------------------------- display

def display():
    win, box = window("Display", "preferences-desktop-display", 420)
    if has_backlight():
        box.pack_start(label("Brightness", "bold"), False, False, 0)
        box.pack_start(scale_row("display-brightness-symbolic", brightness(), 5,
                                 lambda v: run(["doas", "/usr/bin/brightnessctl", "-c", "backlight", "-q", "set", "%d%%" % v])),
                       False, False, 0)
    # Resolution: every mode the screen reports (with no graphics driver
    # that's often just a few, but it's still a choice)
    outs = [l.split()[0] for l in out("xrandr --query").splitlines() if " connected" in l]
    if outs:
        main = outs[0]
        modes, cur_mode, seen = [], None, set()
        grab = False
        for l in out("xrandr --query").splitlines():
            if not l.startswith(" "):
                grab = l.split()[0] == main
                continue
            if grab:
                m = l.split()[0]
                if "x" in m and m not in seen:
                    seen.add(m)
                    modes.append(m)
                    if "*" in l:
                        cur_mode = m
        if modes:
            box.pack_start(label("Resolution", "bold"), False, False, 0)
            rc = Gtk.ComboBoxText()
            for m in modes:
                rc.append(m, m.replace("x", " × ") + ("  (recommended)" if m == modes[0] else ""))
            rc.set_active_id(cur_mode or modes[0])
            state = {"old": cur_mode or modes[0], "busy": False}

            def set_res(c):
                m = c.get_active_id()
                if state["busy"] or not m or m == state["old"]:
                    return
                run(["xrandr", "--output", main, "--mode", m])
                d = Gtk.MessageDialog(transient_for=win, modal=True, message_type=Gtk.MessageType.QUESTION,
                                      buttons=Gtk.ButtonsType.NONE, text="Keep this resolution?")
                d.add_buttons("Go back", Gtk.ResponseType.CANCEL, "Keep", Gtk.ResponseType.OK)
                left = {"n": 15}
                d.format_secondary_text("Going back in %d seconds." % left["n"])

                def tick():
                    left["n"] -= 1
                    if left["n"] <= 0:
                        d.response(Gtk.ResponseType.CANCEL)
                        return False
                    d.format_secondary_text("Going back in %d seconds." % left["n"])
                    return True
                tid = GLib.timeout_add_seconds(1, tick)
                r = d.run()
                GLib.source_remove(tid) if left["n"] > 0 else None
                d.destroy()
                if r == Gtk.ResponseType.OK:
                    state["old"] = m
                    write(CONF + "/resolution", "%s %s" % (main, m) + chr(10))
                    run("cherrystone-home")
                else:
                    run(["xrandr", "--output", main, "--mode", state["old"]])
                    state["busy"] = True
                    c.set_active_id(state["old"])
                    state["busy"] = False
            rc.connect("changed", set_res)
            box.pack_start(rc, False, False, 0)

    # Night light: warmer colours, easier on the eyes at night
    row = Gtk.Box(spacing=12)
    t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    t.pack_start(label("Night light", "bold"), False, False, 0)
    t.pack_start(label("Warmer colours, less blue. Easier on your eyes in the evening.", "small", wrap=True),
                 False, False, 0)
    row.pack_start(t, True, True, 0)
    nl = Gtk.Switch()
    nl.set_valign(Gtk.Align.CENTER)
    now = read(CONF + "/nightlight", "off")
    nl.set_active(now in ("on", "auto"))
    row.pack_end(nl, False, False, 0)
    box.pack_start(row, False, False, 0)
    evening = Gtk.CheckButton(label="Only from 7 pm to 7 am")
    evening.set_active(now == "auto")
    evening.set_sensitive(nl.get_active())

    def night(*_):
        evening.set_sensitive(nl.get_active())
        run(["cherrystone-nightlight", "off" if not nl.get_active() else "auto" if evening.get_active() else "on"])
    nl.connect("notify::active", night)
    evening.connect("toggled", night)
    box.pack_start(evening, False, False, 0)

    # Size: makes text and controls bigger or smaller, 80% to 150%
    box.pack_start(label("Size", "bold"), False, False, 0)
    try:
        cur = max(80, min(150, int(read(CONF + "/textsize", "100").strip())))
    except ValueError:
        cur = 100
    srow = Gtk.Box(spacing=10)
    sval = label("%d%%" % cur, "small")
    sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 80, 150, 5)
    sc.set_draw_value(False)
    sc.set_value(cur)
    for mk in (80, 100, 125, 150):
        sc.add_mark(mk, Gtk.PositionType.BOTTOM, None)
    pend = {}

    def size_changed(s):
        v = int(round(s.get_value() / 5) * 5)
        sval.set_text("%d%%" % v)
        if "id" in pend:
            GLib.source_remove(pend.pop("id"))

        def save():
            pend.pop("id", None)
            write(CONF + "/textsize", "%d" % v + chr(10))
            notify("Size", "Sign out and back in to see the new size.", "preferences-desktop-display")
            return False
        pend["id"] = GLib.timeout_add(900, save)
    sc.connect("value-changed", size_changed)
    srow.pack_start(sc, True, True, 0)
    srow.pack_start(sval, False, False, 0)
    box.pack_start(srow, False, False, 0)

    row = Gtk.Box(spacing=12)
    t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    t.pack_start(label("Animations", "bold"), False, False, 0)
    t.pack_start(label("Windows and menus fade and slide in (with soft shadows on newer computers). "
                       "Off on old computers to keep games and videos smooth.",
                       "small", wrap=True),
                 False, False, 0)
    row.pack_start(t, True, True, 0)
    sw = Gtk.Switch()
    sw.set_valign(Gtk.Align.CENTER)
    sw.set_active(ok(["pgrep", "-x", "picom"]))     # on right now?

    def animations(s, *_):
        if os.path.exists(CONF + "/no-animations"):
            os.remove(CONF + "/no-animations")      # the old way of saying off
        if s.get_active():
            write(CONF + "/animations", "on\n")
            run("cherrystone-picom")
        else:
            write(CONF + "/animations", "off\n")
            run(["pkill", "-x", "picom"])
    sw.connect("notify::active", animations)
    row.pack_end(sw, False, False, 0)
    box.pack_start(row, False, False, 0)


    outs = [l.split()[0] for l in out("xrandr --query").splitlines() if " connected" in l]
    if len(outs) > 1:
        main, other = outs[0], outs[1]
        box.pack_start(label("Second screen", "bold"), False, False, 0)
        cb = Gtk.ComboBoxText()
        for t in ("Show the same thing", "Extend to the right", "Off"):
            cb.append_text(t)
        cb.set_active(0)
        acts = [["--auto", "--same-as", main], ["--auto", "--right-of", main], ["--off"]]
        cb.connect("changed", lambda c: run(["xrandr", "--output", other] + acts[c.get_active()]))
        box.pack_start(cb, False, False, 0)
    buttons(box, button("Done", "main", win.destroy))
    win.show_all()


# ------------------------------------------------------------------ touchpad

def touchpad():
    win, box = window("Touchpad", "input-touchpad", 400)
    conf = CONF + "/touchpad"
    vals = {"tap": "TRUE", "natural": "FALSE"}
    for line in read(conf).splitlines():
        k, _, v = line.partition("=")
        if k in vals:
            vals[k] = v.strip()

    def setting(key, title, sub):
        row = Gtk.Box(spacing=12)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        t.pack_start(label(title, "bold"), False, False, 0)
        if sub:
            t.pack_start(label(sub, "small", wrap=True), False, False, 0)
        row.pack_start(t, True, True, 0)
        sw = Gtk.Switch()
        sw.set_valign(Gtk.Align.CENTER)
        sw.set_active(vals[key] == "TRUE")

        def flip(s, *_):
            vals[key] = "TRUE" if s.get_active() else "FALSE"
            write(conf, "tap=%s\nnatural=%s\n" % (vals["tap"], vals["natural"]))
            run(["cherrystone-touchpad", "apply"])
        sw.connect("notify::active", flip)
        row.pack_end(sw, False, False, 0)
        box.pack_start(row, False, False, 0)
    setting("tap", "Tap to click", "A light tap clicks, no need to press down.")
    setting("natural", "Natural scrolling", "The page follows your fingers, like on a phone.")
    buttons(box, button("Done", "main", win.destroy))
    win.show_all()


# --------------------------------------------------------------- tablet mode

def tablet():
    win, box = window("Tablet mode", "input-tablet preferences-desktop-peripherals", 440)
    now = touch.mode()
    row = Gtk.Box(spacing=12)
    t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    t.pack_start(label("Tablet mode", "bold"), False, False, 0)
    t.pack_start(label("Easier to use with your fingers. The keyboard comes up when you tap a text box.",
                       "small", wrap=True), False, False, 0)
    row.pack_start(t, True, True, 0)
    sw = Gtk.Switch()
    sw.set_valign(Gtk.Align.CENTER)
    sw.set_active(now != "off")
    row.pack_end(sw, False, False, 0)
    box.pack_start(row, False, False, 0)

    picks = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    first = None
    radios = {}
    for mode, title, sub in (
            ("full", "Full screen", "One app at a time, over the whole screen. Swipe up from the bottom left "
                                    "corner for your open apps and the cherry."),
            ("windows", "Windows", "The normal desktop, with taller title bars so windows are easy to drag.")):
        r = first = Gtk.RadioButton.new_from_widget(first)
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        words.set_margin_start(6)
        words.pack_start(label(title, "bold"), False, False, 0)
        words.pack_start(label(sub, "small", wrap=True), False, False, 0)
        r.add(words)
        r.set_active(mode == now or (mode == "full" and now == "off"))
        radios[mode] = r
        picks.pack_start(r, False, False, 0)
    picks.set_sensitive(now != "off")
    box.pack_start(picks, False, False, 0)

    def pick(*_):
        picks.set_sensitive(sw.get_active())
        mode = "off" if not sw.get_active() else next(m for m, r in radios.items() if r.get_active())
        if mode != touch.mode():
            run(["cherrystone-tablet", mode])
            win.destroy()                          # it's drawn for the mode you were in
    sw.connect("notify::active", pick)
    for r in radios.values():
        r.connect("toggled", lambda b: b.get_active() and pick())
    buttons(box, button("Done", "main", win.destroy))
    win.show_all()


# ------------------------------------------------------------------- browser

def browser_picked():
    """firefox or badwolf: the one cherrystone-browser opens."""
    pick = read(CONF + "/browser").strip()
    if pick in ("firefox", "badwolf"):
        return pick
    mem = next((int(l.split()[1]) // 1024 for l in read("/proc/meminfo").splitlines()
                if l.startswith("MemTotal:")), 0)
    return "firefox" if mem >= 1400 else "badwolf"


def browser():
    """Settings > Browser: Firefox, Badwolf, or let Cherrystone pick (by how
    much memory there is).
    cherrystone-browser reads ~/.config/cherrystone/browser."""
    win, box = window("Browser", "web-browser", 420)
    conf = CONF + "/browser"
    cur = read(conf).strip()
    if cur not in ("firefox", "badwolf"):
        cur = "auto"
    try:
        mem = next(int(l.split()[1]) for l in open("/proc/meminfo") if l.startswith("MemTotal:")) // 1024
    except (OSError, StopIteration, ValueError):
        mem = 0
    auto = "Firefox" if mem >= 1400 else "Badwolf"
    why = "this computer has %s of memory" % ("%.1f GB" % (mem / 1024.0) if mem else "an unknown amount")
    have = {"firefox": os.path.exists("/usr/bin/firefox-esr"), "badwolf": os.path.exists("/usr/bin/badwolf")}
    box.pack_start(label("Which browser opens your web pages.", "sub", wrap=True), False, False, 0)
    row = Gtk.Box(spacing=0)
    group = None
    for value, text in (("auto", "Automatic"), ("firefox", "Firefox"), ("badwolf", "Badwolf")):
        rb = Gtk.RadioButton.new_with_label_from_widget(group, text)
        rb.set_mode(False)
        rb.get_style_context().add_class("seg")
        group = group or rb
        rb.set_active(cur == value)
        rb.set_sensitive(value == "auto" or have[value])
        rb.connect("toggled", lambda b, v=value: b.get_active() and pick(v))
        row.pack_start(rb, True, True, 0)
    box.pack_start(row, False, False, 0)
    about = label("", "small", wrap=True)
    box.pack_start(about, False, False, 0)
    WHAT = {
        "auto": "Cherrystone picks %s, because %s." % (auto, why),
        "firefox": "Every site works, and it's the most like other computers. Needs more memory: "
                   "best with 2 GB or more.",
        "badwolf": "Small and quick, made for old computers. A few big sites may not work fully.",
    }

    def pick(value):
        about.set_text(WHAT[value])
        if value == "auto":
            try:
                os.remove(conf)
            except OSError:
                pass
        else:
            write(conf, value + chr(10))
    about.set_text(WHAT[cur])
    box.pack_start(label("Already open browser windows keep going; new ones use your choice.", "small", wrap=True),
                   False, False, 0)
    buttons(box, button("Done", "main", win.destroy))
    win.show_all()


# ------------------------------------------------------------- backup to USB

BACKUP = "Cherrystone backup"
BACKUP_WHAT = ["Documents", "Pictures", "Music", "Videos", "Downloads", "Desktop"]


def usb_drives():
    """USB sticks and SD cards that are plugged in: (name, path, free bytes, last backup or 0)."""
    media = "/run/media/" + os.environ.get("USER", "")
    found = []
    for n in sorted(os.listdir(media)) if os.path.isdir(media) else []:
        p = os.path.join(media, n)
        if not os.path.ismount(p):
            continue
        try:
            st = os.statvfs(p)
            free = st.f_bavail * st.f_frsize
        except OSError:
            continue
        last = read(os.path.join(p, BACKUP, ".last-backup"), "0")
        found.append((n, p, free, int(last) if last.isdigit() else 0))
    return found


def usb():
    """Settings > Connections > USB drives: open one, or make it safe to pull out."""
    win, box = window("USB drives", "drive-removable-media", 440)
    note = label("", "sub", wrap=True)
    rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    box.pack_start(note, False, False, 0)
    box.pack_start(rows, False, False, 0)
    state = {"seen": None, "note": ""}

    def eject(b, name, path):
        b.set_sensitive(False)
        b.set_label("Removing...")

        def work():
            dev = next((l.split()[0] for l in read("/proc/mounts").splitlines()
                        if l.split()[1].replace("\\040", " ") == path), "")
            return bool(dev) and ok(["udisksctl", "unmount", "--no-user-interaction", "-b", dev])

        def done(gone):
            state["note"] = ("You can pull out %s now." % name if gone else
                             "%s is still being used. Close the files that are open from it and try again." % name)
            state["seen"] = None
            look()
        in_thread(work, done)

    def look():
        found = usb_drives()
        now = [(n, p) for n, p, _free, _last in found]
        if now != state["seen"]:
            if state["seen"] is not None:            # something was plugged in or pulled out
                state["note"] = ""
            state["seen"] = now
            for c in rows.get_children():
                rows.remove(c)
            for name, path, free, _last in found:
                row = Gtk.Box(spacing=12)
                row.pack_start(icon("drive-removable-media", 32), False, False, 0)
                t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                t.pack_start(label(name, "bold", wrap=True), False, False, 0)
                t.pack_start(label(size_text(free) + " free", "small"), False, False, 0)
                row.pack_start(t, True, True, 0)
                row.pack_start(button("Open", "plain", lambda *_, p=path: run(["pcmanfm", p])), False, False, 0)
                out_ = button("Remove", "plain")
                out_.connect("clicked", eject, name, path)
                row.pack_start(out_, False, False, 0)
                rows.pack_start(row, False, False, 0)
            rows.show_all()
        note.set_text(state["note"] or ("" if found else "Plug in a USB stick or SD card and it shows up here."))
        note.set_visible(bool(note.get_text()))
        return True

    buttons(box, button("Done", "main", win.destroy))
    win.show_all()
    look()
    GLib.timeout_add_seconds(1, look)


def size_text(n):
    for unit in ("bytes", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return ("%d %s" if unit == "bytes" else "%.1f %s") % (n, unit)
        n /= 1000.0


def backup():
    win, box = window("Backup", "drive-removable-media", 440)
    box.pack_start(label("Copy your files and settings to a USB stick. If you reset Cherrystone or "
                         "move to another computer, you can get them back from it.", "sub", wrap=True),
                   False, False, 0)
    area = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    box.pack_start(area, False, False, 0)
    state = {"drive": None, "seen": None, "busy": False, "hold": 0}
    back_btn = button("Back up now", "main")
    get_btn = button("Get my files back", "plain")

    def fill():
        if state["busy"] or time.time() < state["hold"]:
            return True                   # copying, or showing how it went
        drives = usb_drives()
        key = [(d[0], d[3]) for d in drives]
        if key == state["seen"]:
            return True                   # nothing plugged in or out
        state["seen"] = key
        for c in area.get_children():
            area.remove(c)
        if not drives:
            state["drive"] = None
            area.pack_start(stony("sleepy"), False, False, 0)
            area.pack_start(label("Plug in a USB stick or SD card.", "bold"), False, False, 0)
            area.pack_start(label("It keeps whatever's on it already. Your backup goes in a folder "
                                  "called \"%s\"." % BACKUP, "small", wrap=True), False, False, 0)
        else:
            area.pack_start(label("Back up to", "bold"), False, False, 0)
            group = None
            names = [d[1] for d in drives]
            if state["drive"] not in names:
                state["drive"] = names[0]
            for name, path, free, last in drives:
                when = ("backed up " + time.strftime("%-d %B, ", time.localtime(last)) + clockstyle.hm(last)) if last else "no backup yet"
                rb = Gtk.RadioButton.new_with_label_from_widget(group, "%s  (%s free, %s)" % (name, size_text(free), when))
                group = group or rb
                rb.set_active(path == state["drive"])
                rb.connect("toggled", lambda b, p=path: b.get_active() and (state.__setitem__("drive", p), buttons_ok()))
                area.pack_start(rb, False, False, 0)
            area.pack_start(label("It copies " + ", ".join(BACKUP_WHAT[:-1]) + " and " + BACKUP_WHAT[-1] +
                                  ", plus your settings. Next time, only what's new is copied.",
                                  "small", wrap=True), False, False, 0)
        area.show_all()
        buttons_ok()
        return True

    def buttons_ok():
        drive = state["drive"]
        back_btn.set_sensitive(bool(drive) and not state["busy"])
        get_btn.set_sensitive(bool(drive) and not state["busy"] and
                              os.path.isfile(os.path.join(drive or "/", BACKUP, ".last-backup")))

    def working(text):
        state["busy"] = True
        buttons_ok()
        for c in area.get_children():
            area.remove(c)
        area.pack_start(label(text, "bold"), False, False, 0)
        area.pack_start(label("Don't unplug the USB stick until it's done.", "small"), False, False, 0)
        bar_ = Gtk.ProgressBar()
        area.pack_start(bar_, False, False, 0)
        area.show_all()
        GLib.timeout_add(120, lambda: state["busy"] and (bar_.pulse() or True))
        win.set_deletable(False)

    def finished(code, ok_text, mood="happy"):
        state["busy"] = False
        state["seen"] = None
        state["hold"] = 0
        win.set_deletable(True)
        texts = {0: ok_text,
                 3: "There isn't enough space on the USB stick. Free some up, or use a bigger one.",
                 23: ok_text + " Some files were skipped because USB sticks can't keep their names "
                      "(names with : ? * or similar).",
                 24: ok_text + " Some files changed while they were being copied; back up again to get them."}
        text = texts.get(code, "Something went wrong while copying. Check the USB stick is still plugged in "
                               "and try again.")
        fill()                           # picks the drive again if it was unplugged
        for c in area.get_children():
            area.remove(c)
        area.pack_start(stony(mood if code in (0, 23, 24) else "sad"), False, False, 0)
        area.pack_start(label(text, "bold", wrap=True), False, False, 0)
        area.show_all()
        state["seen"] = None
        state["hold"] = time.time() + 8      # then back to the list of drives
        buttons_ok()

    def save_now():
        drive = state["drive"]
        working("Backing up...")

        def work():
            try:
                return subprocess.run(["cherrystone-backup", "save", drive]).returncode
            except Exception:
                return 1
        in_thread(work, lambda code: finished(code, "All backed up. You can unplug the USB stick now."))

    def get_back():
        drive = state["drive"]
        d = Gtk.MessageDialog(transient_for=win, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.OK_CANCEL, text="Get your files back?")
        d.format_secondary_text("Files from the backup are copied into your folders. Files you already have "
                                "stay, unless the backup has a newer copy.")
        answer = d.run()
        d.destroy()
        if answer != Gtk.ResponseType.OK:
            return
        working("Getting your files back...")

        def work():
            try:
                return subprocess.run(["cherrystone-backup", "restore", drive]).returncode
            except Exception:
                return 1
        in_thread(work, lambda code: finished(
            code, "Your files are back. Some settings, like the wallpaper, change after you sign out and in."))

    back_btn.connect("clicked", lambda *_: save_now())
    get_btn.connect("clicked", lambda *_: get_back())
    fill()
    GLib.timeout_add_seconds(2, fill)      # notices sticks being plugged in or out
    buttons(box, button("Close", "plain", lambda: not state["busy"] and win.destroy()), get_btn, back_btn)
    win.show_all()


# ------------------------------------------------------------ phone transfer

PHONE_PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cherrystone</title>
<style>
* { box-sizing: border-box; }
body { margin: 0; font-family: -apple-system, "Segoe UI", Roboto, sans-serif; color: #202124; background: #fff; }
header { background: @ACCENT@; color: #fff; padding: 18px 20px; font-size: 22px; font-weight: 300; }
main { padding: 4px 20px 40px; max-width: 560px; margin: 0 auto; }
h2 { font-size: 15px; font-weight: 600; color: #5f6368; text-transform: lowercase; margin: 26px 0 10px; }
.big { display: block; width: 100%; background: @ACCENT@; color: #fff; border: 0; font: inherit;
       font-size: 18px; padding: 16px; text-align: center; }
input[type=file] { display: none; }
.f { display: flex; align-items: center; gap: 10px; background: #f1f3f4; padding: 12px 14px; margin-bottom: 6px;
     color: #202124; text-decoration: none; }
.f span { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.f small { color: #5f6368; }
.bar { height: 4px; background: #e8eaed; margin-top: 6px; }
.bar i { display: block; height: 4px; width: 0; background: @ACCENT@; }
.none { color: #5f6368; }
</style></head><body>
<header>Cherrystone</header>
<main>
<h2>send to the computer</h2>
<label class="big" for="pick">Choose photos or files</label>
<input id="pick" type="file" multiple>
<div id="up"></div>
<h2>get from the computer</h2>
<div id="list"><p class="none">Nothing yet. Add files on the computer and they show up here.</p></div>
</main>
<script>
function size(n) { var u = ["bytes", "KB", "MB", "GB"], i = 0; while (n >= 1000 && i < 3) { n /= 1000; i++; }
  return (i ? n.toFixed(1) : n) + " " + u[i]; }
function esc(s) { var d = document.createElement("div"); d.textContent = s; return d.innerHTML; }
var queue = [], busy = false;
document.getElementById("pick").onchange = function () {
  for (var i = 0; i < this.files.length; i++) queue.push(this.files[i]);
  this.value = ""; next();
};
function next() {
  if (busy || !queue.length) return;
  busy = true;
  var f = queue.shift(), row = document.createElement("div");
  row.className = "f"; row.style.display = "block";
  row.innerHTML = "<span>" + esc(f.name) + "</span><div class='bar'><i></i></div>";
  document.getElementById("up").appendChild(row);
  var x = new XMLHttpRequest();
  x.open("PUT", "up/" + encodeURIComponent(f.name));
  x.upload.onprogress = function (e) { if (e.lengthComputable) row.querySelector("i").style.width = (100 * e.loaded / e.total) + "%"; };
  x.onload = function () { row.querySelector(".bar").outerHTML = "<small>" + (x.status == 200 ? "sent" : "didn't work, try again") + "</small>"; busy = false; next(); };
  x.onerror = function () { row.querySelector(".bar").outerHTML = "<small>didn't work, is the computer still on the same Wi-Fi?</small>"; busy = false; next(); };
  x.send(f);
}
var shown = "";
function refresh() {
  var x = new XMLHttpRequest();
  x.open("GET", "list");
  x.onload = function () {
    if (x.status != 200 || x.responseText == shown) return;
    shown = x.responseText;
    var files = JSON.parse(shown), h = "";
    files.forEach(function (f, i) {
      h += "<a class='f' href='get/" + i + "/" + encodeURIComponent(f.name) + "' download><span>" + esc(f.name) +
           "</span><small>" + size(f.size) + "</small></a>";
    });
    document.getElementById("list").innerHTML = h || "<p class='none'>Nothing yet. Add files on the computer and they show up here.</p>";
  };
  x.send();
}
refresh(); setInterval(refresh, 3000);
</script>
</body></html>
"""


WRONG_CODE = b"""<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Phone transfer</title>
<style>body { font-family: sans-serif; margin: 0; padding: 32px 24px; color: #202124; }
h1 { font-weight: 300; font-size: 26px; margin: 0 0 12px; } p { color: #5f6368; line-height: 1.5; }</style>
</head><body><h1>That code doesn't match</h1>
<p>Check the address on the computer's Phone transfer window and try again. The code at the end
changes every time Phone transfer opens, so scanning the QR code again is the easiest way.</p>
</body></html>"""


def local_ip():
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))       # nothing is sent; this just picks the Wi-Fi's address
        ip = s.getsockname()[0]
    except OSError:
        ip = ""
    finally:
        s.close()
    return "" if ip.startswith("127.") else ip


def safe_name(name):
    name = os.path.basename(name.replace("\\", "/")).strip().lstrip(".")
    name = re.sub(r'[\x00-\x1f/:*?"<>|]', "_", name)[:120]
    return name or "file"


def phone():
    import http.server, mimetypes, secrets, urllib.parse
    ip = local_ip()
    if not ip:
        message("Phone transfer", "Connect to Wi-Fi first",
                "Your phone and this computer need to be on the same Wi-Fi.",
                ("Connect to Wi-Fi", "cherrystone-wifi"))
        return
    inbox = os.path.join(HOME, "Downloads", "From phone")
    # the secret part of the address: easy to type on a phone (lowercase, no
    # look-alikes such as 1/l or 0/o, and capitals don't matter), new each time
    token = "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(6))
    shared = []                                  # files on the computer for the phone: paths
    accent = dict(ACCENTS).get(read(CONF + "/accent", "cherry").strip(), "#d81e3c")
    page = PHONE_PAGE.replace("@ACCENT@", accent).encode()

    win, box = window("Phone transfer", "phone", 520)
    got_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

    def received(name):
        got_box.pack_start(label("Got " + name, "small"), False, False, 0)
        got_box.show_all()
        return False

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def parts(self):
            path = urllib.parse.urlsplit(self.path).path
            bits = path.split("/")
            if len(bits) < 3 or bits[1].lower() != token:
                return None
            return bits[2:]

        def reply(self, code, body=b"", kind="text/plain; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            # typed without the / at the end (or with capitals): send the
            # phone on to the right address
            path = urllib.parse.urlsplit(self.path).path
            if path.strip("/").lower() == token and path != "/%s/" % token:
                self.send_response(302)
                self.send_header("Location", "/%s/" % token)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            p = self.parts()
            if p is None:
                return self.reply(404, WRONG_CODE, "text/html; charset=utf-8")
            if p == [""]:
                return self.reply(200, page, "text/html; charset=utf-8")
            if p == ["list"]:
                items = [{"name": os.path.basename(f), "size": os.path.getsize(f)} for f in list(shared)
                         if os.path.isfile(f)]
                return self.reply(200, json.dumps(items).encode(), "application/json")
            if len(p) >= 2 and p[0] == "get" and p[1].isdigit() and int(p[1]) < len(shared):
                f = shared[int(p[1])]
                try:
                    size = os.path.getsize(f)
                    fh = open(f, "rb")
                except OSError:
                    return self.reply(404, b"That file isn't there anymore.")
                with fh:
                    self.send_response(200)
                    self.send_header("Content-Type", mimetypes.guess_type(f)[0] or "application/octet-stream")
                    self.send_header("Content-Length", str(size))
                    self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" +
                                     urllib.parse.quote(os.path.basename(f)))
                    self.end_headers()
                    shutil.copyfileobj(fh, self.wfile, 65536)
                return
            self.reply(404, b"Not here.")

        def do_PUT(self):
            p = self.parts()
            if p is None or len(p) != 2 or p[0] != "up":
                return self.reply(404, b"Not here.")
            name = safe_name(urllib.parse.unquote(p[1]))
            left = int(self.headers.get("Content-Length") or 0)
            os.makedirs(inbox, exist_ok=True)
            stem, ext = os.path.splitext(name)
            target, n = os.path.join(inbox, name), 2
            while os.path.exists(target):
                target, n = os.path.join(inbox, "%s (%d)%s" % (stem, n, ext)), n + 1
            part = target + ".part"
            try:
                with open(part, "wb") as out_f:
                    while left > 0:
                        chunk = self.rfile.read(min(65536, left))
                        if not chunk:
                            break
                        out_f.write(chunk)
                        left -= len(chunk)
                if left:
                    raise OSError("cut short")
                os.rename(part, target)
            except OSError:
                if os.path.exists(part):
                    os.remove(part)
                return self.reply(500, b"Couldn't save it.")
            GLib.idle_add(received, os.path.basename(target))
            self.reply(200, b"ok")

    try:
        server = http.server.ThreadingHTTPServer(("0.0.0.0", 8765), Handler)
    except OSError:
        server = http.server.ThreadingHTTPServer(("0.0.0.0", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = "http://%s:%d/%s/" % (ip, server.server_address[1], token)

    top = Gtk.Box(spacing=18)
    qr = "/tmp/cherrystone-phone-%d.png" % os.getuid()
    if ok(["qrencode", "-s", "6", "-m", "2", "-o", qr, url]):
        top.pack_start(Gtk.Image.new_from_file(qr), False, False, 0)
    side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    side.pack_start(label("Scan this with your phone's camera", "bold", wrap=True), False, False, 0)
    side.pack_start(label("Your phone and this computer need to be on the same Wi-Fi. No app needed.",
                          "sub", wrap=True), False, False, 0)
    side.pack_start(label("Or type this in your phone's browser:", "small", wrap=True), False, False, 0)
    addr = label(url, "code")
    addr.set_line_wrap(True)
    addr.set_line_wrap_mode(Pango.WrapMode.CHAR)
    addr.set_selectable(True)
    side.pack_start(addr, False, False, 0)
    top.pack_start(side, True, True, 0)
    box.pack_start(top, False, False, 0)

    box.pack_start(label("From your phone", "bold"), False, False, 0)
    box.pack_start(label("Files you send go to Downloads > From phone.", "small", wrap=True), False, False, 0)
    box.pack_start(got_box, False, False, 0)

    box.pack_start(label("To your phone", "bold"), False, False, 0)
    sent_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    sent_box.pack_start(label("Add files here and they show up on your phone.", "small", wrap=True), False, False, 0)
    box.pack_start(sent_box, False, False, 0)

    def add_files():
        d = Gtk.FileChooserDialog(title="Send to your phone", transient_for=win, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Add", Gtk.ResponseType.OK)
        d.set_select_multiple(True)
        d.set_current_folder(HOME)
        if d.run() == Gtk.ResponseType.OK:
            for f in d.get_filenames():
                if os.path.isfile(f) and f not in shared:
                    shared.append(f)
                    sent_box.pack_start(label(os.path.basename(f), "small"), False, False, 0)
            sent_box.show_all()
        d.destroy()

    row = buttons(box, button("Done", "main", win.destroy))
    row.pack_start(button("Add files...", "plain", add_files), False, False, 0)
    row.pack_start(button("Open the folder", "plain",
                          lambda: (os.makedirs(inbox, exist_ok=True), run(["pcmanfm", inbox]))), False, False, 0)
    win.show_all()


# ------------------------------------------------------- battery and memory

def battery():
    win, box = window("Battery and memory", "preferences-system-power", 420)
    box.pack_start(label("Battery saver", "bold"), False, False, 0)
    box.pack_start(label("Dims the screen, stops animations and slows the processor a little, so the "
                         "battery lasts longer. It turns off when you plug in.", "small", wrap=True), False, False, 0)
    mode = read(CONF + "/battery-saver", "low").strip() or "low"
    group = None
    for value, text in (("low", "Turn on when the battery is low (20%)"),
                        ("always", "Turn on whenever it's unplugged"),
                        ("off", "Never")):
        rb = Gtk.RadioButton.new_with_label_from_widget(group, text)
        group = group or rb
        rb.set_active(value == mode)

        def picked(b, value=value):
            if b.get_active():
                write(CONF + "/battery-saver", value + "\n")
                if value == "off":
                    run(["cherrystone-batterysaver", "off"])
        rb.connect("toggled", picked)
        box.pack_start(rb, False, False, 0)

    row = Gtk.Box(spacing=12)
    t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    t.pack_start(label("Tab saver", "bold"), False, False, 0)
    t.pack_start(label("Tabs you haven't looked at for 10 minutes go to sleep to free up memory. Click one "
                       "and it wakes up where you left it. Tabs playing sound stay awake.", "small", wrap=True),
                 False, False, 0)
    row.pack_start(t, True, True, 0)
    sw = Gtk.Switch()
    sw.set_valign(Gtk.Align.CENTER)
    sw.set_active(not os.path.exists(CONF + "/no-tabsaver"))

    def tabs(s, *_):
        if s.get_active():
            if os.path.exists(CONF + "/no-tabsaver"):
                os.remove(CONF + "/no-tabsaver")
        else:
            write(CONF + "/no-tabsaver", "")
    sw.connect("notify::active", tabs)
    row.pack_end(sw, False, False, 0)
    box.pack_start(row, False, False, 0)
    buttons(box, button("Done", "main", win.destroy))
    win.show_all()


# --------------------------------------------------------------------- about

def about():
    win, box = window("About Cherrystone", "cherrystone", 440, heading="Cherrystone")
    box.get_children()[0].get_style_context().add_class("big")
    top = Gtk.Box(spacing=16)
    top.pack_start(picture("/usr/share/icons/hicolor/128x128/apps/cherrystone.png", 80), False, False, 0)
    words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    words.set_valign(Gtk.Align.CENTER)
    words.pack_start(label("small. fast. yours.", "bold"), False, False, 0)
    words.pack_start(label("Turns old laptops into simple, safe computers for the web.", "sub", wrap=True),
                     False, False, 0)
    top.pack_start(words, True, True, 0)
    box.pack_start(top, False, False, 0)
    cpu = next((l.split(":", 1)[1].strip() for l in read("/proc/cpuinfo").splitlines()
                if l.startswith("model name")), "unknown processor")
    cpu = re.sub(r"\s+", " ", cpu.replace("(R)", "").replace("(TM)", "").replace(" CPU", ""))
    mem = next((int(l.split()[1]) // 1024 for l in read("/proc/meminfo").splitlines()
                if l.startswith("MemTotal:")), 0)
    started = read("/tmp/cherrystone-started")
    ver = read("/etc/cherrystone-version")
    try:
        ver = time.strftime("%-d %B %Y", time.strptime(ver, "%Y%m%d"))
    except ValueError:
        ver = ver or "unknown"
    build = read("/etc/cherrystone-build").split()   # time, then commit
    if build:
        ver += ", " + ", ".join(build)
    rel = read("/etc/cherrystone-release").strip().replace("-", " ")
    if rel:
        ver = "%s (built %s)" % (rel, ver)
    rows = [("Version", ver),
            ("This computer", "%s, %d MB memory (%s)" % (cpu, mem, "64-bit" if os.uname().machine == "x86_64" else "32-bit")),
            ("Browser", "Firefox" if browser_picked() == "firefox" else "Badwolf (WebKit), with ad blocking"),
            ("Based on", "Alpine Linux " + read("/etc/alpine-release"))]
    if started:
        rows.append(("Started in", started + " seconds"))
    g = Gtk.Grid(column_spacing=14, row_spacing=6)
    for i, (k, v) in enumerate(rows):
        g.attach(label(k, "sub"), 0, i, 1, 1)
        g.attach(label(v, wrap=True), 1, i, 1, 1)
    box.pack_start(g, False, False, 0)
    buttons(box, button("Check for updates", "plain", lambda: (run("cherrystone-update"), win.destroy())),
            button("Close", "main", win.destroy))
    win.show_all()


# ------------------------------------------------------------------- updates
# An installed Cherrystone updates itself: selfupdate.py does the work in the
# background and says how it's going in this file, so the window can be closed.
UPDATE_STATE = "/run/cherrystone-selfupdate.json"


def update():
    single("update")
    win, box = window("Updates", "system-software-update", 500)
    top = Gtk.Box(spacing=14)
    face = picture(STONY % "thinking", 56)
    top.pack_start(face, False, False, 0)
    t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    t.set_valign(Gtk.Align.CENTER)
    head, sub = label("", "bold", wrap=True), label("", "sub", wrap=True)
    t.pack_start(head, False, False, 0)
    t.pack_start(sub, False, False, 0)
    top.pack_start(t, True, True, 0)
    box.pack_start(top, False, False, 0)
    prog = Gtk.ProgressBar()
    prog.set_no_show_all(True)
    box.pack_start(prog, False, False, 0)
    close = button("Close", "plain", win.destroy)
    go = button("Update", "main", lambda: act["do"]())
    go.set_no_show_all(True)
    buttons(box, close, go)
    act = {"do": lambda: None, "seen": None, "wait": 0}

    def show(mood, title, text, done=None, press=None):
        face.set_from_file(STONY % mood)
        head.set_text(title)
        sub.set_text(text)
        prog.set_visible(done is not None)
        if done is not None:
            prog.set_fraction(min(1.0, done))
        go.set_visible(press is not None)
        if press:
            go.set_label(press[0])
            act["do"] = press[1]

    def nice(version):
        return "Cherrystone " + str(version or "").replace("-", " ")

    def start():
        # (what the file says from before doesn't count until this one writes it)
        act["wait"], act["seen"] = 10, read(UPDATE_STATE)
        show("thinking", "Getting ready...", "", 0)
        run(["doas", "/usr/local/sbin/cherrystone-selfupdate", "start"])

    def state():
        try:
            return json.loads(read(UPDATE_STATE) or "{}")
        except ValueError:
            return {}

    def look():
        if act["wait"]:
            if read(UPDATE_STATE) == act["seen"]:
                act["wait"] -= 1
                return True
            act["wait"] = 0
        s = state()
        now, v = s.get("state"), nice(s.get("version"))
        part = s.get("done", 0) / float(s.get("size") or 1)
        if now == "looking":
            show("thinking", "Looking for the new version...", "", 0)
        elif now == "downloading":
            show("happy", "Downloading " + v, "%d of %d MB. You can close this and keep using the computer."
                 % (s["done"] / 1e6, s["size"] / 1e6), part * 0.8)
        elif now == "checking":
            show("thinking", "Checking " + v, "Making sure it all arrived.", 0.8)
        elif now == "installing":
            show("cool", "Putting in " + v, "You can keep using the computer.", 0.82 + part * 0.18)
        elif now == "ready":
            show("excited", v + " is ready", "Restart to start using it. Your files and settings stay.", None,
                 ("Restart now", lambda: run(["cherrystone-power", "restart"])))
        elif now == "problem":
            show("sad", "That didn't work", s.get("text", ""), None, ("Try again", start))
        elif now == "newest":
            show("love", "You have the newest Cherrystone", nice(read("/etc/cherrystone-release").strip()) + ".")
        else:
            return False
        return True

    def checked(text):
        try:
            c = json.loads(text)
        except ValueError:
            c = {"problem": "Couldn't check for updates. Are you online?"}
        mine = nice(read("/etc/cherrystone-release").strip())
        if c.get("problem"):
            show("sad", c["problem"], "This is %s." % mine, None, ("Try again", check))
        elif not c.get("newer"):
            show("love", "You have the newest Cherrystone", mine + ".")
        elif not c.get("installed"):
            show("excited", c["name"] + " is out", "You're using the USB stick, so write the new one to it.", None,
                 ("Download", lambda: (run(["cherrystone-browser",
                                            "https://github.com/damonite-dev/cherrystone-os/releases"]),
                                       win.destroy())))
        elif c.get("didnt_start"):
            show("surprised", nice(c["version"]) + " didn't start last time",
                 "So this is still %s. You can try it again, or wait for the next one." % mine, None,
                 ("Try again", start))
        else:
            show("excited", c["name"] + " is out",
                 "It's a %d MB download. Your files and settings stay." % (c.get("size", 0) / 1e6), None,
                 ("Update", start))
        return False

    def check():
        show("thinking", "Looking for updates...", "")
        in_thread(lambda: out(["/usr/local/sbin/cherrystone-selfupdate", "check"], timeout=60), checked)

    win.show_all()
    if state().get("state") in ("looking", "downloading", "checking", "installing", "ready"):
        look()
    else:
        check()
    # follow along, but only once an update has been started
    GLib.timeout_add(1000, lambda: (look() if act["wait"] or act["seen"] is not None or
                                    state().get("state") in ("looking", "downloading", "checking", "installing",
                                                             "ready") else None) or True)


# ----------------------------------------------------------------- shortcuts

SHORTCUTS = [
    ("Super key", "Apps and search"),
    ("Ctrl+T", "New tab (the home page)"),
    ("Ctrl+W", "Close tab"),
    ("Ctrl+Tab", "Next tab (Ctrl+Shift+Tab: previous)"),
    ("Ctrl+L", "Type a web address"),
    ("Ctrl+H", "History"),
    ("Ctrl+D", "Add this page to the home page (or click the star)"),
    ("F5", "Reload the page"),
    ("Alt+Left", "Back (Alt+Right: forward)"),
    ("Ctrl+F", "Find on the page"),
    ("Ctrl+scroll", "Bigger or smaller page (Ctrl+0: normal)"),
    ("Alt+Tab", "Switch windows"),
    ("Super+arrow keys", "Window on the left or right half, bigger, smaller"),
    ("Super+E", "Files"),
    ("Super+D", "Show the desktop"),
    ("Alt+F4", "Close the window"),
    ("Ctrl+Alt+L", "Lock the screen"),
    ("Print Screen", "Screenshot: part, window or all (Shift: whole screen, Alt: this window)"),
    ("F11", "Full screen"),
    ("Ctrl+Alt+T", "Terminal (with Advanced tools on)"),
    ("Ctrl+Alt+/", "This list"),
]


CHROMEBOOK_SHORTCUTS = [
    ("Search", "Apps and search (like the Super key)"),
    ("Search+Up", "Page Up (Search+Down: Page Down)"),
    ("Search+Left", "Home (Search+Right: End)"),
    ("Search+Backspace", "Delete"),
    ("Search+top row", "F1 to F10"),
]


def shortcuts():
    single("shortcuts")
    win, box = window("Keyboard shortcuts", "preferences-desktop-keyboard-shortcuts", 480)
    g = Gtk.Grid(column_spacing=16, row_spacing=8)
    items = SHORTCUTS
    if read("/sys/class/dmi/id/sys_vendor").strip() == "Google":
        items = CHROMEBOOK_SHORTCUTS + SHORTCUTS[1:]
    for i, (k, v) in enumerate(items):
        kl = label(k, "kbd", xalign=0.5)
        kl.set_halign(Gtk.Align.START)
        g.attach(kl, 0, i, 1, 1)
        g.attach(label(v), 1, i, 1, 1)
    sc = Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sc.set_size_request(-1, min(420, Gdk.Screen.get_default().get_height() - 200))
    sc.add(g)
    box.pack_start(sc, True, True, 0)
    buttons(box, button("Close", "main", win.destroy))
    win.show_all()


# --------------------------------------------------------------------- tiles

COLOURS = ["#3b6fd6", "#d81e3c", "#2e9e5b", "#e0a020", "#8a3bd6", "#5a5a64", "#e06a20", "#1e9ec8"]


def tiles():
    """Everything about the home page's tiles in one window: add a website, pick
    a well-known one, and rename, move or remove what's there."""
    single("tiles")
    mode = out("cherrystone-mode") or "full"
    path = os.path.join(CONF, "tiles-" + mode)
    if not os.path.isfile(path):
        out("cherrystone-home")                    # makes your copy of the tiles
    win, box = window("Home page", "user-home", 560)
    theme = Gtk.IconTheme.get_default()

    def load():
        return [l.split("|") for l in read(path).splitlines() if l.count("|") >= 3]

    def save(items):
        write(path, "".join("|".join(i) + "\n" for i in items))
        # the launcher only keeps the apps that still have a tile
        urls = {i[3] for i in items}
        ours = {a[2] for a in GALLERY}
        apps = [l for l in read(USER_APPS).splitlines() if l.strip()]
        keep = [l for l in apps if l.rsplit(" ", 1)[-1] not in ours - urls]
        if keep != apps:
            write(USER_APPS, "".join(l + "\n" for l in keep))
        run("cherrystone-home")                    # an open home page reloads by itself
        look()

    # --- a website of your own
    row = Gtk.Box(spacing=8)
    url = Gtk.Entry()
    url.set_placeholder_text("Add a website, like example.com")
    row.pack_start(url, True, True, 0)
    err = label("", "error")
    err.set_no_show_all(True)

    def say(text):
        err.set_text(text)
        err.set_visible(bool(text))

    def add_site(*_):
        t = url.get_text().strip()
        app = next((a for a in GALLERY if a[0].lower() == t.lower()), None)
        if app:                                    # typed "spotify"
            if not any(i[3] == app[2] for i in load()):
                toggle(app)
        else:
            u = re.sub(r'[<>"|]', "", t)
            if u and not re.match(r"https?://", u, re.I):
                u = "https://" + u
            if not re.match(r"https?://(localhost|[^\s/.]+\.[^\s/]+|\[[0-9a-f:]+\])(/\S*)?$", u, re.I):
                say("That isn't a web address. It should look like example.com." if t else "")
                return
            items = load()
            if any(i[3].rstrip("/") == u.rstrip("/") for i in items):
                say("That one is already on your home page.")
                return
            n = site_name(u)
            save(items + [[n, n[0].upper(), COLOURS[len(items) % 8], u]])
        say("")
        url.set_text("")
        GLib.idle_add(lambda: adj.set_value(adj.get_upper()) or False)   # show the new one
    url.connect("activate", add_site)
    row.pack_start(button("Add", "main", add_site), False, False, 0)
    box.pack_start(row, False, False, 0)
    box.pack_start(err, False, False, 0)

    inside = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

    # --- well-known ones: one click adds it, another takes it off
    def toggle(app):
        name, _, u, colour, letter, ic = app
        items = load()
        if any(i[3] == u for i in items):
            save([i for i in items if i[3] != u])
        else:
            apps = read(USER_APPS)
            write(USER_APPS, (apps + "\n" if apps else "") + "%s|%s|cherrystone-browser %s\n"
                  % (name, ic if theme.has_icon(ic) else "web-browser", u))
            save(items + [[name, letter, colour, u, ic]])

    inside.pack_start(label("Popular", "bold"), False, False, 0)
    grid = Gtk.Grid(column_spacing=8, row_spacing=8, column_homogeneous=True)
    picks = []
    for n, app in enumerate(GALLERY):
        b = Gtk.Button()
        b.get_style_context().add_class("pick")
        b.set_tooltip_text(app[1])
        v = Gtk.Box(spacing=8)
        v.pack_start(tile_picture(app[4], app[3], app[5]), False, False, 0)
        words = label(app[0])
        words.set_ellipsize(Pango.EllipsizeMode.END)
        v.pack_start(words, True, True, 0)
        b.add(v)
        b.connect("clicked", lambda _b, a=app: toggle(a))
        grid.attach(b, n % 4, n // 4, 1, 1)
        picks.append((app, b, words))
    inside.pack_start(grid, False, False, 0)

    # --- what's there now
    inside.pack_start(label("On your home page", "bold"), False, False, 0)
    lb = Gtk.ListBox()
    lb.get_style_context().add_class("cherry")
    lb.set_selection_mode(Gtk.SelectionMode.NONE)
    inside.pack_start(lb, False, False, 0)

    def swap(i, j):
        items = load()
        if 0 <= i < len(items) and 0 <= j < len(items):
            items[i], items[j] = items[j], items[i]
            save(items)

    def rename(entry, i):
        n = re.sub(r'[<>"&|]', "", entry.get_text()).strip()[:24]
        items = load()
        if i < len(items) and n and n != items[i][0]:
            items[i][0] = n
            if len(items[i]) < 5:                  # no picture: its letter
                items[i][1] = n[0].upper()
            write(path, "".join("|".join(t) + "\n" for t in items))
            run("cherrystone-home")
        return False

    def small(icons, tip, action, on=True):
        b = Gtk.Button()
        b.get_style_context().add_class("icon")
        b.add(icon(icons, 16))
        b.set_tooltip_text(tip)
        b.set_valign(Gtk.Align.CENTER)
        b.set_sensitive(on)
        b.connect("clicked", lambda *_: action())
        return b

    def look():
        items = load()
        there = {i[3] for i in items}
        for app, b, words in picks:
            on = app[2] in there
            words.set_text(("✓ " if on else "") + app[0])
            (b.get_style_context().add_class if on else b.get_style_context().remove_class)("on")
        for r in lb.get_children():
            lb.remove(r)
        for i, t in enumerate(items):
            h = Gtk.Box(spacing=10)
            h.pack_start(tile_picture((t[0][:1] or "?").upper(), t[2], t[4] if len(t) > 4 else ""), False, False, 0)
            name = Gtk.Entry(text=t[0])
            name.set_width_chars(14)
            name.set_max_length(24)
            name.set_tooltip_text("Click to change the name")
            name.connect("focus-out-event", lambda e, _ev, i=i: rename(e, i))
            name.connect("activate", lambda e, i=i: rename(e, i))
            h.pack_start(name, False, False, 0)
            u = label(re.sub(r"^https?://(www\.)?", "", t[3]), "small")
            u.set_ellipsize(Pango.EllipsizeMode.END)
            h.pack_start(u, True, True, 0)
            h.pack_end(small("edit-delete-symbolic list-remove-symbolic", "Remove",
                             lambda i=i: save([x for j, x in enumerate(load()) if j != i])), False, False, 0)
            h.pack_end(small("go-down-symbolic", "Move later", lambda i=i: swap(i, i + 1), i < len(items) - 1),
                       False, False, 0)
            h.pack_end(small("go-up-symbolic", "Move earlier", lambda i=i: swap(i, i - 1), i > 0), False, False, 0)
            lb.add(h)
        lb.show_all()

    sc = Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sc.set_size_request(-1, min(440, Gdk.Screen.get_default().get_height() - 250))
    sc.add(inside)
    adj = sc.get_vadjustment()
    box.pack_start(sc, True, True, 0)
    row = buttons(box, button("Done", "main", win.destroy))

    def original():
        shutil.copy("/usr/share/cherrystone/tiles-" + mode, path)
        save(load())
    row.pack_start(button("Back to the original tiles", "link", original), False, False, 0)
    look()
    win.show_all()


def tile_picture(letter, colour, ic, size=24):
    """A tile's icon, or its letter on its colour when there isn't one."""
    if ic and Gtk.IconTheme.get_default().has_icon(ic):
        return icon(ic, size)
    lab = label(letter, xalign=0.5)
    lab.set_size_request(size, size)
    lab.set_valign(Gtk.Align.CENTER)
    p = Gtk.CssProvider()
    try:
        p.load_from_data(("label { background: %s; color: #ffffff; font-weight: bold; border-radius: 4px; }"
                          % colour).encode())
        lab.get_style_context().add_provider(p, Gtk.STYLE_PROVIDER_PRIORITY_USER + 3)
    except GLib.Error:
        pass                                       # a colour that isn't one
    return lab


def site_name(u):
    """https://www.bbc.co.uk/news -> BBC"""
    host = re.sub(r"^https?://", "", u, flags=re.I).split("/")[0].split("@")[-1].split(":")[0]
    parts = [p for p in host.split(".") if p]
    if len(parts) < 2 or all(p.isdigit() for p in parts):
        return host[:24] or "Website"
    n = parts[-2]
    if len(parts) > 2 and n in ("co", "com", "org", "ac", "gov", "net", "edu"):
        n = parts[-3]
    return (n.upper() if len(n) <= 3 else n.capitalize())[:24]


# --------------------------------------------------------------------- install
# A step-by-step installer with Stony showing the way: language, keyboard,
# time zone, your account, the disk, a last look, then installing. The work
# is done by /usr/local/sbin/cherrystone-install (and cherrystone-setup-
# account, which puts your choices on the new installation).

# language: (LANG, name, name in English, keyboard, time zone). Names in
# scripts the built-in fonts can't draw are in English.
LANGUAGES = [
    ("en_US.UTF-8", "English (US)", "", "us", "America/New_York"),
    ("en_GB.UTF-8", "English (UK)", "", "gb", "Europe/London"),
    ("en_AU.UTF-8", "English (Australia)", "", "us", "Australia/Sydney"),
    ("en_CA.UTF-8", "English (Canada)", "", "us", "America/Toronto"),
    ("es_ES.UTF-8", "Español (España)", "Spanish", "es", "Europe/Madrid"),
    ("es_MX.UTF-8", "Español (Latinoamérica)", "Spanish", "latam", "America/Mexico_City"),
    ("fr_FR.UTF-8", "Français", "French", "fr", "Europe/Paris"),
    ("fr_CA.UTF-8", "Français (Canada)", "French", "ca", "America/Toronto"),
    ("de_DE.UTF-8", "Deutsch", "German", "de", "Europe/Berlin"),
    ("it_IT.UTF-8", "Italiano", "Italian", "it", "Europe/Rome"),
    ("pt_BR.UTF-8", "Português (Brasil)", "Portuguese", "br", "America/Sao_Paulo"),
    ("pt_PT.UTF-8", "Português (Portugal)", "Portuguese", "pt", "Europe/Lisbon"),
    ("nl_NL.UTF-8", "Nederlands", "Dutch", "us", "Europe/Amsterdam"),
    ("pl_PL.UTF-8", "Polski", "Polish", "pl", "Europe/Warsaw"),
    ("sv_SE.UTF-8", "Svenska", "Swedish", "se", "Europe/Stockholm"),
    ("nb_NO.UTF-8", "Norsk", "Norwegian", "no", "Europe/Oslo"),
    ("da_DK.UTF-8", "Dansk", "Danish", "dk", "Europe/Copenhagen"),
    ("fi_FI.UTF-8", "Suomi", "Finnish", "fi", "Europe/Helsinki"),
    ("cs_CZ.UTF-8", "Čeština", "Czech", "cz", "Europe/Prague"),
    ("hu_HU.UTF-8", "Magyar", "Hungarian", "hu", "Europe/Budapest"),
    ("ro_RO.UTF-8", "Română", "Romanian", "ro", "Europe/Bucharest"),
    ("tr_TR.UTF-8", "Türkçe", "Turkish", "tr", "Europe/Istanbul"),
    ("el_GR.UTF-8", "Ελληνικά", "Greek", "gr", "Europe/Athens"),
    ("ru_RU.UTF-8", "Русский", "Russian", "ru", "Europe/Moscow"),
    ("uk_UA.UTF-8", "Українська", "Ukrainian", "ua", "Europe/Kyiv"),
    ("he_IL.UTF-8", "עברית", "Hebrew", "il", "Asia/Jerusalem"),
    ("ar_EG.UTF-8", "Arabic", "", "ara", "Africa/Cairo"),
    ("hi_IN.UTF-8", "Hindi", "", "in", "Asia/Kolkata"),
    ("id_ID.UTF-8", "Bahasa Indonesia", "Indonesian", "us", "Asia/Jakarta"),
    ("vi_VN.UTF-8", "Tiếng Việt", "Vietnamese", "vn", "Asia/Ho_Chi_Minh"),
    ("th_TH.UTF-8", "Thai", "", "th", "Asia/Bangkok"),
    ("zh_CN.UTF-8", "Chinese", "", "cn", "Asia/Shanghai"),
    ("ja_JP.UTF-8", "Japanese", "", "jp", "Asia/Tokyo"),
    ("ko_KR.UTF-8", "Korean", "", "kr", "Asia/Seoul"),
]

KEYBOARDS = [
    ("us", "English (US)"), ("gb", "English (UK)"), ("ie", "Irish"), ("de", "German"),
    ("at", "Austrian"), ("ch", "Swiss"), ("fr", "French"), ("be", "Belgian"),
    ("ca", "French (Canada)"), ("es", "Spanish"), ("latam", "Spanish (Latin America)"),
    ("it", "Italian"), ("pt", "Portuguese"), ("br", "Portuguese (Brazil)"), ("nl", "Dutch"),
    ("se", "Swedish"), ("no", "Norwegian"), ("dk", "Danish"), ("fi", "Finnish"),
    ("is", "Icelandic"), ("pl", "Polish"), ("cz", "Czech"), ("sk", "Slovak"),
    ("hu", "Hungarian"), ("ro", "Romanian"), ("si", "Slovenian"), ("hr", "Croatian"),
    ("lt", "Lithuanian"), ("lv", "Latvian"), ("ee", "Estonian"), ("tr", "Turkish"),
    ("gr", "Greek"), ("ru", "Russian"), ("ua", "Ukrainian"), ("by", "Belarusian"),
    ("bg", "Bulgarian"), ("rs", "Serbian"), ("il", "Hebrew"), ("ara", "Arabic"),
    ("in", "Hindi"), ("th", "Thai"), ("vn", "Vietnamese"), ("cn", "Chinese"),
    ("jp", "Japanese"), ("kr", "Korean"),
]
# Layouts without the Latin letters: English comes with them (Alt+Shift
# switches), so usernames, web addresses and passwords can still be typed
NON_LATIN = {"gr", "ru", "ua", "by", "bg", "rs", "il", "ara", "in", "th"}

STEPS = [("lang", "Language"), ("kb", "Keyboard"), ("tz", "Time zone"),
         ("account", "Account"), ("disk", "Disk"), ("files", "Files"), ("review", "Review")]
# "Install for someone else (OEM)" in the stick's boot menu: only the
# disk. The new owner does the rest, and makes their account, in the
# full-screen setup the first time it starts.
OEM_STEPS = [("disk", "Disk"), ("files", "Files"), ("review", "Review")]
OEM = "cherrystone.oem" in read("/proc/cmdline").split()

INSTALL_STEPS = [  # the "# message" lines cherrystone-install prints, and Stony's mood
    ("Preparing the disk", "thinking", "Clearing a space for Cherrystone."),
    ("Formatting", "surprised", "Formatting. Out with the old!"),
    ("Copying Cherrystone", "happy", "Copying everything over. This is the long bit, so maybe get a drink."),
    ("Setting up your account", "love", "Putting your name on the door."),
    ("Installing the boot loader", "cool", "Teaching the computer to start Cherrystone."),
    ("Finishing", "excited", "Nearly there..."),
]
KEEP_FIRST = [     # and with the files on the disk kept (keepfiles.py), before and near the end
    ("Copying your files", "happy", "Copying your files to the USB drive first. Nothing's been erased yet."),
    ("Checking every file", "thinking", "Reading every copy back, to be sure they're all good."),
]
KEEP_LAST = ("Putting your files back", "love", "Your files are coming home.")


def layout_value(code):
    return "us," + code if code in NON_LATIN else code


def set_layout(value):
    args = ["setxkbmap", "-layout", value, "-option", ""]
    if "," in value:
        args += ["-option", "grp:alt_shift_toggle"]
    run(args)


def current_layout():
    for line in out(["setxkbmap", "-query"]).splitlines():
        if line.startswith("layout:"):
            return line.split()[1]
    return "us"


def time_zones():
    # zone.tab: a zone per country (zone1970.tab leaves out ones like
    # Amsterdam and Oslo, which tick the same as a neighbour)
    found = set()
    tab = read("/usr/share/zoneinfo/zone.tab") or read("/usr/share/zoneinfo/zone1970.tab")
    for line in tab.splitlines():
        f = line.split("\t")
        if not line.startswith("#") and len(f) >= 3:
            found.add(f[2].strip())
    return sorted(found, key=lambda z: (z.split("/")[0], z.split("/")[-1])) + ["UTC"]


def zone_name(z):
    """Europe/London -> ("London", "Europe")"""
    parts = z.split("/")
    return parts[-1].replace("_", " "), " / ".join(p.replace("_", " ") for p in parts[:-1])


def time_in(z, twelve):
    try:
        from zoneinfo import ZoneInfo
        import datetime
        now = datetime.datetime.now(ZoneInfo(z))
    except Exception:
        return ""
    if twelve:                                     # 2:45 pm
        return "%d:%02d %s" % (now.hour % 12 or 12, now.minute, "pm" if now.hour >= 12 else "am")
    return "%02d:%02d" % (now.hour, now.minute)


def whats_on(dev):
    """A short guess at what's on a disk now, for the "it will be erased" warning."""
    seen, fat = [], False
    for line in out(["doas", "/usr/local/sbin/cherrystone-keepfiles-look", "kinds", dev]).splitlines():
        f = line.split(None, 3)
        if len(f) < 3 or f[1] != "part":
            continue
        fs, lab = f[2], (f[3].strip() if len(f) > 3 else "")
        what = {"ntfs": "Windows", "BitLocker": "Windows", "ext4": "Linux", "ext3": "Linux", "ext2": "Linux", "btrfs": "Linux",
                "xfs": "Linux", "hfsplus": "a Mac system", "apfs": "a Mac system",
                "exfat": "files"}.get(fs, "")
        if lab == "CHERRYSTONE":
            what = "an older Cherrystone"
        if what and what not in seen:
            seen.append(what)
        if fs == "vfat" and lab not in ("SYSTEM", "EFI", "ESP", "CHERRYBOOT", "SYSTEM_DRV"):
            fat = True
    if fat and not seen:
        seen.append("files")
    if not seen:
        parts = sum(1 for l in out(["lsblk", "-lnpo", "TYPE", dev]).splitlines() if l.strip() == "part")
        return "nothing that Cherrystone can see" if not parts else "%d partition%s" % (parts, "" if parts == 1 else "s")
    return ", ".join(seen)


def disks():
    """Whole disks of at least 2 GB, except the one Cherrystone runs from."""
    boot = ""
    for line in read("/proc/mounts").splitlines():
        f = line.split()
        if len(f) > 1 and f[1] == "/media/.boot":
            boot = f[0]
    found = []
    for line in out(["lsblk", "-dbpno", "NAME,SIZE,TYPE,MODEL"]).splitlines():
        f = line.split(None, 3)
        if len(f) < 3 or f[2] != "disk" or not f[1].isdigit() or int(f[1]) < 2000000000:
            continue
        if boot.startswith(f[0]) or f[0].startswith(("/dev/zram", "/dev/loop", "/dev/sr", "/dev/fd")):
            continue
        found.append({"dev": f[0], "size": "%d GB" % (int(f[1]) // 1000000000), "bytes": int(f[1]),
                      "model": (f[3].strip() if len(f) > 3 else "") or "Disk",
                      "on": whats_on(f[0])})
    return found


def username_from(name):
    first = (name.strip().split() or [""])[0].lower()
    return re.sub(r"[^a-z0-9]", "", first)[:20]


def installed_copies():
    """Cherrystone already installed on this computer: [(partition, size)],
    not counting the disk it's running from."""
    boot = ""
    for line in read("/proc/mounts").splitlines():
        f = line.split()
        if len(f) > 1 and f[1] == "/media/.boot":
            boot = f[0]
    have = []
    for line in out(["doas", "/usr/local/sbin/cherrystone-recover", "list"], timeout=60).splitlines():
        f = line.split("|")
        if len(f) >= 3 and f[1] == "install" and f[0] != boot:
            have.append((f[0], f[2]))
    return have


def upgrade_or_fresh(have, fresh):
    """Setup's first question when Cherrystone is already installed."""
    R = ["doas", "/usr/local/sbin/cherrystone-recover"]
    win, add, show = flow("Install Cherrystone", "cherrystone", 520, setup=True)
    st = {"dev": have[0][0], "pw": "", "busy": False}

    lb = Gtk.ListBox()
    lb.get_style_context().add_class("cherry")
    lb.set_activate_on_single_click(True)
    for action, ic, text, sub in (
            ("upgrade", "system-software-update software-update-available", "Upgrade",
             "Puts this Cherrystone on it. Your files, settings, apps and Wi-Fi stay."),
            ("fresh", "edit-clear-all", "Fresh install",
             "Erases the disk and sets Cherrystone up from the start.")):
        row = Gtk.ListBoxRow()
        row.action = action
        h = Gtk.Box(spacing=12)
        h.pack_start(icon(ic, 28), False, False, 0)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        t.pack_start(label(text, "bold"), False, False, 0)
        t.pack_start(label(sub, "small", wrap=True), False, False, 0)
        h.pack_start(t, True, True, 0)
        row.add(h)
        lb.add(row)
    add("choose", "excited",
        label("Cherrystone is already on this computer. Do you want to keep your stuff?", "sub", wrap=True),
        lb, bar(button("Cancel", "plain", win.destroy)))

    pw_entry = Gtk.Entry()
    pw_entry.set_visibility(False)
    pw_entry.set_placeholder_text("Password")
    pw_err = label("", "error")
    add("password", "thinking", label("Type the password for the Cherrystone on this computer.",
                                      "sub", wrap=True),
        pw_entry, pw_err, bar(button("Back", "plain", lambda: show("choose", "Upgrade or fresh install?")),
                              button("Upgrade", "main", lambda: check_pw())))

    step = label("Getting ready...", "bold", wrap=True)
    prog = Gtk.ProgressBar()
    add("working", "happy", step, prog,
        label("Keep the computer plugged in, and leave the USB stick or DVD in.", "small", wrap=True))
    res_text = label("", "sub", wrap=True)
    add("result", "cool", res_text,
        bar(button("Close", "plain", win.destroy),
            button("Restart", "main", lambda: run(["cherrystone-power", "restart"]))))

    def check_pw():
        p = subprocess.run(R + ["check", st["dev"]], input=pw_entry.get_text() + "\n", text=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if p.returncode == 0:
            st["pw"] = pw_entry.get_text()
            upgrade()
        else:
            pw_entry.set_text("")
            pw_err.set_text("That's not the password. Try again.")
    pw_entry.connect("activate", lambda *_: check_pw())

    def upgrade():
        st["busy"] = True
        win.set_deletable(False)
        show("working", "Upgrading Cherrystone")
        proc = subprocess.Popen(R + ["repair", st["dev"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
        proc.stdin.write(st["pw"] + "\n")
        proc.stdin.close()

        def update(line):
            if line.startswith("#") and not line.startswith("# Error"):
                step.set_text(line[1:].strip() + "...")
            elif line.strip().isdigit():
                prog.set_fraction(int(line) / 100.0)
            return False

        def work():
            for line in proc.stdout:
                GLib.idle_add(update, line.rstrip("\n"))
            errs = [l[7:] for l in proc.stderr.read().splitlines() if l.startswith("ERROR: ")]
            return proc.wait() == 0 and not errs, errs

        def done(r):
            st["busy"] = False
            win.set_deletable(True)
            good, errs = r
            if good:
                res_text.set_text("Press Restart, and take out the USB stick or DVD when the screen goes dark. "
                                  "Everything you had is still there.")
                show("result", "Upgraded")
            else:
                res_text.set_text((errs[0] if errs else "Something went wrong.") +
                                  " Your files weren't touched.")
                show("result", "The upgrade didn't finish", "sad")
            return False
        in_thread(work, done)

    def picked(_lb, row):
        if row.action == "fresh":
            fresh()
            win.hide()          # (destroying it would quit: it's the app's window)
        elif ok(R + ["haspass", st["dev"]]):
            pw_entry.set_text("")
            pw_err.set_text("")
            show("password", "Password")
            pw_entry.grab_focus()
        else:
            upgrade()
    lb.connect("row-activated", picked)
    win.connect("delete-event", lambda *_: st["busy"])
    win.show_all()
    show("choose", "Upgrade or fresh install?")


def install():
    # One installer at a time (a second click on the shelf button does nothing)
    pidf = "/tmp/cherrystone-install.%d" % os.getuid()
    try:
        if "cherrystone-ui" in read("/proc/%d/cmdline" % int(read(pidf))):
            return True
    except ValueError:
        pass
    write(pidf, str(os.getpid()))
    atexit.register(lambda: os.path.exists(pidf) and os.remove(pidf))

    found = disks()
    # Already installed? Ask first, like Windows Setup: upgrade it (keeps
    # everything) or a fresh install (the steps below)
    have = installed_copies()
    if have and not os.environ.get("CHERRYSTONE_INSTALL_CMD") and not OEM:
        upgrade_or_fresh(have, lambda: install_steps(found))
        return None
    return install_steps(found)


def install_steps(found):
    STEPS = OEM_STEPS if OEM else globals()["STEPS"]
    step_names = [s[0] for s in STEPS]
    if not found:
        return message("Install Cherrystone", "No disk to install on",
                       "Cherrystone couldn't find a disk other than the one it's running from.")

    taken = {l.split(":")[0] for l in read("/etc/passwd").splitlines()} - {"cherrystone"}
    orig_kb = current_layout()
    lang0 = next((l for l in LANGUAGES if l[3] != "us" and layout_value(l[3]) == orig_kb), LANGUAGES[0])
    st = {"i": 0, "lang": lang0, "kb": orig_kb, "tz": read("/etc/timezone") or lang0[4],
          "kb_picked": False, "tz_picked": False, "user_typed": False, "host_typed": False,
          "disk": found[0], "running": False, "done": False, "target": 0.0,
          # keeping the files on the disk: what's on it, "keep" or "erase", and the USB drive
          "scan": None, "scan_for": None, "files": None, "drive": None, "skip": False, "saved": False}
    if st["tz"] == "UTC":
        st["tz"] = lang0[4]

    win, box, side_mood = setup_window("Install for someone else" if OEM else "Install Cherrystone", 560)
    title = box.get_children()[0]

    # Step indicator: a bar per step, then "Step 2 of 6: Keyboard"
    top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    bars = Gtk.Box(spacing=4, homogeneous=True)
    dots = []
    for _, name in STEPS:
        d = Gtk.Box()
        d.get_style_context().add_class("dot")
        d.set_tooltip_text(name)
        bars.pack_start(d, True, True, 0)
        dots.append(d)
    where = label("", "stepno")
    top.pack_start(bars, False, False, 0)
    top.pack_start(where, False, False, 0)
    box.pack_start(top, False, False, 0)
    box.reorder_child(top, 0)

    # Stony, saying something about each step
    talk = Gtk.Box(spacing=12)
    face = Gtk.Image()
    face.set_valign(Gtk.Align.START)
    said = label("", "sub" if side_mood else "bubble", wrap=True)
    said.set_max_width_chars(52)
    said.set_hexpand(True)
    if not side_mood:                          # full screen: Stony is already on the left
        talk.pack_start(face, False, False, 0)
    talk.pack_start(said, True, True, 0)
    box.pack_start(talk, False, False, 0)
    box.reorder_child(talk, 2 if side_mood else 1)

    def stony_says(mood, text):
        side_mood(mood) if side_mood else face.set_from_file(STONY % mood)
        said.set_text(text)

    def snug():
        if not side_mood:
            win.resize(1, 1)

    stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=150)
    stack.set_vhomogeneous(False)
    if side_mood:                              # a page too tall for a small screen scrolls
        fits = Gtk.ScrolledWindow()
        fits.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        fits.add(stack)
        box.pack_start(fits, True, True, 0)
    else:
        box.pack_start(stack, True, True, 0)
    back = button("Back", "plain", lambda: go(-1))
    nextb = button("Next", "main", lambda: go(1))
    nav = buttons(box, back, nextb)
    nav.pack_start(button("Cancel", "link", win.destroy), False, False, 0)

    def scroller(child, height):
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_size_request(-1, height)
        sw.add(child)
        return sw

    def listbox():
        lb = Gtk.ListBox()
        lb.get_style_context().add_class("cherry")
        return lb

    def two_lines(top_text, bottom_text):
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        t.pack_start(label(top_text, "bold"), False, False, 0)
        if bottom_text:
            t.pack_start(label(bottom_text, "small"), False, False, 0)
        return t

    def select(lb, test):
        for row in lb.get_children():
            if test(row):
                lb.select_row(row)
                GLib.idle_add(lambda: (row.get_mapped() and row.grab_focus()) and False)
                return row

    # ---- 1. language
    langs = listbox()
    for l in LANGUAGES:
        row = Gtk.ListBoxRow()
        row.lang = l
        row.add(two_lines(l[1], l[2]))
        langs.add(row)

    def lang_picked(lb, row):
        if not row:
            return
        st["lang"] = row.lang
        if not st["kb_picked"]:
            st["kb"] = layout_value(row.lang[3])
        if not st["tz_picked"]:
            st["tz"] = row.lang[4]
    langs.connect("row-selected", lang_picked)
    p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    p.pack_start(scroller(langs, 200), True, True, 0)
    p.pack_start(label("Websites and the browser will use it. Cherrystone's own screens are "
                       "in English for now.", "small", wrap=True), False, False, 0)
    stack.add_named(p, "lang")

    # ---- 2. keyboard
    kbs = listbox()
    for code, name in KEYBOARDS:
        row = Gtk.ListBoxRow()
        row.kb = layout_value(code)
        row.add(label(name, "bold"))
        kbs.add(row)
    kb_note = label("", "small", wrap=True)

    def kb_picked(lb, row):
        if not row:
            return
        if row.kb != st["kb"]:
            st["kb_picked"] = True
        st["kb"] = row.kb
        set_layout(row.kb)
        kb_note.set_text("Alt+Shift switches between English and %s." % row.get_child().get_text()
                         if "," in row.kb else "")
    kbs.connect("row-selected", kb_picked)
    tryit = Gtk.Entry()
    p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    p.pack_start(scroller(kbs, 170), True, True, 0)
    p.pack_start(label("Try it here", "small"), False, False, 0)
    p.pack_start(tryit, False, False, 0)
    p.pack_start(kb_note, False, False, 0)
    stack.add_named(p, "kb")

    # ---- 3. time zone (the list is filled once the window is up)
    zones = listbox()
    search = Gtk.SearchEntry()
    search.set_placeholder_text("Search for a city or region")
    clock = label("", "small")

    def zone_filter(row):
        q = search.get_text().strip().lower().replace(" ", "_")
        return not q or q in row.zone.lower()
    zones.set_filter_func(zone_filter)
    search.connect("search-changed", lambda *_: zones.invalidate_filter())

    def tz_picked(lb, row):
        if not row:
            return
        if row.zone != st["tz"]:
            st["tz_picked"] = True
        st["tz"] = row.zone
        t = time_in(row.zone, st["lang"][0] in ("en_US.UTF-8", "en_CA.UTF-8", "en_AU.UTF-8"))
        clock.set_text("It's %s there right now." % t if t else "")
    zones.connect("row-selected", tz_picked)

    def fill_zones():
        for z in time_zones():
            row = Gtk.ListBoxRow()
            row.zone = z
            city, region = zone_name(z)
            row.add(two_lines(city, region))
            zones.add(row)
        zones.show_all()
        return False
    p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    p.pack_start(search, False, False, 0)
    p.pack_start(scroller(zones, 170), True, True, 0)
    p.pack_start(clock, False, False, 0)
    stack.add_named(p, "tz")

    # ---- 4. account
    def entry(hint, secret=False, limit=40):
        e = Gtk.Entry()
        e.set_placeholder_text(hint)
        e.set_max_length(limit)
        e.set_hexpand(True)
        if secret:
            e.set_visibility(False)
            e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        return e
    full = entry("Like Alex Smith")
    user = entry("Small letters and numbers", limit=32)
    pw1, pw2 = entry("", True, 128), entry("", True, 128)
    host = entry("Like alex-laptop", limit=63)
    auto = Gtk.Switch(halign=Gtk.Align.START, valign=Gtk.Align.CENTER)
    lock = Gtk.CheckButton()
    lock.add(label("Encrypt my files", "bold"))
    lock_note = label("", "small", wrap=True)

    def lock_picked(*_):
        on = lock.get_active()
        auto.set_sensitive(not on)
        no_pw.set_visible(not on)
        lock_note.set_text(
            "You type your password every time the computer starts, on a real keyboard, and it signs you in too. If you "
            "forget it, your files are gone for good. Nobody can get them back." if on else
            "If the computer gets stolen, nobody can read your files without your password.")
        snug()
    lock.connect("toggled", lock_picked)
    acct_err = label("", "error", wrap=True)
    # two columns, the label over each box, so it fits a 600-pixel-tall screen
    grid = Gtk.Grid(column_spacing=14, row_spacing=2, column_homogeneous=True)
    for n, (text, w) in enumerate((("Your name", full), ("Username", user), ("Password", pw1),
                                    ("Type it again", pw2), ("Computer name", host),
                                    ("Sign in automatically", auto))):
        r, c = n // 2 * 2, n % 2
        grid.attach(label(text, "sub"), c, r, 1, 1)
        grid.attach(w, c, r + 1, 1, 1)
        if r:
            grid.get_child_at(c, r).set_margin_top(6)
    filling = {"on": False}

    def autofill(*_):
        filling["on"] = True
        if not st["user_typed"]:
            user.set_text(username_from(full.get_text()))
        if not st["host_typed"]:
            u = user.get_text()
            host.set_text(u + "-pc" if u else "")
        filling["on"] = False
    full.connect("changed", autofill)
    user.connect("changed", lambda *_: filling["on"] or (st.update(user_typed=True), autofill()))
    host.connect("changed", lambda *_: filling["on"] or st.update(host_typed=True))
    for a, b in ((full, user), (user, pw1), (pw1, pw2), (pw2, host)):
        a.connect("activate", lambda _, b=b: b.grab_focus())
    host.connect("activate", lambda *_: go(1))
    p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    p.pack_start(grid, False, False, 0)
    no_pw = label("No password? Leave both empty if nobody else uses this computer.", "small", wrap=True)
    p.pack_start(no_pw, False, False, 0)
    p.pack_start(lock, False, False, 0)
    p.pack_start(lock_note, False, False, 0)
    lock_note.set_margin_start(28)
    lock_picked()
    p.pack_start(acct_err, False, False, 0)
    stack.add_named(p, "account")

    def account_ok():
        u, h = user.get_text().strip(), host.get_text().strip()
        problem = None
        if not full.get_text().strip():
            problem, w = "Type your name. It goes on the sign-in screen.", full
        elif not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", u):
            problem, w = "The username can only have small letters, numbers, - and _, and starts with a letter.", user
        elif u in taken:
            problem, w = "The username %s is already used by the system. Try another one." % u, user
        elif pw1.get_text() != pw2.get_text():
            problem, w = "The two passwords don't match.", pw2
        elif lock.get_active() and not pw1.get_text():
            problem, w = "Encrypting needs a password.", pw1
        elif lock.get_active() and not re.fullmatch(r"[ -~]+", pw1.get_text()):
            problem, w = "To encrypt, the password can only have plain letters (a to z), numbers and symbols.", pw1
        elif not re.fullmatch(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?", h):
            problem, w = "The computer name can only have small letters, numbers and -.", host
        acct_err.set_text(problem or "")
        if problem:
            w.grab_focus()
        return not problem

    # ---- 5. disk
    drives = listbox()
    for d in found:
        row = Gtk.ListBoxRow()
        row.disk = d
        h = Gtk.Box(spacing=12)
        h.pack_start(icon("drive-harddisk", 32), False, False, 0)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        t.pack_start(label("%s  ·  %s" % (d["model"], d["size"]), "bold"), False, False, 0)
        t.pack_start(label("%s  ·  On it now: %s" % (d["dev"], d["on"]), "small"), False, False, 0)
        h.pack_start(t, True, True, 0)
        row.add(h)
        drives.add(row)
    warn = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    warn.get_style_context().add_class("danger")
    warn_head = label("", "bold", wrap=True)
    warn.pack_start(warn_head, False, False, 0)
    warn.pack_start(label("That means Windows or any other system on it, and every file: photos, "
                          "documents, all of it. This can't be undone.", "sub", wrap=True), False, False, 0)
    sure = Gtk.CheckButton()
    sure.add(label("", "bold", wrap=True))
    warn.pack_start(sure, False, False, 0)
    small_disk = label("This disk is too small to encrypt your files on. It needs 8 GB. Pick another one, or go "
                       "back and turn encrypting off.", "error", wrap=True)

    def disk_ok():
        return sure.get_active() and not (lock.get_active() and st["disk"]["bytes"] < 7500000000)

    def check_disk():
        small_disk.set_visible(lock.get_active() and st["disk"]["bytes"] < 7500000000)
        if STEPS[st["i"]][0] == "disk":
            nextb.set_sensitive(disk_ok())

    def disk_picked(lb, row):
        if not row:
            return
        d = st["disk"] = row.disk
        warn_head.set_text("Everything on %s (%s) will be erased." % (d["model"], d["size"]))
        sure.get_child().set_text("I understand. Erase %s." % d["model"])
        sure.set_active(False)
        check_disk()
    drives.connect("row-selected", disk_picked)
    sure.connect("toggled", lambda *_: check_disk())
    p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    p.pack_start(scroller(drives, min(52 * len(found), 156)), False, False, 0)
    p.pack_start(warn, False, False, 0)
    small_disk.set_no_show_all(True)
    p.pack_start(small_disk, False, False, 0)
    stack.add_named(p, "disk")

    # ---- 6. the files on it: copy them to a USB drive first?
    LOOK = ["doas", "/usr/local/sbin/cherrystone-keepfiles-look"]
    files = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    usb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    stack.add_named(files, "files")

    def look(*args):
        try:
            r = subprocess.run(LOOK + list(args), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            return json.loads(r.stdout)
        except (OSError, ValueError):
            return None

    def files_ok():
        s = st["scan"]
        if not s:
            return False
        if s["found"] or s["trouble"]:
            return st["files"] == "erase" or (st["files"] == "keep" and st["drive"] is not None)
        return True

    def check_next():
        if STEPS[st["i"]][0] == "files":
            nextb.set_sensitive(files_ok())

    TROUBLE = {
        "locked": "%s of this disk is locked with BitLocker, so I can't see the files on it. To keep them, start "
                  "Windows, turn off BitLocker (or Device encryption) in Settings, let it finish, then come back.",
        "asleep": "Windows isn't all the way off, so its files (%s) aren't safe to copy yet. To keep them, start "
                  "Windows and choose Restart instead of Shut down, then come back.",
        "linux": "There's Linux on this disk too (%s). I can't keep files from that.",
        "mac": "There's a Mac system on this disk (%s). I can't keep files from that.",
        "unreadable": "I can't read a part of this disk (%s), so I can't keep what's on it.",
    }

    def fill_files():
        for c in files.get_children():
            files.remove(c)
        s = st["scan"]
        if not s:
            files.pack_start(label("I couldn't look at this disk. Go back and pick it again.", "error", wrap=True),
                             False, False, 0)
            files.show_all()
            return
        for t in s["trouble"]:
            b = Gtk.Box()
            b.get_style_context().add_class("danger")
            b.pack_start(label(TROUBLE[t["what"]] % t["size"], "sub", wrap=True), True, True, 0)
            files.pack_start(b, False, False, 0)
        if not s["found"] and not s["trouble"]:
            files.pack_start(label("I didn't find any files of yours on it.", "bold", wrap=True), False, False, 0)
        first = None
        if s["found"]:
            who = [f["name"] for f in s["found"] if f["person"] and f["name"].lower() not in ("public", "all users")]
            first = Gtk.RadioButton()
            first.add(two_lines("Keep the files (%s)" % size_text(s["size"]),
                                "Copied to a USB drive, checked, and put back at the end."))
            files.pack_start(first, False, False, 0)
            files.pack_start(usb, False, False, 0)
            usb.set_margin_start(28)
        if s["found"] or s["trouble"]:
            hidden = Gtk.RadioButton.new_from_widget(first) if first else Gtk.RadioButton()   # so neither starts picked
            gone = Gtk.RadioButton.new_from_widget(hidden)
            gone.add(two_lines("Erase everything", "The files on it are gone for good."))
            files.pack_start(gone, False, False, 0)
            hidden.set_active(True)

            def picked(*_):
                st["files"] = "keep" if first and first.get_active() else "erase" if gone.get_active() else None
                st["skip"] = False
                usb.set_visible(st["files"] == "keep")
                check_next()
                snug()
            for r, what in ((first, "keep"), (gone, "erase")):
                if r:
                    r.set_active(st["files"] == what)
                    r.connect("toggled", picked)
        if s["found"]:
            note = "This keeps everyone's folders%s, and other folders of yours on the disk. It doesn't keep " \
                   "programs, saved passwords, bookmarks, or email kept in a program like Outlook." % (
                       " (%s)" % ", ".join(who) if who else "")
            if s["online"]:
                note += " %d more %s only in OneDrive, not on this computer, so get %s from onedrive.com." % (
                    s["online"], "file is" if s["online"] == 1 else "files are", "it" if s["online"] == 1 else "them")
            if s["skipped"]:
                note += " I left out %s." % ", ".join(s["skipped"])
            files.pack_start(label(note, "small", wrap=True), False, False, 0)
        files.show_all()
        usb.set_visible(st["files"] == "keep")
        snug()

    def fill_usb(found_now):
        s, old = st["scan"], st["drive"] and st["drive"]["dev"]
        for c in usb.get_children():
            usb.remove(c)
        st["drive"] = None
        if not found_now:
            usb.pack_start(label("Plug in a USB drive with %s free. It keeps whatever's on it already." %
                                 size_text(s["size"] * 1.05 + 1e8), "sub", wrap=True), False, False, 0)
        group = None
        for d in found_now or []:
            need = s["size"] + s["files"] * d["block"] + 5e7
            why = d["why"]
            if not why and d["free"] < need:
                why = "Too full: %s free, and it needs %s" % (size_text(d["free"]), size_text(need))
            if not why and d["kind"] == "vfat" and s["biggest"] >= 2 ** 32 - 1:
                why = "Can't hold files over 4 GB. Use one formatted as exFAT"
            rb = Gtk.RadioButton.new_from_widget(group)
            group = group or rb
            rb.add(label("%s  ·  %s" % (d["name"], why or size_text(d["free"]) + " free"), *(["small"] if why else [])))
            rb.set_sensitive(not why)
            usb.pack_start(rb, False, False, 0)
            if not why and (st["drive"] is None or d["dev"] == old):
                st["drive"] = d
                rb.set_active(True)
            rb.connect("toggled", lambda b, d=d: b.get_active() and st.update(drive=d))
        usb.show_all()
        usb.set_visible(st["files"] == "keep")
        check_next()

    def watch_usb():
        """USB drives being plugged in or out, while this page is open."""
        dev, seen = st["disk"]["dev"], [None]

        def here():
            return STEPS[st["i"]][0] == "files" and not st["running"] and st["scan_for"] == dev and win.get_visible()

        def got(now):
            if here():
                if now != seen[0]:
                    seen[0] = now
                    fill_usb(now)
                GLib.timeout_add_seconds(3, again)

        def again():
            if here():
                in_thread(lambda: look("drives", dev), got)
            return False
        again()

    def open_files():
        """The page comes up: look at the disk, if that hasn't been done yet."""
        dev = st["disk"]["dev"]
        if st["scan_for"] == dev and st["scan"]:
            watch_usb()
            return
        st.update(scan=None, scan_for=dev, files=None, drive=None, skip=False, saved=False)
        for c in files.get_children():
            files.remove(c)
        wait = Gtk.Spinner()
        wait.start()
        h = Gtk.Box(spacing=10)
        h.pack_start(wait, False, False, 0)
        h.pack_start(label("Looking for files on it. A full disk can take a minute.", "sub", wrap=True), True, True, 0)
        files.pack_start(h, False, False, 0)
        files.show_all()

        def got(s):
            if st["scan_for"] != dev or st["running"]:
                return
            st["scan"] = s
            fill_files()
            check_next()
            if s and s["found"] and STEPS[st["i"]][0] == "files":
                watch_usb()
        in_thread(lambda: look("scan", dev), got)

    # ---- 7. review
    review = Gtk.Grid(column_spacing=14, row_spacing=3)
    p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    p.pack_start(review, False, False, 0)
    stack.add_named(p, "review")

    def fill_review():
        for c in review.get_children():
            review.remove(c)
        kb_name = dict((layout_value(c), n) for c, n in KEYBOARDS).get(st["kb"], st["kb"])
        city, region = zone_name(st["tz"])
        d = st["disk"]
        rows = [("Language", st["lang"][1], "lang"),
                ("Keyboard", kb_name, "kb"),
                ("Time zone", city + (", " + region if region else ""), "tz"),
                ("Your name", full.get_text().strip(), "account"),
                ("Username", user.get_text().strip(), "account"),
                ("Password", "Yes" if pw1.get_text() else "None", "account"),
                ("Computer name", host.get_text().strip(), "account"),
                ("Encrypted files", "Yes, opened with your password" if lock.get_active() else "No", "account"),
                ("Sign in automatically", "Yes" if auto.get_active() else "No", "account"),
                ("Install on", "%s (%s, %s)" % (d["model"], d["size"], d["dev"]), "disk")]
        if st["files"]:
            rows.append(("Files on it", "Copied to %s first, then put back" % st["drive"]["name"]
                         if st["files"] == "keep" else "Erased", "files"))
        if lock.get_active():
            rows = [r for r in rows if r[0] != "Sign in automatically"]
        rows = [r for r in rows if r[2] in step_names]
        if OEM:
            rows.append(("Account", "Made by the new owner the first time it starts", "review"))
        for r, (k, v, name) in enumerate(rows):
            step = step_names.index(name)
            review.attach(label(k, "sub"), 0, r, 1, 1)
            val = label(v, "bold")
            val.set_hexpand(True)
            val.set_ellipsize(Pango.EllipsizeMode.END)
            review.attach(val, 1, r, 1, 1)
            if k in ("Language", "Keyboard", "Time zone", "Your name", "Install on", "Files on it", "Edition"):
                ch = button("Change", "link", lambda s=step: jump(s))
                ch.get_style_context().add_class("mini")
                review.attach(ch, 2, r, 1, 1)
        gone = label("Everything on %s will be erased%s." % (
            d["model"], ", once the files are copied and checked" if st["files"] == "keep" else ""), "error", wrap=True)
        review.attach(gone, 0, len(rows), 3, 1)
        review.show_all()

    # ---- 8. installing, then done or went wrong
    now = label("Getting ready...", "bold", wrap=True)
    prog = Gtk.ProgressBar()
    checks = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    check_rows, todo = [], []

    def list_steps():
        todo[:] = INSTALL_STEPS
        if st["files"] == "keep":
            todo[:] = ([] if st["saved"] else KEEP_FIRST) + INSTALL_STEPS[:-1] + [KEEP_LAST, INSTALL_STEPS[-1]]
        for r in check_rows:
            checks.remove(r)
        check_rows[:] = [label("○   " + text, "sub") for text, _, _ in todo]
        for r in check_rows:
            checks.pack_start(r, False, False, 0)
        checks.show_all()
    p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    for w in (checks, prog, now,
              label("Keep the computer plugged in, and leave the USB stick or DVD in.", "small", wrap=True)):
        p.pack_start(w, False, False, 0)
    stack.add_named(p, "run")
    p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    p.pack_start(label("Press Restart now, and take out the USB stick or DVD when the screen goes dark. "
                       "Cherrystone will start from the disk, set up the way you picked.",
                       "sub", wrap=True), False, False, 0)
    kept = [label("", "bold", wrap=True) for _ in range(2)]       # about the files, on both "done" pages
    p.pack_start(kept[0], False, False, 0)
    stack.add_named(p, "done")
    p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    p.pack_start(label("Shut it down and take out the USB stick or DVD. The first time it starts, its new "
                       "owner sets it up: their name, a password, Wi-Fi, and light or dark.",
                       "sub", wrap=True), False, False, 0)
    p.pack_start(kept[1], False, False, 0)
    stack.add_named(p, "done-oem")

    def say_kept():
        if st["files"] != "keep":
            return
        try:
            r = json.loads(read("/run/cherrystone-keep-result.json"))
        except ValueError:
            r = {"why": "stopped", "bad": 0, "folder": "Files from Windows"}
        where_ = "on the USB drive, in \"%s\"" % r["folder"]
        if r["why"] == "space":
            text = "There wasn't enough room to put your files back. They're all safe " + where_ + "."
        elif r["why"]:
            text = "Putting your files back stopped partway. They're all safe " + where_ + "."
        elif r["bad"]:
            text = "Your files are back, except %d that didn't copy right. Those are " % r["bad"] + where_ + "."
        else:
            text = "Your files are back%s. There's still a copy " % (
                ", for when the new owner makes their account" if OEM else "") + where_ + "."
        if lock.get_active():
            text += " The ones on the USB drive aren't encrypted."
        for l in kept:
            l.set_text(text)
    err = label("", "sub", wrap=True)
    p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    p.pack_start(err, False, False, 0)
    err_note = label("", "sub", wrap=True)
    p.pack_start(err_note, False, False, 0)
    stack.add_named(p, "error")

    # ---- moving between steps
    SAYS = {
        "lang": ("excited", "Hi, I'm Stony! I'll help you put Cherrystone on this computer. "
                            "It takes about ten minutes. First, which language?"),
        "kb": ("thinking", "Try typing in the box. If the letters come out like the keys say, "
                           "you've got the right one."),
        "tz": ("sleepy", "This keeps the clock right. I don't like being woken up at the wrong time."),
        "account": ("wink", "Now this computer gets your name on it. If you pick a password, "
                            "make it one you'll remember!"),
        "disk": ("surprised", "Careful now. I'm going to wipe this disk completely clean. If there are "
                              "files on it you want, I can copy them to a USB drive first. That's next."),
        "files": ("thinking", "Is there anything on it you'd miss?"),
        "review": ("cool", "Here's everything. Nothing happens until you press Install, "
                           "so take your time."),
    }
    if OEM:
        SAYS["disk"] = ("excited", "Setting this computer up for someone else? I'll put Cherrystone on it, "
                                   "and they'll make their account the first time it starts. "
                                   "This disk gets wiped completely clean, but you can keep the files on it.")

    def show_step(i):
        st["i"] = i
        name, step_name = STEPS[i]
        for n, d in enumerate(dots):
            ctx = d.get_style_context()
            ctx.add_class("on") if n <= i else ctx.remove_class("on")
        where.set_text("Step %d of %d: %s" % (i + 1, len(STEPS), step_name))
        stony_says(*SAYS[name])
        title.set_text({"lang": "Pick your language", "kb": "Pick your keyboard",
                        "tz": "Where are you?", "account": "Make your account",
                        "disk": "Where should Cherrystone go?", "files": "Keep the files on it?",
                        "review": "Ready to install"}[name])
        back.set_visible(i > 0)
        nextb.set_label("Install" if name == "review" else "Next")
        nextb.set_sensitive(name != "disk" or disk_ok())
        if name == "lang":
            select(langs, lambda r: r.lang == st["lang"])
        elif name == "kb":
            select(kbs, lambda r: r.kb == st["kb"]) or kb_picked(kbs, None)
            set_layout(st["kb"])
            GLib.idle_add(lambda: tryit.grab_focus() and False)
        elif name == "tz":
            search.set_text("")
            select(zones, lambda r: r.zone == st["tz"])
        elif name == "account":
            GLib.idle_add(lambda: (user if full.get_text() else full).grab_focus() and False)
        elif name == "disk":
            if not drives.get_selected_row():
                drives.select_row(drives.get_row_at_index(0))
            check_disk()
        elif name == "files":
            nextb.set_sensitive(files_ok())
            open_files()
        elif name == "review":
            fill_review()
            GLib.idle_add(lambda: nextb.grab_focus() and False)
        stack.set_visible_child_name(name)
        snug()

    def jump(i):
        show_step(i)

    def go(step):
        i = st["i"]
        if step < 0:
            return show_step(max(0, i - 1))
        if STEPS[i][0] == "account" and not account_ok():
            return
        if STEPS[i][0] == "disk" and not disk_ok():
            return
        if STEPS[i][0] == "files" and not files_ok():
            return
        if STEPS[i][0] == "review":
            return start()
        show_step(i + 1)

    def finished(heading, page, mood, text):
        top.hide()
        title.set_text(heading)
        stony_says(mood, text)
        for c in nav.get_children():
            nav.remove(c)
        stack.set_visible_child_name(page)
        snug()

    # The bar glides to each new number instead of jumping
    def tick():
        cur = prog.get_fraction()
        if st["target"] > cur:
            prog.set_fraction(cur + (st["target"] - cur) * 0.2)
        return st["running"]

    def mark(n):
        for k, r in enumerate(check_rows):
            text = todo[k][0]
            ctx = r.get_style_context()
            if k < n:
                r.set_text("✓   " + text)
                ctx.remove_class("bold")
                ctx.add_class("sub")
            elif k == n:
                r.set_text("●   " + text)
                ctx.remove_class("sub")
                ctx.add_class("bold")
        if n < len(todo):
            _, mood, line = todo[n]
            stony_says(mood, line)

    def start():
        st["running"] = True
        list_steps()
        st["target"] = 0.0
        prog.set_fraction(0.0)
        finished("Installing Cherrystone", "run", "thinking", todo[0][2])
        mark(0)
        win.set_deletable(False)
        GLib.timeout_add(50, tick)
        settings = "".join("%s=%s\n" % kv for kv in (
            ("lang", st["lang"][0]), ("keyboard", st["kb"]), ("timezone", st["tz"]),
            ("name", full.get_text().strip()), ("user", user.get_text().strip()),
            ("host", host.get_text().strip()), ("autologin", "1" if auto.get_active() else "0"),
            ("password", pw1.get_text())))
        if lock.get_active():
            settings += "encrypt=1\n"
        if OEM:
            settings = "oem=1\n"
        if st["files"] == "keep":
            settings += "keep=%s\n" % st["drive"]["dev"]
            settings += "keepskip=1\n" if st["skip"] else ""
            settings += "keepdone=1\n" if st["saved"] else ""
        cmd = os.environ.get("CHERRYSTONE_INSTALL_CMD")   # for trying the screens out
        cmd = cmd.split() if cmd else ["doas", "/usr/local/sbin/cherrystone-install"]
        proc = subprocess.Popen(cmd + [st["disk"]["dev"]], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        proc.stdin.write(settings)
        proc.stdin.close()

        def update(line):
            if line.startswith("#"):
                msg = line[1:].strip()
                names = [s[0] for s in todo]
                if msg == "Preparing the disk" and st["files"] == "keep":
                    st["saved"] = True             # copied and checked, and from here on it's being erased
                if msg in names:
                    mark(names.index(msg))
                elif msg == "Done":
                    mark(len(names))
                if not msg.startswith("Error"):
                    now.set_text(msg + "...")
            elif line.strip().isdigit():
                st["target"] = int(line) / 100.0
                now.set_text("%s... %d%%" % (now.get_text().split("...")[0], int(line)))
            return False

        def work():
            for line in proc.stdout:
                GLib.idle_add(update, line.rstrip("\n"))
            errors = [l[7:].strip() for l in proc.stderr.read().splitlines() if l.startswith("ERROR: ")]
            return proc.wait() == 0 and not errors, errors

        def done(result):
            good, errors = result
            st["running"] = False
            win.set_deletable(True)
            say_kept()
            if good and OEM:
                st["done"] = True
                prog.set_fraction(1.0)
                finished("Ready for its new owner", "done-oem", "laughing",
                         "All done! You can shut it down now.")
                nav.pack_end(button("Shut down", "main", lambda: run(["cherrystone-power", "off"])),
                             False, False, 0)
            elif good:
                st["done"] = True
                prog.set_fraction(1.0)
                finished("Cherrystone is installed!", "done", "laughing",
                         "We did it! See you on the other side.")
                nav.pack_end(button("Restart now", "main", lambda: run(["cherrystone-power", "restart"])),
                             False, False, 0)
                nav.pack_end(button("Later", "plain", win.destroy), False, False, 0)
            else:
                why = errors[0] if errors else "an unknown problem"
                some = why.startswith("BAD ")          # files on the disk that can't be read
                err.set_text("%s." % why[4:] if some else "It stopped with: %s." % why)
                err_note.set_text(
                    "Your files are safe on the USB drive. You can try again." if st["saved"] else
                    "Nothing was erased. The rest of the files are copied and checked." if some else
                    "Nothing was erased. You can try again." if st["files"] == "keep" else
                    "You can try again.")
                def without():
                    st["skip"] = True
                    start()
                finished("The install didn't finish", "error", "sad",
                         "Oh no. Something went wrong, sorry about that.")
                nav.pack_end(button("Try again", "main", lambda: (top.show(), retry())), False, False, 0)
                if some:
                    nav.pack_end(button("Go on without them", "plain", without), False, False, 0)
                nav.pack_end(button("Close", "plain", win.destroy), False, False, 0)
            nav.show_all()
            return False
        in_thread(work, done)

    def retry():
        for c in nav.get_children():
            nav.remove(c)
        nav.pack_start(button("Cancel", "link", win.destroy), False, False, 0)
        nav.pack_end(nextb, False, False, 0)
        nav.pack_end(back, False, False, 0)
        nav.show_all()
        show_step(len(STEPS) - 1)

    def closing(*_):
        return st["running"]     # can't close it halfway through

    def put_keyboard_back(*_):
        # Cancelled: the USB stick's own keyboard layout again
        if not st["done"] and st["kb"] != orig_kb:
            set_layout(orig_kb)
    win.connect("delete-event", closing)
    win.connect("destroy", put_keyboard_back)
    win.connect("key-press-event", lambda w, e: st["running"])   # Esc does nothing while running
    win.show_all()
    show_step(0)
    GLib.idle_add(fill_zones)


# ------------------------------------------------------------ shared: flows

def flow(title, icon_name="cherrystone", width=460, setup=False):
    """A window whose pages cross-fade (pick, confirm, working, done...).
    Returns win, add(name, mood, *widgets), show(name, heading, mood=None).
    setup: it gets the whole screen, like the installer."""
    if setup:
        win, box, side_mood = setup_window(title, width)
    else:
        (win, box), side_mood = window(title, icon_name, width), None
    heading = box.get_children()[0]
    stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=200)
    stack.set_vhomogeneous(False)
    box.pack_start(stack, True, True, 0)
    pages = {}                                     # name: (Stony's mood, the picture)

    def add(name, mood, *widgets):
        p = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        pages[name] = (mood, stony(mood) if mood and not side_mood else None)
        if pages[name][1]:
            p.pack_start(pages[name][1], False, False, 0)
        for w in widgets:
            if side_mood and w is widgets[-1] and isinstance(w, ButtonBar):
                p.pack_end(w, False, False, 0)             # at the bottom of the card
            else:
                p.pack_start(w, False, False, 0)
        stack.add_named(p, name)
        return p

    def show(name, text, mood=None):
        heading.set_text(text)
        mood, pic = mood or pages[name][0], pages[name][1]
        if side_mood and mood:
            side_mood(mood)
        elif pic:
            pic.set_from_file(STONY % mood)
        stack.set_visible_child_name(name)
        if not side_mood:
            win.resize(1, 1)
    return win, add, show


class ButtonBar(Gtk.Box):
    pass


def bar(*items):
    """A row of buttons, right-aligned (for inside a flow page)."""
    row = ButtonBar(spacing=8)
    for b in reversed(items):
        row.pack_end(b, False, False, 0)
    return row


def drive_list(drives, on_pick):
    """A list of drives (dicts with dev, size, name); the first is picked."""
    lb = Gtk.ListBox()
    lb.get_style_context().add_class("cherry")
    for d in drives:
        row = Gtk.ListBoxRow()
        row.drive = d
        h = Gtk.Box(spacing=12)
        h.pack_start(icon(d.get("icon", "drive-removable-media drive-harddisk"), 32), False, False, 0)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        t.pack_start(label(d["name"], "bold"), False, False, 0)
        t.pack_start(label("%s  ·  %s" % (d["size"], d["dev"]), "small"), False, False, 0)
        h.pack_start(t, True, True, 0)
        row.add(h)
        lb.add(row)
    if drives:
        lb.select_row(lb.get_row_at_index(0))
        on_pick(drives[0])
    lb.connect("row-selected", lambda l, r: r and on_pick(r.drive))
    return lb


def boot_device():
    for line in read("/proc/mounts").splitlines():
        f = line.split()
        if len(f) > 1 and f[1] == "/media/.boot":
            return f[0]
    return ""


# ------------------------------------------------------------ Save my stuff

def save():
    if " /media/.save " in read("/proc/mounts") or os.path.isdir("/media/.boot/persist"):
        return message("Save my stuff", "Your stuff is being saved",
                       "Settings, Wi-Fi passwords and files are kept when you restart.", mood="happy")
    boot = boot_device()
    drives = []
    for line in out(["lsblk", "-lpno", "NAME,SIZE,TYPE,LABEL"]).splitlines():
        f = line.split(None, 3)
        if len(f) < 3 or f[2] not in ("disk", "part") or (boot and boot.startswith(f[0])):
            continue
        if f[0].startswith(("/dev/zram", "/dev/loop", "/dev/sr", "/dev/fd")):
            continue
        drives.append({"dev": f[0], "size": f[1], "name": (f[3].strip() if len(f) > 3 else "") or "USB stick or card"})
    if not drives:
        return message("Save my stuff", "Plug in a second USB stick or SD card",
                       "Cherrystone keeps your settings and files on it. (Or install Cherrystone "
                       "on this computer, which keeps everything by itself.)", mood="thinking")

    win, add, show = flow("Save my stuff", "drive-removable-media")
    state = {"drive": None, "busy": False}
    lb = drive_list(drives, lambda d: state.update(drive=d))
    add("pick", "happy",
        label("From a USB stick, Cherrystone forgets everything when it turns off. Pick another "
              "stick or card to keep your settings and files on.", "sub", wrap=True),
        lb, bar(button("Cancel", "plain", win.destroy), button("Next", "main", lambda: confirm())))

    warn = label("", "bold", wrap=True)
    add("confirm", "sad", warn,
        label("It will be used only for Cherrystone from now on.", "sub", wrap=True),
        bar(button("Back", "plain", lambda: show("pick", "Save my stuff")),
            button("Erase and use it", "main", lambda: start())))

    def confirm():
        d = state["drive"]
        warn.set_text("Everything on %s (%s) will be erased." % (d["name"], d["size"]))
        warn.get_style_context().add_class("error")
        show("confirm", "Are you sure?")

    spin = Gtk.Spinner()
    add("run", "thinking", spin, label("Getting it ready. Leave it plugged in.", "sub", wrap=True))
    add("done", "excited",
        label("Keep it plugged in. From the next restart your settings and files are kept.", "sub", wrap=True),
        bar(button("Later", "plain", win.destroy),
            button("Restart now", "main", lambda: run(["cherrystone-power", "restart"]))))
    err = label("", "sub", wrap=True)
    add("error", "sad", err, bar(button("Close", "main", win.destroy)))

    def start():
        state["busy"] = True
        win.set_deletable(False)
        spin.start()
        show("run", "Setting it up...")

        def work():
            p = subprocess.run(["doas", "/usr/local/sbin/cherrystone-make-save", state["drive"]["dev"]],
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            errs = [l[7:] for l in p.stderr.splitlines() if l.startswith("ERROR: ")]
            return p.returncode == 0, errs

        def done(r):
            good, errs = r
            state["busy"] = False
            win.set_deletable(True)
            spin.stop()
            if good:
                show("done", "Done")
            else:
                err.set_text("It stopped with: %s." % (errs[0] if errs else "an unknown problem"))
                show("error", "That didn't work")
            return False
        in_thread(work, done)

    win.connect("delete-event", lambda *_: state["busy"])
    win.show_all()
    show("pick", "Save my stuff")


# ------------------------------------------------------------------- Reset

def reset():
    if not os.path.isdir("/media/.save/upper") and not os.path.isdir("/media/.boot/persist/upper"):
        return message("Reset Cherrystone", "Nothing to reset",
                       "Nothing is saved on this computer: Cherrystone already starts fresh every time.",
                       mood="happy")
    win, add, show = flow("Reset Cherrystone", "edit-clear-all")

    def go():
        if not ok(["doas", "/usr/local/sbin/cherrystone-reset-on-restart"]):
            notify("Reset Cherrystone", "Couldn't start the reset.", "dialog-error")
    add("ask", "sad",
        label("Puts Cherrystone back the way it was new: your settings, Wi-Fi passwords, your "
              "password and the files kept in Cherrystone are erased.", "sub", wrap=True),
        label("It restarts first, and asks for your password and to confirm before anything "
              "is erased.", "sub", wrap=True),
        bar(button("Cancel", "plain", win.destroy), button("Restart and reset", "main", go)))
    win.show_all()
    show("ask", "Reset Cherrystone")


# -------------------------------------------------------------- Linux apps

def linuxapps():
    win, box = window("Advanced tools", "utilities-terminal", 420)
    f = CONF + "/linux-apps"
    box.pack_start(label("For people who know Linux: a Terminal and a Task Manager in the "
                         "launcher, Ctrl+Alt+T, and the whole system (and hidden files) in Files. "
                         "Most people never need these.", "sub", wrap=True), False, False, 0)
    row = Gtk.Box(spacing=12)
    row.pack_start(label("Show advanced tools", "bold"), True, True, 0)
    sw = Gtk.Switch()
    sw.set_valign(Gtk.Align.CENTER)
    sw.set_active(os.path.exists(f))

    def flip(s, *_):
        on = s.get_active()
        if on:
            write(f, "")
        elif os.path.exists(f):
            os.remove(f)
        # Files: the whole system (/, /var, /etc...) and hidden files only with this on
        v = "1" if on else "0"
        run("sed -i 's/^places_root=.*/places_root=%s/' ~/.config/libfm/libfm.conf; "
            "sed -i 's/^show_hidden=.*/show_hidden=%s/' ~/.config/pcmanfm/default/pcmanfm.conf; "
            "pkill -x pcmanfm; sleep 1; pcmanfm --daemon-mode" % (v, v))
    sw.connect("notify::active", flip)
    row.pack_end(sw, False, False, 0)
    box.pack_start(row, False, False, 0)
    buttons(box, button("Done", "main", win.destroy))
    win.show_all()


# ---------------------------------------------------------------- Recovery
# Boot menu > Recovery: repair an installed Cherrystone, get your files off
# it, or reset it. The root side (cherrystone-recover) does the work and
# checks the password before touching anything.

def recovery():
    R = ["doas", "/usr/local/sbin/cherrystone-recover"]
    win, add, show = flow("Cherrystone Recovery", "cherrystone", 560)
    win.set_deletable(False)                      # it's the only thing running
    state = {"dev": None, "pw": "", "after": None, "busy": False}

    # 1. the main page: the one or two things people come here for. The rest
    # (erasing, other drives, a terminal) is under Advanced options.
    intro = label("", "sub", wrap=True)

    def listbox():
        lb = Gtk.ListBox()
        lb.get_style_context().add_class("cherry")
        lb.set_activate_on_single_click(True)
        lb.connect("row-activated", lambda l, r: picked(l, r))
        return lb

    def item(lb, icon_name, text, sub, action, dev=None):
        row = Gtk.ListBoxRow()
        row.action, row.dev = action, dev
        h = Gtk.Box(spacing=12)
        h.pack_start(icon(icon_name, 28), False, False, 0)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        t.pack_start(label(text, "bold"), False, False, 0)
        if sub:
            t.pack_start(label(sub, "small", wrap=True), False, False, 0)
        h.pack_start(t, True, True, 0)
        row.add(h)
        lb.add(row)

    def booted_from():
        for line in read("/proc/mounts").splitlines():
            f = line.split()
            if len(f) > 1 and f[1] == "/media/.boot":
                return f[0]
        return ""

    def fill():
        for lb_ in (main_lb, adv_lb):
            for r in lb_.get_children():
                lb_.remove(r)
        installs, saves = [], []
        for line in out(R + ["list"], timeout=60).splitlines():
            parts = line.split("|")
            if len(parts) >= 3:
                (installs if parts[1] == "install" else saves).append((parts[0], parts[2]))
        here = booted_from()
        if installs:
            dev = installs[0][0]
            if dev != here:
                item(main_lb, "system-run applications-system", "Fix Cherrystone",
                     "Puts fresh system files on it from this USB stick, which also updates it. "
                     "Your settings and files are kept.", "repair", dev)
                intro.set_text("Is Cherrystone not working right? Fixing it usually helps, and your "
                               "stuff is kept.")
            else:
                intro.set_text("Cherrystone can't fix itself while it's running from this disk. To fix it, "
                               "start the computer from a Cherrystone USB stick and pick Recovery. "
                               "You can still get your files off it here.")
            item(main_lb, "folder", "Get my files", "Open them so you can copy them onto a USB stick.",
                 "files", dev)
            item(adv_lb, "edit-clear-all", "Erase everything and start fresh",
                 "Erases your settings and files on this computer.", "reset", dev)
        elif saves:
            intro.set_text("Found your Save my stuff drive.")
            item(main_lb, "folder", "Get my files", "Open them so you can copy them somewhere else.",
                 "files", saves[0][0])
            item(adv_lb, "edit-clear-all", "Erase the Save my stuff drive", "Erases everything on it.",
                 "reset", saves[0][0])
            saves = saves[1:]
        else:
            intro.set_text("Didn't find Cherrystone on this computer. (A disk that's badly broken may not "
                           "show up at all.)")
        # other drives, if there are more than one
        for dev, size in installs[1:]:
            name = "%s (%s)" % (dev.replace("/dev/", ""), size)
            if dev != here:
                item(adv_lb, "system-run applications-system", "Fix Cherrystone on %s" % name, None, "repair", dev)
            item(adv_lb, "folder", "Get files from %s" % name, None, "files", dev)
            item(adv_lb, "edit-clear-all", "Erase %s" % name, None, "reset", dev)
        for dev, size in saves:
            name = "%s (%s)" % (dev.replace("/dev/", ""), size)
            item(adv_lb, "folder", "Get files from the Save my stuff drive %s" % name, None, "files", dev)
            item(adv_lb, "edit-clear-all", "Erase the Save my stuff drive %s" % name, None, "reset", dev)
        item(adv_lb, "utilities-terminal", "Open a terminal", "Type commands yourself.", "terminal")
        main_lb.set_visible(bool(main_lb.get_children()))
        main_lb.show_all()
        adv_lb.show_all()

    main_lb = listbox()
    main_lb.set_no_show_all(True)
    more = button("Advanced options", "plain", lambda: show("advanced", "Advanced options"))
    foot = Gtk.Box(spacing=8)
    foot.pack_start(more, False, False, 0)
    foot.pack_end(button("Shut down", "plain", lambda: run(["cherrystone-power", "off"])), False, False, 0)
    foot.pack_end(button("Restart", "plain", lambda: run(["cherrystone-power", "restart"])), False, False, 0)
    add("list", "thinking", intro, main_lb, foot)

    # 1b. advanced options
    adv_lb = listbox()
    sc = Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sc.set_propagate_natural_height(True)
    sc.set_max_content_height(300)
    sc.add(adv_lb)
    add("advanced", None, sc, bar(button("Back", "plain", lambda: home())))

    def home():
        state.update(dev=None, pw="")
        show("list", "Cherrystone Recovery")

    def result(mood, heading, text):
        res_text.set_text(text)
        res_pic.set_from_file(STONY % mood)
        show("result", heading)

    # 2. password (only when that Cherrystone has one)
    pw_entry = Gtk.Entry()
    pw_entry.set_visibility(False)
    pw_entry.set_placeholder_text("Password")
    pw_err = label("", "error")
    add("password", "thinking", label("This Cherrystone has a password. Type it to go on.", "sub", wrap=True),
        pw_entry, pw_err,
        bar(button("Back", "plain", home), button("OK", "main", lambda: check_pw())))

    def check_pw():
        pw = pw_entry.get_text()
        p = subprocess.run(R + ["check", state["dev"]], input=pw + "\n", text=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if p.returncode == 0:
            state["pw"] = pw
            state["after"]()
        else:
            pw_entry.set_text("")
            pw_err.set_text("That's not the password. Try again.")
    pw_entry.connect("activate", lambda *_: check_pw())

    def with_password(then):
        state["after"] = then
        if ok(R + ["haspass", state["dev"]]):
            pw_entry.set_text("")
            pw_err.set_text("")
            show("password", "Password")
            pw_entry.grab_focus()
        else:
            then()

    # 3a. repair: confirm, then progress
    add("repair", "happy",
        label("It checks the disk, puts fresh system files on it from this USB stick and fixes how "
              "it starts. Your settings and files are kept. It takes a few minutes; keep the "
              "computer plugged in.", "sub", wrap=True),
        bar(button("Back", "plain", lambda: home()), button("Fix it", "main", lambda: repair())))
    step = label("Getting ready...", "bold", wrap=True)
    prog = Gtk.ProgressBar()
    add("working", "happy", step, prog, label("Keep the computer plugged in.", "sub", wrap=True))

    def repair():
        state["busy"] = True
        show("working", "Fixing Cherrystone")
        proc = subprocess.Popen(R + ["repair", state["dev"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
        proc.stdin.write(state["pw"] + "\n")
        proc.stdin.close()

        def update(line):
            if line.startswith("#") and not line.startswith("# Error"):
                step.set_text(line[1:].strip() + "...")
            elif line.strip().isdigit():
                prog.set_fraction(int(line) / 100.0)
            return False

        def work():
            for line in proc.stdout:
                GLib.idle_add(update, line.rstrip("\n"))
            errs = [l[7:] for l in proc.stderr.read().splitlines() if l.startswith("ERROR: ")]
            return proc.wait() == 0 and not errs, errs

        def done(r):
            state["busy"] = False
            good, errs = r
            if good:
                result("cool", "Fixed",
                       "Take out the USB stick or DVD and restart to start Cherrystone from the disk.")
            else:
                result("sad", "It didn't finish",
                       errs[0] if errs else "Something went wrong.")
            return False
        in_thread(work, done)

    # 3b. files
    def files():
        p = subprocess.run(R + ["files", state["dev"]], input=state["pw"] + "\n", text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        d = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""
        if os.path.isdir(d):
            run(["pcmanfm", d])
            result("happy", "Your files are open in Files",
                   "They're read-only. Plug in a USB stick and copy what you need onto it.")
        else:
            errs = [l[7:] for l in p.stderr.splitlines() if l.startswith("ERROR: ")]
            result("sad", "Couldn't open the files", errs[0] if errs else "Something went wrong.")

    # 3c. reset: type ERASE
    erase = Gtk.Entry()
    erase.set_placeholder_text("ERASE")
    erase_go = button("Erase", "main", lambda: do_reset())
    erase_go.set_sensitive(False)
    erase.connect("changed", lambda e: erase_go.set_sensitive(e.get_text() == "ERASE"))
    add("reset", "surprised",
        label("This erases everything kept on it: settings, Wi-Fi passwords, the password and every "
              "file. It can't be undone.", "sub", wrap=True),
        label("To erase it, type ERASE (in capitals):", "bold", wrap=True), erase,
        bar(button("Cancel", "plain", home), erase_go))

    def do_reset():
        p = subprocess.run(R + ["reset", state["dev"]], input=state["pw"] + "\n", text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if p.returncode == 0:
            result("happy", "Erased", "It starts fresh next time." + (
                " It still asks for the same password when it starts." if "encrypted" in p.stdout else ""))
        else:
            errs = [l[7:] for l in p.stderr.splitlines() if l.startswith("ERROR: ")]
            result("sad", "Nothing was erased", errs[0] if errs else "Something went wrong.")

    # 4. how it went
    res_text = label("", "sub", wrap=True)
    res = add("result", "happy", res_text, bar(button("Done", "main", lambda: (fill(), home()))))
    res_pic = res.get_children()[0]

    def picked(lb, row):
        if row.action == "terminal":
            run(["lxterminal", "-e", "su", "-l", "root"])
            return
        state["dev"] = row.dev
        if row.action == "repair":
            with_password(lambda: show("repair", "Fix Cherrystone?"))
        elif row.action == "files":
            with_password(files)
        elif row.action == "reset":
            def ask():
                erase.set_text("")
                show("reset", "Woah there!")
                erase.grab_focus()
            with_password(ask)

    win.connect("delete-event", lambda *_: True)
    win.connect("key-press-event", lambda w, e: True if e.keyval == Gdk.KEY_Escape else False)
    fill()
    win.show_all()
    home()


# ---------------------------------------------------------------------- main


# ------------------------------------------------------------------- gallery
# Popular web apps for the home page: a tile there, and an entry in the
# launcher. (Name, what it is, address, tile colour, letter,
# Papirus icon name.)
GALLERY = [
    ("Spotify", "Music and podcasts", "https://open.spotify.com", "#1db954", "S", "spotify"),
    ("Discord", "Chat with friends", "https://discord.com/app", "#5865f2", "D", "discord"),
    ("WhatsApp", "Messages from your phone", "https://web.whatsapp.com", "#25d366", "W", "whatsapp"),
    ("Netflix", "Films and shows", "https://www.netflix.com", "#b20710", "N", "netflix"),
    ("Outlook", "Microsoft email", "https://outlook.live.com", "#0a64d8", "O", "ms-outlook"),
    ("Office", "Word, Excel and PowerPoint", "https://www.office.com", "#d83b01", "O", "ms-office"),
    ("Canva", "Make posters and slides", "https://www.canva.com", "#00a3c4", "C", "canva"),
    ("Photopea", "Edit photos", "https://www.photopea.com", "#18a497", "P", "photopea"),
    ("Scratch", "Make games and stories", "https://scratch.mit.edu", "#f7a531", "S", "scratch"),
    ("Khan Academy", "Free lessons", "https://www.khanacademy.org", "#14bf96", "K", "khanacademy"),
    ("Duolingo", "Learn a language", "https://www.duolingo.com", "#58cc02", "D", "duolingo"),
    ("Classroom", "Google Classroom", "https://classroom.google.com", "#1e8e3e", "C", "google-classroom"),
    ("Telegram", "Messages", "https://web.telegram.org", "#2aabee", "T", "telegram"),
    ("Twitch", "Live streams", "https://www.twitch.tv", "#9146ff", "T", "twitch"),
    ("Reddit", "Communities", "https://www.reddit.com", "#ff4500", "R", "reddit"),
    ("Pinterest", "Ideas and pictures", "https://www.pinterest.com", "#e60023", "P", "pinterest"),
]
USER_APPS = os.path.join(CONF, "apps-user")       # the launcher's extra entries


SCREENS = {"wifi": wifi, "power": power, "password": password, "notifications": notifications,
           "profile": profile, "wallpaper": wallpaper, "display": display, "touchpad": touchpad,
           "tablet": tablet, "usb": usb,
           "about": about, "shortcuts": shortcuts, "tiles": tiles, "install": install,
           "save": save, "reset": reset, "linuxapps": linuxapps, "recovery": recovery,
           "battery": battery,
           "backup": backup, "phone": phone, "browser": browser, "update": update}

# Dark mode (Settings > Personalize): the same colour swap as the rest of Cherrystone
_DARK = [('#f8eef0', '#26262a'), ('#ffffff', '#18181a'), ('#f8f9fa', '#1e1e21'), ('#f1f3f4', '#26262a'), ('#e8eaed', '#303035'), ('#dadce0', '#3c3c42'), ('#d7d9dc', '#303035'), ('#c4c7cc', '#3c3c42'), ('#fde4e8', '#4a1a26'), ('#fbe3e8', '#4a1a26'), ('#f9c9d2', '#5c1f2e'), ('#202124', '#ececef'), ('#3c4043', '#c8c8cc'), ('#5f6368', '#a0a0a6'), ('#80868b', '#8a8a90'), ('#9aa0a6', '#76767c'), ('#bdc1c6', '#5a5a60')]


try:                                       # Personalize > Accent colour
    import sys as _sys
    _sys.path.insert(0, "/usr/lib/cherrystone")
    from accent import accent as _accent
except Exception:
    def _accent(css):
        return css


# Personalize > Accent colour (cherrystone-theme knows the shades of each)
ACCENTS = [("cherry", "#d81e3c"), ("blue", "#2b6fd6"), ("green", "#2e9b4f"), ("orange", "#e0701c"),
           ("purple", "#6b4bc9"), ("teal", "#0f8f8a"), ("pink", "#c43e8a")]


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


if __name__ == "__main__":
    prov = Gtk.CssProvider()
    try:
        prov.load_from_data(_accent(_darken(CSS)))
    except OSError:
        prov.load_from_data(_accent(CSS))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    args = sys.argv[1:] or ["about"]
    if args[0] == "slider":
        if not slider(args[1] if len(args) > 1 else "volume"):
            sys.exit(0)
    elif args[0] == "message":
        message(*(args[1:4] + [""] * (3 - len(args[1:4]))))
    elif args[0] in SCREENS:
        if SCREENS[args[0]]() is not None:   # a screen that only showed a notice
            sys.exit(0)
    else:
        sys.exit("unknown screen: " + args[0])
    Gtk.main()
