#!/usr/bin/env python3
# Tablet mode: hold your finger still for a moment and it's a right click,
# in every app. The mouse pointer also hides while you use your fingers and
# comes back when you move a mouse. Runs while tablet mode is on
# (cherrystone-tablet starts and stops it).
#
# Tapping a text box brings up the on-screen keyboard. Onboard does that when
# you go to a box, but not when you were already in it (you put the keyboard
# away, then tap to type some more), so that's here too, in a second process:
# asking an app about its text boxes can be slow, and touches can't wait.
#
# Each touch in an app's window comes here first. A tap, or a finger that starts moving, is handed
# on to the app straight away, exactly as it happened; one that stays still
# for HOLD is kept, and a right click is sent in its place. If this stops
# running, touches just go to the apps as normal.
# Installed as /usr/local/bin/cherrystone-press.
import ctypes
import os
import select
import signal
import sys
import time
from ctypes import POINTER, Structure, c_char_p, c_double, c_int, c_long, c_uint, c_ulong, c_void_p

HOLD = 0.5                      # seconds
try:
    SCALE = float(os.environ.get("CHERRYSTONE_SCALE", "1"))
except ValueError:
    SCALE = 1.0
STILL = 12 * SCALE              # a finger never stays perfectly still: pixels it may wander
# These want every touch at once (keys have to feel instant), or have no menus.
# Only apps' windows are watched, not the whole screen: when it was, the first
# touch after typing on the on-screen keyboard got lost.
SKIP = (b"Onboard", b"CherryTablet", b"CherrySignin")

BEGIN, UPDATE, END = 18, 19, 20                 # XI_TouchBegin, ...
RAW_MOTION = 17                                 # a mouse or touchpad (fingers don't send these)
ACCEPT, REJECT = 6, 7                           # XIAcceptTouch, XIRejectTouch
ALL_MASTERS = 1
GENERIC = 35
MAP_NOTIFY = 19
SUBSTRUCTURE = 1 << 19                          # tells when windows open


class Mapped(Structure):                         # XMapEvent
    _fields_ = [("type", c_int), ("serial", c_ulong), ("send_event", c_int), ("display", c_void_p),
                ("event", c_ulong), ("window", c_ulong), ("override", c_int)]


class Cookie(Structure):
    _fields_ = [("type", c_int), ("serial", c_ulong), ("send_event", c_int), ("display", c_void_p),
                ("extension", c_int), ("evtype", c_int), ("cookie", c_uint), ("data", c_void_p)]


class Event(ctypes.Union):
    _fields_ = [("type", c_int), ("cookie", Cookie), ("pad", c_long * 24)]


class Touch(Structure):                          # XIDeviceEvent, up to what's needed
    _fields_ = [("type", c_int), ("serial", c_ulong), ("send_event", c_int), ("display", c_void_p),
                ("extension", c_int), ("evtype", c_int), ("time", c_ulong), ("deviceid", c_int),
                ("sourceid", c_int), ("detail", c_int), ("root", c_ulong), ("event", c_ulong), ("child", c_ulong),
                ("root_x", c_double), ("root_y", c_double)]


class Mask(Structure):
    _fields_ = [("deviceid", c_int), ("mask_len", c_int), ("mask", c_void_p)]


class Modifiers(Structure):
    _fields_ = [("modifiers", c_int), ("status", c_int)]


X = ctypes.CDLL("libX11.so.6")
XI = ctypes.CDLL("libXi.so.6")
XT = ctypes.CDLL("libXtst.so.6")
XF = ctypes.CDLL("libXfixes.so.3")
X.XOpenDisplay.restype = c_void_p
X.XOpenDisplay.argtypes = [c_char_p]
X.XDefaultRootWindow.restype = c_ulong
X.XDefaultRootWindow.argtypes = [c_void_p]
X.XInternAtom.restype = c_ulong
X.XInternAtom.argtypes = [c_void_p, c_char_p, c_int]
X.XQueryExtension.argtypes = [c_void_p, c_char_p] + [POINTER(c_int)] * 3
X.XQueryTree.argtypes = [c_void_p, c_ulong, POINTER(c_ulong), POINTER(c_ulong), POINTER(POINTER(c_ulong)),
                         POINTER(c_uint)]
X.XSelectInput.argtypes = [c_void_p, c_ulong, c_long]
X.XGetWindowProperty.argtypes = [c_void_p, c_ulong, c_ulong, c_long, c_long, c_int, c_ulong, POINTER(c_ulong),
                                 POINTER(c_int), POINTER(c_ulong), POINTER(c_ulong), POINTER(c_void_p)]
for f in (X.XFree, X.XPending, X.XFlush, X.XConnectionNumber):
    f.argtypes = [c_void_p]
X.XNextEvent.argtypes = [c_void_p, c_void_p]
X.XGetEventData.argtypes = X.XFreeEventData.argtypes = [c_void_p, c_void_p]
X.XSetErrorHandler.argtypes = [c_void_p]
XI.XIQueryVersion.argtypes = [c_void_p, POINTER(c_int), POINTER(c_int)]
XI.XIGrabTouchBegin.argtypes = [c_void_p, c_int, c_ulong, c_int, POINTER(Mask), c_int, POINTER(Modifiers)]
XI.XISelectEvents.argtypes = [c_void_p, c_ulong, POINTER(Mask), c_int]
XF.XFixesQueryVersion.argtypes = [c_void_p, POINTER(c_int), POINTER(c_int)]
XF.XFixesHideCursor.argtypes = XF.XFixesShowCursor.argtypes = [c_void_p, c_ulong]
XI.XIAllowTouchEvents.argtypes = [c_void_p, c_int, c_uint, c_ulong, c_int]
XT.XTestFakeMotionEvent.argtypes = [c_void_p, c_int, c_int, c_int, c_ulong]
XT.XTestFakeButtonEvent.argtypes = [c_void_p, c_uint, c_int, c_ulong]


def text_boxes(taps):
    """The second process: shows the keyboard when a tap is in the text box
    you're already in. taps: a pipe with a line "x y" for each tap."""
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi, Gio, GLib
    here = {"box": None}
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)

    def keyboard(what):
        bus.call("org.onboard.Onboard", "/org/onboard/Onboard/Keyboard", "org.onboard.Onboard.Keyboard",
                 what, None, None, Gio.DBusCallFlags.NO_AUTO_START, 2000, None, None)

    def focus(event):
        was = here["box"]
        try:
            if event.detail1:
                states = event.source.get_state_set()
                here["box"] = event.source if states.contains(Atspi.StateType.EDITABLE) else None
            elif event.source == was:
                here["box"] = None
        except GLib.Error:
            here["box"] = None
        if was and not here["box"]:
            GLib.timeout_add(300, put_away)

    def put_away():
        """You left the text box, and not for another one. (Onboard misses it
        when the app you go to has nothing focused, or when we showed it.)"""
        if not here["box"]:
            keyboard("Hide")
        return False

    def look(x, y):
        try:
            box = here["box"]
            if box and box.get_state_set().contains(Atspi.StateType.FOCUSED):
                r = box.get_component_iface().get_extents(Atspi.CoordType.SCREEN)
                if r.x <= x < r.x + r.width and r.y <= y < r.y + r.height:
                    keyboard("Show")
        except (GLib.Error, AttributeError):
            pass                                 # the app closed meanwhile
        return False

    def tapped(pipe, _why):
        line = pipe.readline()
        if not line:                             # the first process ended
            Atspi.event_quit()
            return False
        x, y = line.split()
        GLib.timeout_add(150, look, int(x), int(y))     # once the app has had the tap
        return True
    Atspi.init()
    Atspi.EventListener.new(focus).register("object:state-changed:focused")
    GLib.io_add_watch(taps, GLib.IO_IN | GLib.IO_HUP, tapped)
    Atspi.event_main()


out, tell = os.pipe()
if os.fork() == 0:
    os.close(tell)
    text_boxes(os.fdopen(out, buffering=1))
    os._exit(0)
os.close(out)
signal.signal(signal.SIGCHLD, signal.SIG_IGN)
signal.signal(signal.SIGPIPE, signal.SIG_IGN)
os.set_blocking(tell, False)

d = X.XOpenDisplay(None)
if not d:
    sys.exit("no screen")
# a window can close while it's being asked about: that's fine
ignore = ctypes.CFUNCTYPE(c_int, c_void_p, c_void_p)(lambda *_: 0)
X.XSetErrorHandler(ctypes.cast(ignore, c_void_p))
root = X.XDefaultRootWindow(d)
opcode, a, b = c_int(), c_int(), c_int()
major, minor = c_int(2), c_int(2)
if not X.XQueryExtension(d, b"XInputExtension", ctypes.byref(opcode), ctypes.byref(a), ctypes.byref(b)) \
        or XI.XIQueryVersion(d, ctypes.byref(major), ctypes.byref(minor)):
    sys.exit("this X server has no touch")
WM_CLASS = X.XInternAtom(d, b"WM_CLASS", 0)

bits = (ctypes.c_ubyte * 4)()
for e in (BEGIN, UPDATE, END):
    bits[e >> 3] |= 1 << (e & 7)
mask = Mask(ALL_MASTERS, len(bits), ctypes.cast(bits, c_void_p))
anymod = Modifiers(-2147483648, 0)               # XIAnyModifier
raw = (ctypes.c_ubyte * 4)()
raw[RAW_MOTION >> 3] |= 1 << (RAW_MOTION & 7)
XI.XISelectEvents(d, root, ctypes.byref(Mask(ALL_MASTERS, len(raw), ctypes.cast(raw, c_void_p))), 1)
XF.XFixesQueryVersion(d, ctypes.byref(c_int(4)), ctypes.byref(c_int(0)))     # (it has to be asked first)
X.XFlush(d)


def wm_class(win):
    kind, form, n, left, data = c_ulong(), c_int(), c_ulong(), c_ulong(), c_void_p()
    if X.XGetWindowProperty(d, win, WM_CLASS, 0, 64, 0, 0, ctypes.byref(kind), ctypes.byref(form), ctypes.byref(n),
                            ctypes.byref(left), ctypes.byref(data)) or not data.value:
        return b""
    try:
        return ctypes.string_at(data, n.value)
    finally:
        X.XFree(data)


def children(win):
    r, parent, kids, n = c_ulong(), c_ulong(), POINTER(c_ulong)(), c_uint()
    if not X.XQueryTree(d, win, ctypes.byref(r), ctypes.byref(parent), ctypes.byref(kids), ctypes.byref(n)):
        return []
    found = kids[:n.value]
    if n.value:
        X.XFree(kids)
    return found


def watch(frame):
    """Touches in this window come here first, if it's an app's: the window
    manager's frame has no name itself, but the app inside it does. (Menus
    have no frame.)"""
    if wm_class(frame):
        return
    name = next(filter(None, map(wm_class, children(frame))), b"")
    if name and not any(s in name for s in SKIP):
        XI.XIGrabTouchBegin(d, ALL_MASTERS, frame, 0, ctypes.byref(mask), 1, ctypes.byref(anymod))


X.XSelectInput(d, root, SUBSTRUCTURE)
for w in children(root):
    watch(w)

down = {}                       # fingers we haven't handed on yet: id -> [device, x, y, when, window]
kept = set()                    # ones that became a right click
pointer = {"hidden": False, "ours": 0.0}


def show_pointer(on):
    if pointer["hidden"] == on:
        (XF.XFixesShowCursor if on else XF.XFixesHideCursor)(d, root)
        pointer["hidden"] = not on


def hand_on(touch):
    device, _x, _y, _when, win = down.pop(touch)
    XI.XIAllowTouchEvents(d, device, touch, win, REJECT)


def right_click(touch):
    device, x, y, _, win = down.pop(touch)
    XI.XIAllowTouchEvents(d, device, touch, win, ACCEPT)
    kept.add(touch)
    pointer["ours"] = time.monotonic()           # this isn't you moving a mouse
    XT.XTestFakeMotionEvent(d, -1, int(x), int(y), 0)
    XT.XTestFakeButtonEvent(d, 3, 1, 0)
    XT.XTestFakeButtonEvent(d, 3, 0, 0)


def handle(t):
    if t.evtype == RAW_MOTION:
        if not down and time.monotonic() - pointer["ours"] > 0.2:
            show_pointer(True)
    elif t.evtype == BEGIN:
        show_pointer(False)
        down[t.detail] = [t.deviceid, t.root_x, t.root_y, time.monotonic(), t.event]
        if len(down) > 1 or kept:                # two fingers: a pinch
            for touch in list(down):
                hand_on(touch)
    elif t.detail in down:
        _, x, y, _, _ = down[t.detail]
        if t.evtype == END:
            try:
                os.write(tell, b"%d %d\n" % (x, y))
            except OSError:                      # it's gone or busy: no matter
                pass
        if t.evtype == END or abs(t.root_x - x) > STILL or abs(t.root_y - y) > STILL:
            hand_on(t.detail)
    elif t.evtype == END:
        kept.discard(t.detail)


ev = Event()
while True:
    while X.XPending(d):
        X.XNextEvent(d, ctypes.byref(ev))
        if ev.type == GENERIC and ev.cookie.extension == opcode.value and X.XGetEventData(d, ctypes.byref(ev)):
            handle(ctypes.cast(ev.cookie.data, POINTER(Touch)).contents)
            X.XFreeEventData(d, ctypes.byref(ev))
        elif ev.type == MAP_NOTIFY:
            watch(ctypes.cast(ctypes.byref(ev), POINTER(Mapped)).contents.window)
    now = time.monotonic()
    for touch in [k for k, v in down.items() if now - v[3] >= HOLD]:
        right_click(touch)
    X.XFlush(d)
    if not X.XPending(d):
        wait = min((v[3] + HOLD - now for v in down.values()), default=None)
        select.select([X.XConnectionNumber(d)], [], [], None if wait is None else max(0, wait))
