#!/usr/bin/env python3
# Classroom/Library mode, the part you see.
#   cherrystone-classroom setup          the setup (Settings > Classroom mode);
#                                        asks for the staff PIN once there is one
#   cherrystone-classroom firstrun       a new computer: if a USB stick with
#                                        Classroom settings shows up, offer them
#   cherrystone-classroom idle MINUTES   start over after MINUTES with nobody
#                                        using the computer (a warning first)
# The settings themselves are kept by cherrystone-classroom-admin (as root).
import ctypes, glob, json, os, subprocess, sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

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


# ------------------------------------------------------------ the setup
ADMIN = "/usr/local/sbin/cherrystone-classroom-admin"
MAKER = "file:///usr/share/cherrystone/startpage-maker.html"
CSS = b"""
window.oobe { background: #ffffff; }
.oobe .band { background: #d81e3c; }
.oobe .step { color: #d81e3c; font-size: 10pt; }
.oobe .title { font-size: 22pt; font-weight: 300; color: #202124; }
.oobe .sub { font-size: 10.5pt; color: #5f6368; }
.oobe .error { color: #c5221f; }
.oobe .good { color: #188038; }
.oobe button.next { background: #d81e3c; color: #ffffff; border: none; border-radius: 4px; padding: 8px 22px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.24); }
.oobe button.next:hover { background: #b8172f; }
.oobe button.link { background: none; border: none; box-shadow: none; color: #5f6368; }
.oobe button.link:hover { color: #202124; }
.oobe button.plain { border-radius: 4px; }
"""


def admin(*args, data=""):
    """Runs the root part. Returns (ok, message)."""
    try:
        r = subprocess.run(["doas", ADMIN] + list(args), input=data, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def status():
    # through doas: the settings file is readable only by root
    ok, out = admin("status")
    return dict(l.split("=", 1) for l in out.splitlines() if "=" in l) if ok else {}


def sticks_with_settings():
    try:
        out = subprocess.run([ADMIN, "find"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [l for l in out.splitlines() if l]


def sticks():
    """Mounted USB sticks and SD cards this person can write to."""
    base = "/run/media/" + os.environ.get("USER", "")
    try:
        return [os.path.join(base, d) for d in sorted(os.listdir(base)) if os.path.isdir(os.path.join(base, d))]
    except OSError:
        return []


WIFI_WARNING = ("The Wi-Fi password goes on the stick as plain text, so anyone with the stick can read it. "
                "Use a guest network's password, not a private one.")


# Badwolf asks where to save, so the page could be in any of these
PAGE_DIRS = ("~/Downloads", "~", "~/Desktop", "~/Documents")


def newest_startpage():
    files = [f for d in PAGE_DIRS for f in glob.glob(os.path.expanduser(d + "/startpage*.html"))]
    return max(files, key=os.path.getmtime) if files else None


def lab(text, cls=None, wrap=True):
    l = Gtk.Label(label=text, xalign=0)
    l.set_line_wrap(wrap)
    l.set_max_width_chars(52)
    if cls:
        l.get_style_context().add_class(cls)
    return l


def button(text, cls, action):
    b = Gtk.Button(label=text)
    b.get_style_context().add_class(cls)
    b.connect("clicked", lambda *_: action())
    return b


def setup():
    p = Gtk.CssProvider()
    p.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    now = status()
    has_pin = now.get("pin") == "yes"
    answers = {"pin": "", "mode": now.get("mode", "normal"), "idle_minutes": int(now.get("idle_minutes", 5) or 5)}
    if "--classroom" in sys.argv[2:]:      # from first-run setup: "Classroom or library" was picked
        answers["mode"] = "classroom"

    win = Gtk.Window(title="Classroom mode")
    win.get_style_context().add_class("oobe")
    win.set_icon_name("cherrystone")
    win.set_position(Gtk.WindowPosition.CENTER)
    win.set_default_size(560, 470)
    win.set_resizable(False)
    win.connect("destroy", Gtk.main_quit)
    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    band = Gtk.Box()
    band.get_style_context().add_class("band")
    band.set_size_request(-1, 6)
    root.pack_start(band, False, False, 0)
    stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
    root.pack_start(stack, True, True, 0)
    win.add(root)
    order = []

    def page(name, step, title, sub, body, back=True, next_label="Next", on_next=None):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_border_width(28)
        if step:
            box.pack_start(lab(step, "step"), False, False, 0)
        box.pack_start(lab(title, "title"), False, False, 0)
        if sub:
            box.pack_start(lab(sub, "sub"), False, False, 0)
        box.pack_start(body, False, False, 6)
        nav = Gtk.Box(spacing=8)
        if back and order:
            prev = order[-1]
            nav.pack_start(button("Back", "link", lambda: stack.set_visible_child_name(prev)), False, False, 0)
        if on_next:
            nav.pack_end(button(next_label, "next", on_next), False, False, 0)
        box.pack_end(nav, False, False, 0)
        stack.add_named(box, name)
        order.append(name)

    def go(name):
        stack.set_visible_child_name(name)

    # PIN first, once there is one
    if has_pin:
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        pin_in = Gtk.Entry(visibility=False, input_purpose=Gtk.InputPurpose.PIN, max_length=12)
        pin_err = lab("", "error")
        body.pack_start(pin_in, False, False, 0)
        body.pack_start(pin_err, False, False, 0)

        def check_pin():
            ok, _ = admin("check", data=pin_in.get_text() + "\n")
            if ok:
                answers["pin"] = pin_in.get_text()
                go("mode")
            else:
                pin_err.set_text("That's not the PIN.")
                pin_in.set_text("")
        pin_in.connect("activate", lambda *_: check_pin())
        page("pin", None, "Staff PIN", "Enter the PIN to change Classroom mode.", body, back=False,
             next_label="Continue", on_next=check_pin)

    # 1. Normal or Classroom/Library
    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    normal = Gtk.RadioButton.new_with_label(None, "Normal: people sign in and their stuff is kept")
    classroom = Gtk.RadioButton.new_with_label_from_widget(
        normal, "Classroom or Library: every session starts clean, nothing is kept")
    (classroom if answers["mode"] == "classroom" else normal).set_active(True)
    body.pack_start(normal, False, False, 0)
    body.pack_start(classroom, False, False, 0)

    def after_mode():
        answers["mode"] = "classroom" if classroom.get_active() else "normal"
        go("page" if answers["mode"] == "classroom" else "done")
        if answers["mode"] == "normal":
            finish()
    page("mode", "Step 1 of 5", "How will this computer be used?", None, body, back=False, on_next=after_mode)

    # 2. The start page
    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    found = lab("", "sub")

    def look():
        f = newest_startpage()
        answers["startpage"] = f
        if f:
            found.set_text("Found %s. It'll be the start page." % os.path.basename(f))
            found.get_style_context().add_class("good")
        else:
            found.set_text("No new start page saved. The one you made before stays."
                           if os.path.exists("/etc/cherrystone/startpage.html") else
                           "No start page saved yet. Without one, the normal Cherrystone home page is used.")
            found.get_style_context().remove_class("good")
    row = Gtk.Box(spacing=8)
    def open_maker():
        subprocess.Popen(["cherrystone-browser", MAKER])
        win.iconify()          # out of the way; it's on the side bar to come back to
    row.pack_start(button("Open the Start Page Maker", "plain", open_maker), False, False, 0)
    row.pack_start(button("Look again", "link", look), False, False, 0)
    body.pack_start(row, False, False, 0)
    body.pack_start(found, False, False, 0)
    look()
    page("page", "Step 2 of 5", "The start page",
         "Make the page people see in the browser: your name, links and opening hours. Save it, then come back here.",
         body, on_next=lambda: (look(), go("wifi")))

    # 3. Wi-Fi (optional)
    grid = Gtk.Grid(row_spacing=8, column_spacing=12)
    ssid = Gtk.Entry(max_length=32, placeholder_text="Wi-Fi name")
    psk = Gtk.Entry(max_length=63, visibility=False, placeholder_text="Password (leave empty for an open network)")
    grid.attach(ssid, 0, 0, 1, 1)
    grid.attach(psk, 0, 1, 1, 1)
    ssid.set_hexpand(True)
    page("wifi", "Step 3 of 5", "Wi-Fi (optional)",
         "This computer joins it by itself. Leave it empty to keep what's saved, or if it uses a cable.",
         grid, on_next=lambda: go("idle"))

    # 4. Idle reset
    body = Gtk.Box(spacing=10)
    mins = Gtk.SpinButton.new_with_range(1, 120, 1)
    mins.set_value(answers["idle_minutes"])
    body.pack_start(lab("Start over after", None, False), False, False, 0)
    body.pack_start(mins, False, False, 0)
    body.pack_start(lab("minutes with nobody using it", None, False), False, False, 0)
    page("idle", "Step 4 of 5", "When someone walks away",
         "A warning shows for 30 seconds first. Playing a video counts as someone being there.",
         body, on_next=lambda: go("newpin"))

    # 5. The PIN
    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    pin1 = Gtk.Entry(visibility=False, max_length=12, input_purpose=Gtk.InputPurpose.PIN,
                     placeholder_text="New PIN, 4 to 12 numbers" + (" (empty keeps the old one)" if has_pin else ""))
    pin2 = Gtk.Entry(visibility=False, max_length=12, input_purpose=Gtk.InputPurpose.PIN, placeholder_text="The same PIN again")
    pin_msg = lab("", "error")
    for w in (pin1, pin2, pin_msg):
        body.pack_start(w, False, False, 0)

    def after_pin():
        a, b = pin1.get_text(), pin2.get_text()
        if not a and has_pin:
            pass
        elif not (a.isdigit() and 4 <= len(a) <= 12):
            pin_msg.set_text("The PIN has to be 4 to 12 numbers.")
            return
        elif a != b:
            pin_msg.set_text("Those two don't match.")
            return
        answers["new_pin"] = a
        go("done")
        finish()
    page("newpin", "Step 5 of 5", "Staff PIN",
         "You'll need it to change these settings or turn Classroom mode off. Write it down somewhere safe.",
         body, next_label="Finish", on_next=after_pin)

    # Done
    done_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    done_msg = lab("", "sub")
    done_body.pack_start(done_msg, False, False, 0)
    done_title = lab("Saving...", "title")
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    box.set_border_width(28)
    box.pack_start(done_title, False, False, 0)
    box.pack_start(done_body, False, False, 6)
    done_nav = Gtk.Box(spacing=8)
    box.pack_end(done_nav, False, False, 0)
    stack.add_named(box, "done")

    def finish():
        req = {"pin": answers["pin"], "mode": answers["mode"], "idle_minutes": int(mins.get_value()),
               "wifi_name": ssid.get_text().strip(), "wifi_password": psk.get_text(),
               "new_pin": answers.get("new_pin", ""), "startpage": answers.get("startpage") or ""}
        if answers["mode"] == "normal":
            req = {"pin": answers["pin"], "mode": "normal"}
        ok, msg = admin("apply", data=json.dumps(req))
        for c in done_nav.get_children():
            done_nav.remove(c)
        if not ok:
            done_title.set_text("That didn't work")
            done_msg.set_text("Nothing was changed. (%s)" % (msg.splitlines() or ["unknown error"])[-1])
            done_nav.pack_end(button("Close", "next", win.destroy), False, False, 0)
        else:
            on = answers["mode"] == "classroom"
            done_title.set_text("All set" if on else "Classroom mode is off")
            done_msg.set_text("Sign out to start Classroom mode. From then on, every session starts clean, "
                              "and Settings > Classroom mode asks for the PIN." if on else
                              "Sign out, and people sign in as usual again.")
            done_nav.pack_end(button("Sign out now", "next", lambda: subprocess.run(["openbox", "--exit"])),
                              False, False, 0)
            done_nav.pack_end(button("Later", "link", win.destroy), False, False, 0)
            if on:
                add_export(done_body, req.get("new_pin") or answers["pin"])
        done_nav.show_all()

    def add_export(box, pin):
        """Export settings to USB: set up more computers the same way."""
        exp_msg = lab(WIFI_WARNING, "sub")

        def do_export():
            found = sticks()
            if not found:
                exp_msg.set_text("Plug in a USB stick first, then try again. " + WIFI_WARNING)
                return
            ok, msg = admin("export", found[0], data=pin + "\n")
            if ok:
                exp_msg.set_text("Saved to %s. Plug it into the next computer before setting it up, "
                                 "and it offers to use these settings." % os.path.basename(found[0]))
            else:
                exp_msg.set_text("Couldn't save to the stick. (%s)" % (msg.splitlines() or ["unknown error"])[-1])
        box.pack_start(button("Export settings to USB", "plain", do_export), False, False, 6)
        box.pack_start(exp_msg, False, False, 0)
        box.show_all()

    win.show_all()
    go("pin" if has_pin else "mode")
    Gtk.main()


def firstrun():
    """A new computer (no Classroom settings yet): watch for a USB stick
    with settings on it for a couple of minutes after signing in, and ask
    once."""
    asked = os.path.expanduser("~/.config/cherrystone/classroom-asked")
    if os.environ.get("USER") == "guest" or os.path.exists(asked) or status().get("pin") == "yes":
        return
    state = {"tries": 0}

    def look():
        state["tries"] += 1
        found = sticks_with_settings()
        if found:
            ask(found[0])
            return False
        return state["tries"] < 24          # every 5 seconds for 2 minutes

    def ask(d):
        os.makedirs(os.path.dirname(asked), exist_ok=True)
        open(asked, "w").close()
        dlg = Gtk.MessageDialog(message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO,
                                text="Found Classroom settings. Use these?")
        dlg.format_secondary_text("A USB stick has Classroom/Library mode settings on it. With them, this computer "
                                  "starts clean for every person and uses the same start page, Wi-Fi and staff PIN.")
        dlg.set_keep_above(True)
        answer = dlg.run()
        dlg.destroy()
        if answer == Gtk.ResponseType.YES:
            ok, msg = admin("import", d, data="\n")
            done = Gtk.MessageDialog(message_type=Gtk.MessageType.INFO if ok else Gtk.MessageType.ERROR,
                                     buttons=Gtk.ButtonsType.OK,
                                     text="Done. Sign out to start Classroom mode." if ok else "That didn't work")
            if not ok:
                done.format_secondary_text("Nothing was changed. (%s)" % (msg.splitlines() or ["unknown error"])[-1])
            done.run()
            done.destroy()
        Gtk.main_quit()

    if look():
        GLib.timeout_add_seconds(5, look)
        Gtk.main()


def main():
    args = sys.argv[1:]
    if args[:1] == ["setup"]:
        setup()
    elif args[:1] == ["firstrun"]:
        firstrun()
    elif args[:1] == ["idle"]:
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
        sys.stderr.write("usage: cherrystone-classroom setup | firstrun | idle MINUTES\n")
        sys.exit(2)


if __name__ == "__main__":
    main()
