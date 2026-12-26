#!/usr/bin/env python3
# Photos, opened without a file: pick one first.
#   cherrystone-photos [FILE]   picture viewer (gpicview); no FILE: pick a picture
import os
import sys

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

GLib.set_prgname("CherryPick")
HOME = os.path.expanduser("~")


def pick():
    d = Gtk.FileChooserNative.new("Choose a picture", None, Gtk.FileChooserAction.OPEN, "Open", "Cancel")
    start = os.path.join(HOME, "Pictures")
    d.set_current_folder(start if os.path.isdir(start) else HOME)
    f = Gtk.FileFilter()
    f.set_name("Pictures")
    f.add_mime_type("image/*")
    d.add_filter(f)
    every = Gtk.FileFilter()
    every.set_name("All files")
    every.add_pattern("*")
    d.add_filter(every)
    path = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
    d.destroy()
    return path


path = sys.argv[1] if len(sys.argv) > 1 else pick()
if path:
    os.execvp("gpicview", ["gpicview", path])
