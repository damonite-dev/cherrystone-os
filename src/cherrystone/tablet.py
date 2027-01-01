#!/usr/bin/env python3
# Tablet mode: Cherrystone for fingers. Off until you turn it on (Settings >
# Tablet mode, or quick settings on computers with a touchscreen). It has two
# modes, and a button in each goes to the other:
#
# Window mode is the normal desktop, with taller title bars so windows are easy
# to drag and close with a finger.
#
# Full screen mode is one app at a time:
#   - the side bar and the title bars go away and apps fill the screen
#   - swipe up from the bottom left corner (or tap the small handle there): an
#     L-shaped bar comes out of it with your open apps, last used first, and
#     along the bottom the cherry (Start), Window mode, the keyboard and the
#     clock (quick settings). A button on each app puts it side by side with
#     the one you're in
#   - Start is a full screen of tiles: the cherry, or the Super key
# In both, the on-screen keyboard comes up by itself when you tap a text box,
# and holding your finger still is a right click (press.py).
#
#   cherrystone-tablet full|windows|off   pick a mode
#   cherrystone-tablet status             which one it is
#   cherrystone-tablet start    show or hide Start
#   cherrystone-tablet bar      show or hide the L-shaped bar
#   cherrystone-tablet run      the part that stays running (cherrystone-shelf
#                               starts it instead of the side bar)
#
# The mode is kept in ~/.config/cherrystone/tablet. Installed as
# /usr/local/bin/cherrystone-tablet.
import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.parse

HOME = os.path.expanduser("~")
CONF = os.path.join(HOME, ".config", "cherrystone")
STATE = os.path.join(CONF, "tablet")
SEEN = os.path.join(CONF, "tablet-bar-seen")      # you've found the bar: no more hint
PID = "/tmp/cherrystone-tablet.%d" % os.getuid()
try:
    SCALE = float(os.environ.get("CHERRYSTONE_SCALE", "1"))
except ValueError:
    SCALE = 1.0


def px(n):
    return int(n * SCALE + 0.5)


def read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def run(cmd):
    """Start something and don't wait (a shell command, or an argv list)."""
    subprocess.Popen(cmd, shell=isinstance(cmd, str), start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def quiet(*cmd):
    try:
        return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def running():
    """The part that stays running, if it is."""
    try:
        pid = int(read(PID))
        with open("/proc/%d/cmdline" % pid, "rb") as f:
            return pid if b"cherrystone-tablet" in f.read() else None
    except (OSError, ValueError):
        return None


def title_bars(mode):
    """Taller window title bars, easy to drag and close with a finger.
    (.xinitrc puts them right at sign-in too.)"""
    path = os.path.join(HOME, ".config", "openbox", "rc.xml")
    xml = read(path)
    if not xml:
        return
    size = px(8 if mode == "off" else 14)
    new = re.sub(r'(<font place="(?:Active|Inactive)Window">.*?<size>)[0-9.]*(</size>)',
                 lambda m: "%s%d%s" % (m.group(1), size, m.group(2)), xml, flags=re.S)
    # Cherrystone's own windows normally stay above the others, which here would
    # put them over the keyboard
    new = re.sub(r'(<application class="Cherry\*">.*?<layer>)\w+(</layer>)',
                 r"\g<1>%s\2" % ("above" if mode == "off" else "normal"), new, flags=re.S)
    if new != xml:
        write(path + ".new", new + "\n")
        os.replace(path + ".new", path)
    quiet("openbox", "--reconfigure")


def fingers(on):
    """What both modes have: the on-screen keyboard shows when you tap a text
    box, and holding your finger still is a right click (press.py)."""
    quiet("pkill", "-u", str(os.getuid()), "-f", "/cherrystone-press$")
    if on:
        run("cherrystone-keyboard restart")
        run("cherrystone-press")
    else:
        quiet("pkill", "-u", str(os.getuid()), "-x", "onboard")


TOUCH_CSS = """/* tablet mode: bigger things to tap in the apps that aren't Cherrystone's own,
   like Files. (tablet.py writes this, and empties it again.) */
window menubar > menuitem, menu > menuitem, .context-menu > menuitem { padding: 11px 14px; font-size: 12.5pt; }
window menubar { font-size: 12.5pt; }
window toolbar button { min-width: 40px; min-height: 40px; }
window toolbar button.toggle { min-width: 16px; padding-left: 0; padding-right: 0; }
window toolbar entry, filechooser entry { min-height: 40px; font-size: 12.5pt; }
window iconview, window treeview.view, window statusbar { font-size: 12.5pt; }
window treeview.view { -GtkTreeView-vertical-separator: 14; }
window treeview header button { padding: 8px; }
filechooser { font-size: 12.5pt; }
filechooser placessidebar row { min-height: 44px; }
filechooser button, dialog buttonbox button { min-height: 44px; min-width: 44px; padding-left: 14px; padding-right: 14px; }
dialog entry { min-height: 40px; }
notebook > header tab { min-height: 40px; }
window scrollbar slider { min-width: 10px; min-height: 48px; }
"""


def folders_open():
    try:
        def ask(*args):
            return subprocess.run(["xprop", *args], capture_output=True, text=True, timeout=5).stdout
        return any("pcmanfm" in ask("-id", w, "WM_CLASS").lower()
                   for w in re.findall("0x[0-9a-f]+", ask("-root", "_NET_CLIENT_LIST")))
    except (OSError, subprocess.SubprocessError):
        return True


def files(on, restart=True):
    """Bigger icons in Files, and one tap opens things."""
    path = os.path.join(HOME, ".config", "gtk-3.0", "touch.css")
    write(path, TOUCH_CSS if on else "")
    path = os.path.join(HOME, ".config", "libfm", "libfm.conf")
    conf = old = read(path)
    if conf:
        for key, usual, big in (("single_click", 0, 1), ("big_icon_size", 64, 96), ("small_icon_size", 24, 40),
                                ("pane_icon_size", 24, 40), ("thumbnail_size", 128, 160)):
            line = "%s=%d" % (key, big if on else usual)
            conf, n = re.subn(r"(?m)^%s=.*$" % key, line, conf)
            if not n:
                conf = conf.replace("[config]", "[config]\n" + line, 1)
    if not restart:
        if conf != old:
            write(path, conf + "\n")
        return
    # Files stays running in the background and writes its settings when it
    # ends, so it's stopped first. Not while you have a folder open.
    if conf != old and not folders_open():
        ran = quiet("pkill", "-KILL", "-u", str(os.getuid()), "-x", "pcmanfm")
        write(path, conf + "\n")
        if ran:
            run(["pcmanfm", "--daemon-mode"])


def notes(on):
    """Notifications at the top, so they don't cover the keyboard."""
    path = os.path.join(HOME, ".config", "dunst", "dunstrc.d", "50-tablet.conf")
    if on:
        write(path, "[global]\n    origin = top-center\n    offset = 0x8\n")
    elif os.path.exists(path):
        os.remove(path)
    quiet("dunstctl", "reload")


def switch(mode):
    before = read(STATE, "off")
    write(STATE, mode + "\n")
    if mode != "full" and running():
        os.kill(running(), signal.SIGTERM)
    title_bars(mode)
    if (before == "off") != (mode == "off"):
        fingers(mode != "off")
        files(mode != "off")
        notes(mode != "off")
        if quiet("pkill", "-u", str(os.getuid()), "-x", "picom"):      # the animations, with other settings
            for _ in range(20):
                if not quiet("pgrep", "-x", "picom"):
                    break
                time.sleep(0.1)
            quiet("cherrystone-picom")
    os.execvp("cherrystone-shelf", ["cherrystone-shelf"])    # the side bar, or "run" below


def poke(sig):
    pid = running()
    if pid:
        os.kill(pid, sig)
    return 0 if pid else 1


arg = sys.argv[1] if len(sys.argv) > 1 else "status"
if arg == "status":
    print(read(STATE) if read(STATE) in ("full", "windows") else "off")
    sys.exit(0)
if arg in ("full", "windows", "off"):
    switch(arg)
if arg == "files":                # (from autostart, before Files starts)
    files(read(STATE, "off") in ("full", "windows"), restart=False)
    sys.exit()
if arg == "start":
    sys.exit(poke(signal.SIGUSR1))
if arg == "bar":
    sys.exit(poke(signal.SIGUSR2))
if arg == "lock":                 # (from cherrystone-lock)
    sys.exit(poke(signal.SIGHUP))
if arg == "unlock":
    sys.exit(poke(signal.SIGWINCH))
if arg != "run":
    sys.exit("usage: cherrystone-tablet full|windows|off|status|files|start|bar|lock|unlock")
if read(STATE) != "full":         # switched off just before this started
    sys.exit()

# ------------------------------------------------------------ stays running

signal.signal(signal.SIGINT, signal.SIG_DFL)       # told to stop while still starting: just stop
with open(PID + ".lock", "w") as one:       # (two can start at the same moment)
    fcntl.flock(one, fcntl.LOCK_EX)
    again = running()             # new colours or a new picture: start over quietly
    if again:
        os.kill(again, signal.SIGINT)
    write(PID, str(os.getpid()))

import ctypes
import math

import cairo
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GdkX11, GLib, Gtk, Pango

Gdk.set_program_class("CherryTablet")         # picom: no shadow or zoom on these

ACCENT = "#d81e3c"
sys.path.insert(0, "/usr/lib/cherrystone")
import clockstyle                             # 12 or 24 hours
try:                                          # Personalize > Accent colour
    from accent import colour
    ACCENT = colour()
except Exception:
    pass
DARK = read(os.path.join(CONF, "theme")) == "dark"
ANIM = not (os.environ.get("CHERRYSTONE_OLD_PC") or os.path.exists(CONF + "/no-animations")
            or read(CONF + "/animations") == "off")
US = read("/etc/timezone").startswith((
    "America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles",
    "America/Phoenix", "America/Anchorage", "America/Detroit", "America/Boise",
    "America/Indiana", "America/Kentucky", "America/North_Dakota", "Pacific/Honolulu"))

COLUMN = px(196)          # the L: how wide the apps part is...
FOOT = px(88)             # ...and how tall the bottom part is
SOFT = px(14)             # room for its shadow
CORNER = px(44)           # how close to the corner a swipe starts
HANDLE = px(36)           # the small L that shows where
CELL, GAP = px(118), px(10)

CSS = """
.bar button, .start button { background: none; background-image: none; border: none; box-shadow: none;
    text-shadow: none; padding: 0; color: #ffffff; border-radius: 8px; }
.bar label { color: #ffffff; }
.bar .head { color: #bdc1c6; font-size: 9.5pt; }
.bar .name { font-size: 9.5pt; }
.bar button.foot { padding: 0 6px; }
.bar button.foot label { font-size: 9pt; }
.bar button.foot:hover, .bar button.app:hover { background: rgba(255, 255, 255, 0.10); }
.bar button.foot:active, .bar button.app:active { background: rgba(255, 255, 255, 0.18); }
.bar button.app { padding: 8px; }
.bar button.app.now { background: rgba(255, 255, 255, 0.12); }
.bar button.cherry { background: ACCENT; border-radius: 0; }
.bar button.cherry:active { background: shade(ACCENT, 0.8); }
.bar button.shut { background: rgba(24, 24, 26, 0.82); border-radius: 100px; }
.bar button.shut:hover, .bar button.shut:active { background: ACCENT; }
.bar .time { font-size: 15pt; font-weight: 300; }
.bar scrolledwindow undershoot, .bar scrolledwindow overshoot,
.start scrolledwindow undershoot, .start scrolledwindow overshoot { background: none; }

.start .hello { color: #ffffff; font-size: 27pt; font-weight: 300; }
.start .hint { color: rgba(255, 255, 255, 0.85); font-size: 10.5pt; }
.start .group { color: #ffffff; font-size: 13pt; font-weight: 300; }
.start entry { background: SURFACE; color: INK; border: none; border-bottom: 2px solid ACCENT;
    border-radius: 4px 4px 0 0; padding: 8px 14px; font-size: 12pt; }
.start button.tile { background: SURFACE; box-shadow: 0 1px 4px rgba(0, 0, 0, 0.35); }
.start button.tile label { color: INK; font-size: 10pt; }
.start button.tile:hover { background: shade(SURFACE, HOVER); }
.start button.tile:active { background: shade(SURFACE, PRESS); }
.start button.tile.colour, .start button.tile.colour:hover { background: ACCENT; }
.start button.tile.colour:active { background: shade(ACCENT, 0.8); }
.start button.tile.colour label, .start button.tile.photo label { color: #ffffff; }
.start button.tile .huge { font-size: 30pt; font-weight: 300; }
""".replace("ACCENT", ACCENT).replace("SURFACE", "#26262a" if DARK else "#ffffff") \
   .replace("INK", "#ececef" if DARK else "#202124") \
   .replace("HOVER", "1.2" if DARK else "0.96").replace("PRESS", "1.5" if DARK else "0.88")


# ------------------------------------------------------------- open windows
# Asked from the X server directly: it's quick, and it says when they change.

class XEvent(ctypes.Union):
    _fields_ = [("type", ctypes.c_int), ("pad", ctypes.c_long * 24)]


class XClientMessage(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
                ("format", ctypes.c_int), ("data", ctypes.c_long * 5)]


class Windows:
    PROPERTY_CHANGE = 1 << 22                 # PropertyChangeMask
    TO_ROOT = (1 << 19) | (1 << 20)           # SubstructureNotify | SubstructureRedirect

    def __init__(self, changed):
        x = self.x = ctypes.CDLL("libX11.so.6")
        ulong, ptr = ctypes.c_ulong, ctypes.c_void_p
        x.XOpenDisplay.restype = ptr
        x.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x.XDefaultRootWindow.restype = ulong
        x.XDefaultRootWindow.argtypes = [ptr]
        x.XInternAtom.restype = ulong
        x.XInternAtom.argtypes = [ptr, ctypes.c_char_p, ctypes.c_int]
        x.XGetAtomName.restype = ptr
        x.XGetAtomName.argtypes = [ptr, ulong]
        x.XGetWindowProperty.argtypes = [
            ptr, ulong, ulong, ctypes.c_long, ctypes.c_long, ctypes.c_int, ulong, ctypes.POINTER(ulong),
            ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ulong), ctypes.POINTER(ulong), ctypes.POINTER(ptr)]
        x.XFree.argtypes = [ptr]
        x.XSelectInput.argtypes = [ptr, ulong, ctypes.c_long]
        x.XSendEvent.argtypes = [ptr, ulong, ctypes.c_int, ctypes.c_long, ptr]
        x.XFlush.argtypes = x.XPending.argtypes = x.XConnectionNumber.argtypes = [ptr]
        x.XNextEvent.argtypes = [ptr, ptr]
        x.XSetErrorHandler.restype = ptr
        x.XSetErrorHandler.argtypes = [ptr]
        self.d = x.XOpenDisplay(None)
        self.root = x.XDefaultRootWindow(self.d)
        self.atoms, self.names = {}, {}
        # A window can close while we're asking about it. That's fine; without
        # this, X would end the program. (GTK's own errors still go to GTK.)
        kind = ctypes.CFUNCTYPE(ctypes.c_int, ptr, ptr)
        old = {}

        def on_error(display, event):
            return 0 if display == self.d or not old.get("fn") else old["fn"](display, event)
        self.on_error = kind(on_error)
        before = x.XSetErrorHandler(ctypes.cast(self.on_error, ptr))
        if before:
            old["fn"] = kind(before)
        self.changed = changed
        x.XSelectInput(self.d, self.root, self.PROPERTY_CHANGE)
        x.XFlush(self.d)
        GLib.io_add_watch(x.XConnectionNumber(self.d), GLib.IO_IN, self.events)

    def events(self, *_):
        ev = XEvent()
        while self.x.XPending(self.d):
            self.x.XNextEvent(self.d, ctypes.byref(ev))
        self.changed()
        return True

    def atom(self, name):
        if name not in self.atoms:
            self.atoms[name] = self.x.XInternAtom(self.d, name.encode(), 0)
        return self.atoms[name]

    def atom_name(self, atom):
        if atom not in self.names:
            p = self.x.XGetAtomName(self.d, atom)
            self.names[atom] = ctypes.string_at(p).decode() if p else ""
            if p:
                self.x.XFree(p)
        return self.names[atom]

    def get(self, xid, name, limit=1024):
        """A property: a list of numbers, or bytes for text."""
        kind, form = ctypes.c_ulong(), ctypes.c_int()
        count, left, data = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p()
        if self.x.XGetWindowProperty(self.d, xid, self.atom(name), 0, limit, 0, 0, ctypes.byref(kind),
                                     ctypes.byref(form), ctypes.byref(count), ctypes.byref(left),
                                     ctypes.byref(data)) or not data.value:
            return []
        try:
            if form.value == 32:
                return list(ctypes.cast(data, ctypes.POINTER(ctypes.c_ulong))[:count.value])
            return ctypes.string_at(data, count.value * form.value // 8)
        finally:
            self.x.XFree(data)

    def names_in(self, xid, prop):
        got = self.get(xid, prop)
        return [self.atom_name(a) for a in got] if isinstance(got, list) else []

    def send(self, xid, name, *data):
        m = XClientMessage(type=33, send_event=1, window=xid, message_type=self.atom(name), format=32)
        for i, v in enumerate(data):
            m.data[i] = v
        ev = XEvent()
        ctypes.memmove(ctypes.byref(ev), ctypes.byref(m), ctypes.sizeof(m))
        self.x.XSendEvent(self.d, self.root, 0, self.TO_ROOT, ctypes.byref(ev))
        self.x.XFlush(self.d)

    def open(self):
        return self.get(self.root, "_NET_CLIENT_LIST") or []

    def active(self):
        return (self.get(self.root, "_NET_ACTIVE_WINDOW") or [0])[0]

    def kind(self, xid):
        """The program's name, like "Pcmanfm"."""
        got = self.get(xid, "WM_CLASS")
        return got.split(b"\0")[1].decode(errors="replace") if got and got.count(b"\0") > 1 else ""

    def is_app(self, xid):
        types = self.names_in(xid, "_NET_WM_WINDOW_TYPE")
        if types and not {"_NET_WM_WINDOW_TYPE_NORMAL", "_NET_WM_WINDOW_TYPE_DIALOG"} & set(types):
            return False
        return "_NET_WM_STATE_SKIP_TASKBAR" not in self.names_in(xid, "_NET_WM_STATE") and \
            self.kind(xid) not in ("CherryTablet", "CherrySignin", "CherrySnip", "CherryQuick", "Onboard")

    def title(self, xid):
        t = self.get(xid, "_NET_WM_NAME") or self.get(xid, "WM_NAME") or b""
        return (t if isinstance(t, bytes) else b"").decode(errors="replace") or self.kind(xid) or "App"

    def icon(self, xid, size):
        """Its own icon: the smallest one that's big enough."""
        raw, best, i = self.get(xid, "_NET_WM_ICON", 200000), None, 0
        while isinstance(raw, list) and i + 2 < len(raw):
            w, h = raw[i], raw[i + 1]
            if not (0 < w <= 512 and 0 < h <= 512) or i + 2 + w * h > len(raw):
                break
            if best is None or (best[0] < size and w > best[0]) or size <= w < best[0]:
                best = (w, h, i + 2)
            i += 2 + w * h
        if not best:
            return None
        w, h, at = best
        data = bytearray()
        for p in raw[at:at + w * h]:
            data += bytes(((p >> 16) & 255, (p >> 8) & 255, p & 255, (p >> 24) & 255))
        pb = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(data)), GdkPixbuf.Colorspace.RGB, True, 8, w, h, w * 4)
        return pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)

    def show(self, xid):
        self.send(xid, "_NET_ACTIVE_WINDOW", 2, 0, 0)

    def close(self, xid):
        self.send(xid, "_NET_CLOSE_WINDOW", 0, 2)

    def state(self, xid, on, first, second=None):
        self.send(xid, "_NET_WM_STATE", 1 if on else 0, self.atom(first), self.atom(second) if second else 0, 2)

    def fill(self, xid, on=True):
        self.state(xid, on, "_NET_WM_STATE_MAXIMIZED_VERT", "_NET_WM_STATE_MAXIMIZED_HORZ")

    def bare(self, xid, on=True):
        """No title bar (Openbox's own state for it)."""
        self.state(xid, on, "_OB_WM_STATE_UNDECORATED")

    def place(self, xid, x, y, w, h):
        self.send(xid, "_NET_MOVERESIZE_WINDOW", 1 | 15 << 8 | 2 << 12, x, y, w, h)

    def is_page(self, xid):
        """An ordinary window that can fill the screen: not a dialog, or a
        small one that can't be resized."""
        types = self.names_in(xid, "_NET_WM_WINDOW_TYPE")
        if (self.get(xid, "WM_WINDOW_ROLE") or b"").rstrip(b"\0") == b"GtkFileChooserDialog":
            return True
        return (not types or "_NET_WM_WINDOW_TYPE_NORMAL" in types) and not self.get(xid, "WM_TRANSIENT_FOR") \
            and "_NET_WM_ACTION_MAXIMIZE_VERT" in self.names_in(xid, "_NET_WM_ALLOWED_ACTIONS")


# ----------------------------------------------------------------- helpers

def label(text, *classes, xalign=0.0):
    lb = Gtk.Label(label=text, xalign=xalign)
    lb.set_ellipsize(Pango.EllipsizeMode.END)
    for c in classes:
        lb.get_style_context().add_class(c)
    return lb


def icon(names, size):
    theme = Gtk.IconTheme.get_default()
    names = names.split()
    img = Gtk.Image.new_from_icon_name(next((n for n in names if theme.has_icon(n)), names[-1]), Gtk.IconSize.DIALOG)
    img.set_pixel_size(size)
    return img


def clock_text():
    return clockstyle.hm(ampm=False)


def rounded(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def cover(pb, w, h):
    """The picture scaled and cropped to fill w x h."""
    s = max(w / pb.get_width(), h / pb.get_height())
    pb = pb.scale_simple(max(w, math.ceil(pb.get_width() * s)), max(h, math.ceil(pb.get_height() * s)),
                         GdkPixbuf.InterpType.BILINEAR)
    return pb.new_subpixbuf((pb.get_width() - w) // 2, (pb.get_height() - h) // 2, w, h)


def screen_size():
    d = Gdk.Display.get_default()
    g = (d.get_primary_monitor() or d.get_monitor(0)).get_geometry()
    return g.x, g.y, g.width, g.height


def work_area():
    """The screen without the keyboard."""
    d = Gdk.Display.get_default()
    return (d.get_primary_monitor() or d.get_monitor(0)).get_workarea()


class Picture(Gtk.DrawingArea):
    """A picture with round corners."""
    def __init__(self, pb, radius=6):
        super().__init__()
        self.pb, self.radius = pb, radius
        self.set_size_request(pb.get_width(), pb.get_height())

    def do_draw(self, cr):
        rounded(cr, 0, 0, self.pb.get_width(), self.pb.get_height(), self.radius)
        Gdk.cairo_set_source_pixbuf(cr, self.pb, 0, 0)
        cr.fill()
        return False


# ------------------------------------------------------------ the L-shaped bar

class Bar:
    def __init__(self, app):
        self.app = app
        self.at = 0.0                 # 0 hidden, 1 all the way out
        self.drag = None
        self.timer = 0
        self.outside = None
        win = self.win = Gtk.Window(type=Gtk.WindowType.POPUP)
        win.set_app_paintable(True)
        win.get_style_context().add_class("bar")
        self.soft = win.get_screen().is_composited() and win.get_screen().get_rgba_visual() is not None
        if self.soft:                 # round corner and shadow need see-through (animations on)
            win.set_visual(win.get_screen().get_rgba_visual())
        win.connect("draw", self.draw)
        win.connect("event", self.event)

        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        side.set_size_request(COLUMN, -1)
        side.set_halign(Gtk.Align.START)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(4))
        self.list.set_border_width(px(8))
        self.list.set_valign(Gtk.Align.END)           # by the corner, close to your thumb
        scroll.add(self.list)
        low = scroll.get_vadjustment()
        low.connect("changed", lambda a: a.set_value(a.get_upper()))
        side.pack_start(scroll, True, True, 0)
        page.pack_start(side, True, True, 0)

        foot = Gtk.Box()
        foot.set_size_request(-1, FOOT)
        cherry = Gtk.Button()
        cherry.get_style_context().add_class("cherry")
        cherry.set_size_request(COLUMN, FOOT)
        cherry.set_tooltip_text("Start")
        cherry.add(self.white_cherry(px(40)))
        cherry.connect("clicked", lambda *_: (self.slide(0), app.start.toggle()))
        foot.pack_start(cherry, False, False, 0)
        for text, pic, act in (
                ("Window mode", "window-restore-symbolic view-restore-symbolic", lambda: run([sys.argv[0], "windows"])),
                ("Keyboard", "input-keyboard-symbolic", lambda: run("cherrystone-keyboard"))):
            foot.pack_start(self.foot_button(text, icon(pic, px(24)), act), False, False, 0)
        self.time = label("", "time", xalign=0.5)
        self.date = label("", xalign=0.5)
        foot.pack_start(self.foot_button(None, self.time, lambda: run("cherrystone-quick"), self.date), False, False, 0)
        page.pack_start(foot, False, False, 0)
        page.set_margin_end(SOFT)
        win.add(page)
        page.show_all()

        self.place()

    def white_cherry(self, size):
        pic = cairo.ImageSurface.create_from_png("/usr/share/icons/hicolor/128x128/apps/cherrystone.png")
        area = Gtk.DrawingArea()

        def draw(a, cr):
            cr.translate((a.get_allocated_width() - size) / 2, (a.get_allocated_height() - size) / 2)
            cr.scale(size / pic.get_width(), size / pic.get_height())
            cr.set_source_rgb(1, 1, 1)
            cr.mask_surface(pic, 0, 0)
        area.connect("draw", draw)
        return area

    def foot_button(self, text, top, act, bottom=None):
        b = Gtk.Button()
        b.get_style_context().add_class("foot")
        b.set_size_request(px(112), FOOT)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(4))
        box.set_valign(Gtk.Align.CENTER)
        box.pack_start(top, False, False, 0)
        box.pack_start(bottom or label(text, xalign=0.5), False, False, 0)
        b.add(box)
        b.connect("clicked", lambda *_: (self.slide(0), act()))
        return b

    def place(self):
        """Fit it, and the corner you swipe from, to the screen (again after it changes)."""
        self.sx, self.sy, sw, sh = screen_size()
        self.h = sh
        self.w = min(self.win.get_child().get_preferred_width()[1] + SOFT, sw)
        self.win.set_size_request(self.w, sh)
        self.win.resize(self.w, sh)
        self.win.realize()
        lshape = cairo.Region([cairo.RectangleInt(0, 0, COLUMN, sh),
                               cairo.RectangleInt(0, sh - FOOT, self.w - SOFT, FOOT)])
        # taps in the empty part go to what's behind; without see-through
        # windows it's cut out altogether (see move)
        self.lshape = lshape
        if self.soft:
            self.win.input_shape_combine_region(lshape)
        self.win.move(self.sx, self.sy)
        self.move()
        if getattr(self, "behind", None):
            self.win.unregister_window(self.behind)
            self.behind.destroy()
        self.behind = self.invisible(self.sx, self.sy, sw, sh)      # a tap anywhere else closes it
        # the handle: a small L in the corner
        if not getattr(self, "handle", None):
            self.edge = self.invisible(self.sx, self.sy + sh - CORNER, CORNER, CORNER)
            self.handle = Gtk.Window(type=Gtk.WindowType.POPUP)
            self.handle.set_app_paintable(True)
            if self.soft:
                self.handle.set_visual(self.handle.get_screen().get_rgba_visual())
            self.handle.connect("draw", self.draw_handle)
            self.handle.set_size_request(HANDLE, HANDLE)
            self.handle.resize(HANDLE, HANDLE)
            self.handle.realize()
            self.handle.input_shape_combine_region(cairo.Region())     # the corner gets the taps
            if not self.soft:
                thick = px(6)
                self.handle.shape_combine_region(cairo.Region([
                    cairo.RectangleInt(0, 0, thick, HANDLE), cairo.RectangleInt(0, HANDLE - thick, HANDLE, thick)]))
        self.low = None
        self.corner()
        self.edge.show()
        self.handle.show()

    def corner(self):
        """Put the corner where the screen ends, or on top of the keyboard while
        that's up, so it isn't over a key."""
        area = work_area()
        low = min(self.sy + self.h, area.y + area.height)
        if low != self.low:
            self.low = low
            self.edge.move(self.sx, low - CORNER)
            self.handle.move(self.sx, low - HANDLE)
            return True
        return False

    def invisible(self, x, y, w, h):
        attr = Gdk.WindowAttr()
        attr.window_type = Gdk.WindowType.TEMP
        attr.wclass = Gdk.WindowWindowClass.INPUT_ONLY
        attr.override_redirect = True
        attr.x, attr.y, attr.width, attr.height = x, y, w, h
        attr.event_mask = (Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                           | Gdk.EventMask.BUTTON1_MOTION_MASK | Gdk.EventMask.TOUCH_MASK)
        win = Gdk.Window.new(None, attr, Gdk.WindowAttributesType.X | Gdk.WindowAttributesType.Y
                             | Gdk.WindowAttributesType.NOREDIR)
        self.win.register_window(win)
        return win

    def draw_handle(self, w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        n, t = HANDLE, px(6)
        r = t / 2
        # grey with a light rim, so it shows on both light and dark pages
        cr.move_to(-1, 0.5)
        cr.arc(t - r - 0.5, r + 0.5, r, -math.pi / 2, 0)
        cr.arc_negative(t + r, n - t - r, r, math.pi, math.pi / 2)
        cr.arc(n - r - 0.5, n - t + r, r, -math.pi / 2, 0)
        cr.line_to(n - 0.5, n + 1)
        cr.line_to(-1, n + 1)
        cr.close_path()
        cr.set_source_rgba(0.2, 0.2, 0.22, 0.85)
        cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, 0.5)
        cr.set_line_width(1)
        cr.stroke()
        return True

    def path(self, cr, grow=0):
        r, right, bend = px(12), self.w - SOFT + grow, COLUMN + grow
        top = self.h - FOOT - grow
        cr.new_path()
        cr.move_to(0, 0)
        cr.line_to(bend, 0)
        cr.arc_negative(bend + r, top - r, r, math.pi, math.pi / 2)     # the inside of the L
        cr.arc(right - r, top + r, r, -math.pi / 2, 0)
        cr.line_to(right, self.h)
        cr.line_to(0, self.h)
        cr.close_path()

    def draw(self, _w, cr):
        if self.soft:
            cr.set_operator(cairo.OPERATOR_SOURCE)
            cr.set_source_rgba(0, 0, 0, 0)
            cr.paint()
            cr.set_operator(cairo.OPERATOR_OVER)
            for i in range(SOFT, 0, -2):
                self.path(cr, i)
                cr.set_source_rgba(0, 0, 0, 0.045)
                cr.fill()
            self.path(cr)
        else:
            cr.rectangle(0, 0, self.w, self.h)
        cr.set_source_rgb(0.094, 0.094, 0.102)         # the side bar's colour
        cr.fill()
        return False

    # ---- sliding

    def move(self):
        """Show as much of it as is out: both arms grow from the corner, the tall
        one as high as your finger."""
        if self.at >= 1:
            self.win.shape_combine_region(None if self.soft else self.lshape)
            return
        soft = SOFT if self.soft else 0
        up = int(self.h * self.at)
        part = min(1.0, up / px(240))           # the rest is out well before the tall arm
        side, foot = int((COLUMN + soft) * min(1.0, part * 2)), int((self.w - SOFT + soft) * part)
        tall = min(up, FOOT + soft)
        self.win.shape_combine_region(cairo.Region([cairo.RectangleInt(0, self.h - up, side, up),
                                                    cairo.RectangleInt(0, self.h - tall, foot, tall)]))

    def out(self):
        return self.at > 0

    def appear(self):
        """Get it ready, with nothing of it showing yet."""
        self.app.snap()                 # a picture of the app you're in, before the bar covers it
        self.fill()
        self.tick()
        self.move()
        self.behind.show()
        self.behind.raise_()
        self.win.show()
        self.win.get_window().raise_()
        self.handle.hide()

    def slide(self, to):
        """Open (1) or close (0) the rest of the way."""
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        if to and not self.win.get_visible():
            self.appear()
        start, t0, took = self.at, time.monotonic(), 0.2 if ANIM else 0.001

        def step():
            t = min(1.0, (time.monotonic() - t0) / took)
            self.at = start + (to - start) * (1 - (1 - t) ** 3)
            self.move()
            if t < 1:
                return True
            self.timer = 0
            if to:
                if not os.path.exists(SEEN):
                    write(SEEN, "")
            else:
                self.win.hide()
                self.behind.hide()
                self.app.look()
            return False
        self.timer = GLib.timeout_add(12, step)

    def event(self, _w, ev):
        where = ev.get_window()
        if where not in (self.edge, self.behind):
            return False
        T = Gdk.EventType
        down, moved = ev.type in (T.BUTTON_PRESS, T.TOUCH_BEGIN), ev.type in (T.MOTION_NOTIFY, T.TOUCH_UPDATE)
        up = ev.type in (T.BUTTON_RELEASE, T.TOUCH_END, T.TOUCH_CANCEL)
        if where == self.behind:
            if down:
                self.slide(0)
            return True
        if not (down or moved or up):
            return False
        y = ev.get_root_coords()[2]
        if down:
            if self.timer:
                GLib.source_remove(self.timer)
                self.timer = 0
            self.drag = {"y": y, "far": 0, "last": y, "going": 0}
        elif self.drag and moved:
            d = self.drag
            d["far"] = max(d["far"], d["y"] - y)
            d["going"], d["last"] = d["last"] - y, y
            if not self.out() and d["far"] < px(6):
                return True             # not a drag yet
            if not self.win.get_visible():
                self.appear()
            self.at = max(0.001, min(1.0, (d["y"] - y) / (d["y"] - self.sy)))
            self.move()
        elif self.drag and up:
            d, self.drag = self.drag, None
            if self.out():
                self.slide(1 if ev.type != T.TOUCH_CANCEL and d["going"] >= 0 and self.at * self.h > px(24) else 0)
            elif ev.type != T.TOUCH_CANCEL and abs(y - d["y"]) < px(12):
                self.slide(1)           # a tap on the handle
        return True

    # ---- what's in it

    def tick(self):
        self.time.set_text(clock_text())
        self.date.set_text(time.strftime("%a, %b ") + str(time.localtime().tm_mday))

    def fill(self):
        for c in self.list.get_children():
            c.destroy()
        head = label("Open apps" if self.app.recent else "Nothing open yet", "head")
        head.set_margin_start(px(8))
        self.list.pack_start(head, False, False, 0)
        for xid in reversed(self.app.recent):         # the last one you used is the lowest
            self.list.pack_start(self.entry(xid), False, False, 0)
        self.list.show_all()

    def entry(self, xid):
        x = self.app.x
        pics = Gtk.Overlay()
        b = Gtk.Button()
        b.get_style_context().add_class("app")
        if xid == self.app.last and not self.app.start.get_visible():
            b.get_style_context().add_class("now")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(6))
        w = COLUMN - 2 * px(8) - 16
        thumb = self.app.thumbs.get(xid)
        if thumb is not None:
            box.pack_start(Picture(thumb), False, False, 0)
        row = Gtk.Box(spacing=px(8))
        pb = x.icon(xid, px(20))
        row.pack_start(Gtk.Image.new_from_pixbuf(pb) if pb else icon(x.kind(xid).lower() + " application-x-executable",
                                                                      px(20)), False, False, 0)
        row.pack_start(label(x.title(xid), "name"), True, True, 0)
        if thumb is None:               # not seen yet: room for the close button
            row.set_margin_end(px(36))
            row.set_margin_start(px(40))
            row.set_size_request(-1, px(32))
        box.pack_start(row, False, False, 0)
        box.set_size_request(w, -1)
        b.add(box)
        b.connect("clicked", lambda *_: (self.slide(0), self.app.go(xid)))
        pics.add(b)
        shut = Gtk.Button()
        shut.get_style_context().add_class("shut")
        shut.set_size_request(px(36), px(36))
        shut.add(icon("window-close-symbolic", px(16)))
        shut.set_tooltip_text("Close")
        shut.set_halign(Gtk.Align.END)
        shut.set_valign(Gtk.Align.START)
        shut.set_margin_top(px(4))
        shut.set_margin_end(px(4))
        shut.connect("clicked", lambda *_: x.close(xid))
        pics.add_overlay(shut)
        # two apps at once: this one next to the one you're in
        both = xid in self.app.pair
        if both or self.app.partner(xid):
            beside = Gtk.Button()
            beside.get_style_context().add_class("shut")
            beside.set_size_request(px(36), px(36))
            beside.add(icon("view-fullscreen-symbolic" if both else "view-dual-symbolic object-flip-horizontal-symbolic",
                            px(16)))
            beside.set_tooltip_text("Only this one" if both else "Side by side")
            beside.set_halign(Gtk.Align.START)
            beside.set_valign(Gtk.Align.START)
            beside.set_margin_top(px(4))
            beside.set_margin_start(px(4))
            beside.connect("clicked", lambda *_: (self.slide(0), self.app.alone(xid) if both else self.app.beside(xid)))
            pics.add_overlay(beside)
        return pics


# ------------------------------------------------------------------- Start

class Start(Gtk.Window):
    """Every app and web app as tiles, over your wallpaper. Swipe sideways for
    more; type to search."""
    BIG = {"cherrystone-browser": 2, "pcmanfm": 2}          # tiles two wide

    def __init__(self, app):
        super().__init__(title="Start")
        self.app = app
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.get_style_context().add_class("start")
        self.connect("delete-event", lambda *_: self.hide() or True)
        self.connect("key-press-event", self.key)
        self.bg = None
        self.size = None
        self.waiting = 0

    def toggle(self):
        if self.get_visible():
            if self.app.recent:
                self.hide()
                self.app.go(self.app.recent[0])
        else:
            self.open()

    def open(self):
        self.app.snap()
        self.build()
        self.waiting = time.monotonic() + 1.5       # (for look(), below)
        self.maximize()                 # (not real full screen: that would cover the keyboard)
        self.show_all()
        self.present_with_time(GdkX11.x11_get_server_time(self.get_window()))
        self.set_focus(None)            # so the keyboard doesn't come up until you tap the search box

    def draw_bg(self, area, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        if self.bg is None or self.size != (w, h):
            self.size = (w, h)
            wall = read(CONF + "/wallpaper")
            if wall == "none":
                wall = "/usr/share/backgrounds/cherrystone-plain.png"
            if not os.path.isfile(wall):
                wall = "/usr/share/backgrounds/cherrystone/arc.png"
            self.bg = area.get_window().create_similar_surface(cairo.CONTENT_COLOR, w, h)
            c = cairo.Context(self.bg)
            try:
                Gdk.cairo_set_source_pixbuf(c, cover(GdkPixbuf.Pixbuf.new_from_file(wall), w, h), 0, 0)
            except GLib.Error:
                c.set_source_rgb(0.16, 0.05, 0.09)
            c.paint()
            c.set_source_rgba(0, 0, 0, 0.45)       # so white words read on any picture
            c.paint()
        cr.set_source_surface(self.bg, 0, 0)
        cr.paint()
        return False

    # ---- what the tiles are

    def apps(self):
        """(name, icon, command) of everything in the launcher."""
        out = subprocess.run(["cherrystone-launcher", "--list"], capture_output=True, text=True).stdout
        return [l.split("|", 2) for l in out.splitlines() if l.count("|") >= 2]

    def web(self):
        """(name, icon, command, colour) of the home page's tiles."""
        mode = subprocess.run(["cherrystone-mode"], capture_output=True, text=True).stdout.strip() or "normal"
        text = read(CONF + "/tiles-" + mode) or read("/usr/share/cherrystone/tiles-" + mode)
        rows = [l.split("|") for l in text.splitlines() if l.count("|") >= 3]
        return [(r[0], r[4] if len(r) > 4 else "web-browser", ["cherrystone-browser", r[3]]) for r in rows
                if r[3].startswith(("http://", "https://"))]

    def weather(self):
        """What the weather widget last saw, if that's from the last few hours."""
        try:
            with open(HOME + "/.cache/cherrystone/weather.json") as f:
                w = json.load(f)
            if time.time() - w["at"] < 3 * 3600 and w.get("tz") == read("/etc/timezone"):
                return "%d°" % round(w["temp"]), "High %d°  Low %d°" % (round(w["hi"]), round(w["lo"]))
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def photo(self):
        """The newest picture in Pictures (not screenshots)."""
        try:
            pics = [e for e in os.scandir(HOME + "/Pictures")
                    if e.is_file() and e.name.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]
            for e in sorted(pics, key=lambda e: -e.stat().st_mtime)[:3]:
                try:
                    size = 2 * CELL + GAP
                    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(e.path, size * 3, size * 3, True)
                    return cover(pb.apply_embedded_orientation(), size, size)
                except GLib.Error:
                    pass
        except OSError:
            pass
        return None

    # ---- building it

    def tile(self, name, pic, action, wide=1, cls=None):
        b = Gtk.Button()
        b.get_style_context().add_class("tile")
        if cls:
            b.get_style_context().add_class(cls)
        over = Gtk.Overlay()
        self.tint(b, pic)
        im = icon(pic, px(48))
        im.set_halign(Gtk.Align.CENTER)
        im.set_valign(Gtk.Align.CENTER)
        im.set_margin_bottom(px(16))
        over.add(im)
        over.add_overlay(self.corner(label(name)))
        b.add(over)
        b.connect("clicked", lambda *_: self.launch(action))
        b.words, b.launch = name.lower(), action
        b.again = lambda: self.tile(name, pic, action)[0]       # another one, for the search
        return b, wide, 1

    @staticmethod
    def tint(b, pic):
        """The tile takes a little of its icon's main colour."""
        theme = Gtk.IconTheme.get_default()
        try:
            pb = theme.load_icon(next((n for n in pic.split() if theme.has_icon(n)), "web-browser"), 48,
                                 Gtk.IconLookupFlags.FORCE_SIZE)
        except GLib.Error:
            return
        data, n, row = pb.get_pixels(), pb.get_n_channels(), pb.get_rowstride()
        total, mix = 0.001, [0.0, 0.0, 0.0]
        for y in range(4, pb.get_height() - 4, 3):
            for x in range(4, pb.get_width() - 4, 3):
                p = data[y * row + x * n:y * row + x * n + n]
                if n == 4 and p[3] < 128:
                    continue
                strong = (max(p[:3]) - min(p[:3])) / 255 + 0.02     # colourful bits count most
                total += strong
                for i in range(3):
                    mix[i] += p[i] * strong
        base, much = ((34, 34, 38), 0.42) if DARK else ((255, 255, 255), 0.30)
        rgb = tuple(int(base[i] * (1 - much) + mix[i] / total * much) for i in range(3))
        css = Gtk.CssProvider()
        css.load_from_data(("button.tile, button.tile:hover { background: rgb(%d, %d, %d); }"
                            "button.tile:active { background: shade(rgb(%d, %d, %d), %s); }"
                            % (rgb * 2 + ("1.3" if DARK else "0.85",))).encode())
        b.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 3)

    @staticmethod
    def corner(lb):
        lb.set_halign(Gtk.Align.START)
        lb.set_valign(Gtk.Align.END)
        lb.set_margin_start(px(10))
        lb.set_margin_end(px(6))
        lb.set_margin_bottom(px(8))
        return lb

    def live(self, big, small, action, cls=None):
        """A wide tile that tells you something: the time, the weather."""
        b = Gtk.Button()
        b.get_style_context().add_class("tile")
        if cls:
            b.get_style_context().add_class(cls)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        top = label(big, "huge")
        top.set_margin_start(px(12))
        top.set_margin_top(px(4))
        box.pack_start(top, False, False, 0)
        low = self.corner(label(small))
        box.pack_end(low, False, False, 0)
        b.add(box)
        b.connect("clicked", lambda *_: run(action))
        b.words, b.launch = "", None
        b.top, b.low = top, low
        return b, 2, 1

    def build(self):
        if self.get_child():
            self.get_child().destroy()
        _x, _y, sw, sh = screen_size()
        side = max(px(24), sw // 22)
        over = Gtk.Overlay()
        bg = Gtk.DrawingArea()
        bg.connect("draw", self.draw_bg)
        over.add(bg)
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        top = Gtk.Box(spacing=px(20))
        top.set_margin_start(side)
        top.set_margin_end(side)
        top.set_margin_top(px(24))
        hour = time.localtime().tm_hour
        name = "" if os.environ.get("USER") == "guest" else read(CONF + "/name").split("\n")[0]
        hello = label(("Good morning" if 5 <= hour < 12 else "Good afternoon" if 12 <= hour < 18 else "Good evening")
                      + (", " + name if name else ""), "hello")
        top.pack_start(hello, True, True, 0)
        self.entry = Gtk.Entry(placeholder_text="Search apps or the web")
        self.entry.set_size_request(min(px(300), sw // 3), -1)
        self.entry.set_valign(Gtk.Align.CENTER)
        self.entry.connect("changed", self.filter)
        self.entry.connect("activate", self.enter)
        top.pack_end(self.entry, False, False, 0)
        page.pack_start(top, False, False, 0)

        groups = []
        clock = self.live(clock_text(), time.strftime("%A, %B ") + str(time.localtime().tm_mday),
                          "cherrystone-quick", "colour")
        self.clock = clock[0]
        first = [clock]
        w = self.weather()
        if w:
            first.append(self.live(w[0], w[1], ["cherrystone-browser", "https://www.google.com/search?q=weather"]))
        apps = self.apps()
        pb = self.photo()
        if pb:
            b = Gtk.Button()
            b.get_style_context().add_class("tile")
            b.get_style_context().add_class("photo")
            pics = Gtk.Overlay()
            pics.add(Picture(pb, 8))
            pics.add_overlay(self.corner(label("Photos")))
            b.add(pics)
            b.connect("clicked", lambda *_: self.launch("cherrystone-photos"))
            b.words, b.launch = "photos", "cherrystone-photos"
            b.again = lambda: self.tile("Photos", "gpicview", "cherrystone-photos")[0]
            first.append((b, 2, 2))
        groups.append(("Today", first))
        have = {n for n, _, _ in apps}
        web = [self.tile(n, i, c) for n, i, c in self.web() if n not in have]
        mine = [self.tile(n, i, c, self.BIG.get(c, 1)) for n, i, c in apps]
        groups += [("Apps", mine)] + ([("Web", web)] if web else [])

        self.tiles = []
        self.row = Gtk.Box(spacing=px(36))
        self.row.set_margin_start(side)
        self.row.set_margin_end(side)
        self.row.set_valign(Gtk.Align.START)
        top.show_all()                         # (hidden widgets have no height)
        used = top.get_preferred_height()[1] + px(24 + 24 + 34 + 38)
        rows = max(2, min(5 if sw > sh else 10, (sh - used + GAP) // (CELL + GAP)))
        for title, tiles in groups:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=px(10))
            box.pack_start(label(title, "group"), False, False, 0)
            grid = Gtk.Fixed()
            for (b, wide, tall), (cx, cy) in zip(tiles, self.arrange(tiles, rows)):
                b.set_size_request(wide * CELL + (wide - 1) * GAP, tall * CELL + (tall - 1) * GAP)
                grid.put(b, cx * (CELL + GAP), cy * (CELL + GAP))
                self.tiles.append(b)
            box.pack_start(grid, False, False, 0)
            self.row.pack_start(box, False, False, 0)
        self.found = Gtk.Box(spacing=GAP)       # while you type: just what matches
        self.found.set_margin_start(side)
        self.found.set_margin_end(side)
        self.found.set_valign(Gtk.Align.START)
        self.pages = Gtk.Stack()
        self.pages.set_vhomogeneous(False)
        self.pages.set_hhomogeneous(False)
        self.pages.add_named(self.row, "all")
        self.pages.add_named(self.found, "found")
        scroll = Gtk.ScrolledWindow()
        # (EXTERNAL: no scrolling up and down, but the keyboard may cover some)
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.EXTERNAL)
        scroll.set_margin_top(px(24))
        scroll.add(self.pages)
        scroll.add_events(Gdk.EventMask.SCROLL_MASK)
        scroll.connect("scroll-event", self.wheel)
        page.pack_start(scroll, True, True, 0)
        self.hint = label("" if os.path.exists(SEEN) else "Swipe up from the bottom left corner for your open apps "
                          "and to go back to windows.", "hint", xalign=0.5)
        self.hint.set_margin_bottom(px(16))
        page.pack_end(self.hint, False, False, 0)
        over.add_overlay(page)
        self.add(over)

    @staticmethod
    def arrange(tiles, rows):
        """Where each tile goes: top to bottom in strips two wide, small ones
        side by side, then the next strip."""
        taken, spots = set(), []
        for _b, wide, tall in tiles:
            tall = min(tall, rows)
            strip = 0
            while True:
                at = next(((x, y) for y in range(rows - tall + 1) for x in range(strip, strip + 3 - wide)
                           if not any((x + i, y + j) in taken for i in range(wide) for j in range(tall))), None)
                if at:
                    break
                strip += 2
            taken |= {(at[0] + i, at[1] + j) for i in range(wide) for j in range(tall)}
            spots.append(at)
        return spots

    @staticmethod
    def wheel(scroll, ev):
        """A mouse wheel goes sideways here."""
        ok, dx, dy = ev.get_scroll_deltas()
        if not ok:
            dy = {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(ev.direction, 0)
            dx = {Gdk.ScrollDirection.LEFT: -1, Gdk.ScrollDirection.RIGHT: 1}.get(ev.direction, 0)
        a = scroll.get_hadjustment()
        a.set_value(a.get_value() + (dx + dy) * CELL)
        return True

    # ---- using it

    def launch(self, action):
        run(action)
        # once the app covers it, so all the tiles don't flash by first
        GLib.timeout_add(1200, lambda: self.entry.set_text("") or False)

    def matches(self):
        q = self.entry.get_text().strip().lower()
        # names that start with it first
        return sorted((b for b in self.tiles if q and q in b.words), key=lambda b: not b.words.startswith(q))

    def filter(self, *_):
        q, hits = self.entry.get_text().strip(), self.matches()
        for b in self.found.get_children():
            b.destroy()
        for hit in hits[:12]:
            b = hit.again()
            b.set_size_request(CELL, CELL)
            self.found.pack_start(b, False, False, 0)
        self.found.show_all()
        self.pages.set_visible_child_name("found" if q else "all")
        self.hint.set_text("" if not q else "Enter opens %s" % hits[0].words.title() if hits
                           else "Not an app? Enter searches the web.")

    def enter(self, *_):
        q, hits = self.entry.get_text().strip(), self.matches()
        if not q:
            return
        if hits:
            self.launch(hits[0].launch)
        elif "://" in q or ("." in q and " " not in q):
            self.launch(["cherrystone-browser", q if "://" in q else "https://" + q])
        else:
            self.launch(["cherrystone-browser", "https://www.google.com/search?q=" + urllib.parse.quote_plus(q)])

    def key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            if self.entry.get_text():
                self.entry.set_text("")
            else:
                self.toggle()
            return True
        ch = Gdk.keyval_to_unicode(ev.keyval)
        if not self.entry.has_focus() and ch > 32 and not ev.state & (Gdk.ModifierType.CONTROL_MASK
                                                                       | Gdk.ModifierType.MOD1_MASK):
            self.entry.grab_focus_without_selecting()
        return False

    def tick(self):
        if self.get_visible():
            self.clock.top.set_text(clock_text())
            self.clock.low.set_text(time.strftime("%A, %B ") + str(time.localtime().tm_mday))


# --------------------------------------------------------------- all of it

class Tablet:
    def __init__(self):
        css = Gtk.CssProvider()
        css.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 2)
        self.recent = []              # open apps, last used first
        self.thumbs = {}              # small pictures of them
        self.filled = set()           # the windows made full size here...
        self.bared = set()            # ...and the ones without their title bar
        self.last = 0
        self.pair = []                # two apps side by side: the left one, the right one
        self.known = None
        self.wait = 0
        self.locked = quiet("pgrep", "-f", "cherrystone-signin --lock")
        self.x = Windows(self.soon)
        self.start = Start(self)
        self.bar = Bar(self)
        self.lock(self.locked)
        if not self.recent or not again:
            self.start.open()
        for sig, fn in ((signal.SIGUSR1, self.pressed), (signal.SIGUSR2, self.bar_key), (signal.SIGTERM, self.end),
                        (signal.SIGHUP, lambda: self.lock(True)), (signal.SIGWINCH, lambda: self.lock(False)),
                        (signal.SIGINT, Gtk.main_quit)):
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, lambda f=fn: f() or True)
        GLib.timeout_add_seconds(5, self.tick)
        Gdk.Screen.get_default().connect("size-changed", lambda *_: GLib.timeout_add(300, self.resized))
        # animations switched on or off (Settings > Display): start over, with
        # or without the see-through corner
        Gdk.Screen.get_default().connect("composited-changed", lambda sc: sc.is_composited() != self.bar.soft
                                         and run([sys.argv[0], "run"]))
        quiet("pkill", "-x", "tint2")

    def lock(self, on):
        """Nothing of this over the lock screen: no corner to swipe from either."""
        self.locked = on
        if on and self.bar.out():
            self.bar.slide(0)
        self.bar.edge.hide() if on else self.bar.edge.show()
        self.look()

    def pressed(self):                # the cherry, or the Super key
        if self.locked:
            return
        self.bar.slide(0) if self.bar.out() else None
        self.start.toggle()

    def bar_key(self):
        if not self.locked:
            self.bar.slide(0 if self.bar.out() else 1)

    def resized(self):
        self.bar.place()
        self.lock(self.locked)
        if self.start.get_visible():
            self.start.build()
            self.start.show_all()
        return False

    def tick(self):
        if running() != os.getpid():      # another one took over
            Gtk.main_quit()
        self.start.tick()
        if self.bar.out():
            self.bar.tick()
        return True

    def soon(self):
        """Windows changed: look once, not for each little change."""
        if not self.wait:
            self.wait = GLib.timeout_add(60, self.look)

    def look(self):
        self.wait = 0
        x, every = self.x, self.x.open()
        apps = [w for w in every if x.is_app(w)]
        fresh = [w for w in apps if w not in self.recent]
        now = x.active()
        self.recent = fresh[::-1] + [w for w in self.recent if w in apps]
        if now in self.recent:
            self.recent.remove(now)
            self.recent.insert(0, now)
            if now != self.last:
                GLib.timeout_add(1500, self.snap, now)
            self.last = now
        self.thumbs = {w: p for w, p in self.thumbs.items() if w in apps}
        self.filled &= set(apps)
        if self.pair and not set(self.pair) <= set(apps):
            self.unpair()                     # one of the two closed: the other gets the screen
        self.bared &= set(apps)
        for w in fresh:
            if x.is_page(w):
                state = x.names_in(w, "_NET_WM_STATE")
                if "_NET_WM_STATE_MAXIMIZED_VERT" not in state:
                    x.fill(w)
                    self.filled.add(w)
                elif (x.get(w, "WM_WINDOW_ROLE") or b"").rstrip(b"\0") == b"fit":      # (touch.py)
                    self.filled.add(w)
                if "_OB_WM_STATE_UNDECORATED" not in state:
                    x.bare(w)
                    self.bared.add(w)
                elif again and self.known is None:
                    self.bared.add(w)         # taken off by the one that ran before this
                # Cherrystone's own apps stay above other windows; here that
                # would hide the app you switch to
                x.state(w, False, "_NET_WM_STATE_ABOVE")
            elif self.known is None:
                # a small one from before tablet mode, like Settings: it can't
                # fill the screen, but it shouldn't sit on top of Start
                x.state(w, False, "_NET_WM_STATE_ABOVE")
        if self.start.get_visible() and self.known is not None and (fresh or now in apps):
            # Start has only just opened, and the app before it is still the
            # active one for a moment: that's no reason to close it again
            if fresh or time.monotonic() > self.start.waiting:
                self.start.hide()
            else:
                self.wait = self.wait or GLib.timeout_add(200, self.look)
        elif self.start.get_visible() and now == self.start.get_window().get_xid():
            self.start.waiting = 0
        # no handle over a full-screen video
        full = now and "_NET_WM_STATE_FULLSCREEN" in x.names_in(now, "_NET_WM_STATE") and now in apps
        if self.bar.corner() and self.pair:    # the keyboard came up or went away
            self.halves()
        self.bar.handle.set_visible(not (self.locked or full or self.bar.out()))
        if not self.recent and self.known and not self.locked:
            self.start.open()                 # closed the last one: back to Start
        if self.bar.out() and (self.recent != self.known):
            self.bar.fill()
        self.known = list(self.recent)
        return False

    def snap(self, only=None):
        """A small picture of the app you're using, for the bar. (Only when it's
        really what's on the screen.)"""
        w = self.x.active()
        if w not in self.recent or (only and w != only) or self.start.get_visible() or self.bar.win.get_visible():
            return False
        win = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), w)
        if win is None:
            return False
        r, (sx, sy, sw, sh) = win.get_frame_extents(), screen_size()
        x, y = max(r.x, sx), max(r.y, sy)
        rw, rh = min(r.x + r.width, sx + sw) - x, min(r.y + r.height, sy + sh) - y
        if rw < 20 or rh < 20:
            return False
        pb = Gdk.pixbuf_get_from_window(Gdk.get_default_root_window(), x, y, rw, rh)
        if pb:
            tw = COLUMN - 2 * px(8) - 16
            self.thumbs[w] = cover(pb, tw, tw * 10 // 16)
        return False

    def go(self, xid):
        self.start.hide()
        for w in self.pair if xid in self.pair else []:
            self.x.show(w)
        self.x.show(xid)

    def partner(self, xid):
        """The app xid would go next to: the last other one you used."""
        if not self.x.is_page(xid):
            return None
        return next((w for w in self.recent if w != xid and self.x.is_page(w)), None)

    def beside(self, xid):
        """Two apps at once, each on half of the screen."""
        other = self.partner(xid)
        if not other:
            return
        self.unpair()
        self.pair = [other, xid]
        self.halves()
        self.go(xid)

    def halves(self):
        a = work_area()
        for i, w in enumerate(self.pair):
            self.x.fill(w, False)
            if a.width >= a.height:
                half = a.width // 2
                self.x.place(w, a.x + i * (half + 1), a.y, half - 1, a.height)
            else:                         # held upright: one above the other
                half = a.height // 2
                self.x.place(w, a.x, a.y + i * (half + 1), a.width, half - 1)

    def alone(self, xid):
        self.unpair()
        self.go(xid)

    def unpair(self):
        for w in self.pair:
            if w in self.recent:
                self.x.fill(w)
                self.filled.add(w)
        self.pair = []

    def end(self):
        """Leaving full screen mode: windows go back to how they were."""
        for w in self.bared:
            self.x.bare(w, False)
        for w in self.filled:
            self.x.fill(w, False)
        self.bar.win.hide()
        self.bar.handle.hide()
        self.start.hide()
        GLib.timeout_add(250, self.make_room)

    def make_room(self):
        """The side bar is back: move windows out from under it."""
        side = px(60) + 1
        sx, sy, sw, sh = screen_size()
        for i, w in enumerate(self.pair):     # two side by side: normal windows again, title bars and all
            self.x.place(w, sx + side + px(20 + 60 * i), sy + px(20 + 50 * i), (sw - side) * 6 // 10, sh * 6 // 10)
        for w in self.filled - set(self.pair):
            win = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), w)
            if win and win.get_frame_extents().x < side and \
                    "_NET_WM_STATE_MAXIMIZED_VERT" not in self.x.names_in(w, "_NET_WM_STATE"):
                self.x.send(w, "_NET_MOVERESIZE_WINDOW", 1 << 8 | 2 << 12, side + px(20), 0, 0, 0)
        Gtk.main_quit()
        return False


tablet = Tablet()
Gtk.main()
if running() == os.getpid():
    os.remove(PID)
