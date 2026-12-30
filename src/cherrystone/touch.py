# Tablet mode's helpers for Cherrystone's own apps (tablet.py is the mode
# itself). In full screen mode an app calls fit() just before it shows its
# window: it then fills the screen, with bigger text and buttons, its contents
# in the middle and an arrow at the top to go back. In every other mode fit()
# does nothing, so windows are just as they always were.
# Installed as /usr/lib/cherrystone/touch.py.
import glob
import os

STATE = os.path.expanduser("~/.config/cherrystone/tablet")


def mode():
    """"off", or tablet mode's "full" (full screen) or "windows"."""
    try:
        with open(STATE) as f:
            m = f.read().strip()
    except OSError:
        return "off"
    return m if m in ("full", "windows") else "off"


def has_touchscreen():
    for path in glob.glob("/run/udev/data/c13:*"):
        try:
            with open(path, errors="replace") as f:
                if "ID_INPUT_TOUCHSCREEN=1" in f.read():
                    return True
        except OSError:
            pass
    return False


CSS = b"""
window.fit button { min-height: 44px; min-width: 44px; }
window.fit button.fitback { background: none; background-image: none; border: none; box-shadow: none;
    border-radius: 100px; min-width: 52px; min-height: 52px; padding: 0; }
window.fit button.fitback:active { background: alpha(#808080, 0.3); }
window.fit button.round { min-width: 60px; min-height: 60px; border-radius: 30px; }
window.fit button.tile { min-height: 64px; }
window.fit scale { min-height: 44px; }
window.fit scale slider { min-width: 28px; min-height: 28px; margin: -12px; }
window.fit list row { padding-top: 14px; padding-bottom: 14px; }
window.fit switch { min-width: 64px; min-height: 32px; }
window.fit switch slider { min-width: 30px; min-height: 30px; }
window.fit entry { min-height: 44px; }
window.fit check, window.fit radio { min-width: 24px; min-height: 24px; }
window.fit checkbutton, window.fit radiobutton { padding-top: 8px; padding-bottom: 8px; }
window.fit scrollbar slider { min-width: 10px; min-height: 48px; }
window.fit textview, window.fit textview text { font-size: 14pt; }
"""
BIGGER = 1.25                     # all text, in full screen mode


def text_size():
    """Everything written in the app gets bigger (sizes in pt)."""
    from gi.repository import Gtk
    s = Gtk.Settings.get_default()
    now = s.get_property("gtk-xft-dpi")
    s.set_property("gtk-xft-dpi", int((now if now > 0 else 96 * 1024) * BIGGER))


def fit(win, back=True, wide=None):
    """Make win (with its contents already added) right for the mode you're in.
    back=False: no arrow, just the bigger text and buttons, for apps that
    already fill their window. wide=BOX: its contents get the whole screen, and
    the arrow goes at the top of BOX."""
    if mode() != "full":
        return False
    from gi.repository import Gdk, Gtk
    css = Gtk.CssProvider()
    css.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 3)
    text_size()
    win.get_style_context().add_class("fit")
    if not back:
        return True
    arrow = Gtk.Button.new_from_icon_name("go-previous-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
    arrow.get_style_context().add_class("fitback")
    arrow.set_halign(Gtk.Align.START)
    arrow.set_margin_start(12)
    arrow.set_margin_top(12)
    arrow.set_tooltip_text("Back")
    # (not while a window can't be closed, like halfway through installing)
    arrow.connect("clicked", lambda *_: win.get_deletable() and win.close())
    screen = win.get_screen()
    if wide is not None:
        wide.pack_start(arrow, False, False, 0)
        wide.reorder_child(arrow, 0)
        page = win.get_child()
    else:
        inside = win.get_child()
        win.remove(inside)
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        page.pack_start(arrow, False, False, 0)
        # wider too, so there's room to tap
        width = inside.get_size_request()[0]
        if width > 0:
            inside.set_size_request(min(int(width * 1.5), screen.get_width() - 40), -1)
        inside.set_halign(Gtk.Align.CENTER)
        inside.set_valign(Gtk.Align.START)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll.add(inside)
        page.pack_start(scroll, True, True, 0)
        win.add(page)
    win.set_resizable(True)
    # its size if you go to window mode while it's open
    _, want = page.get_preferred_size()
    win.set_default_size(min(max(want.width, 640), screen.get_width() * 3 // 4),
                         min(max(want.height, 480), screen.get_height() * 3 // 4))
    win.set_role("fit")             # tells tablet.py who made it full size
    win.maximize()
    return True
