#!/usr/bin/env python3
# Cherrystone's Media Player: a plain window with the video (or the song's
# name) on top and a few big controls underneath, like the Windows one.
# mpv does the playing inside it; this only draws the controls and tells mpv
# what to do over its control socket. Light on purpose: no extra libraries.
#
#   Click the video     pause / play        Space   pause / play
#   Double-click        full screen         F, Esc  full screen on / off
#   Left / Right        back / on 10 s      Up/Down louder / quieter
#   Ctrl+O              open something else M       sound off / on
#
#   cherrystone-media [FILE]   no FILE: a big "Open a video or song" button
#   cherrystone-media --add    pick a file and play it in the open player
# A second file opened from Files plays in the player that's already open.
# Installed as /usr/local/bin/cherrystone-media.
import json, os, socket, subprocess, sys, threading, time, urllib.parse
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gtk, Gdk, GdkX11, GLib
sys.path.insert(0, "/usr/lib/cherrystone")
import touch

GLib.set_prgname("cherrystone-media")
Gdk.set_program_class("Cherrystone-media")
HOME = os.path.expanduser("~")
SOCK = "/tmp/cherrystone-mpv-%d" % os.getuid()

ACCENT, ACCENT_DARK = "#d81e3c", "#b3122f"
try:                                       # Personalize > Accent colour
    for pair in open(os.path.join(HOME, ".config/cherrystone/accent-map")).read().split():
        a, b = pair.lower().split(":")
        if a == "d81e3c":
            ACCENT = "#" + b
        elif a == "b3122f":
            ACCENT_DARK = "#" + b
except (OSError, ValueError):
    pass

CSS = ("""
window.media, .media .page { background: #000000; }
.media .empty { background: #18181a; }
.media .bar { background: #1f1f22; padding: 6px 14px 10px; }
.media .bar label { color: #e8eaed; font-size: 9.5pt; }
.media .title { color: #ffffff; font-size: 10.5pt; }
.media .bar button { background: transparent; background-image: none; border: none; box-shadow: none;
                     border-radius: 4px; color: #ffffff; min-width: 36px; min-height: 36px; padding: 0; }
.media .bar button:hover { background: rgba(255, 255, 255, 0.10); }
.media .bar button image { color: #ffffff; }
.media .bar button.play { background: ACCENT; border-radius: 999px; min-width: 48px; min-height: 48px; }
.media .bar button.play:hover { background: ACCENT_DARK; }
.media scale trough { background: #4a4a50; min-height: 4px; border: none; border-radius: 100px; }
.media scale highlight { background: ACCENT; border: none; border-radius: 100px; }
.media scale slider { background: #ffffff; border: none; min-width: 14px; min-height: 14px;
                      border-radius: 999px; box-shadow: none; }
.media .big { color: #ffffff; font-size: 26pt; font-weight: 300; }
.media .soft { color: #a0a0a6; font-size: 11pt; }
.media button.open { background: ACCENT; background-image: none; color: #ffffff; border: none;
                     border-radius: 4px; padding: 10px 22px; box-shadow: none; }
.media button.open label { color: #ffffff; font-size: 11pt; }
.media button.open:hover { background: ACCENT_DARK; }
""").replace("ACCENT_DARK", ACCENT_DARK).replace("ACCENT", ACCENT).encode()


def clock(s):
    s = int(max(0, s or 0))
    h, m, s = s // 3600, s // 60 % 60, s % 60
    return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)


def icon_button(name, tip, cb, size=Gtk.IconSize.LARGE_TOOLBAR):
    b = Gtk.Button.new_from_icon_name(name, size)
    b.set_tooltip_text(tip)
    b.set_can_focus(False)
    b.connect("clicked", lambda *_: cb())
    return b


def send_to_open_player(path):
    """A player is already open: play this there instead of opening another."""
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(1)
        s.connect(SOCK)
        s.sendall((json.dumps({"command": ["loadfile", path, "replace"]}) + "\n").encode())
        s.close()
        return True
    except OSError:
        return False


def choose(parent):
    d = Gtk.FileChooserNative.new("Choose a video or song", parent, Gtk.FileChooserAction.OPEN, "Open", "Cancel")
    start = os.path.join(HOME, "Videos")
    d.set_current_folder(start if os.path.isdir(start) else HOME)
    f = Gtk.FileFilter()
    f.set_name("Videos and music")
    f.add_mime_type("video/*")
    f.add_mime_type("audio/*")
    d.add_filter(f)
    every = Gtk.FileFilter()
    every.set_name("All files")
    every.add_pattern("*")
    d.add_filter(every)
    path = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
    d.destroy()
    return path


class Mpv:
    """mpv running inside our window, driven over its JSON control socket."""
    WATCH = ["pause", "time-pos", "duration", "volume", "mute", "media-title", "vid", "idle-active"]

    def __init__(self, xid, on_change, on_event):
        self.on_change, self.on_event = on_change, on_event
        self.sock = None
        try:
            os.remove(SOCK)
        except OSError:
            pass
        self.proc = subprocess.Popen(
            ["mpv", "--wid=%d" % xid, "--idle=yes", "--keep-open=yes", "--force-window=no",
             "--no-osc", "--osd-level=0", "--no-input-default-bindings", "--input-vo-keyboard=no",
             "--input-cursor=no", "--cursor-autohide=no", "--no-terminal",
             "--input-ipc-server=" + SOCK],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.waiting = []

    def connect(self):
        """Called until mpv's socket is up (it takes a moment to start)."""
        if self.proc.poll() is not None:
            return False
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.connect(SOCK)
        except OSError:
            return True                    # not yet: try again
        self.sock = s
        for i, name in enumerate(self.WATCH):
            self.send("observe_property", i + 1, name)
        for cmd in self.waiting:
            self.send(*cmd)
        self.waiting = []
        threading.Thread(target=self.read, daemon=True).start()
        return False

    def read(self):
        f = self.sock.makefile("r", encoding="utf-8", errors="replace")
        for line in f:
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if msg.get("event") == "property-change":
                GLib.idle_add(self.on_change, msg.get("name"), msg.get("data"))
            elif "event" in msg:
                GLib.idle_add(self.on_event, msg)

    def send(self, *cmd):
        if self.sock is None:
            self.waiting.append(cmd)
            return
        try:
            self.sock.sendall((json.dumps({"command": list(cmd)}) + "\n").encode())
        except OSError:
            pass

    def quit(self):
        self.send("quit")
        try:
            self.proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            self.proc.kill()


class Player(Gtk.Window):
    def __init__(self, first):
        super().__init__(title="Media Player")
        self.set_icon_name("mpv")
        self.set_default_size(860, 540)
        self.get_style_context().add_class("media")
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_USER + 4)
        self.first = first
        touch.fit(self, back=False)            # tablet mode: bigger buttons
        self.state = {"pause": True, "time-pos": 0, "duration": 0, "volume": 100, "mute": False,
                      "media-title": "", "vid": False, "idle-active": True}
        self.loaded = False
        self.full = False
        self.hide_at = 0
        self.last_click = 0
        self.moving_slider = False

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(box)

        # what's on top: nothing open yet / the video / a song
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        box.pack_start(self.stack, True, True, 0)

        empty = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        empty.get_style_context().add_class("empty")
        empty.set_valign(Gtk.Align.FILL)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        inner.set_valign(Gtk.Align.CENTER)
        inner.set_halign(Gtk.Align.CENTER)
        inner.set_vexpand(True)
        big = Gtk.Label(label="Media Player")
        big.get_style_context().add_class("big")
        inner.pack_start(big, False, False, 0)
        self.empty_note = Gtk.Label(label="Watch a video or listen to music.")
        self.empty_note.get_style_context().add_class("soft")
        inner.pack_start(self.empty_note, False, False, 0)
        ob = Gtk.Button(label="Open a video or song")
        ob.get_style_context().add_class("open")
        ob.set_halign(Gtk.Align.CENTER)
        ob.connect("clicked", lambda *_: self.open_file())
        inner.pack_start(ob, False, False, 8)
        drag = Gtk.Label(label="or drag one here")
        drag.get_style_context().add_class("soft")
        inner.pack_start(drag, False, False, 0)
        empty.pack_start(inner, True, True, 0)
        self.stack.add_named(empty, "empty")

        self.video = Gtk.DrawingArea()
        self.video.get_style_context().add_class("page")
        self.video.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.video.connect("button-press-event", self.click_video)
        self.video.connect("realize", self.start_mpv)
        self.stack.add_named(self.video, "video")

        song = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        song.get_style_context().add_class("empty")
        note = Gtk.Image.new_from_icon_name("audio-x-generic", Gtk.IconSize.DIALOG)
        note.set_pixel_size(96)
        note.set_valign(Gtk.Align.END)
        note.set_vexpand(True)
        song.pack_start(note, True, True, 0)
        self.song_title = Gtk.Label()
        self.song_title.get_style_context().add_class("big")
        self.song_title.set_line_wrap(True)
        self.song_title.set_justify(Gtk.Justification.CENTER)
        self.song_title.set_max_width_chars(40)
        self.song_title.set_valign(Gtk.Align.START)
        self.song_title.set_vexpand(True)
        song.pack_start(self.song_title, True, True, 0)
        self.stack.add_named(song, "song")

        # the bar: time bar on top, then the buttons
        bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        bar.get_style_context().add_class("bar")
        self.bar = bar
        times = Gtk.Box(spacing=10)
        self.now = Gtk.Label(label="0:00")
        self.total = Gtk.Label(label="0:00")
        self.slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 1)
        self.slider.set_draw_value(False)
        self.slider.set_can_focus(False)
        self.slider.connect("change-value", self.seek_to)
        self.slider.connect("button-press-event", lambda *_: self.__setattr__("moving_slider", True) or False)
        self.slider.connect("button-release-event", lambda *_: self.__setattr__("moving_slider", False) or False)
        times.pack_start(self.now, False, False, 0)
        times.pack_start(self.slider, True, True, 0)
        times.pack_start(self.total, False, False, 0)
        bar.pack_start(times, False, False, 0)

        row = Gtk.Box(spacing=6)
        self.title = Gtk.Label(xalign=0)
        self.title.get_style_context().add_class("title")
        self.title.set_ellipsize(3)            # Pango.EllipsizeMode.END
        self.title.set_width_chars(10)
        open_b = icon_button("folder-open-symbolic", "Open something else (Ctrl+O)", self.open_file)
        left = Gtk.Box(spacing=6)
        left.pack_start(open_b, False, False, 0)
        left.pack_start(self.title, True, True, 4)
        mid = Gtk.Box(spacing=10)
        mid.pack_start(icon_button("media-seek-backward-symbolic", "Back 10 seconds (Left)",
                                   lambda: self.seek(-10)), False, False, 0)
        self.play = icon_button("media-playback-start-symbolic", "Play (Space)", self.toggle, Gtk.IconSize.DND)
        self.play.get_style_context().add_class("play")
        mid.pack_start(self.play, False, False, 0)
        mid.pack_start(icon_button("media-seek-forward-symbolic", "On 10 seconds (Right)",
                                   lambda: self.seek(10)), False, False, 0)
        right = Gtk.Box(spacing=6)
        self.vol = Gtk.VolumeButton()
        self.vol.set_can_focus(False)
        self.vol.set_value(1.0)
        self.vol.connect("value-changed", self.volume_to)
        self.full_b = icon_button("view-fullscreen-symbolic", "Full screen (F)", self.toggle_full)
        right.pack_end(self.full_b, False, False, 0)
        right.pack_end(self.vol, False, False, 0)
        # three equal parts, so Play stays right in the middle
        grid = Gtk.Grid(column_homogeneous=True)
        left.set_hexpand(True)
        mid.set_halign(Gtk.Align.CENTER)
        grid.attach(left, 0, 0, 1, 1)
        grid.attach(mid, 1, 0, 1, 1)
        grid.attach(right, 2, 0, 1, 1)
        row.pack_start(grid, True, True, 0)
        bar.pack_start(row, False, False, 0)
        box.pack_start(bar, False, False, 0)

        # drop a file on the window to play it
        self.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY)
        self.drag_dest_add_uri_targets()
        self.connect("drag-data-received", self.dropped)

        self.add_events(Gdk.EventMask.POINTER_MOTION_MASK)
        self.connect("motion-notify-event", self.moved)
        self.connect("key-press-event", self.key)
        self.connect("destroy", self.closing)
        self.mpv = None
        self.show_all()
        self.stack.set_visible_child_name("video")      # realises it, which starts mpv
        GLib.timeout_add(250, self.update)

    # --------------------------------------------------------------- mpv
    def start_mpv(self, area):
        gw = area.get_window()
        gw.ensure_native()
        self.mpv = Mpv(gw.get_xid(), self.changed, self.event)
        GLib.timeout_add(50, self.mpv.connect)
        if self.first:
            self.load(self.first)
        else:
            GLib.idle_add(lambda: self.stack.set_visible_child_name("empty") and False)

    def load(self, path):
        self.loaded = True
        self.empty_note.set_text("Watch a video or listen to music.")
        self.mpv.send("loadfile", path, "replace")
        self.mpv.send("set_property", "pause", False)

    def changed(self, name, value):
        self.state[name] = value
        if name == "pause":
            self.show_play_state()
        elif name == "media-title":
            title = value or ""
            self.title.set_text(title)
            self.song_title.set_text(title)
            self.set_title((title + " - " if title else "") + "Media Player")
        elif name in ("vid", "idle-active"):
            self.pick_page()
        elif name == "volume" and value is not None:
            self.vol.handler_block_by_func(self.volume_to)
            self.vol.set_value(min(1.0, value / 100.0))
            self.vol.handler_unblock_by_func(self.volume_to)
        return False

    def show_play_state(self):
        playing = self.loaded and not self.state.get("pause")
        self.play.get_image().set_from_icon_name(
            "media-playback-pause-symbolic" if playing else "media-playback-start-symbolic", Gtk.IconSize.DND)
        self.play.set_tooltip_text("Pause (Space)" if playing else "Play (Space)")

    def event(self, msg):
        if msg.get("event") == "end-file" and msg.get("reason") == "error":
            self.loaded = False
            self.empty_note.set_text("That file couldn't be played. Try another one.")
            self.stack.set_visible_child_name("empty")
            self.show_play_state()
        return False

    def pick_page(self):
        if self.state.get("idle-active") and not self.loaded:
            page = "empty"
        elif self.state.get("vid"):
            page = "video"
        elif self.state.get("idle-active"):
            return
        else:
            page = "song"
        if self.stack.get_visible_child_name() != page:
            self.stack.set_visible_child_name(page)

    def update(self):
        # four times a second is plenty for the time bar
        pos, dur = self.state.get("time-pos") or 0, self.state.get("duration") or 0
        self.now.set_text(clock(pos))
        self.total.set_text(clock(dur))
        if not self.moving_slider:
            adj = self.slider.get_adjustment()
            adj.set_upper(max(1, dur))
            adj.set_value(min(pos, max(1, dur)))
        if self.full and self.hide_at and time.monotonic() > self.hide_at:
            self.hide_at = 0
            self.bar.hide()
            gw = self.get_window()
            if gw is not None:
                gw.set_cursor(Gdk.Cursor.new_from_name(gw.get_display(), "none"))
        return True

    # ------------------------------------------------------------ controls
    def toggle(self):
        if self.loaded:
            self.mpv.send("cycle", "pause")
        else:
            self.open_file()

    def seek(self, s):
        if self.loaded:
            self.mpv.send("seek", s, "relative")

    def seek_to(self, _scale, _scroll, value):
        if self.loaded:
            self.mpv.send("seek", max(0.0, value), "absolute")
            self.state["time-pos"] = value
        return False

    def volume_to(self, _b, value):
        self.mpv.send("set_property", "volume", round(value * 100))
        if value > 0 and self.state.get("mute"):
            self.mpv.send("set_property", "mute", False)

    def open_file(self):
        path = choose(self)
        if path:
            self.load(path)

    def dropped(self, _w, _ctx, _x, _y, data, _info, _time):
        uris = data.get_uris()
        if uris:
            u = urllib.parse.urlsplit(uris[0])
            self.load(urllib.parse.unquote(u.path) if u.scheme == "file" else uris[0])

    def click_video(self, _w, e):
        if e.button != 1:
            return False
        if e.type == Gdk.EventType._2BUTTON_PRESS:
            # the two clicks before this already paused and played again
            self.toggle_full()
        elif e.type == Gdk.EventType.BUTTON_PRESS:
            self.toggle()
        return True

    def toggle_full(self):
        if self.full:
            self.unfullscreen()
        else:
            self.fullscreen()
        self.full = not self.full
        self.full_b.get_image().set_from_icon_name(
            "view-restore-symbolic" if self.full else "view-fullscreen-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
        self.moved()

    def moved(self, *_):
        # in full screen, the bar shows when you move the mouse and hides again
        if self.full:
            self.hide_at = time.monotonic() + 2.5
        if not self.bar.get_visible():
            self.bar.show()
        gw = self.get_window()
        if gw is not None:
            gw.set_cursor(None)
        return False

    def key(self, _w, e):
        k, ctrl = e.keyval, e.state & Gdk.ModifierType.CONTROL_MASK
        if ctrl and k in (Gdk.KEY_o, Gdk.KEY_O):
            self.open_file()
        elif k in (Gdk.KEY_space, Gdk.KEY_k, Gdk.KEY_K, Gdk.KEY_AudioPlay, Gdk.KEY_AudioPause):
            self.toggle()
        elif k == Gdk.KEY_Left:
            self.seek(-10)
        elif k == Gdk.KEY_Right:
            self.seek(10)
        elif k == Gdk.KEY_Up:
            self.mpv.send("add", "volume", 5)
        elif k == Gdk.KEY_Down:
            self.mpv.send("add", "volume", -5)
        elif k in (Gdk.KEY_m, Gdk.KEY_M):
            self.mpv.send("cycle", "mute")
        elif k in (Gdk.KEY_f, Gdk.KEY_F, Gdk.KEY_F11):
            self.toggle_full()
        elif k == Gdk.KEY_Escape and self.full:
            self.toggle_full()
        else:
            return False
        self.moved()
        return True

    def closing(self, *_):
        if self.mpv is not None:
            self.mpv.quit()
        Gtk.main_quit()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    first = args[0] if args else None
    if first and first.startswith("file://"):
        first = urllib.parse.unquote(urllib.parse.urlsplit(first).path)
    if "--add" in sys.argv[1:]:
        first = first or choose(None)
        if not first:
            return
    # one player: a file opened while it's open plays there
    if first and send_to_open_player(first):
        return
    Player(first)
    Gtk.main()


if __name__ == "__main__":
    main()
