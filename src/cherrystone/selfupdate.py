#!/usr/bin/env python3
# Updates an installed Cherrystone. (/usr/local/sbin/cherrystone-selfupdate)
#   check     is there a newer one? (anyone can run it)
#   start     download it, check it and get it ready, in the background (root)
#   good      the desktop came up, so keep this version (root, every start)
#
# The disk has room for two copies of the system, a and b:
#   a   /cherrystone.sfs     /boot/vmlinuz   /boot/initramfs
#   b   /b/cherrystone.sfs   /b/vmlinuz      /b/initramfs
# (and the kernels again on the CHERRYBOOT partition, for UEFI computers).
# An update goes in the one that isn't running, and the boot loader is told to
# start it once. If the desktop comes up, "good" makes it the normal one. If
# not, turning the computer off and on starts the old one again.
# Your files and settings (/persist) are the same for both.
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

API = "https://api.github.com/repos/damonite-dev/cherrystone-os/releases?per_page=1"
DISK = "/media/.boot"
WORK = DISK + "/update"                 # the download, and what's waiting to be tried
WAITING = WORK + "/waiting.json"
STATE = "/run/cherrystone-selfupdate.json"   # how it's going (Settings > Updates reads it)
LOCK = "/run/cherrystone-selfupdate.lock"
FILES = {"a": ("cherrystone.sfs", "boot/vmlinuz", "boot/initramfs"),
         "b": ("b/cherrystone.sfs", "b/vmlinuz", "b/initramfs")}
ESP = "/run/cherrystone-update-esp"
ISO = "/run/cherrystone-update-iso"


class Problem(Exception):
    """Something to tell the person, in plain words."""


def read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def load(path):
    try:
        return json.loads(read(path) or "{}")
    except ValueError:
        return {}


def write(path, text):
    """All of it or none of it, even if the power goes."""
    with open(path + ".new", "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.rename(path + ".new", path)


def say(state, **more):
    write(STATE, json.dumps(dict(more, state=state)))
    os.chmod(STATE, 0o644)


def words(path="/proc/cmdline"):
    return read(path).split()


def installed():
    return "cherrystone.live" not in words() and os.path.isdir(DISK + "/persist")


def running():
    return "b" if "cherrystone.slot=b" in words() else "a"


def parts(version):
    """0.9-beta -> (0, 9, 0, 0), 0.9 -> (0, 9, 0, 1): a finished one beats its beta."""
    number, _, beta = version.lstrip("v").partition("-")
    n = [int(re.sub(r"\D", "", p) or 0) for p in number.split(".")][:3]
    return tuple(n + [0] * (3 - len(n)) + [0 if beta else 1])


def fetch(url, start=0):
    head = {"User-Agent": "cherrystone-update"}
    if start:
        head["Range"] = "bytes=%d-" % start
    return urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=30)


def newest():
    """The newest release, if it's newer than this one: version, name, url, size, sha256."""
    try:
        with fetch(API) as r:
            release = json.loads(r.read(4 << 20))[0]
    except (OSError, ValueError, IndexError, KeyError):
        raise Problem("Couldn't check for updates. Are you online?")
    tag = release.get("tag_name", "")
    if not re.fullmatch(r"v?\d+(\.\d+){0,2}(-[A-Za-z0-9.]+)?", tag):
        raise Problem("Couldn't check for updates. Try again later.")
    if parts(tag) <= parts(read("/etc/cherrystone-release", "0")):
        return None
    arch = "x86_64" if os.uname().machine == "x86_64" else "x86"
    found = {"version": tag.lstrip("v"), "name": release.get("name") or "Cherrystone " + tag.lstrip("v")}
    for a in release.get("assets", []):
        digest = a.get("digest") or ""
        if a.get("name") == "cherrystone-%s.iso" % arch and re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            found.update(url=a["browser_download_url"], size=int(a["size"]), sha256=digest[7:])
    return found


# ------------------------------------------------------------- the boot loaders

def disk_part():
    return next((l.split()[0] for l in read("/proc/mounts").splitlines() if l.split()[1] == DISK), "")


def esp_part():
    """CHERRYBOOT on the same disk ("" on installs without it: BIOS only)."""
    dev = disk_part()
    whole = re.sub(r"p\d+$", "", dev) if re.match(r"/dev/(nvme|mmcblk|loop)", dev) else re.sub(r"\d+$", "", dev)
    out = subprocess.run(["blkid"], stdout=subprocess.PIPE, text=True).stdout
    for l in out.splitlines():
        if 'LABEL="CHERRYBOOT"' in l and l.startswith(whole):
            return l.split(":")[0]
    return ""


class Esp:
    """The CHERRYBOOT partition, mounted while it's needed (None if there isn't one)."""
    def __enter__(self):
        self.on = esp_part()
        if not self.on:
            return None
        os.makedirs(ESP, exist_ok=True)
        subprocess.run(["mount", "-t", "vfat", self.on, ESP], check=True)
        return ESP

    def __exit__(self, *_):
        if self.on:
            os.sync()
            subprocess.run(["umount", ESP], check=True)


def grubenv(esp, **values):
    """GRUB's own little settings file: exactly 1024 bytes, changed in place
    because GRUB writes to the same spot on the disk when it starts."""
    text = "# GRUB Environment Block\n" + "".join("%s=%s\n" % kv for kv in values.items())
    path = esp + "/boot/grub/grubenv"
    with open(path, "r+b" if os.path.exists(path) else "wb") as f:
        f.write(text.encode().ljust(1024, b"#"))
        f.flush()
        os.fsync(f.fileno())


def boot_menu(normal, other=None):
    """syslinux.cfg (BIOS): `normal` starts by itself, `other` is under it in
    the hidden menu."""
    path = DISK + "/boot/syslinux/syslinux.cfg"
    old = read(path)
    top = old[:re.search(r"^DEFAULT ", old, re.M).start()]
    options = re.search(r"^\s*APPEND (.*)$", old, re.M).group(1).replace(" cherrystone.slot=b", "")
    text = top + "DEFAULT cherrystone-%s\n" % normal
    for slot in [normal] + ([other] if other else []):
        _, kernel, initramfs = FILES[slot]
        text += ("\nLABEL cherrystone-%s\n\tMENU LABEL %s\n\tKERNEL /%s\n\tINITRD /%s\n\tAPPEND %s%s\n" % (
            slot, "Cherrystone" if slot == normal else "Cherrystone (the other version)", kernel, initramfs,
            options, " cherrystone.slot=b" if slot == "b" else ""))
    write(path, text)


def once(slot):
    subprocess.run(["extlinux"] + (["--once=cherrystone-" + slot] if slot else ["--clear-once"])
                   + [DISK + "/boot/syslinux"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def remove(slot):
    """Empties a copy (never the running one)."""
    assert slot != running()
    boot_menu(running())
    once(None)
    with Esp() as esp:
        if esp:
            grubenv(esp, slot=running(), once="")
            for f in FILES[slot][1:]:
                if os.path.exists(esp + "/" + f):
                    os.remove(esp + "/" + f)
    for f in FILES[slot]:
        if os.path.exists(DISK + "/" + f):
            os.remove(DISK + "/" + f)
    os.sync()


# ------------------------------------------------------------------ the update

def download(new):
    iso = WORK + "/%s.iso" % new["sha256"][:16]
    for f in os.listdir(WORK):                  # an older download that's no use now
        if f.endswith(".iso") and WORK + "/" + f != iso:
            os.remove(WORK + "/" + f)
    tries = 0
    while True:
        have = os.path.getsize(iso) if os.path.exists(iso) else 0
        if have >= new["size"]:
            break
        try:
            with fetch(new["url"], have) as r, open(iso, "ab" if have and r.status == 206 else "wb") as f:
                have = f.tell()
                shown = 0
                while True:
                    block = r.read(1 << 18)
                    if not block:
                        break
                    f.write(block)
                    have += len(block)
                    if have > new["size"]:
                        break
                    tries = 0
                    if time.time() - shown > 1:
                        shown = time.time()
                        say("downloading", version=new["version"], done=have, size=new["size"])
        except (OSError, urllib.error.URLError) as e:
            if getattr(e, "errno", None) == 28:
                raise Problem("The disk is full. Delete some files and try again.")
        if have < new["size"]:                  # dropped: wait a bit, carry on from there
            tries += 1
            if tries > 20:
                raise Problem("The download stopped. It carries on from here when you try again.")
            time.sleep(min(30, 3 * tries))
    say("checking", version=new["version"])
    h = hashlib.sha256()
    with open(iso, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    if os.path.getsize(iso) != new["size"] or h.hexdigest() != new["sha256"]:
        os.remove(iso)
        raise Problem("The download was damaged, so it wasn't used. Try again.")
    return iso


def copy(src, dst, progress=None):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(src, "rb") as i, open(dst, "wb") as o:
        for block in iter(lambda: i.read(4 << 20), b""):
            o.write(block)
            if progress:
                progress(o.tell())
        o.flush()
        os.fsync(o.fileno())


def put_in(iso, new, slot):
    """Copies the new version from its ISO into the empty copy, and has it
    start next time (once)."""
    os.makedirs(ISO, exist_ok=True)
    subprocess.run(["mount", "-t", "iso9660", "-o", "ro,loop", iso, ISO], check=True)
    try:
        src = [ISO + "/" + f for f in FILES["a"]]
        size = os.path.getsize(src[0])
        copy(src[0], DISK + "/" + FILES[slot][0],
             lambda n: say("installing", version=new["version"], done=n, size=size))
        for s, d in zip(src[1:], FILES[slot][1:]):
            copy(s, DISK + "/" + d)
        with Esp() as esp:
            if esp:
                for s, d in zip(src[1:], FILES[slot][1:]):
                    copy(s, esp + "/" + d)
    finally:
        subprocess.run(["umount", ISO])
    os.remove(iso)
    os.sync()
    write(WAITING, json.dumps({"version": new["version"], "slot": slot, "boot": read("/proc/sys/kernel/random/boot_id")}))
    boot_menu(running(), slot)
    once(slot)
    with Esp() as esp:
        if esp:
            grubenv(esp, slot=running(), once=slot)


def start():
    if not installed():
        raise Problem("Only a Cherrystone that's installed on the computer can update itself.")
    if load(WAITING).get("slot"):
        return say("ready", version=load(WAITING)["version"])
    say("looking")
    new = newest()
    if not new:
        return say("newest")
    if "url" not in new:
        raise Problem("The new version isn't ready to download yet. Try again later.")
    os.makedirs(WORK, exist_ok=True)
    slot = "a" if running() == "b" else "b"
    remove(slot)
    have = sum(os.path.getsize(WORK + "/" + f) for f in os.listdir(WORK) if f.startswith(new["sha256"][:16]))
    need = 2 * new["size"] - have + (200 << 20)
    free = shutil.disk_usage(DISK).free
    if free < need:
        raise Problem("The update needs %.1f GB of free space, and there's %.1f GB. Delete some files and try again."
                      % (need / 1e9, free / 1e9))
    put_in(download(new), new, slot)
    say("ready", version=new["version"])


def good():
    """The desktop is up. After an update: keep it, or notice that it's the
    old version that's running because the new one didn't start."""
    if not installed():
        return
    wait = load(WAITING)
    if not wait.get("slot"):
        return
    if wait["slot"] == running():
        other = "a" if running() == "b" else "b"
        with Esp() as esp:
            if esp:
                grubenv(esp, slot=running(), once="")
        boot_menu(running(), other)
        os.remove(WAITING)
        os.sync()
        say("updated", version=wait["version"])
    elif wait.get("boot") != read("/proc/sys/kernel/random/boot_id"):
        remove(wait["slot"])
        os.remove(WAITING)
        write(WORK + "/didnt-start", wait["version"])
        say("didnt-start", version=wait["version"])


def background(work):
    lock = open(LOCK, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return                                  # already going
    if os.fork():
        return
    os.setsid()
    null = os.open("/dev/null", os.O_RDWR)
    for n in (0, 1, 2):
        os.dup2(null, n)
    try:
        work()
    except Problem as e:
        say("problem", text=str(e))
    except Exception as e:                      # (not a bare traceback nobody sees)
        say("problem", text="The update didn't work. The Cherrystone you have is fine.", why=repr(e))
    os._exit(0)


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "check":
        try:
            new = newest()
        except Problem as e:
            print(json.dumps({"problem": str(e)}))
            return
        out = dict(new or {}, newer=bool(new), installed=installed())
        if new and read(WORK + "/didnt-start") == new["version"]:
            out["didnt_start"] = True
        print(json.dumps(out))
    elif os.getuid() != 0:
        sys.exit("cherrystone-selfupdate: needs root")
    elif what == "start":
        background(start)
    elif what == "good":
        good()
    else:
        sys.exit("cherrystone-selfupdate check|start|good")


main()
