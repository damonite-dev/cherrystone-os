#!/usr/bin/env python3
# Classroom/Library mode, the part that runs as root (through doas, from
# the setup and the staff page). Everything is kept in one file,
# /etc/cherrystone/classroom.conf, readable only by root:
#
#   mode=classroom            (or normal)
#   idle_minutes=5            (start over after this long with nobody using it)
#   wifi_name=Library Guest   (optional)
#   wifi_password=...         (optional)
#   pin=pbkdf2-sha256$ROUNDS$SALT$HASH   (the staff PIN, salted and hashed)
#
# The start page staff made is /etc/cherrystone/startpage.html.
#
#   cherrystone-classroom-admin status           mode and idle minutes (anyone)
#   cherrystone-classroom-admin check            PIN on stdin: exit 0 if right
#   cherrystone-classroom-admin apply            JSON on stdin (see apply())
#   cherrystone-classroom-admin off              PIN on stdin: back to normal
#   cherrystone-classroom-admin export DIR       PIN on stdin: settings to a USB stick
#   cherrystone-classroom-admin import DIR       settings from a USB stick
#   cherrystone-classroom-admin find             USB sticks with settings on them
#
# Changing anything needs the PIN once one is set. Before that (a new
# computer) only the main account can set it up, never a guest.
import hashlib, hmac, json, os, re, shutil, subprocess, sys, time

DIR = "/etc/cherrystone"
CONF = DIR + "/classroom.conf"
PAGE = DIR + "/startpage.html"
KEYS = ("mode", "idle_minutes", "wifi_name", "wifi_password", "pin")
ROUNDS = 120000
STICK_DIR = "cherrystone-settings"
caller = os.environ.get("DOAS_USER") or os.environ.get("SUDO_USER") or ""


def fail(msg, code=1):
    sys.stderr.write(msg + "\n")
    sys.exit(code)


def clean(value, limit=64):
    """One line, no control characters, not too long."""
    value = "".join(c for c in str(value) if c.isprintable())
    return value[:limit]


def read_conf(path=CONF):
    conf = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n")
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                if k in KEYS:
                    conf[k] = clean(v, 200)
    except (OSError, UnicodeDecodeError):
        pass
    return check_conf(conf)


def check_conf(conf):
    """Fix up or drop anything that doesn't look right."""
    out = {}
    out["mode"] = "classroom" if conf.get("mode") == "classroom" else "normal"
    try:
        n = int(conf.get("idle_minutes", "5"))
    except ValueError:
        n = 5
    out["idle_minutes"] = str(min(max(n, 1), 120))
    name = clean(conf.get("wifi_name", ""), 32)
    if name:
        out["wifi_name"] = name
        out["wifi_password"] = clean(conf.get("wifi_password", ""), 63)
    if re.fullmatch(r"pbkdf2-sha256\$\d+\$[0-9a-f]{32}\$[0-9a-f]{64}", conf.get("pin", "")):
        out["pin"] = conf["pin"]
    # Without a PIN nobody could get back into the settings, so no Classroom mode
    if not out.get("pin"):
        out["mode"] = "normal"
    return out


def write_conf(conf, path=CONF, mode=0o600):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".new"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("# Cherrystone Classroom/Library mode. Change it with the setup\n"
                "# (Settings > Classroom mode), not by hand.\n")
        for k in KEYS:
            if k in conf:
                f.write("%s=%s\n" % (k, conf[k]))
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def hash_pin(pin, salt=None, rounds=ROUNDS):
    salt = salt or os.urandom(16).hex()
    h = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), rounds).hex()
    return "pbkdf2-sha256$%d$%s$%s" % (rounds, salt, h)


def pin_ok(conf, pin):
    stored = conf.get("pin")
    if not stored:
        return False
    _, rounds, salt, _ = stored.split("$")
    return hmac.compare_digest(hash_pin(pin, salt, int(rounds)), stored)


def need_pin(conf, pin):
    """Changes need the PIN once there is one; before that, not from a guest."""
    if conf.get("pin"):
        if not pin_ok(conf, pin or ""):
            time.sleep(2)              # slows down guessing
            fail("wrong PIN", 3)
    elif caller == "guest":
        fail("a guest can't set this up", 4)


def set_wifi(conf):
    name = conf.get("wifi_name")
    if not name:
        return
    con = "Cherrystone " + name
    subprocess.run(["nmcli", "connection", "delete", con], capture_output=True)
    cmd = ["nmcli", "connection", "add", "type", "wifi", "con-name", con, "ssid", name,
           "connection.autoconnect", "yes"]
    if conf.get("wifi_password"):
        cmd += ["wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", conf["wifi_password"]]
    subprocess.run(cmd, capture_output=True)


def copy_page(src):
    """The start page from the Start Page Maker. Only from the person's
    Downloads or a USB stick, an HTML file, not too big."""
    real = os.path.realpath(src)
    home = os.path.realpath(os.path.expanduser("~" + caller)) if caller else None
    allowed = [d for d in ((home + "/Downloads/") if home else None, "/run/media/", "/media/") if d]
    if not any(real.startswith(d) for d in allowed):
        fail("that start page isn't in Downloads or on a USB stick")
    if not real.endswith(".html") or not os.path.isfile(real) or os.path.getsize(real) > 2 * 1024 * 1024:
        fail("that isn't a start page")
    with open(real, encoding="utf-8", errors="replace") as f:
        page = f.read()
    if 'id="cherrystone-startpage"' not in page:
        fail("that page wasn't made with the Start Page Maker")
    os.makedirs(DIR, exist_ok=True)
    with open(PAGE + ".new", "w", encoding="utf-8") as f:
        f.write(page)
    os.chmod(PAGE + ".new", 0o644)
    os.replace(PAGE + ".new", PAGE)


def apply():
    """stdin: {"pin": current PIN (if there is one), "mode", "idle_minutes",
    "wifi_name", "wifi_password", "new_pin" (optional), "startpage" (a file
    path, optional)}"""
    try:
        req = json.loads(sys.stdin.read(65536))
    except ValueError:
        fail("bad request")
    conf = read_conf()
    need_pin(conf, req.get("pin"))
    new = dict(conf)
    for k in ("mode", "idle_minutes"):
        if k in req:
            new[k] = str(req[k])
    # Wi-Fi: only when a name is given (empty keeps what's saved)
    if str(req.get("wifi_name") or "").strip():
        new["wifi_name"] = str(req["wifi_name"]).strip()
        new["wifi_password"] = str(req.get("wifi_password") or "")
    pin = str(req.get("new_pin") or "")
    if pin:
        if not re.fullmatch(r"\d{4,12}", pin):
            fail("the PIN has to be 4 to 12 numbers")
        new["pin"] = hash_pin(pin)
    if new.get("mode") == "classroom" and not new.get("pin"):
        fail("Classroom mode needs a PIN")
    new = check_conf(new)
    if req.get("startpage"):
        copy_page(str(req["startpage"]))
    write_conf(new)
    if str(req.get("wifi_name") or "").strip():
        set_wifi(new)
    print("ok")


def stick_dirs():
    """Mounted USB sticks and SD cards (and the Cherrystone stick itself)."""
    found = []
    for base in ("/run/media",):
        try:
            users = os.listdir(base)
        except OSError:
            continue
        for u in users:
            try:
                found += [os.path.join(base, u, d) for d in sorted(os.listdir(os.path.join(base, u)))]
            except OSError:
                pass
    if os.path.ismount("/media/.boot"):
        found.append("/media/.boot")
    return [d for d in found if os.path.isdir(d)]


def on_stick(d):
    real = os.path.realpath(d)
    return os.path.isdir(real) and (real.startswith("/run/media/") or real == "/media/.boot") and os.path.ismount(
        real if real == "/media/.boot" else os.path.join("/", *real.split("/")[:5]))


def export(d):
    """The settings and the start page into cherrystone-settings on a stick.
    The Wi-Fi password is in there as plain text (the setup says so)."""
    conf = read_conf()
    need_pin(conf, sys.stdin.readline().strip())
    if not on_stick(d):
        fail("that isn't a USB stick")
    out = os.path.join(os.path.realpath(d), STICK_DIR)
    os.makedirs(out, exist_ok=True)
    write_conf(conf, os.path.join(out, "classroom.conf"), 0o644)
    if os.path.exists(PAGE):
        shutil.copyfile(PAGE, os.path.join(out, "startpage.html"))
    os.sync()
    print(out)


def import_(d):
    """Settings from a stick (made with export). Needs the PIN if this
    computer already has one."""
    conf = read_conf()
    need_pin(conf, sys.stdin.readline().strip())
    if not on_stick(d):
        fail("that isn't a USB stick")
    src = os.path.join(os.path.realpath(d), STICK_DIR)
    new = read_conf(os.path.join(src, "classroom.conf"))
    if not new.get("pin"):
        fail("the settings on that stick have no PIN")
    if os.path.isfile(os.path.join(src, "startpage.html")):
        copy_page(os.path.join(src, "startpage.html"))
    write_conf(new)
    set_wifi(new)
    print("ok")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "status":
        c = read_conf()
        print("mode=%s\nidle_minutes=%s\npin=%s" % (c["mode"], c["idle_minutes"], "yes" if c.get("pin") else "no"))
        return
    if cmd == "find":
        for d in stick_dirs():
            if os.path.isfile(os.path.join(d, STICK_DIR, "classroom.conf")):
                print(d)
        return
    if os.geteuid() != 0:
        fail("run this as root (through doas)")
    if cmd == "check":
        conf = read_conf()
        if not pin_ok(conf, sys.stdin.readline().strip()):
            time.sleep(2)
            sys.exit(3)
    elif cmd == "apply":
        apply()
    elif cmd == "export" and len(sys.argv) > 2:
        export(sys.argv[2])
    elif cmd == "import" and len(sys.argv) > 2:
        import_(sys.argv[2])
    elif cmd == "off":
        conf = read_conf()
        need_pin(conf, sys.stdin.readline().strip())
        conf["mode"] = "normal"
        write_conf(conf)
    else:
        fail(__doc__ or "usage: see the top of this file", 2)


if __name__ == "__main__":
    main()
