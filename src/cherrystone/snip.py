#!/usr/bin/env python3
# Cherrystone's snipping tool, opened by Print Screen (or Super+Shift+S).
# The screen freezes and dims a little so you know it's waiting, and a bar
# at the top picks what to take:
#   Part of it    drag a box (the default)
#   Window        the window under the mouse lights up; click it
#   Whole screen  taken straight away
# Esc (or the X) cancels. The picture goes to cherrystone-screenshot, which
# saves it in Pictures > Screenshots, copies it and says so.
#   cherrystone-snip [area|window]
# Installed as /usr/local/bin/cherrystone-snip-tool (cherrystone-snip runs it).
import os, re, subprocess, sys, tempfile
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gtk, Gdk, GdkX11, GLib
import cairo

Gdk.set_program_class("CherrySnip")      # picom shows it at once, no zoom-in

DIM = 0.45                                # how dark the screen gets
ACCENT = "#d81e3c"
try:                                      # the accent colour from Personalize
    for pair in open(os.path.expanduser("~/.config/cherrystone/accent-map")).read().split():
        if pair.lower().startswith("d81e3c:"):
            ACCENT = "#" + pair.split(":")[1]
except OSError:
    pass

CSS = ("""
.bar { background: #ffffff; padding: 4px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.35); }
.bar button { background: transparent; background-image: none; border: none; border-radius: 4px;
              box-shadow: none; color: #202124; padding: 8px 16px; font-size: 10.5pt; }
.bar button:hover { background: #f1f3f4; }
.bar button.on, .bar button.on:hover { background: ACCENT; color: #ffffff; }
.bar button.on label { color: #ffffff; }
.bar separator { margin: 6px 4px; background: #dadce0; min-width: 1px; }
.tip { color: #ffffff; font-size: 11pt; margin-top: 12px; }
""").replace("ACCENT", ACCENT).encode()


def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def window_rects():
    """Open windows, topmost first, as (x, y, w, h) with their title bars.
    Leaves out the shelf, the desktop and minimised windows."""
    try:
        out = subprocess.run(["xprop", "-root", "_NET_CLIENT_LIST_STACKING"],
                             capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    display = Gdk.Display.get_default()
    rects = []
    for xid in reversed(re.findall(r"0x[0-9a-fA-F]+", out)):
        try:
            info = subprocess.run(["xprop", "-id", xid, "_NET_WM_WINDOW_TYPE", "_NET_WM_STATE"],
                                  capture_output=True, text=True, timeout=2).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        if re.search(r"TYPE_(DOCK|DESKTOP|NOTIFICATION)|STATE_HIDDEN", info):
            continue
        try:
            win = GdkX11.X11Window.foreign_new_for_display(display, int(xid, 16))
        except (TypeError, GLib.Error):
            win = None
        if win is None:
            continue
        r = win.get_frame_extents()
        if r.width > 1 and r.height > 1:
            rects.append((r.x, r.y, r.width, r.height))
    return rects


class Snip(Gtk.Window):
    def __init__(self, mode):
        super().__init__(title="Screenshot")
        screen = Gdk.Screen.get_default()
        root = Gdk.get_default_root_window()
        self.sw, self.sh = root.get_width(), root.get_height()
        # freeze the screen as it is right now
        self.shot = Gdk.pixbuf_get_from_window(root, 0, 0, self.sw, self.sh)
        self.frozen = cairo.ImageSurface(cairo.FORMAT_RGB24, self.sw, self.sh)
        cr = cairo.Context(self.frozen)
        Gdk.cairo_set_source_pixbuf(cr, self.shot, 0, 0)
        cr.paint()
        self.windows = window_rects()
        self.mode = mode
        self.start = None          # where the drag began
        self.sel = None            # (x, y, w, h)
        self.dim = 0.0             # fades in

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(screen, prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 5)

        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_keep_above(True)
        self.move(0, 0)
        self.set_default_size(self.sw, self.sh)
        self.fullscreen()

        over = Gtk.Overlay()
        self.area = Gtk.DrawingArea()
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                             Gdk.EventMask.POINTER_MOTION_MASK)
        self.area.connect("draw", self.draw)
        self.area.connect("button-press-event", self.press)
        self.area.connect("motion-notify-event", self.motion)
        self.area.connect("button-release-event", self.release)
        over.add(self.area)

        # the bar, at the top in the middle
        top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        top.set_halign(Gtk.Align.CENTER)
        top.set_valign(Gtk.Align.START)
        top.set_margin_top(16)
        bar = Gtk.Box(spacing=2)
        bar.get_style_context().add_class("bar")
        self.buttons = {}
        for key, text in (("area", "Part of it"), ("window", "Window"), ("screen", "Whole screen")):
            b = Gtk.Button(label=text)
            b.set_can_focus(False)
            b.connect("clicked", lambda _b, k=key: self.pick(k))
            bar.pack_start(b, False, False, 0)
            self.buttons[key] = b
        bar.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), False, False, 0)
        close = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.BUTTON)
        close.set_can_focus(False)
        close.set_tooltip_text("Cancel (Esc)")
        close.connect("clicked", lambda _b: self.cancel())
        bar.pack_start(close, False, False, 0)
        top.pack_start(bar, False, False, 0)
        self.tip = Gtk.Label()
        self.tip.get_style_context().add_class("tip")
        self.tip.set_halign(Gtk.Align.CENTER)
        top.pack_start(self.tip, False, False, 0)
        over.add_overlay(top)
        self.top = top

        self.add(over)
        self.connect("key-press-event", self.key)
        self.pick(mode)
        self.show_all()
        GLib.timeout_add(16, self.fade_in)
        GLib.timeout_add(60, self.grab_keys)

    def grab_keys(self):
        # take the keyboard, so Esc and Enter reach us whatever had focus
        self.present()
        gw = self.get_window()
        if gw is not None:
            Gdk.Display.get_default().get_default_seat().grab(
                gw, Gdk.SeatCapabilities.KEYBOARD, False, None, None, None, None)
        return False

    # ------------------------------------------------------------ modes
    def pick(self, mode):
        if mode == "screen":
            return self.take((0, 0, self.sw, self.sh))
        self.mode = mode
        self.sel = None
        for k, b in self.buttons.items():
            ctx = b.get_style_context()
            (ctx.add_class if k == mode else ctx.remove_class)("on")
        self.tip.set_text("Drag a box around what you want" if mode == "area" else "Click a window")
        if mode == "window":
            x, y = self.pointer()
            self.sel = self.window_at(x, y)
        self.area.queue_draw()

    def pointer(self):
        seat = Gdk.Display.get_default().get_default_seat()
        _s, x, y = seat.get_pointer().get_position()
        return x, y

    def window_at(self, x, y):
        for r in self.windows:
            if r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]:
                return r
        return None

    # ------------------------------------------------------------ mouse
    def press(self, _w, e):
        if e.button == 3:
            return self.cancel()
        if e.button != 1:
            return False
        if self.mode == "area":
            self.start = (e.x, e.y)
            self.sel = (e.x, e.y, 0, 0)
            self.top.set_opacity(0.0)         # out of the way while you drag
        elif self.mode == "window" and self.sel:
            self.take(self.sel)
        return True

    def motion(self, _w, e):
        if self.mode == "area" and self.start:
            x0, y0 = self.start
            self.sel = (min(x0, e.x), min(y0, e.y), abs(e.x - x0), abs(e.y - y0))
            self.area.queue_draw()
        elif self.mode == "window":
            r = self.window_at(e.x, e.y)
            if r != self.sel:
                self.sel = r
                self.area.queue_draw()
        return True

    def release(self, _w, e):
        if self.mode != "area" or not self.start or e.button != 1:
            return False
        self.start = None
        self.top.set_opacity(1.0)
        if self.sel and self.sel[2] >= 4 and self.sel[3] >= 4:
            self.take(self.sel)
        else:                                  # just a click: start again
            self.sel = None
            self.area.queue_draw()
        return True

    def key(self, _w, e):
        if e.keyval == Gdk.KEY_Escape:
            self.cancel()
        elif e.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and self.mode == "window" and self.sel:
            self.take(self.sel)
        return True

    # ------------------------------------------------------------ drawing
    def fade_in(self):
        self.dim = min(DIM, self.dim + DIM / 8)
        self.area.queue_draw()
        return self.dim < DIM

    def draw(self, _w, cr):
        cr.set_source_surface(self.frozen, 0, 0)
        cr.paint()
        # the see-through black, with a hole where your picture will be
        cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        cr.rectangle(0, 0, self.sw, self.sh)
        if self.sel and self.sel[2] > 0 and self.sel[3] > 0:
            cr.rectangle(*self.sel)
        cr.set_source_rgba(0, 0, 0, self.dim)
        cr.fill()
        if self.sel and self.sel[2] > 0 and self.sel[3] > 0:
            x, y, w, h = self.sel
            cr.set_line_width(2)
            cr.set_source_rgb(*rgb(ACCENT))
            cr.rectangle(x + 1, y + 1, w - 2, h - 2)
            cr.stroke()
            if self.mode == "area" and self.start:
                self.size_label(cr, x, y, w, h)
        return False

    def size_label(self, cr, x, y, w, h):
        text = "%d × %d" % (w, h)
        cr.select_font_face("Cantarell")
        cr.set_font_size(12)
        e = cr.text_extents(text)
        bx = min(x, self.sw - e.width - 16)
        by = y + h + 6 if y + h + 30 < self.sh else y - 26
        cr.rectangle(bx, by, e.width + 16, 22)
        cr.set_source_rgb(*rgb(ACCENT))
        cr.fill()
        cr.move_to(bx + 8 - e.x_bearing, by + 15)
        cr.set_source_rgb(1, 1, 1)
        cr.show_text(text)

    # ------------------------------------------------------------ done
    def take(self, r):
        x, y, w, h = (int(round(v)) for v in r)
        x, y = max(0, x), max(0, y)
        w, h = min(w, self.sw - x), min(h, self.sh - y)
        if w < 1 or h < 1:
            return
        fd, path = tempfile.mkstemp(prefix="cherrystone-snip-", suffix=".png")
        os.close(fd)
        try:
            self.shot.new_subpixbuf(x, y, w, h).savev(path, "png", [], [])
        except GLib.Error:
            os.remove(path)
            return self.cancel()
        self.hide()
        subprocess.Popen(["cherrystone-screenshot", "done", path], start_new_session=True)
        Gtk.main_quit()

    def cancel(self):
        Gtk.main_quit()
        return True


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("area", "window") else "area"
    # only one at a time: pressing Print Screen again does nothing
    try:
        lock = open("/tmp/cherrystone-snip.%d" % os.getuid(), "w")
        import fcntl
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return
    Snip(mode)
    Gtk.main()


if __name__ == "__main__":
    main()
