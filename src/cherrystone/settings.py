#!/usr/bin/env python3
# Cherrystone Settings and quick settings, in the same look as the sign-in screen.
#   cherrystone-settings            Settings
#   cherrystone-settings advanced   the rarely needed things
#   cherrystone-settings quick      quick settings, above the clock (click the clock)
import os, re, sys, json, signal, subprocess, threading, time
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

sys.path.insert(0, "/usr/lib/cherrystone")
import clockstyle
import touch

GUEST = os.environ.get("USER") == "guest"

CSS = b"""
window.cherry { background: #ffffff; }
window.floating { border-radius: 8px; }
.title { font-size: 21pt; font-weight: 300; color: #202124; }
.clock { font-size: 25.5pt; font-weight: 300; color: #202124; }
.sub { color: #5f6368; }
.small { font-size: 8.5pt; color: #3c4043; }
button.tile { background: none; background-image: none; border: none; border-radius: 4px;
              padding: 6px 10px; box-shadow: none; }
button.tile label, .line label { color: #202124; }
button.tile:hover { background: #f8eef0; }
button.tile .name, .line .name { font-size: 11.5pt; }
button.tile .what, .line .what { font-size: 9pt; color: #5f6368; }
list.kinds { background: #f1f3f4; }
list.kinds row { padding: 11px 14px; border-radius: 4px; margin: 0 8px 2px; color: #202124;
              transition: background-color 150ms ease-out; }
list.kinds row label { font-size: 11pt; }
list.kinds row:hover { background: #fde4e8; }
list.kinds row:selected { background: #d81e3c; color: #ffffff; }
.side { background: #f1f3f4; }
button.round { background: #f1f3f4; background-image: none; border: none; border-radius: 24px;
               min-width: 46px; min-height: 46px; padding: 0; box-shadow: none; }
button.round:hover { background: #fde4e8; }
button.round.on { background: #d81e3c; }
button.round.on image { color: #ffffff; }
button.link { background: none; background-image: none; border: none; box-shadow: none;
              color: #d81e3c; padding: 4px 8px; }
scale trough, scale highlight { min-height: 4px; border: none; border-radius: 100px; }
scale highlight { background: #d81e3c; }
scale slider { background: #d81e3c; background-image: none; border: none; border-radius: 100px;
               min-width: 16px; min-height: 16px; margin: -6px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.24); }
button { transition: background-color 150ms ease-out, color 150ms ease-out; }
button.tile:active, button.round:active { background: #f9c9d2; }
button.round.on:active { background: #b3122f; }
.note { background: #f1f3f4; border-radius: 8px; padding: 8px 12px; margin: 1px 3px 4px;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.24); }
.note .app { font-size: 8.5pt; color: #5f6368; }
.note .what { font-weight: bold; color: #202124; }
.note .body { color: #3c4043; }
.head { font-weight: bold; color: #202124; }
"""


def run(cmd):
    subprocess.Popen(cmd, shell=True, start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def out(cmd):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return ""


def icon(names, size):
    theme = Gtk.IconTheme.get_default()
    names = names.split()
    pick = next((n for n in names if theme.has_icon(n)), names[-1])
    img = Gtk.Image.new_from_icon_name(pick, Gtk.IconSize.DIALOG)
    img.set_pixel_size(size)
    return img


def tile(name, what, icons, action):
    # A row: the icon, the name, and what's in it
    b = Gtk.Button()
    b.get_style_context().add_class("tile")
    box = Gtk.Box(spacing=16)
    # Papirus's Bluetooth icon is a tall oval that fills its whole square, so
    # it's drawn smaller to look the same size as the others
    pic = icon(icons, 24 if "bluetooth" in icons else 32)
    pic.set_size_request(32, -1)
    box.pack_start(pic, False, False, 0)
    words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    words.set_valign(Gtk.Align.CENTER)
    for text, cls in ((name, "name"), (what, "what")):
        lab = Gtk.Label(label=text, xalign=0)
        lab.set_line_wrap(True)
        lab.get_style_context().add_class(cls)
        words.pack_start(lab, False, False, 0)
    b.what = lab
    box.pack_start(words, True, True, 0)
    b.add(box)
    b.set_size_request(-1, 56)
    b.connect("clicked", lambda *_: action() if callable(action) else run(action))
    return b


def styled(win, *classes):
    for c in ("cherry",) + classes:
        win.get_style_context().add_class(c)


# ------------------------------------------------------------------ Settings

def classroom():
    # Settings stays on top of other windows, so it closes and lets the
    # Classroom setup (and the Start Page Maker it opens) have the screen
    run("cherrystone-classroom setup")
    Gtk.main_quit()


def conf(name, default=""):
    try:
        with open(os.path.expanduser("~/.config/cherrystone/" + name)) as f:
            return f.read().strip() or default
    except OSError:
        return default


def switch(name, what, icons, on, flip):
    """A row like tile(), with a switch: flip(True or False) does it."""
    row = Gtk.Box(spacing=16)
    row.set_border_width(10)
    pic = icon(icons, 32)
    row.pack_start(pic, False, False, 0)
    words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    words.set_valign(Gtk.Align.CENTER)
    for text, cls in ((name, "name"), (what, "what")):
        lab = Gtk.Label(label=text, xalign=0)
        lab.set_line_wrap(True)
        lab.get_style_context().add_class(cls)
        words.pack_start(lab, False, False, 0)
    row.pack_start(words, True, True, 0)
    sw = Gtk.Switch()
    sw.set_valign(Gtk.Align.CENTER)
    sw.set_active(on)
    sw.connect("notify::active", lambda s, _p: flip(s.get_active()))
    sw.get_accessible().set_name(name)
    row.pack_end(sw, False, False, 0)
    row.get_style_context().add_class("line")
    return row


def slide(name, sc):
    """A slider with its name above it (None when there's nothing to slide)."""
    if not sc:
        return None
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.set_border_width(10)
    lab = Gtk.Label(label=name, xalign=0)
    lab.get_style_context().add_class("name")
    box.pack_start(lab, False, False, 0)
    box.pack_start(sc, False, False, 0)
    box.get_style_context().add_class("line")
    return box


def loudness():
    row = slide("Volume", volume())
    if not row:
        row = Gtk.Label(label="Cherrystone can't find a sound card in this computer.", xalign=0)
        row.set_line_wrap(True)
        row.set_margin_start(10)
        row.set_margin_bottom(10)
        row.get_style_context().add_class("sub")
    return row


def speakers():
    if not mixer():
        return None
    return tile("Test the speakers", "Says left, then right", "audio-speakers multimedia-volume-control",
                "aplay -q /usr/share/sounds/alsa/Front_Left.wav /usr/share/sounds/alsa/Front_Right.wav")


def microphone():
    now = out("amixer sget Capture")
    m = re.search(r"\[(\d+)%\]", now)
    if "Capture" not in now or not m:
        return None
    return slide("Microphone", slider("audio-input-microphone-symbolic", int(m.group(1)),
                                      lambda v: run("amixer -q sset Capture %d%% cap" % v)))


def quiet():
    return switch("Do not disturb", "Notifications wait until you turn it off",
                  "preferences-system-notifications preferences-desktop-notification", out("dunstctl is-paused") == "true",
                  lambda on: run("dunstctl set-paused %s" % ("true" if on else "false")))


def night():
    return switch("Night light", "Warmer colours for the evening",
                  "night-light redshift weather-clear-night preferences-desktop-display",
                  conf("nightlight", "off") in ("on", "auto"),
                  lambda on: run("cherrystone-nightlight %s" % ("on" if on else "off")))


def dark():
    return switch("Dark mode", "Open apps change when you open them again",
                  "preferences-desktop-theme weather-clear-night", conf("theme", "light") == "dark",
                  lambda on: run("cherrystone-theme %s" % ("dark" if on else "light")))


# The categories down the left, and what each one has. A row is its name,
# what's in it, its icon and what it opens, or a function that makes the row
# (a switch or a slider; None when this computer doesn't have it).
KINDS = [
    ("Connections", "preferences-system-network network-wireless", [
        ("Wi-Fi", "Pick a network", "network-wireless preferences-system-network", "cherrystone-wifi"),
        ("Bluetooth", "Headphones, mice and keyboards", "preferences-system-bluetooth bluetooth", "cherrystone-bluetooth"),
        ("USB drives", "Open them, or remove them safely", "drive-removable-media", "cherrystone-ui usb"),
        ("Phone transfer", "Send files to and from your phone", "phone", "cherrystone-phone"),
        ("Wired and VPN", "Cables, VPN and network addresses", "preferences-system-network network-wired",
         "nm-connection-editor"),
    ]),
    ("Display", "preferences-desktop-display video-display", [
        lambda: slide("Brightness", brightness()),
        night,
        ("Screen", "Size, resolution, animations and a second screen", "preferences-desktop-display video-display",
         "cherrystone-display"),
    ]),
    ("Sound and notifications", "preferences-desktop-sound multimedia-volume-control audio-volume-high", [
        loudness, microphone, speakers, quiet,
    ]),
    ("Personalize", "preferences-desktop-wallpaper preferences-desktop-background image-x-generic", [
        dark,
        ("Colour and wallpaper", "The accent colour and the picture behind everything",
         "preferences-desktop-wallpaper preferences-desktop-background image-x-generic", "cherrystone-wallpaper"),
    ]),
    ("Account", "preferences-desktop-user user-info avatar-default", [
        ("Name and picture", "Shown when you sign in", "preferences-desktop-user user-info avatar-default",
         "cherrystone-profile"),
        ("Password", "For signing in and the lock screen",
         "preferences-desktop-user-password dialog-password system-lock-screen", "cherrystone-lockpass"),
    ]),
    ("Browser", "web-browser firefox", [
        ("Browser", "Firefox or Badwolf", "web-browser firefox", "cherrystone-ui browser"),
        ("Home page", "The tiles on it", "user-home web-browser", "cherrystone-tiles"),
    ]),
    ("Keyboard and touch", "preferences-desktop-keyboard input-keyboard", [
        ("Keyboard", "The layout", "preferences-desktop-keyboard input-keyboard", "cherrystone-welcome --settings keyboard"),
        ("Shortcuts", "What the keys do", "preferences-desktop-keyboard-shortcuts input-keyboard", "cherrystone-shortcuts"),
        ("Touchpad", "Tapping and scrolling", "input-touchpad preferences-desktop-peripherals", "cherrystone-touchpad"),
        ("Tablet mode", "For using it with your fingers", "input-tablet preferences-desktop-peripherals",
         "cherrystone-ui tablet"),
    ]),
    ("System", "computer video-display", [
        ("Updates", "Get the newest Cherrystone", "system-software-update software-update-available", "cherrystone-update"),
        ("Date and time", "Time zone and the 12 or 24-hour clock", "preferences-system-time clock",
         "cherrystone-welcome --settings time"),
        ("Battery and memory", "Battery saver and sleeping tabs", "preferences-system-power battery", "cherrystone-battery"),
        ("About", "The version and what's inside", "help-about dialog-information", "cherrystone-about"),
    ]),
    ("Backup and reset", "drive-removable-media", [
        ("Backup", "Copy your files to a USB stick", "drive-removable-media", "cherrystone-backup-app"),
        ("Save my stuff", "Keep your files when you run it from a stick", "document-save drive-removable-media",
         "cherrystone-save"),
        ("Reset", "Erase everything and start over", "edit-clear-all edit-clear", "cherrystone-reset"),
    ]),
    ("Advanced", "preferences-system applications-system", [
        ("Advanced tools", "Terminal and Task Manager", "utilities-terminal", "cherrystone-linuxapps"),
        ("Classroom mode", "For computers a lot of people share", "applications-education preferences-system", classroom),
    ]),
]
# Running from the USB stick: Install comes first (it's how you keep Cherrystone)
LIVE = "cherrystone.live" in open("/proc/cmdline").read().split() if os.path.exists("/proc/cmdline") else False
if LIVE:
    next(k for k in KINDS if k[0] == "System")[2].insert(
        0, ("Install", "Put Cherrystone on this computer", "system-software-install drive-harddisk", "cherrystone-installer"))
if GUEST:
    # Classroom/Library mode: staff change it from here, with the PIN
    fine = {"Wi-Fi", "Bluetooth", "USB drives", "Screen", "Battery and memory", "Touchpad", "Tablet mode", "About"} | \
        ({"Classroom mode"} if os.environ.get("CHERRYSTONE_CLASSROOM") else set())
    KINDS = [(k, i, [x for x in items if x != dark and (callable(x) or x[0] in fine)]) for k, i, items in KINDS]
    KINDS = [k for k in KINDS if k[2]]


def settings(start):
    full = touch.mode() == "full"
    win = Gtk.Window(title="Settings")
    win.set_icon_name("preferences-system")
    win.set_position(Gtk.WindowPosition.CENTER)
    styled(win)
    win.connect("destroy", Gtk.main_quit)
    win.connect("key-press-event", lambda w, e: e.keyval == Gdk.KEY_Escape and w.destroy())
    area = Gdk.Display.get_default()
    area = (area.get_primary_monitor() or area.get_monitor(0)).get_workarea()
    win.set_default_size(min(860, area.width - 40), min(620, area.height - 60))

    stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=120)
    kinds = Gtk.ListBox()
    kinds.get_style_context().add_class("kinds")
    side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    side.get_style_context().add_class("side")
    side.set_size_request(min(330 if full else 250, area.width * 2 // 5), -1)
    title = Gtk.Label(label="settings", xalign=0)
    title.get_style_context().add_class("title")
    title.set_margin_start(20)
    title.set_margin_top(4 if full else 16)
    side.pack_start(title, False, False, 0)
    rows = Gtk.ScrolledWindow()
    rows.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    rows.add(kinds)
    side.pack_start(rows, True, True, 0)

    for name, icons, items in KINDS:
        row = Gtk.ListBoxRow()
        line = Gtk.Box(spacing=12)
        line.pack_start(icon(icons, 24), False, False, 0)
        line.pack_start(Gtk.Label(label=name, xalign=0), True, True, 0)
        row.add(line)
        row.name = name
        kinds.add(row)

        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        page.set_border_width(20)
        head = Gtk.Label(label=name, xalign=0)
        head.get_style_context().add_class("title")
        head.set_margin_start(10)
        head.set_margin_bottom(10)
        page.pack_start(head, False, False, 0)
        for item in items:
            b = item() if callable(item) else tile(*item)
            if not b:
                continue
            page.pack_start(b, False, False, 0)
            if not callable(item) and item[0] == "Wi-Fi":
                connected(b.what)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(page)
        stack.add_named(scroll, name)

    kinds.connect("row-selected", lambda _l, row: row and stack.set_visible_child_name(row.name))
    both = Gtk.Box()
    both.pack_start(side, False, False, 0)
    both.pack_start(stack, True, True, 0)
    win.add(both)
    touch.fit(win, wide=side)                      # tablet mode: fills the screen
    win.show_all()
    want = "Advanced" if start == "advanced" else KINDS[0][0]
    kinds.select_row(next((r for r in kinds.get_children() if r.name == want), kinds.get_row_at_index(0)))
    kinds.get_selected_row().grab_focus()


def connected(what):
    """The network you're on, under Wi-Fi. (Asking takes a moment.)"""
    def ask():
        name, on = network()
        if on:
            GLib.idle_add(what.set_text, "Plugged in with a cable" if name == "Wired" else "Connected to " + name)
    threading.Thread(target=ask, daemon=True).start()


# ------------------------------------------------------------ Quick settings

def mixer():
    for ctl in ("Master", "PCM"):
        if subprocess.run(["amixer", "sget", ctl], capture_output=True).returncode == 0:
            return ctl
    return None


def network():
    ssid = out("nmcli -t -f active,ssid dev wifi | awk -F: '$1 == \"yes\" { print $2; exit }'")
    if ssid:
        return ssid, True
    if "ethernet:connected" in out("nmcli -t -f type,state dev"):
        return "Wired", True
    return "Wi-Fi", False


def battery():
    for b in sorted(os.listdir("/sys/class/power_supply")) if os.path.isdir("/sys/class/power_supply") else []:
        p = os.path.join("/sys/class/power_supply", b)
        if b.startswith("BAT") and os.path.exists(p + "/capacity"):
            cap = open(p + "/capacity").read().strip()
            st = open(p + "/status").read().strip() if os.path.exists(p + "/status") else ""
            return cap + "%" + (" · charging" if st == "Charging" else "")
    return None


def slider(icons, value, on_change):
    row = Gtk.Box(spacing=10)
    row.pack_start(icon(icons, 22), False, False, 0)
    sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
    sc.set_draw_value(False)
    sc.set_value(value)
    pending = {}

    def changed(s):
        if "id" in pending:
            GLib.source_remove(pending["id"])

        def apply():
            pending.pop("id", None)
            on_change(int(s.get_value()))
            return False
        pending["id"] = GLib.timeout_add(120, apply)
    sc.connect("value-changed", changed)
    row.pack_start(sc, True, True, 0)
    return row


def volume():
    """The volume slider, or None without a sound card."""
    ctl = mixer()
    if not ctl:
        return None
    m = re.search(r"\[(\d+)%\]", out("amixer sget %s" % ctl))
    return slider("audio-volume-high-symbolic", int(m.group(1)) if m else 50,
                  lambda v: run("amixer -q sset %s %d%% unmute" % (ctl, v)))


def brightness():
    """The brightness slider, or None when the screen can't change it."""
    most = out("brightnessctl -c backlight max")
    if not most.isdigit() or int(most) <= 0:
        return None
    now = out("brightnessctl -c backlight get")
    return slider("display-brightness-symbolic", int(now) * 100 // int(most) if now.isdigit() else 100,
                  lambda v: run("doas /usr/bin/brightnessctl -c backlight -q set %d%%" % max(v, 5)))


def round_button(label, icons, action, on=False, close=None):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    b = Gtk.Button()
    b.get_style_context().add_class("round")
    if on:
        b.get_style_context().add_class("on")
    b.add(icon(icons, 20))
    b.set_halign(Gtk.Align.CENTER)
    b.set_tooltip_text(label)

    def go(*_):
        if close:
            close()
        action() if callable(action) else run(action)
    b.connect("clicked", go)
    box.pack_start(b, False, False, 0)
    lab = Gtk.Label(label=label)
    lab.get_style_context().add_class("small")
    lab.set_line_wrap(True)   # "Battery saver" on two lines rather than cut off
    lab.set_justify(Gtk.Justification.CENTER)
    lab.set_max_width_chars(10)
    box.pack_start(lab, False, False, 0)
    return box


def quick():
    pidf = "/tmp/cherrystone-quick.%d" % os.getuid()
    try:  # clicking the clock again closes it
        os.kill(int(open(pidf).read()), signal.SIGTERM)
        os.remove(pidf)
        return False
    except Exception:
        pass
    open(pidf, "w").write(str(os.getpid()))

    win = Gtk.Window(title="Quick settings")
    win.set_wmclass("CherryQuick", "CherryQuick")
    screen = win.get_screen()
    if screen.is_composited() and screen.get_rgba_visual():   # round corners need see-through ones
        win.set_visual(screen.get_rgba_visual())
        win.get_style_context().add_class("floating")
    win.set_decorated(False)
    win.set_skip_taskbar_hint(True)
    win.set_keep_above(True)
    win.set_resizable(False)
    styled(win, "pop")

    def close(*_):
        try:
            os.remove(pidf)
        except Exception:
            pass
        Gtk.main_quit()
    win.connect("destroy", close)
    win.connect("focus-out-event", lambda *_: win.destroy())
    win.connect("key-press-event", lambda w, e: e.keyval == Gdk.KEY_Escape and w.destroy())
    shut = win.destroy

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    box.set_border_width(18)
    box.set_size_request(460 if touch.mode() == "full" else 340, -1)

    top = Gtk.Box(spacing=8)
    left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    c = Gtk.Label(label=clockstyle.hm(), xalign=0)
    c.get_style_context().add_class("clock")
    d = Gtk.Label(label=time.strftime("%A %-d %B"), xalign=0)
    d.get_style_context().add_class("sub")
    left.pack_start(c, False, False, 0)
    left.pack_start(d, False, False, 0)
    top.pack_start(left, True, True, 0)
    bat = battery()
    if bat:
        bl = Gtk.Label(label=bat)
        bl.get_style_context().add_class("sub")
        top.pack_end(bl, False, False, 0)
        top.pack_end(icon("battery-good-symbolic battery-full-symbolic", 18), False, False, 0)
    box.pack_start(top, False, False, 0)

    # Notifications: the latest three, newest first (the rest: See all)
    try:
        notes = json.loads(out("dunstctl history"))["data"][0]
    except Exception:
        notes = []
    notes = [n for n in notes if n.get("appname", {}).get("data") != "osd"]
    nbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    head = Gtk.Box(spacing=4)
    hl = Gtk.Label(label="Notifications", xalign=0)
    hl.get_style_context().add_class("head")
    head.pack_start(hl, True, True, 0)
    if len(notes) > 3:
        more = Gtk.Button(label="See all %d" % len(notes))
        more.get_style_context().add_class("link")
        more.connect("clicked", lambda *_: (run("cherrystone-notifications"), shut()))
        head.pack_end(more, False, False, 0)
    if notes:
        clear = Gtk.Button(label="Clear all")
        clear.get_style_context().add_class("link")

        def clear_all(*_):
            run("dunstctl history-clear")
            for c in nbox.get_children()[1:]:
                nbox.remove(c)
            nothing = Gtk.Label(label="No notifications", xalign=0)
            nothing.get_style_context().add_class("sub")
            nbox.pack_start(nothing, False, False, 0)
            nothing.show()
            clear.hide()
            if len(notes) > 3:
                more.hide()
            win.resize(1, 1)                   # shrink, then stay next to the side bar
            GLib.idle_add(place)
        clear.connect("clicked", clear_all)
        head.pack_end(clear, False, False, 0)
    nbox.pack_start(head, False, False, 0)
    if not notes:
        nothing = Gtk.Label(label="No notifications", xalign=0)
        nothing.get_style_context().add_class("sub")
        nbox.pack_start(nothing, False, False, 0)
    for n in notes[:3]:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        card.get_style_context().add_class("note")
        for text, cls in ((n.get("appname", {}).get("data", ""), "app"),
                          (n.get("summary", {}).get("data", ""), "what"),
                          (re.sub(r"<[^>]*>", "", n.get("body", {}).get("data", "")).strip(), "body")):
            if text:
                lab = Gtk.Label(label=text, xalign=0)
                lab.set_line_wrap(True)
                lab.set_max_width_chars(40)
                lab.set_lines(2)
                lab.set_ellipsize(3)           # Pango.EllipsizeMode.END
                lab.get_style_context().add_class(cls)
                card.pack_start(lab, False, False, 0)
        nbox.pack_start(card, False, False, 0)
    box.pack_start(nbox, False, False, 0)
    box.pack_start(Gtk.Separator(), False, False, 0)

    net, connected = network()
    paused = out("dunstctl is-paused") == "true"

    def toggle_dnd():
        run("dunstctl set-paused toggle")
    row = Gtk.Grid(column_spacing=8, row_spacing=10, column_homogeneous=True)
    warm = out("cherrystone-nightlight status") == "on"
    saver = out("cherrystone-batterysaver status") == "on"
    for i, w in enumerate([
        round_button(net, "network-wired-symbolic" if net == "Wired" else "network-wireless-signal-excellent-symbolic" if connected
                     else "network-wireless-offline-symbolic", "cherrystone-wifi", connected, shut),
        round_button("Bluetooth", "bluetooth-active-symbolic", "cherrystone-bluetooth", False, shut),
        round_button("Do not disturb" if paused else "Notifications",
                     "notifications-disabled-symbolic" if paused else "preferences-system-notifications-symbolic",
                     "cherrystone-notifications", paused, shut),
    ] + ([round_button("Battery saver", "battery-caution-symbolic battery-low-symbolic",
                       "cherrystone-batterysaver toggle", saver, shut)] if bat else []) + (
        # on a touchscreen, or once tablet mode is on: a way in, and a way back to full screen
        [round_button("Full screen", "view-fullscreen-symbolic", "cherrystone-tablet full", False, shut)]
        if touch.mode() == "windows" else
        [round_button("Tablet mode", "input-tablet-symbolic", "cherrystone-tablet full", False, shut)]
        if touch.mode() == "off" and touch.has_touchscreen() else []) + [
        round_button("Night light", "night-light-symbolic weather-clear-night-symbolic", "cherrystone-nightlight toggle",
                     warm, shut),
        round_button("Settings", "emblem-system-symbolic", "cherrystone-settings", False, shut),
    ]):
        row.attach(w, i % 4, i // 4, 1, 1)
    box.pack_start(row, False, False, 0)

    for sc in (volume(), brightness()):
        if sc:
            box.pack_start(sc, False, False, 0)

    sep = Gtk.Separator()
    box.pack_start(sep, False, False, 0)
    bottom = Gtk.Grid(column_spacing=8, column_homogeneous=True)
    for i, w in enumerate([
        round_button("Lock", "system-lock-screen-symbolic", "cherrystone-lock", False, shut),
        round_button("Sign out", "system-log-out-symbolic", "openbox --exit", False, shut),
        round_button("Restart", "system-reboot-symbolic", "cherrystone-power restart", False, shut),
        round_button("Shut down", "system-shutdown-symbolic", "cherrystone-power off", False, shut),
    ]):
        if GUEST and i == 0:
            continue
        bottom.attach(w, i, 0, 1, 1)
    box.pack_start(bottom, False, False, 0)

    def place():
        w, h = win.get_size()
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        g = mon.get_geometry()
        try:
            bar = int(60 * float(os.environ.get("CHERRYSTONE_SCALE", "1")) + 0.5)
        except ValueError:
            bar = 60
        gap = bar * 8 // 60                       # a small gap, so it floats like a card
        if touch.mode() == "full":                # (no side bar there)
            bar = 0
        win.move(g.x + bar + gap, g.y + g.height - h - gap)   # next to the side bar
        return False

    win.add(box)
    touch.fit(win, back=False)
    win.show_all()
    place()
    win.present()
    return True


# Dark mode (Settings > Personalize): the same colour swap as the rest of Cherrystone
_DARK = [('#f8eef0', '#26262a'), ('#ffffff', '#18181a'), ('#f8f9fa', '#1e1e21'), ('#f1f3f4', '#26262a'), ('#e8eaed', '#303035'), ('#dadce0', '#3c3c42'), ('#d7d9dc', '#303035'), ('#c4c7cc', '#3c3c42'), ('#fde4e8', '#4a1a26'), ('#fbe3e8', '#4a1a26'), ('#f9c9d2', '#5c1f2e'), ('#202124', '#ececef'), ('#3c4043', '#c8c8cc'), ('#5f6368', '#a0a0a6'), ('#80868b', '#8a8a90'), ('#9aa0a6', '#76767c'), ('#bdc1c6', '#5a5a60')]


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


if __name__ == "__main__":
    prov = Gtk.CssProvider()
    try:
        prov.load_from_data(_accent(_darken(CSS)))
    except OSError:
        prov.load_from_data(_accent(CSS))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                             Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "quick":
        if not quick():
            sys.exit(0)
    else:
        settings(arg)
    Gtk.main()
