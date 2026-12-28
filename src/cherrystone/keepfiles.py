#!/usr/bin/env python3
# Keeps the files on a Windows disk while Cherrystone is installed over it.
# (/usr/local/sbin/cherrystone-keepfiles, run by cherrystone-install as root)
#   scan DISK                    what's on it that someone would miss, as JSON
#   drives DISK                  the USB drives it could be copied to, as JSON
#   save DISK DRIVE FROM TO [skip]  copy it to the USB drive, then read every file
#                                back and compare. Only exits with 0 if all of it
#                                is there. With skip, files Windows' disk can't
#                                give us are left out instead of stopping.
#   restore DRIVE UPPER FROM TO  put the copies in UPPER/home/.from-windows
#   settle HOMES HOME UID GID    move them from there into someone's home folder
# FROM and TO are which part of the installer's progress bar this is.
#
# The rules, since this may be somebody's only copy of their photos:
#  - the Windows disk is only ever read
#  - cherrystone-install doesn't touch the disk until save has exited with 0
#  - the copy on the USB drive is never deleted, not even after restore
import datetime
import errno
import fcntl
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys

WORK = "/run/cherrystone-keep.%d" % os.getpid()   # where disks get mounted
LOCK = "/run/cherrystone-keep.lock"
STATE = "/run/cherrystone-keep.json"          # which folder on the USB drive (save writes it, restore reads it)
RESULT = "/run/cherrystone-keep-result.json"  # how putting them back went (the installer reads it)
STAGE = ".from-windows"
LIST = ".cherrystone-files"                   # every file in the copy, with its size and checksum
ELSE = "Everything else"
CHUNK = 1 << 20

# Not copied. All compared in small letters.
SKIP_ANYWHERE = {"desktop.ini", "thumbs.db", "$recycle.bin", "recycler", "system volume information"}
SKIP_ROOT = {"windows", "winnt", "program files", "program files (x86)", "programdata", "perflogs", "recovery",
             "users", "documents and settings", "msocache", "config.msi", "windows.old", "boot", "bootmgr",
             "bootnxt", "bootsect.bak", "boot.ini", "ntldr", "ntdetect.com", "io.sys", "msdos.sys", "autoexec.bat",
             "config.sys", "pagefile.sys", "hiberfil.sys", "swapfile.sys", "dumpstack.log", "dumpstack.log.tmp",
             "intel", "amd", "nvidia", "drivers", "inetpub", "onedrivetemp", "esd", "efi"}
SKIP_PERSON = {"appdata", "application data", "local settings", "cookies", "nethood", "printhood", "recent",
               "sendto", "start menu", "templates", "intelgraphicsprofiles", "microsoftedgebackups"}
NOT_PEOPLE = {"default", "default user", "defaultuser0", "defaultapppool", "localservice",
              "networkservice", "wdagutilityaccount"}
SHARED = {"public", "all users"}
FOLDERS = {"documents": "Documents", "my documents": "Documents", "desktop": "Desktop", "pictures": "Pictures",
           "music": "Music", "videos": "Videos", "downloads": "Downloads"}

# Windows' file attributes (from the disk, through the ntfs3 driver)
SPARSE, OFFLINE, ENCRYPTED, RECALL_OPEN, RECALL_READ = 0x200, 0x1000, 0x4000, 0x40000, 0x400000


class Problem(Exception):
    """Something to tell the person, in plain words."""


def out(cmd):
    try:
        return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def run(*cmd):
    return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


# ------------------------------------------------------------------ disks

def kind_of(dev):
    """What's on a partition, from its first bytes."""
    try:
        with open(dev, "rb") as f:
            b = f.read(0x10050)
    except OSError:
        return "unreadable"
    if b[3:11] == b"-FVE-FS-":
        return "bitlocker"
    if b[3:11] == b"NTFS    ":
        return "ntfs"
    if b[3:11] == b"EXFAT   ":
        return "exfat"
    if b[82:87] == b"FAT32" or b[54:57] == b"FAT":
        return "vfat"
    if b[1080:1082] == b"\x53\xef":
        return "linux"
    if b[:4] == b"LUKS" or b[0x10040:0x10048] == b"_BHRfS_M" or b[:4] == b"XFSB":
        return "linux"
    if b[1024:1026] in (b"H+", b"HX") or b[32:36] == b"NXSB":
        return "mac"
    return ""


def parts(disk):
    """[(device, size, label)] of a disk's partitions (or the disk itself, if it has none)."""
    found, whole = [], []
    for line in out(["lsblk", "-lnbpo", "NAME,TYPE,SIZE,LABEL", disk]).splitlines():
        f = line.split(None, 3)
        if len(f) < 3 or not f[2].isdigit():
            continue
        one = (f[0], int(f[2]), f[3].strip() if len(f) > 3 else "")
        (whole if f[1] == "disk" else found).append(one)
    return found or whole


def mounted_at(dev):
    for line in open("/proc/mounts"):
        f = line.split()
        if f[0] == dev:
            return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), f[1]), f[3].split(",")
    return None, []


def mount(dev, kind, where, write=False):
    os.makedirs(where, exist_ok=True)
    how = "rw,noatime" if write else "ro,noatime"
    # Reading Windows' disk goes through the kernel's own driver: it can read
    # OneDrive's folders, which ntfs-3g can't. Writing goes through ntfs-3g.
    ways = {"ntfs": [("ntfs-3g", how)] if write else [("ntfs3", how + ",iocharset=utf8")],
            "vfat": [("vfat", how + ",utf8=1")], "exfat": [("exfat", how)], "linux": [("ext4", how)]}
    return any(run("mount", "-t", t, "-o", o, dev, where) for t, o in ways.get(kind, []))


def unmount_all():
    if os.path.isdir(WORK):
        for n in sorted(os.listdir(WORK)):
            p = os.path.join(WORK, n)
            if os.path.ismount(p):
                run("umount", p) or run("umount", "-l", p)
            if not os.path.ismount(p):
                os.rmdir(p)
        if not os.listdir(WORK):
            os.rmdir(WORK)


# ------------------------------------------------------------------ what to keep

def attributes(path):
    try:
        return int.from_bytes(os.getxattr(path, "system.ntfs_attrib", follow_symlinks=False)[:4], "little")
    except OSError:
        return 0


def asleep(root):
    """Windows' Fast Startup leaves the disk half in use when it "shuts down"."""
    for n in os.listdir(root):
        if n.lower() == "hiberfil.sys":
            try:
                with open(os.path.join(root, n), "rb") as f:
                    return f.read(4).lower() == b"hibr"
            except OSError:
                return True
    return False


def plan(root):
    """Which folders on a Windows disk are somebody's: [(name, person?, folder, what to leave out)]"""
    found, top = [], {n.lower(): n for n in os.listdir(root)}
    is_windows = "users" in top or "documents and settings" in top
    for homes in ("users", "documents and settings"):
        base = os.path.join(root, top.get(homes, ""))
        # ("Documents and Settings" on newer Windows is a link to Users)
        if homes not in top or os.path.islink(base) or not os.path.isdir(base):
            continue
        for n in sorted(os.listdir(base)):
            p = os.path.join(base, n)
            if n.lower() not in NOT_PEOPLE and os.path.isdir(p) and not os.path.islink(p):
                found.append((n, True, p, SKIP_PERSON))
    found.append((ELSE, False, root, SKIP_ROOT))
    return found, is_windows


def files(folder, leave_out):
    """Every file and folder in it: (path from there, lstat or None, what's wrong or None).
    What's wrong: "online" (only in OneDrive, not on this disk) or an error."""
    todo = [""]
    while todo:
        rel = todo.pop()
        try:
            names = sorted(os.listdir(os.path.join(folder, rel)))
        except OSError as e:
            yield rel, None, e.strerror or "can't be read"
            continue
        for n in names:
            low = n.lower()
            if low in SKIP_ANYWHERE or (not rel and (low in leave_out or low.startswith(("ntuser", "$")))):
                continue
            r = os.path.join(rel, n)
            p = os.path.join(folder, r)
            try:
                st = os.lstat(p)
            except OSError as e:
                yield r, None, e.strerror or "can't be read"
                continue
            if stat.S_ISLNK(st.st_mode):
                # Windows' own shortcuts to folders (like "My Music" in Documents): the
                # folder they point to is copied by itself
                continue
            a = attributes(p)
            if stat.S_ISDIR(st.st_mode):
                yield (r, st, "online") if a & RECALL_OPEN else (r, st, None)
                if not a & RECALL_OPEN:
                    todo.append(r)
            elif stat.S_ISREG(st.st_mode):
                if a & (OFFLINE | RECALL_OPEN | RECALL_READ) or (a & SPARSE and not st.st_blocks and st.st_size >= 4096):
                    # Reading it here would give a file full of nothing
                    yield r, st, "online"
                elif a & ENCRYPTED:
                    yield r, st, "encrypted by Windows"
                else:
                    yield r, st, None


def look(disk):
    """Mounts what's readable on the disk: ([(name, person?, folder, leave out)], [trouble], [left out])"""
    found, trouble, skipped, names = [], [], [], set()
    for i, (dev, size, name) in enumerate(parts(disk)):
        kind = kind_of(dev)
        gb = "%.0f GB" % (size / 1e9) if size >= 1e9 else "%.0f MB" % (size / 1e6)
        if kind == "bitlocker":
            trouble.append({"what": "locked", "size": gb})
        elif kind in ("linux", "mac"):
            trouble.append({"what": kind, "size": gb})
        elif kind in ("ntfs", "vfat", "exfat"):
            at = os.path.join(WORK, "windows%d" % i)
            old, _ = mounted_at(dev)
            if old and old != at:
                run("umount", old)
            if not os.path.ismount(at) and not mount(dev, kind, at):
                trouble.append({"what": "unreadable", "size": gb})
                continue
            try:
                if asleep(at):
                    trouble.append({"what": "asleep", "size": gb})
                    continue
                what, is_windows = plan(at)
            except OSError:
                trouble.append({"what": "unreadable", "size": gb})
                continue
            low = {n.lower() for n in os.listdir(at)}
            if not is_windows and (("efi" in low and size < 2e9) or name == "CHERRYBOOT"):
                continue                                          # only for starting the computer
            if not is_windows and re.search(r"recover|restore|winre|system reserved", name, re.I):
                if low - SKIP_ANYWHERE - SKIP_ROOT:
                    skipped.append("%s (%s)" % (name, gb))
                continue
            for n, person, folder, leave_out in what:
                base, k = n, 2
                while n.lower() in names:                         # two disks, or two people called the same
                    n, k = "%s (%d)" % (base, k), k + 1
                names.add(n.lower())
                found.append((n, person, folder, leave_out))
        elif size > 1e9:
            trouble.append({"what": "unreadable", "size": gb})
    return found, trouble, skipped


def scan(disk):
    found, trouble, skipped = look(disk)
    people, total, count, online, biggest = [], 0, 0, 0, 0
    for name, person, folder, leave_out in found:
        size = n = 0
        for rel, st, wrong in files(folder, leave_out):
            if wrong == "online":
                online += 1
            elif st and stat.S_ISREG(st.st_mode):
                size += st.st_size
                biggest = max(biggest, st.st_size)
                n += 1
            elif wrong:
                n += 1                       # can't be read: still something they'd miss
        if n:
            people.append({"name": name, "person": person, "size": size, "files": n})
            total += size
            count += n
    return {"found": people, "size": total, "files": count, "online": online, "biggest": biggest,
            "trouble": trouble, "skipped": skipped}


# ------------------------------------------------------------------ USB drives

def room_for(size, count, drive_block):
    """Space a copy needs: files take whole blocks, and leave a little over."""
    return size + count * drive_block + 50 * 1000 * 1000


def drives(disk):
    boot = next((l.split()[0] for l in open("/proc/mounts") if l.split()[1] == "/media/.boot"), "")
    found = []
    listed = json.loads(out(["lsblk", "-Jbpo", "NAME,TYPE,SIZE,LABEL,MODEL,TRAN,RM"]) or "{}").get("blockdevices", [])
    for d in listed:
        name = d["name"]
        usb = d.get("tran") == "usb" or str(d.get("rm")).lower() in ("1", "true") or "/mmcblk" in name
        if d["type"] != "disk" or not usb or name == disk or not int(d["size"] or 0):
            continue
        kids = [c for c in d.get("children", []) if c["type"] == "part"] or [d]
        if boot and any(c["name"] == boot for c in kids + [d]):
            continue                                              # what Cherrystone is running from
        for c in kids:
            kind, size = kind_of(c["name"]), int(c["size"] or 0)
            if size < 100e6:
                continue
            one = {"dev": c["name"], "name": (c.get("label") or d.get("model") or "USB drive").strip(),
                   "size": size, "free": 0, "block": 4096, "kind": kind, "why": ""}
            at, how = mounted_at(c["name"])
            mine = not at
            if mine:
                at = os.path.join(WORK, "look")
                if not mount(c["name"], kind, at):
                    at = None
            if at:
                v = os.statvfs(at)
                one["free"], one["block"] = v.f_bavail * v.f_frsize, v.f_frsize
                if mine:
                    run("umount", at)
            else:
                one["why"] = {"bitlocker": "Locked with BitLocker", "mac": "Set up for a Mac, so it can't be used here",
                              "": "Not formatted"}.get(kind, "Can't be read")
            found.append(one)
    return found


# ------------------------------------------------------------------ copying

class Bar:
    def __init__(self, lo, hi, total):
        self.lo, self.hi, self.total, self.done, self.last = lo, hi, max(1, total), 0, -1

    def add(self, n):
        self.done += n
        now = self.lo + int((self.hi - self.lo) * min(1.0, self.done / self.total))
        if now != self.last:
            self.last = now
            print(now, flush=True)


def say(text):
    print("# " + text, flush=True)


def checksum(path, bar=None):
    h = hashlib.blake2b(digest_size=20)
    with open(path, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                return h.hexdigest()
            h.update(b)
            if bar:
                bar.add(len(b))


def drive_trouble(e):
    if e.errno == errno.ENOSPC:
        return Problem("The USB drive is full. Use a bigger one")
    if e.errno == errno.EFBIG:
        return Problem("One of the files is too big for how this USB drive is formatted. Use another drive")
    return Problem("The USB drive stopped working while copying. Check it's plugged in, or use another one")


def copy_one(src, dst, bar):
    """Copies a file and returns its checksum. An OSError here is about src; trouble with the drive is a Problem."""
    h = hashlib.blake2b(digest_size=20)
    with open(src, "rb") as f:
        try:
            g = open(dst, "wb")
        except OSError as e:
            if e.errno in (errno.EINVAL, errno.ENAMETOOLONG, errno.EILSEQ):
                raise                                             # a name the drive can't have: skip just this one
            raise drive_trouble(e)
        try:
            while True:
                b = f.read(CHUNK)
                if not b:
                    break
                h.update(b)
                try:
                    g.write(b)
                except OSError as e:
                    raise drive_trouble(e)
                bar.add(len(b))
        finally:
            try:
                g.close()
            except OSError as e:
                raise drive_trouble(e)
    return h.hexdigest()


def save(disk, drive, lo, hi, skip):
    if drive == disk or drive in [p[0] for p in parts(disk)]:
        raise Problem("The files can't be copied to the same disk")
    say("Copying your files")
    if skip and already(disk, drive):
        print(hi, flush=True)
        return
    found, trouble, _ = look(disk)
    if not found:
        raise Problem("The files on the disk can't be read anymore")

    at, how = mounted_at(drive)
    if at and "rw" not in how:
        run("umount", at)
        at = None
    if not at:
        at = os.path.join(WORK, "usb")
        if not mount(drive, kind_of(drive), at, write=True):
            raise Problem("The USB drive can't be written to. Try another one")

    todo, bad, online, total = [], [], [], 0
    for name, person, folder, leave_out in found:
        for rel, st, wrong in files(folder, leave_out):
            shown = os.path.join(name, rel)
            if wrong == "online":
                online.append(shown)
            elif wrong:
                bad.append((shown, wrong))
            else:
                todo.append((shown, os.path.join(folder, rel), st))
                total += st.st_size if stat.S_ISREG(st.st_mode) else 0
    v = os.statvfs(at)
    base = "Files from Windows " + datetime.date.today().isoformat()
    top, k = os.path.join(at, base), 2
    while os.path.exists(top) and not same_disk(top, disk):
        top, k = os.path.join(at, "%s (%d)" % (base, k)), k + 1
    # (trying again after something went wrong uses the same folder)
    have = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(top) for f in fs)
    if v.f_bavail * v.f_frsize < room_for(max(0, total - have), len(todo), v.f_frsize):
        raise Problem("There isn't enough space on the USB drive. Use a bigger one")

    try:
        os.makedirs(top, exist_ok=True)
        with open(os.path.join(top, ".disk"), "w") as f:
            f.write(disk_id(disk))
    except OSError as e:
        raise drive_trouble(e)
    mid = lo + (hi - lo) * 2 // 3
    bar, done = Bar(lo, mid, total), []
    for shown, src, st in todo:
        dst = os.path.join(top, shown)
        try:
            if stat.S_ISDIR(st.st_mode):
                os.makedirs(dst, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
        except OSError as e:
            if e.errno in (errno.EINVAL, errno.ENAMETOOLONG, errno.EILSEQ):
                bad.append((shown, e.strerror))
                continue
            raise drive_trouble(e)
        try:
            h = copy_one(src, dst, bar)
        except OSError as e:
            bad.append((shown, e.strerror or "can't be read"))
            if os.path.exists(dst):
                os.remove(dst)                                    # half a file is worse than none
            continue
        try:
            os.utime(dst, (st.st_mtime, st.st_mtime))
        except OSError:
            pass
        done.append((shown, os.path.getsize(dst), h))

    # Really on the drive, and not just in memory: write it all out, forget it, and read it back
    say("Checking every file")
    os.sync()
    with open("/proc/sys/vm/drop_caches", "w") as f:
        f.write("3")
    bar = Bar(mid, hi, total)
    for shown, size, h in done:
        p = os.path.join(top, shown)
        try:
            good = os.path.getsize(p) == size and checksum(p, bar) == h
        except OSError:
            good = False
        if not good:
            raise Problem("The USB drive didn't keep the files right. Don't trust it, use another one")

    try:
        with open(os.path.join(top, LIST), "w") as f:
            for one in done:
                f.write(json.dumps(one) + "\n")
        note = os.path.join(top, "Not copied.txt")
        if os.path.exists(note):
            os.remove(note)
        if bad or online:
            with open(note, "w", encoding="utf-8", errors="replace", newline="\r\n") as f:
                if bad:
                    f.write("These couldn't be read:\n\n" + "".join("%s (%s)\n" % b for b in bad) + "\n")
                if online:
                    f.write("These are only in OneDrive, so they weren't on the computer:\n\n" +
                            "".join(o + "\n" for o in online))
    except OSError as e:
        raise drive_trouble(e)
    os.sync()
    write(STATE, {"drive": drive, "disk": disk_id(disk), "folder": os.path.basename(top),
                  "people": [n for n, person, _, _ in found if person]})
    if bad and not skip:
        some = ", ".join(b[0] for b in bad[:3]) + (" and more" if len(bad) > 3 else "")
        raise Problem("BAD %d file%s couldn't be read: %s" % (len(bad), "" if len(bad) == 1 else "s", some))


def already(disk, drive):
    """Was everything that can be read copied and checked a moment ago? (then "go on without
    the others" doesn't have to do it all again)"""
    try:
        with open(STATE) as f:
            state = json.load(f)
        at, _ = mounted_at(drive)
        if not at:
            at = os.path.join(WORK, "usb")
            mount(drive, kind_of(drive), at)
        return (state["disk"] == disk_id(disk) and state["drive"] == drive and
                os.path.isfile(os.path.join(at, state["folder"], LIST)))
    except (OSError, ValueError, KeyError):
        return False


def disk_id(disk):
    """Something that tells this disk from another one."""
    return "|".join(sorted(out(["lsblk", "-nbo", "SIZE,MODEL,SERIAL", disk]).split()))


def same_disk(top, disk):
    try:
        with open(os.path.join(top, ".disk")) as f:
            return f.read() == disk_id(disk)
    except OSError:
        return False


def write(path, what):
    with open(path + ".new", "w") as f:
        json.dump(what, f)
    os.chmod(path + ".new", 0o644)
    os.replace(path + ".new", path)


# ------------------------------------------------------------------ putting them back

def restore(drive, upper, lo, hi):
    """Never stops the install: whatever happens, the copy is on the USB drive."""
    say("Putting your files back")
    result = {"put": 0, "bad": 0, "why": "", "folder": ""}
    try:
        with open(STATE) as f:
            state = json.load(f)
        result["folder"] = state["folder"]
        at, _ = mounted_at(drive)
        if not at:
            at = os.path.join(WORK, "usb")
            if not mount(drive, kind_of(drive), at):
                raise OSError(errno.EIO, "can't open the USB drive")
        top = os.path.join(at, state["folder"])
        with open(os.path.join(top, LIST)) as f:
            todo = [json.loads(l) for l in f]
        total = sum(t[1] for t in todo)
        v = os.statvfs(upper)
        if v.f_bavail * v.f_frsize < room_for(total, len(todo), v.f_frsize) + 1000 * 1000 * 1000:
            result["why"] = "space"
            return
        homes = os.path.join(upper, "home")
        if not os.path.isdir(homes):
            os.makedirs(homes)
            os.chmod(homes, 0o755)
        stage = os.path.join(homes, STAGE)
        os.makedirs(stage)
        os.chmod(stage, 0o700)
        bar = Bar(lo, hi, total)
        for shown, size, h in todo:
            src, dst = os.path.join(top, shown), os.path.join(stage, shown)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                got = copy_one(src, dst, bar)
            except OSError:
                got = ""
            if got != h:
                result["bad"] += 1
                if os.path.exists(dst):
                    os.remove(dst)
                continue
            t = os.stat(src).st_mtime
            os.utime(dst, (t, t))
            result["put"] += 1
        write(os.path.join(stage, ".people"), state["people"])
        os.sync()
    except (OSError, ValueError, KeyError, Problem) as e:
        print("putting files back: %s" % e, file=sys.stderr)
        result["why"] = "stopped"
    finally:
        write(RESULT, result)


def settle(homes, home, uid, gid):
    """One person's files go in the folders with the same names. With more people, or for anything
    else, they go in a folder called From Windows."""
    stage = os.path.join(homes, STAGE)
    if not os.path.isdir(stage):
        return
    try:
        with open(os.path.join(stage, ".people")) as f:
            people = [n for n in json.load(f) if os.path.isdir(os.path.join(stage, n))]
        os.remove(os.path.join(stage, ".people"))
    except (OSError, ValueError):
        people = []
    for d, _, fs in os.walk(stage):
        for n in [""] + fs:
            p = os.path.join(d, n) if n else d
            os.chown(p, uid, gid, follow_symlinks=False)
            os.chmod(p, 0o644 if n else 0o755)

    def folder(p):
        if not os.path.isdir(p):
            folder(os.path.dirname(p))
            os.mkdir(p)
            os.chown(p, uid, gid)
        return p

    def move(src, dst):
        if os.path.isdir(src) and os.path.isdir(dst):
            for n in os.listdir(src):
                move(os.path.join(src, n), os.path.join(dst, n))
            os.rmdir(src)
            return
        name, dot, k = os.path.splitext(dst)[0], os.path.splitext(dst)[1], 1
        while os.path.lexists(dst):                               # never over something that's there
            dst = "%s (from Windows%s)%s" % (name, "" if k == 1 else " %d" % k, dot)
            k += 1
        folder(os.path.dirname(dst))
        shutil.move(src, dst)

    rest = os.path.join(home, "From Windows")
    real = [n for n in people if n.lower() not in SHARED]
    if len(real) == 1:
        me = os.path.join(stage, real[0])
        for n in sorted(os.listdir(me)):
            p = os.path.join(me, n)
            if n.lower() in FOLDERS and os.path.isdir(p):
                move(p, os.path.join(home, FOLDERS[n.lower()]))
            elif n.lower().startswith("onedrive") and os.path.isdir(p):
                # OneDrive often takes over Desktop, Documents and Pictures
                for m in sorted(os.listdir(p)):
                    q = os.path.join(p, m)
                    if m.lower() in FOLDERS and os.path.isdir(q):
                        move(q, os.path.join(home, FOLDERS[m.lower()]))
                if os.listdir(p):
                    move(p, os.path.join(rest, n))
            else:
                move(p, os.path.join(rest, n))
        shutil.rmtree(me, ignore_errors=False)
    for n in sorted(os.listdir(stage)):
        move(os.path.join(stage, n), os.path.join(rest, n))
    os.rmdir(stage)


def main(a):
    if not a:
        sys.exit("usage: cherrystone-keepfiles scan|drives|save|restore|settle ...")
    # One at a time: the installer looks for USB drives every few seconds
    lock = open(LOCK, "w") if a[0] != "settle" else None
    if lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
    try:
        if a[0] == "scan" and len(a) == 2:
            print(json.dumps(scan(a[1])))
        elif a[0] == "drives" and len(a) == 2:
            print(json.dumps(drives(a[1])))
        elif a[0] == "save" and len(a) in (5, 6):
            save(a[1], a[2], int(a[3]), int(a[4]), a[5:] == ["skip"])
        elif a[0] == "restore" and len(a) == 5:
            restore(a[1], a[2], int(a[3]), int(a[4]))
        elif a[0] == "settle" and len(a) == 5:
            settle(a[1], a[2], int(a[3]), int(a[4]))
        else:
            sys.exit("usage: cherrystone-keepfiles scan|drives|save|restore|settle ...")
    except Problem as e:
        print("ERROR: %s" % e, file=sys.stderr)
        sys.exit(2)
    finally:
        unmount_all()


if __name__ == "__main__":
    main(sys.argv[1:])
