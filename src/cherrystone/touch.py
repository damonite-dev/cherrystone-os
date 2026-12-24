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
window.fit { font-size: 12.5pt; }
window.fit button { min-height: 40px; min-width: 40px; }
window.fit button.tile { min-height: 56px; }
window.fit button.tile label { font-size: 14pt; }
window.fit button.fitback { background: none; background-image: none; border: none; box-shadow: none;
    border-radius: 100px; min-width: 48px; min-height: 48px; padding: 0; }
window.fit scale slider { min-width: 26px; min-height: 26px; margin: -11px; }
window.fit list row { padding-top: 12px; padding-bottom: 12px; }
window.fit switch { min-width: 60px; min-height: 28px; }
window.fit switch slider { min-width: 26px; min-height: 26px; }
window.fit entry { min-height: 40px; }
window.fit textview { font-size: 15pt; }
window.fit textview text { font-size: 15pt; }
window.fit.calc button { font-size: 24pt; }
window.fit.calc .screen { font-size: 44pt; }
"""


def fit(win, fill=False, back=True):
    """Make win (with its contents already added) right for the mode you're in.
    fill: the contents stretch over the whole screen (the Calculator's keys)
    instead of staying in the middle. back=False: no arrow, just the bigger
    text and buttons, for apps that already fill their window."""
    if mode() != "full":
        return False
    from gi.repository import Gdk, Gtk
    css = Gtk.CssProvider()
    css.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 3)
    win.get_style_context().add_class("fit")
    if not back:
        return True
    inside = win.get_child()
    win.remove(inside)
    page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    arrow = Gtk.Button.new_from_icon_name("go-previous-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
    arrow.get_style_context().add_class("fitback")
    arrow.set_halign(Gtk.Align.START)
    arrow.set_margin_start(12)
    arrow.set_margin_top(12)
    arrow.set_tooltip_text("Back")
    # (not while a window can't be closed, like halfway through installing)
    arrow.connect("clicked", lambda *_: win.get_deletable() and win.close())
    page.pack_start(arrow, False, False, 0)
    if fill:
        page.pack_start(inside, True, True, 0)
    else:
        inside.set_halign(Gtk.Align.CENTER)
        inside.set_valign(Gtk.Align.START)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll.add(inside)
        page.pack_start(scroll, True, True, 0)
    win.add(page)
    win.set_resizable(True)
    # its size if you go to window mode while it's open
    screen, (_, want) = win.get_screen(), page.get_preferred_size()
    win.set_default_size(min(max(want.width, 640), screen.get_width() * 3 // 4),
                         min(max(want.height, 480), screen.get_height() * 3 // 4))
    win.set_role("fit")             # tells tablet.py who made it full size
    win.maximize()
    return True
