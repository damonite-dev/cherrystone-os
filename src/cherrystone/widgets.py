#!/usr/bin/env python3
# Desktop widgets: flat tiles down the right of the desktop, behind your
# windows. Drag one to put it anywhere (a note by its NOTE label); right-click
# > Put widgets back lines them up on the right again. You pick which ones: clock, weather, notes, battery, calendar and
# links to any website (with your own name and colour).
#
#   cherrystone-widgets          show them (started at sign-in)
#   cherrystone-widgets toggle   on/off (right-click the desktop > Widgets on/off)
#   cherrystone-widgets add      choose a widget to add (also: right-click a widget)
#
# On or off is kept in ~/.config/cherrystone/widgets ("on"/"off"). Until you
# choose, they're on, except on old computers (CHERRYSTONE_OLD_PC), where
# every bit of memory counts. Which widgets, in order:
# ~/.config/cherrystone/widgets.json. Installed as /usr/local/bin/cherrystone-widgets.
import calendar
import json
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request

CONF = os.path.expanduser("~/.config/cherrystone")
STATE = os.path.join(CONF, "widgets")
LIST = os.path.join(CONF, "widgets.json")
NOTE = os.path.join(CONF, "sticky-note")          # the first note (older versions had one)
CACHE = os.path.expanduser("~/.cache/cherrystone/weather.json")
PID = "/tmp/cherrystone-widgets-%d.pid" % os.getuid()
W = 286          # the same width as the home page's live tiles
GAP = 6
DEFAULT = [{"type": "clock"}, {"type": "weather"}, {"type": "note", "id": 1}]
COLOURS = ["#d81e3c", "#2b6fd6", "#2e9b4f", "#e0701c", "#6b4bc9", "#0f8f8a", "#c43e8a", "#5f6368"]


def running():
    try:
        pid = int(open(PID).read().strip())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


def load():
    try:
        items = json.load(open(LIST))
        if isinstance(items, list):
            return [i for i in items if isinstance(i, dict) and i.get("type") in KINDS]
    except (OSError, ValueError):
        pass
    return [dict(i) for i in DEFAULT]


def store(items):
    os.makedirs(CONF, exist_ok=True)
    with open(LIST + ".new", "w") as fh:
        json.dump(items, fh, indent=1)
    os.replace(LIST + ".new", LIST)


def refresh():
    # tell the running widgets to rebuild from the list, or start them
    pid = running()
    if pid:
        os.kill(pid, signal.SIGUSR1)
    else:
        os.makedirs(CONF, exist_ok=True)
        open(STATE, "w").write("on\n")
        subprocess.Popen([sys.argv[0]], start_new_session=True)


def toggle():
    os.makedirs(CONF, exist_ok=True)
    pid = running()
    if pid:
        open(STATE, "w").write("off\n")
        os.kill(pid, signal.SIGTERM)
    else:
        open(STATE, "w").write("on\n")
        subprocess.Popen([sys.argv[0]], start_new_session=True)
    sys.exit(0)


KINDS = {"clock": "Clock", "weather": "Weather", "note": "Note", "battery": "Battery",
         "calendar": "Calendar", "link": "Website link"}

if len(sys.argv) > 1 and sys.argv[1] == "toggle":
    toggle()

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

try:                                       # Personalize > Accent colour
    sys.path.insert(0, "/usr/lib/cherrystone")
    from accent import accent as _accent
except Exception:
    def _accent(css):
        return css

css = Gtk.CssProvider()
css.load_from_data(_accent(b"""
window.wg { color: #ffffff; }
window.clock { background: #d81e3c; }
window.weather { background: #2b6fd6; }
window.battery { background: #2e9b4f; }
window.calendar { background: #ffffff; color: #202124; }
window.note { background: #fff1a8; color: #3c3a2a; }
.wg .big { font-size: 34.5pt; font-weight: 300; }
.wg .mid { font-size: 22.5pt; font-weight: 300; }
.wg .glyph { font-size: 28.5pt; }
.wg .line { font-size: 10.5pt; }
.wg .small { font-size: 9pt; opacity: 0.85; }
.calendar .day { font-size: 9pt; min-width: 32px; min-height: 20px; }
.calendar .head { font-size: 8pt; opacity: 0.6; }
.calendar .today { background: #d81e3c; color: #ffffff; }
.calendar .other { opacity: 0.3; }
.note .head { font-size: 9pt; opacity: 0.7; }
.note textview, .note textview text { background: #fff1a8; color: #3c3a2a; font-size: 10.5pt; }
.pick button { border-radius: 4px; padding: 10px 14px; }
"""))
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css,
                                         Gtk.STYLE_PROVIDER_PRIORITY_USER + 2)


def label(text, cls, xalign=0.0):
    lb = Gtk.Label(label=text)
    lb.set_xalign(xalign)
    lb.get_style_context().add_class(cls)
    return lb


def browse(url):
    subprocess.Popen(["cherrystone-browser", url], start_new_session=True)


# your time zone's city (for the weather) and whether it's in the US
# (12-hour clock and Fahrenheit)
tz = ""
try:
    tz = "".join(c for c in open("/etc/timezone").read().strip() if c.isalnum() or c in "_/+-")
except OSError:
    pass
city = tz.split("/")[-1].replace("_", " ")
US = tz.startswith(("America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles",
                    "America/Phoenix", "America/Anchorage", "America/Detroit", "America/Boise",
                    "America/Indiana", "America/Kentucky", "America/North_Dakota", "Pacific/Honolulu"))


# ------------------------------------------------------------- choosing
def ask_link(parent=None):
    # name and address for a link tile; returns (name, url) or None
    d = Gtk.Dialog(title="Website link", transient_for=parent, modal=True)
    d.add_button("Cancel", Gtk.ResponseType.CANCEL)
    ok = d.add_button("Add", Gtk.ResponseType.OK)
    ok.get_style_context().add_class("suggested-action")
    d.set_default_response(Gtk.ResponseType.OK)
    box = d.get_content_area()
    box.set_spacing(8)
    box.set_border_width(16)
    name, url = Gtk.Entry(), Gtk.Entry()
    name.set_placeholder_text("Name, like News")
    url.set_placeholder_text("Address, like bbc.com/news")
    url.set_activates_default(True)
    for w in (label("Name", "line"), name, label("Address", "line"), url):
        box.pack_start(w, False, False, 0)
    d.show_all()
    r = d.run()
    n, u = name.get_text().strip(), url.get_text().strip()
    d.destroy()
    if r != Gtk.ResponseType.OK or not u:
        return None
    if "://" not in u:
        u = "https://" + u
    if not n:
        n = urllib.parse.urlparse(u).netloc.replace("www.", "").split(".")[0].title() or "Link"
    return n[:24], u


def add_widget(kind, parent=None):
    items = load()
    item = {"type": kind}
    if kind == "note":
        used = [i.get("id", 1) for i in items if i["type"] == "note"]
        item["id"] = next(n for n in range(1, 100) if n not in used)
    elif kind == "link":
        got = ask_link(parent)
        if not got:
            return
        item["name"], item["url"] = got
        item["colour"] = COLOURS[sum(1 for i in items if i["type"] == "link") % len(COLOURS)]
    items.append(item)
    store(items)


def chooser():
    # cherrystone-widgets add: a small window of widget buttons
    win = Gtk.Window(title="Add a widget")
    win.set_position(Gtk.WindowPosition.CENTER)
    win.set_icon_name("cherrystone")
    win.set_resizable(False)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.set_border_width(16)
    box.get_style_context().add_class("pick")
    box.pack_start(label("Pick a widget for your desktop.", "line"), False, False, 4)
    for kind, name in KINDS.items():
        b = Gtk.Button(label=name)
        b.get_child().set_xalign(0)

        def picked(_b, k=kind):
            win.hide()
            add_widget(k, win)
            refresh()
            Gtk.main_quit()
        b.connect("clicked", picked)
        box.pack_start(b, False, False, 0)
    win.add(box)
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()
    sys.exit(0)


if len(sys.argv) > 1 and sys.argv[1] == "add":
    chooser()

if running():
    sys.exit(0)
open(PID, "w").write(str(os.getpid()))


# ------------------------------------------------------------- the tiles
windows = []        # (window, height, index) of what's on screen now
timers = []         # GLib sources to stop when rebuilding


def every(seconds, fn):
    fn()
    timers.append(GLib.timeout_add_seconds(seconds, lambda: fn() or True))


def hide_all(*_):
    try:
        open(STATE, "w").write("off\n")
    except OSError:
        pass
    Gtk.main_quit()


def remove(index):
    items = load()
    if 0 <= index < len(items):
        items.pop(index)
        store(items)
    GLib.idle_add(rebuild)


def move(index, step):
    items = load()
    j = index + step
    if 0 <= index < len(items) and 0 <= j < len(items):
        items[index], items[j] = items[j], items[index]
        store(items)
    GLib.idle_add(rebuild)


def menu_for(index):
    def menu(widget, event):
        if event.button != 3:
            return False
        m = Gtk.Menu()
        add = Gtk.MenuItem(label="Add a widget")
        sub = Gtk.Menu()
        for kind, name in KINDS.items():
            it = Gtk.MenuItem(label=name)
            it.connect("activate", lambda _i, k=kind: (add_widget(k), GLib.idle_add(rebuild)))
            sub.append(it)
        add.set_submenu(sub)
        m.append(add)
        for text, fn in (("Move up", lambda *_: move(index, -1)),
                         ("Move down", lambda *_: move(index, 1)),
                         ("Put widgets back", lambda *_: put_back()),
                         ("Remove this widget", lambda *_: remove(index))):
            it = Gtk.MenuItem(label=text)
            it.connect("activate", fn)
            m.append(it)
        m.append(Gtk.SeparatorMenuItem())
        for text, fn in (("Hide widgets", hide_all),
                         ("Personalize", lambda *_: subprocess.Popen(["cherrystone-wallpaper"]))):
            it = Gtk.MenuItem(label=text)
            it.connect("activate", fn)
            m.append(it)
        m.show_all()
        m.popup_at_pointer(event)
        widget._menu = m                   # keep it alive while it's open
        return True
    return menu


def tile(cls, height, index, typing=False):
    win = Gtk.Window()
    win.get_style_context().add_class("wg")
    win.get_style_context().add_class(cls)
    win.set_decorated(False)
    win.set_skip_taskbar_hint(True)
    win.set_skip_pager_hint(True)
    win.set_keep_below(True)
    # the desktop layer: always under your windows, even when clicked
    win.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
    win.set_accept_focus(typing)           # only notes take typing
    win.stick()
    win.set_default_size(W, height)
    win.set_size_request(W, height)
    win.connect("delete-event", lambda *_: True)
    box = Gtk.EventBox()
    box.set_visible_window(False)
    box.connect("button-press-event", menu_for(index))
    draggable(win, box, index)
    win.add(box)
    windows.append((win, height, index))
    return win, box


def draggable(win, box, index):
    """Drag a widget with the left button to move it; where you leave it is kept."""
    box.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                   Gdk.EventMask.BUTTON1_MOTION_MASK)
    drag = {"from": None, "moved": False}

    def press(_w, event):
        if event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS:
            drag["from"] = (event.x_root, event.y_root) + tuple(win.get_position())
            drag["moved"] = False
        return False

    def motion(_w, event):
        if drag["from"] is None:
            return False
        x0, y0, wx, wy = drag["from"]
        dx, dy = event.x_root - x0, event.y_root - y0
        if not drag["moved"] and abs(dx) + abs(dy) < 8:
            return False                   # a click, not a drag (yet)
        drag["moved"] = True
        win.move(int(wx + dx), int(wy + dy))
        return True

    def release(_w, event):
        if event.button != 1 or drag["from"] is None:
            return False
        drag["from"] = None
        if not drag["moved"]:
            return False                   # a plain click: links and weather open
        x, y = win.get_position()
        items = load()
        if 0 <= index < len(items):
            items[index]["x"], items[index]["y"] = int(x), int(y)
            store(items)
        return True                        # it was a drag, so don't open anything

    box.connect("button-press-event", press)
    box.connect("motion-notify-event", motion)
    box.connect("button-release-event", release)

    # the four-way arrow over a widget, so it's clear you can move it
    def realized(w):
        gw = w.get_window()
        if gw is not None:
            gw.set_cursor(Gdk.Cursor.new_from_name(gw.get_display(), "move"))
    win.connect("realize", realized)


def put_back():
    items = load()
    for it in items:
        it.pop("x", None)
        it.pop("y", None)
    store(items)
    GLib.idle_add(rebuild)


def column(margin_top=6):
    c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    c.set_margin_start(14)
    c.set_margin_end(14)
    c.set_margin_top(margin_top)
    c.set_margin_bottom(12)
    return c


def make_clock(item, index):
    win, box = tile("clock", 120, index)
    col = column()
    t, d = label("", "big"), label("", "line")
    col.pack_start(t, False, False, 0)
    col.pack_end(d, False, False, 0)
    box.add(col)

    def tick():
        now = time.localtime()
        if US:                             # 3:07 pm in the US, 15:07 elsewhere
            t.set_text("%d:%02d %s" % (now.tm_hour % 12 or 12, now.tm_min,
                                       "am" if now.tm_hour < 12 else "pm"))
        else:
            t.set_text("%d:%02d" % (now.tm_hour, now.tm_min))
        d.set_text(time.strftime("%A, %B ", now) + str(now.tm_mday))
    every(5, tick)


KIND_W = [(0, "Clear", "☀"), (2, "Partly cloudy", "⛅"), (3, "Cloudy", "☁"),
          (48, "Foggy", "☁"), (57, "Drizzle", "☂"), (67, "Rain", "☂"),
          (77, "Snow", "❄"), (82, "Showers", "☂"), (86, "Snow showers", "❄"),
          (99, "Thunderstorms", "⚡")]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "cherrystone-widgets"})
    return json.loads(urllib.request.urlopen(req, timeout=15).read().decode())


def make_weather(item, index):
    win, box = tile("weather", 120, index)
    over = Gtk.Overlay()
    col = column()
    temp, what, hilo = label("", "big"), label("Weather", "line"), label("Looking outside...", "small")
    col.pack_start(temp, False, False, 0)
    tail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    tail.pack_start(what, False, False, 0)
    tail.pack_start(hilo, False, False, 0)
    col.pack_end(tail, False, False, 0)
    glyph = label("", "glyph", 1.0)
    glyph.set_halign(Gtk.Align.END)
    glyph.set_valign(Gtk.Align.START)
    glyph.set_margin_end(14)
    glyph.set_margin_top(8)
    over.add(col)
    over.add_overlay(glyph)
    box.add(over)

    def show(w):
        k = next((k for k in KIND_W if w["code"] <= k[0]), KIND_W[2])
        temp.set_text("%d°" % round(w["temp"]))
        glyph.set_text(k[2])
        what.set_text("%s in %s" % (k[1], city))
        hilo.set_text("High %d°  Low %d°" % (round(w["hi"]), round(w["lo"])))
        return False

    def fetch():
        try:
            g = get("https://geocoding-api.open-meteo.com/v1/search?count=1&name=" + urllib.parse.quote(city))
            p = g["results"][0]
            f = get("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
                    "&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min"
                    "&forecast_days=1&timezone=auto%s"
                    % (p["latitude"], p["longitude"], "&temperature_unit=fahrenheit" if US else ""))
            w = {"at": time.time(), "tz": tz, "us": US, "temp": f["current"]["temperature_2m"],
                 "code": f["current"]["weather_code"], "hi": f["daily"]["temperature_2m_max"][0],
                 "lo": f["daily"]["temperature_2m_min"][0]}
            os.makedirs(os.path.dirname(CACHE), exist_ok=True)
            json.dump(w, open(CACHE, "w"))
            GLib.idle_add(show, w)
        except Exception:
            def offline():
                if not temp.get_text():
                    what.set_text("Weather")
                    hilo.set_text("Connect to the internet to see it")
                return False
            GLib.idle_add(offline)

    def tick():
        if not tz or tz == "UTC":
            what.set_text("Weather")
            hilo.set_text("Pick your time zone in Settings")
            return
        try:
            w = json.load(open(CACHE))
            if w.get("tz") == tz and w.get("us") == US:
                show(w)
                if time.time() - w["at"] < 30 * 60:
                    return
        except Exception:
            pass
        threading.Thread(target=fetch, daemon=True).start()
    every(10 * 60, tick)

    def click(_w, event):
        if event.button == 1 and city:
            browse("https://www.google.com/search?q=" + urllib.parse.quote("weather " + city))
    box.connect("button-release-event", click)


def make_note(item, index):
    n = item.get("id", 1)
    path = NOTE if n == 1 else "%s-%d" % (NOTE, n)
    win, box = tile("note", 150, index, typing=True)
    col = column(8)
    col.set_margin_start(12)
    col.set_margin_end(12)
    col.pack_start(label("NOTE", "head"), False, False, 0)
    tv = Gtk.TextView()
    tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    buf = tv.get_buffer()
    try:
        buf.set_text(open(path).read())
    except OSError:
        buf.set_text("Click here to write a note.")
    col.pack_start(tv, True, True, 0)
    box.add(col)
    pending = {"id": 0}

    def save():
        pending["id"] = 0
        try:
            os.makedirs(CONF, exist_ok=True)
            start, end = buf.get_bounds()
            open(path, "w").write(buf.get_text(start, end, False))
        except OSError:
            pass
        return False

    def changed(*_):
        if pending["id"]:
            GLib.source_remove(pending["id"])
        pending["id"] = GLib.timeout_add(800, save)
    buf.connect("changed", changed)
    savers.append(lambda: pending["id"] and save())


def make_battery(item, index):
    win, box = tile("battery", 96, index)
    col = column()
    big, line = label("", "mid"), label("Battery", "line")
    col.pack_start(big, False, False, 0)
    col.pack_end(line, False, False, 0)
    box.add(col)

    def tick():
        for b in sorted(os.listdir("/sys/class/power_supply")) if os.path.isdir("/sys/class/power_supply") else []:
            p = os.path.join("/sys/class/power_supply", b)
            try:
                if not b.startswith("BAT"):
                    continue
                cap = int(open(os.path.join(p, "capacity")).read())
                st = open(os.path.join(p, "status")).read().strip()
            except (OSError, ValueError):
                continue
            big.set_text("%d%%" % cap)
            line.set_text({"Charging": "Battery, charging", "Full": "Battery, full"}.get(st, "Battery"))
            return
        big.set_text("Plugged in")
        line.set_text("No battery on this computer")
    every(30, tick)


def make_calendar(item, index):
    win, box = tile("calendar", 206, index)
    col = column(10)
    title = label("", "line")
    grid = Gtk.Grid()
    grid.set_column_homogeneous(True)
    grid.set_row_spacing(2)
    col.pack_start(title, False, False, 2)
    col.pack_start(grid, False, False, 4)
    box.add(col)
    shown = {"day": None}

    def tick():
        today = time.localtime()
        if shown["day"] == today.tm_yday:
            return
        shown["day"] = today.tm_yday
        for c in grid.get_children():
            grid.remove(c)
        title.set_text(time.strftime("%B %Y", today))
        first = 6 if US else 0                        # weeks start on Sunday in the US
        cal = calendar.Calendar(firstweekday=first)
        names = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
        for col_i in range(7):
            grid.attach(label(names[(first + col_i) % 7], "head", 0.5), col_i, 0, 1, 1)
        for r, week in enumerate(cal.monthdatescalendar(today.tm_year, today.tm_mon)):
            for c, day in enumerate(week):
                lb = label(str(day.day), "day", 0.5)
                if day.month != today.tm_mon:
                    lb.get_style_context().add_class("other")
                elif day.day == today.tm_mday:
                    lb.get_style_context().add_class("today")
                grid.attach(lb, c, r + 1, 1, 1)
        grid.show_all()
    every(60, tick)


def make_link(item, index):
    win, box = tile("link-%d" % index, 96, index)
    colour = item.get("colour", "#5f6368")
    if not (colour.startswith("#") and len(colour) == 7):
        colour = "#5f6368"
    p = Gtk.CssProvider()
    p.load_from_data(_accent(("window.link-%d { background: %s; }" % (index, colour)).encode()))
    win.get_style_context().add_provider(p, Gtk.STYLE_PROVIDER_PRIORITY_USER + 3)
    col = column()
    name = item.get("name", "Link")
    url = item.get("url", "")
    col.pack_start(label(name, "mid"), False, False, 0)
    col.pack_end(label(urllib.parse.urlparse(url).netloc.replace("www.", ""), "small"), False, False, 0)
    box.add(col)

    def click(_w, event):
        if event.button == 1 and url.startswith(("http://", "https://")):
            browse(url)
    box.connect("button-release-event", click)


MAKERS = {"clock": make_clock, "weather": make_weather, "note": make_note,
          "battery": make_battery, "calendar": make_calendar, "link": make_link}
savers = []


# ------------------------------------------------------------- placement
def place():
    # where you dragged them, or down the right of the screen (a new column to
    # the left when one fills up)
    disp = Gdk.Display.get_default()
    mon = disp.get_primary_monitor() or disp.get_monitor(0)
    wa = mon.get_workarea()
    items = load()
    x = wa.x + wa.width - W - 24
    y = wa.y + 24
    for win, h, index in windows:
        # its real height: text (bigger with Settings > Display > Size) can
        # make it taller than asked, and the next one goes under it
        h = max(h, win.get_preferred_height()[1], win.get_size()[1])
        it = items[index] if 0 <= index < len(items) else {}
        if isinstance(it.get("x"), int) and isinstance(it.get("y"), int):
            # kept on screen, even if the screen got smaller since
            win.move(max(wa.x, min(it["x"], wa.x + wa.width - W)),
                     max(wa.y, min(it["y"], wa.y + wa.height - h)))
            continue
        if y + h > wa.y + wa.height - 24 and y > wa.y + 24:
            x -= W + GAP
            y = wa.y + 24
        win.move(x, y)
        y += h + GAP


def rebuild(*_):
    for s in savers:
        s()
    savers.clear()
    for t in timers:
        GLib.source_remove(t)
    timers.clear()
    for win, _h, _i in windows:
        win.destroy()
    windows.clear()
    for index, item in enumerate(load()):
        try:
            MAKERS[item["type"]](item, index)
        except Exception as e:             # one broken widget doesn't stop the rest
            print("widget %s: %s" % (item.get("type"), e), file=sys.stderr)
    place()
    for win, _h, _i in windows:
        win.show_all()
    place()                                # again, once they're on screen
    return False


def bye(*_):
    for s in savers:
        s()
    Gtk.main_quit()


rebuild()
GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda *_: bye() or False)
GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, lambda *_: rebuild() or True)
try:
    Gtk.main()
finally:
    try:
        os.remove(PID)
    except OSError:
        pass
