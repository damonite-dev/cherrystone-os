#!/usr/bin/env python3
# Snapping: drag a window to the left or right edge of the screen and it takes
# that half, to a corner and it takes a quarter, to the top and it's full size.
# A coloured area shows where it will go. Drag it away again and it gets its
# old size back.
# Openbox starts this when you start dragging a title bar (rc.xml), and it ends
# when you let go, so nothing stays running. It talks to the X server directly
# instead of loading GTK, so it's up right away on slow computers too.
# Installed as /usr/local/bin/cherrystone-snap.
import ctypes
import os
import sys
import time

CONF = os.path.expanduser("~/.config/cherrystone/")
SAVED = "_CHERRYSTONE_SNAPPED"        # on a snapped window: the size it had

X = ctypes.CDLL("libX11.so.6")
ulong, ptr, cint, uint = ctypes.c_ulong, ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
P = ctypes.POINTER
for fn, res, args in (
        ("XOpenDisplay", ptr, [ctypes.c_char_p]), ("XDefaultRootWindow", ulong, [ptr]),
        ("XInternAtom", ulong, [ptr, ctypes.c_char_p, cint]),
        ("XGetWindowProperty", cint, [ptr, ulong, ulong, ctypes.c_long, ctypes.c_long, cint, ulong, P(ulong), P(cint),
                                      P(ulong), P(ulong), P(ptr)]),
        ("XChangeProperty", cint, [ptr, ulong, ulong, ulong, cint, cint, ptr, cint]),
        ("XDeleteProperty", cint, [ptr, ulong, ulong]), ("XFree", cint, [ptr]), ("XFlush", cint, [ptr]),
        ("XSync", cint, [ptr, cint]), ("XSendEvent", cint, [ptr, ulong, cint, ctypes.c_long, ptr]),
        ("XQueryPointer", cint, [ptr, ulong, P(ulong), P(ulong), P(cint), P(cint), P(cint), P(cint), P(uint)]),
        ("XQueryTree", cint, [ptr, ulong, P(ulong), P(ulong), P(ptr), P(uint)]),
        ("XGetGeometry", cint, [ptr, ulong, P(ulong), P(cint), P(cint), P(uint), P(uint), P(uint), P(uint)]),
        ("XTranslateCoordinates", cint, [ptr, ulong, ulong, cint, cint, P(cint), P(cint), P(ulong)]),
        ("XCreateWindow", ulong, [ptr, ulong, cint, cint, uint, uint, uint, cint, uint, ptr, ulong, ptr]),
        ("XMoveResizeWindow", cint, [ptr, ulong, cint, cint, uint, uint]), ("XMapWindow", cint, [ptr, ulong]),
        ("XUnmapWindow", cint, [ptr, ulong]), ("XRestackWindows", cint, [ptr, P(ulong), cint]),
        ("XGrabPointer", cint, [ptr, ulong, cint, uint, cint, cint, ulong, ulong, ulong]),
        ("XUngrabPointer", cint, [ptr, ulong]), ("XGetSelectionOwner", ulong, [ptr, ulong]), ("XSetErrorHandler", ptr, [ptr])):
    f = getattr(X, fn)
    f.restype, f.argtypes = res, args


class ClientMessage(ctypes.Structure):
    _fields_ = [("type", cint), ("serial", ulong), ("send_event", cint), ("display", ptr), ("window", ulong),
                ("message_type", ulong), ("format", cint), ("data", ctypes.c_long * 5), ("room", ctypes.c_long * 12)]


class Attributes(ctypes.Structure):
    _fields_ = [("background_pixmap", ulong), ("background_pixel", ulong), ("border_pixmap", ulong),
                ("border_pixel", ulong), ("bit_gravity", cint), ("win_gravity", cint), ("backing_store", cint),
                ("backing_planes", ulong), ("backing_pixel", ulong), ("save_under", cint), ("event_mask", ctypes.c_long),
                ("do_not_propagate_mask", ctypes.c_long), ("override_redirect", cint), ("colormap", ulong),
                ("cursor", ulong)]


class Screen(ctypes.Structure):
    _fields_ = [("number", cint), ("x", ctypes.c_short), ("y", ctypes.c_short), ("w", ctypes.c_short),
                ("h", ctypes.c_short)]


# a window that closes while it's being dragged is no reason to stop
on_error = ctypes.CFUNCTYPE(cint, ptr, ptr)(lambda *_: 0)
X.XSetErrorHandler(ctypes.cast(on_error, ptr))
D = X.XOpenDisplay(None)
if not D:
    sys.exit(1)
ROOT = X.XDefaultRootWindow(D)


def read(name, default=""):
    try:
        with open(CONF + name) as f:
            return f.read().strip() or default
    except OSError:
        return default


def atom(name):
    return X.XInternAtom(D, name.encode(), 0)


def get(win, name):
    """A property that's a list of numbers."""
    kind, form, n, left, data = ulong(), cint(), ulong(), ulong(), ptr()
    if X.XGetWindowProperty(D, win, atom(name), 0, 64, 0, 0, kind, form, n, left, data) or not data.value:
        return []
    got = list(ctypes.cast(data, P(ulong))[:n.value]) if form.value == 32 else []
    X.XFree(data)
    return got


def put(win, name, kind, values):
    X.XChangeProperty(D, win, atom(name), atom(kind), 32, 0, (ulong * len(values))(*values), len(values))


def send(win, name, *data):
    m = ClientMessage(type=33, send_event=1, window=win, message_type=atom(name), format=32)
    for i, v in enumerate(data):
        m.data[i] = v
    X.XSendEvent(D, ROOT, 0, 1 << 19 | 1 << 20, ctypes.byref(m))
    X.XFlush(D)


def pointer():
    """Where it is, and whether the button (or your finger) is still down."""
    a, b, x, y, c, d, mask = ulong(), ulong(), cint(), cint(), cint(), cint(), uint()
    X.XQueryPointer(D, ROOT, a, b, x, y, c, d, mask)
    return x.value, y.value, bool(mask.value & 1 << 8)


def moving():
    """Whether Openbox is still moving a window: then it has the pointer, and
    nobody else can take it."""
    if X.XGrabPointer(D, ROOT, 0, 0, 1, 1, 0, 0, 0):
        return True
    X.XUngrabPointer(D, 0)
    X.XSync(D, 0)
    return False


def size(win):
    r, x, y, w, h, b, d = ulong(), cint(), cint(), uint(), uint(), uint(), uint()
    X.XGetGeometry(D, win, r, x, y, w, h, b, d)
    return w.value, h.value


def frame(win):
    """The window with its title bar (what Openbox puts around it)."""
    while True:
        root, up, kids, n = ulong(), ulong(), ptr(), uint()
        if not X.XQueryTree(D, win, root, up, kids, n):
            return win
        if kids.value:
            X.XFree(kids)
        if up.value in (0, ROOT):
            return win
        win = up.value


def maximized(win):
    return {atom("_NET_WM_STATE_MAXIMIZED_VERT"), atom("_NET_WM_STATE_MAXIMIZED_HORZ")} <= set(get(win, "_NET_WM_STATE"))


def maximize(win, on):
    send(win, "_NET_WM_STATE", int(on), atom("_NET_WM_STATE_MAXIMIZED_VERT"), atom("_NET_WM_STATE_MAXIMIZED_HORZ"), 2)


def put_at(win, x, y, w, h):
    """The whole window, with its title bar, exactly there."""
    left, right, top, bottom = (get(win, "_NET_FRAME_EXTENTS") + [0] * 4)[:4]
    send(win, "_NET_MOVERESIZE_WINDOW", 1 | 15 << 8 | 2 << 12, x, y, w - left - right, h - top - bottom)


def screens():
    try:
        xin = ctypes.CDLL("libXinerama.so.1")
        xin.XineramaQueryScreens.restype, xin.XineramaQueryScreens.argtypes = P(Screen), [ptr, P(cint)]
        n = cint()
        got = xin.XineramaQueryScreens(D, n)
        return [(s.x, s.y, s.w, s.h) for s in got[:n.value]]
    except (OSError, AttributeError):
        return []


ALL = [(0, 0) + size(ROOT)]
ALL = screens() or ALL
WORK = (get(ROOT, "_NET_WORKAREA") + [0, 0, 0, 0])[:4]


def area(x, y):
    """The screen the pointer is on, without the side bar."""
    sx, sy, sw, sh = next((s for s in ALL if s[0] <= x < s[0] + s[2] and s[1] <= y < s[1] + s[3]), ALL[0])
    if WORK[2] == 0:
        return sx, sy, sw, sh
    left, top = max(sx, WORK[0]), max(sy, WORK[1])
    return left, top, min(sx + sw, WORK[0] + WORK[2]) - left, min(sy + sh, WORK[1] + WORK[3]) - top


def spot(x, y, near):
    """Where a window let go of here belongs: ("full" or "part", x, y, w, h),
    or None for anywhere else."""
    ax, ay, aw, ah = area(x, y)
    left, right = x <= ax + near, x >= ax + aw - 1 - near
    if left or right:
        half = aw // 2
        px, pw = (ax, half) if left else (ax + half, aw - half)
        if y < ay + ah // 6:
            return "part", px, ay, pw, ah // 2
        if y > ay + ah - ah // 6:
            return "part", px, ay + ah // 2, pw, ah - ah // 2
        return "part", px, ay, pw, ah
    if y <= ay + near // 2:
        return "full", ax, ay, aw, ah
    return None


class Preview:
    """The coloured area: see-through with animations on, otherwise only its
    edge (four thin windows)."""
    def __init__(self, under):
        self.under = under
        self.soft = bool(X.XGetSelectionOwner(D, atom("_NET_WM_CM_S0")))
        self.now = None
        colour = {"blue": 0x2b6fd6, "green": 0x2e9b4f, "orange": 0xe0701c, "purple": 0x6b4bc9, "teal": 0x0f8f8a,
                  "pink": 0xc43e8a}.get(read("accent"), 0xd81e3c)
        look = Attributes(background_pixel=0xff000000 | colour, override_redirect=1)
        self.wins = [X.XCreateWindow(D, ROOT, 0, 0, 1, 1, 0, 0, 1, None, 1 << 1 | 1 << 9, ctypes.byref(look))
                     for _ in range(1 if self.soft else 4)]
        for w in self.wins:
            name = b"cherrystone-snap\0CherrySnip\0"         # picom: no shadow or animation on these
            X.XChangeProperty(D, w, atom("WM_CLASS"), 31, 8, 0, name, len(name))
            if self.soft:
                put(w, "_NET_WM_WINDOW_OPACITY", "CARDINAL", [int(0xffffffff * 0.35)])

    def show(self, where):
        if where == self.now:
            return
        self.now = where
        if where is None:
            for w in self.wins:
                X.XUnmapWindow(D, w)
        else:
            x, y, w, h = where[1:]
            t = 6
            parts = [(x, y, w, h)] if self.soft else [(x, y, w, t), (x, y + h - t, w, t), (x, y, t, h), (x + w - t, y, t, h)]
            for win, at in zip(self.wins, parts):
                X.XMoveResizeWindow(D, win, *at)
                X.XRestackWindows(D, (ulong * 2)(self.under, win), 2)      # behind the window you hold
                X.XMapWindow(D, win)
        X.XFlush(D)


def main():
    win = (get(ROOT, "_NET_ACTIVE_WINDOW") or [0])[0]
    x0, y0, down = pointer()
    # (only windows that can change size)
    if not win or not down or atom("_NET_WM_ACTION_MAXIMIZE_VERT") not in get(win, "_NET_WM_ALLOWED_ACTIONS"):
        return
    # a finger covers the edge and is less exact than a mouse: more room for it
    near = max(8, area(x0, y0)[2] // 16) if read("tablet", "off") != "off" else 8
    preview = Preview(frame(win))
    full, moved, where, x, y = maximized(win), False, None, x0, y0
    pulled = False
    while down:
        time.sleep(0.016)
        x, y, down = pointer()
        # (a finger doesn't count as a button anymore after pulling a window down)
        down = down or (pulled and moving())
        if not down:
            break
        moved = moved or abs(x - x0) > 12 or abs(y - y0) > 12
        if full:                        # Openbox doesn't move these: pull it down first
            if y - y0 > 24:
                full = False
                big = size(win)
                send(win, "_NET_WM_MOVERESIZE", x, y, 11, 1, 2)         # (it's holding on to it)
                maximize(win, False)
                for _ in range(20):                 # until it has its normal size
                    time.sleep(0.02)
                    if size(win) != big:
                        break
                w, _h = size(win)
                left, right, top, _bottom = (get(win, "_NET_FRAME_EXTENTS") + [0] * 4)[:4]
                ax, ay, aw, ah = area(x, y)
                w = min(w + left + right, aw)
                send(win, "_NET_MOVERESIZE_WINDOW", 1 | 3 << 8 | 2 << 12,
                     max(ax, min(x - w // 2, ax + aw - w)), max(ay, y - top // 2))
                send(win, "_NET_WM_MOVERESIZE", x, y, 8, 1, 2)          # and Openbox takes over
                X.XSync(D, 0)
                time.sleep(0.1)
                pulled = True
            continue
        where = spot(x, y, near) if moved else None
        preview.show(where)
    preview.show(None)
    X.XSync(D, 0)
    if not moved:
        return
    time.sleep(0.03)                    # let Openbox finish the move first
    if where and where[0] == "full":
        maximize(win, True)
    elif where:
        if not get(win, SAVED):
            put(win, SAVED, "CARDINAL", list(size(win)))
        maximize(win, False)
        put_at(win, *where[1:])
    elif get(win, SAVED) and not full:
        # pulled out of its place: its old size again, still under the pointer
        w, h = get(win, SAVED)[:2]
        X.XDeleteProperty(D, win, atom(SAVED))
        left, right, top, bottom = (get(win, "_NET_FRAME_EXTENTS") + [0] * 4)[:4]
        ax, ay, aw, _ah = area(x, y)
        wide = w + left + right
        put_at(win, max(ax, min(x - wide // 2, ax + aw - wide)), max(ay, y - top // 2), wide, h + top + bottom)
    X.XSync(D, 0)


main()
