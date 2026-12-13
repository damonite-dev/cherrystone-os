#!/usr/bin/env python3
# Classroom/Library mode, the part you see.
#   cherrystone-classroom idle MINUTES   start over after MINUTES with nobody
#                                        using the computer (a warning first)
# The settings themselves are kept by cherrystone-classroom-admin (as root).
import ctypes, glob, os, subprocess, sys

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

GLib.set_prgname("CherryClassroom")   # window class Cherry*: on top, focused
WARN_SECONDS = 30


# ------------------------------------------------------------ idle reset
class _XssInfo(ctypes.Structure):
    _fields_ = [("window", ctypes.c_ulong), ("state", ctypes.c_int), ("kind", ctypes.c_int),
                ("til_or_since", ctypes.c_ulong), ("idle", ctypes.c_ulong), ("event_mask", ctypes.c_ulong)]


class IdleClock:
    """How long since the last key press or mouse move (from X itself, so it
    costs nothing)."""

    def __init__(self):
        x11 = ctypes.cdll.LoadLibrary("libX11.so.6")
        self.xss = ctypes.cdll.LoadLibrary("libXss.so.1")
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XDefaultRootWindow.restype = ctypes.c_ulong
        x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        self.xss.XScreenSaverAllocInfo.restype = ctypes.POINTER(_XssInfo)
        self.xss.XScreenSaverQueryInfo.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(_XssInfo)]
        self.dpy = x11.XOpenDisplay(None)
        if not self.dpy:
            raise OSError("no display")
        self.root = x11.XDefaultRootWindow(self.dpy)
        self.info = self.xss.XScreenSaverAllocInfo()

    def seconds(self):
        self.xss.XScreenSaverQueryInfo(self.dpy, self.root, self.info)
        return self.info.contents.idle // 1000


def sound_playing():
    """Someone watching a video isn't touching anything, but isn't gone either."""
    for f in glob.glob("/proc/asound/card*/pcm*p/sub*/status"):
        try:
            with open(f) as s:
                if "RUNNING" in s.read(200):
                    return True
        except OSError:
            pass
    return False


def start_over():
    # Signing out ends the guest session, which wipes everything; the next
    # one starts clean on the start page
    subprocess.run(["openbox", "--exit"])
    Gtk.main_quit()


def idle(minutes):
    clock = IdleClock()
    limit = max(1, minutes) * 60
    warn = {"win": None, "left": 0}

    def close_warning(*_):
        if warn["win"]:
            warn["win"].destroy()
            warn["win"] = None

    def show_warning():
        win = Gtk.Window(title="Still there?")
        win.set_position(Gtk.WindowPosition.CENTER)
        win.set_keep_above(True)
        win.set_resizable(False)
        win.set_skip_taskbar_hint(True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_border_width(24)
        title = Gtk.Label(xalign=0)
        title.set_markup("<span size='x-large'>Still there?</span>")
        text = Gtk.Label(xalign=0)
        text.set_line_wrap(True)
        text.set_max_width_chars(40)
        btn = Gtk.Button(label="I'm still here")
        btn.connect("clicked", close_warning)
        box.pack_start(title, False, False, 0)
        box.pack_start(text, False, False, 0)
        box.pack_end(btn, False, False, 0)
        win.add(box)
        win.connect("destroy", lambda *_: warn.update(win=None))
        win.show_all()
        warn.update(win=win, text=text, left=WARN_SECONDS)

    def tick():
        quiet = clock.seconds()
        if sound_playing():
            quiet = 0
        last, warn["last"] = warn.get("last", 0), quiet
        if warn["win"]:
            # anything at all (a key, the mouse) and the warning goes away
            if quiet < last:
                close_warning()
                return True
            warn["left"] -= 1
            if warn["left"] <= 0:
                start_over()
                return False
            warn["text"].set_text("Nobody has used this computer for a while. In %d seconds it starts "
                                  "over, and everything from this session is cleared." % warn["left"])
        elif quiet >= limit - WARN_SECONDS:
            show_warning()
            warn["text"].set_text("Nobody has used this computer for a while. In %d seconds it starts "
                                  "over, and everything from this session is cleared." % warn["left"])
        return True

    GLib.timeout_add_seconds(1, tick)
    Gtk.main()


def main():
    args = sys.argv[1:]
    if args[:1] == ["idle"]:
        try:
            minutes = int(args[1]) if len(args) > 1 else 5
        except ValueError:
            minutes = 5
        try:
            idle(minutes)
        except OSError as e:
            sys.stderr.write("cherrystone-classroom: can't watch for idle: %s\n" % e)
            sys.exit(1)
    else:
        sys.stderr.write("usage: cherrystone-classroom idle MINUTES\n")
        sys.exit(2)


if __name__ == "__main__":
    main()
