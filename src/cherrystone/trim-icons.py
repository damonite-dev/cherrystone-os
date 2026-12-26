# Trims the Papirus icon theme (about 200 MB) to what this system can show.
# Papirus has icons for thousands of programs Cherrystone doesn't have, and
# every folder in about 25 colours. Kept: app icons whose name appears in a
# .desktop file or in Cherrystone's own scripts (that includes the
# home page's popular sites), the standard generic names, everything that isn't an app or a
# folder colour, and whatever a kept icon links to.
# Run inside the system image by mkiso.sh, before the icon cache is made.
import os
import re
import sys

P = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/icons/Papirus"

words = set()
for top in ("/usr/share/applications", "/usr/local/share/applications", "/usr/local/bin",
            "/usr/local/sbin", "/usr/lib/cherrystone", "/usr/share/cherrystone", "/etc/skel", "/etc/xdg"):
    for root, _, files in os.walk(top):
        for f in files:
            try:
                with open(os.path.join(root, f), errors="ignore") as fh:
                    words.update(re.findall(r"[A-Za-z0-9._+-]+", fh.read()))
            except OSError:
                pass

GENERIC = re.compile(r"^(application|applications|preferences|system|utilities|accessories|help|user|"
                     r"distributor-logo|web-browser|internet|multimedia|office|cherrystone)")
COLOURS = ("adwaita black blue bluegrey breeze brown carmine cyan darkcyan deeporange green grey indigo "
           "magenta nordic orange palebrown paleorange pink red teal violet white yaru yellow").split()
FOLDER_COLOUR = re.compile(r"^(folder|user)-(%s)(-|\.svg$)" % "|".join(COLOURS))

drop, keep = [], []
for size in os.listdir(P):
    for kind, test in (("apps", lambda n: n in words or GENERIC.match(n)),
                       ("places", lambda n: not FOLDER_COLOUR.match(n + ".svg"))):
        d = os.path.join(P, size, kind)
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            path = os.path.join(d, f)
            name = f[:-4] if f.endswith(".svg") else f
            (keep if test(name) else drop).append(path)
    # every other folder (actions, status, mimetypes, ...) stays whole
    for kind in os.listdir(os.path.join(P, size)) if os.path.isdir(os.path.join(P, size)) else ():
        if kind not in ("apps", "places"):
            d = os.path.join(P, size, kind)
            if os.path.isdir(d):
                keep.extend(os.path.join(d, f) for f in os.listdir(d))

# a kept icon may be a link to a dropped one (folder.svg -> folder-blue.svg): keep the whole chain
needed = set()
for path in keep:
    while os.path.islink(path) and path not in needed:
        needed.add(path)
        path = os.path.normpath(os.path.join(os.path.dirname(path), os.readlink(path)))
    needed.add(path)

gone = 0
for path in drop:
    if path not in needed:
        os.remove(path)
        gone += 1

# anything left pointing at nothing
for root, _, files in os.walk(P):
    for f in files:
        p = os.path.join(root, f)
        if os.path.islink(p) and not os.path.exists(p):
            os.remove(p)
            gone += 1
print("trim-icons: removed %d of %d Papirus icons" % (gone, len(drop) + len(keep)))
