#!/bin/sh
# Cherrystone extras, sourced by rootfs-config.sh (same $tmp, $BRAND, helpers):
# quick settings, Wi-Fi picker, sliders, notification history, lock screen,
# web apps, install to disk, and "Save my stuff".

# =========================================================== quick settings

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-quick <<'EOF'
#!/bin/sh
# Click the clock: quick settings (part of cherrystone-settings). Clicking
# again, pressing Esc or clicking anywhere else closes it.
exec cherrystone-settings quick
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-slider <<'EOF'
#!/bin/sh
# cherrystone-slider volume|brightness (part of cherrystone-ui)
exec cherrystone-ui "slider" "$1"
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-wifi <<'EOF'
#!/bin/sh
# Pick a Wi-Fi network and connect (part of cherrystone-ui)
exec cherrystone-ui wifi
EOF

# ===================================================== notification history

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-notifications <<'EOF'
#!/bin/sh
# Missed notifications and Do not disturb (part of cherrystone-ui)
exec cherrystone-ui notifications
EOF

# ================================================================ lock screen

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-lock <<'EOF'
#!/bin/sh
# Lock the screen. Without a lock password, press Enter to unlock;
# set a password in Settings > Lock password.
pgrep -x i3lock >/dev/null && exit 0
img="/tmp/cherrystone-lock.$(id -u).png"
cherrystone-lockimage "$img" 2>/dev/null && exec i3lock -n -f -i "$img"
exec i3lock -n -c f1f3f4
EOF

# The lock screen's picture, in the sign-in screen's look: your wallpaper,
# picture and name, with room in the middle for i3lock's typing ring.
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-lockimage <<'EOF'
#!/usr/bin/env python3
import os, subprocess, sys
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib

HOME = os.path.expanduser("~")
def read(p):
    try:
        return open(p).read().strip()
    except OSError:
        return ""

scr = Gdk.Screen.get_default()
w, h = scr.get_width(), scr.get_height()
css = Gtk.CssProvider()
try:                                       # Personalize > Accent colour
    import sys as _sys
    _sys.path.insert(0, "/usr/lib/cherrystone")
    from accent import accent as _accent
except Exception:
    def _accent(css):
        return css
css.load_from_data(_accent(b"""
.pod { background: rgba(255,255,255,0.9); border-radius: 0; padding: 16px 40px; }
.name { font-size: 20px; font-weight: bold; color: #202124; }
.hint { background: rgba(255,255,255,0.9); border-radius: 0; padding: 6px 16px; color: #3c4043; }
"""))
Gtk.StyleContext.add_provider_for_screen(scr, css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)

win = Gtk.OffscreenWindow()
ov = Gtk.Overlay()
win.add(ov)
wall = read(HOME + "/.config/cherrystone/wallpaper")
if not os.path.isfile(wall):
    wall = "/usr/share/backgrounds/cherrystone/blossom-light.png"
try:
    pb = GdkPixbuf.Pixbuf.new_from_file(wall)
    k = max(w / pb.get_width(), h / pb.get_height())
    pb = pb.scale_simple(max(w, int(pb.get_width() * k + 1)), max(h, int(pb.get_height() * k + 1)),
                         GdkPixbuf.InterpType.BILINEAR)
    bg = Gtk.Image.new_from_pixbuf(pb.new_subpixbuf((pb.get_width() - w) // 2, (pb.get_height() - h) // 2, w, h))
except GLib.Error:
    bg = Gtk.Box()
bg.set_size_request(w, h)
ov.add(bg)

# top and bottom are the same height, so the gap (the ring) is dead centre
ring = min(240, h // 2)
side = max(110, min(150, (h - ring) // 2 - 40))
# The layout box is see-through; only the picture card and the hint are white
pod = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
pod.set_halign(Gtk.Align.CENTER)
pod.set_valign(Gtk.Align.CENTER)
top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
top.set_size_request(300, side)
card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
card.get_style_context().add_class("pod")
card.set_halign(Gtk.Align.CENTER)
card.set_valign(Gtk.Align.END)
pic = HOME + "/.face"
if not os.path.isfile(pic):
    pic = "/usr/share/icons/hicolor/128x128/apps/cherrystone.png"
size = min(80, side - 70)
try:
    face = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(pic, size, size, True))
except GLib.Error:
    face = Gtk.Image.new_from_icon_name("avatar-default", Gtk.IconSize.DIALOG)
card.pack_start(face, False, False, 0)
name = Gtk.Label(label=read(HOME + "/.config/cherrystone/name") or "Cherrystone")
name.get_style_context().add_class("name")
card.pack_start(name, False, False, 0)
top.pack_end(card, False, False, 0)
pod.pack_start(top, False, False, 0)
gap = Gtk.Box()
gap.set_size_request(-1, ring)
pod.pack_start(gap, False, False, 0)
locked = subprocess.run(["doas", "/usr/local/sbin/cherrystone-checkpass"], input=b"\n",
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0
bottom = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
bottom.set_size_request(300, side)
hint = Gtk.Label(label="Locked. Type your password, then press Enter." if locked
                 else "Locked. Press Enter to unlock.")
hint.get_style_context().add_class("hint")
hint.set_halign(Gtk.Align.CENTER)
bottom.pack_start(hint, False, False, 0)
pod.pack_start(bottom, False, False, 0)
ov.add_overlay(pod)

win.show_all()
for _ in range(50):
    while Gtk.events_pending():
        Gtk.main_iteration()
pix = win.get_pixbuf()
if pix is None:
    sys.exit(1)
pix.savev(sys.argv[1], "png", [], [])
EOF

# Sets or removes the password (sign-in, lock screen). Reads the new password
# on stdin; an empty one removes it. The same password locks root too (the
# rescue console on Ctrl+Alt+F2 and the early-boot rescue shell), so it
# can't be got around from there.
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-setpass <<'EOF'
#!/bin/sh
IFS= read -r pw || pw=""
# the account: "cherrystone", or the name picked in the installer
u="$(cat /etc/cherrystone-user 2>/dev/null)"
grep -q "^$u:" /etc/passwd 2>/dev/null && [ -n "$u" ] || u=cherrystone
if [ -z "$pw" ]; then
	passwd -d "$u" >/dev/null
	passwd -d root >/dev/null
	rule="permit nopass :cherrystone as root"
else
	printf '%s:%s\nroot:%s\n' "$u" "$pw" "$pw" | chpasswd
	rule="permit persist :cherrystone as root"
fi
# sudo asks for the password only when there is one
echo "$rule" > /etc/doas.d/sudo.conf.new && chmod 0600 /etc/doas.d/sudo.conf.new &&
	mv /etc/doas.d/sudo.conf.new /etc/doas.d/sudo.conf
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-lockpass <<'EOF'
#!/bin/sh
# Settings > Password (part of cherrystone-ui)
exec cherrystone-ui password
EOF

# =================================================================== web apps

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-webapp <<'EOF'
#!/bin/sh
# Open a web app in the browser
exec cherrystone-browser "$1"
EOF

webapp() { # id name url colour letter
	makefile root:root 0644 "$tmp"/usr/share/applications/cherrystone-$1.desktop <<EOF
[Desktop Entry]
Type=Application
Name=$2
Exec=cherrystone-webapp $3
Icon=${6:-cherrystone-$1}
Categories=Network;
EOF
	echo "$2|${6:-cherrystone-$1}|cherrystone-webapp $3" >> "$tmp"/usr/share/cherrystone/apps
	if command -v magick >/dev/null 2>&1; then
		magick -size 96x96 xc:none -fill "$4" -draw "circle 48,48 48,4" \
			-fill white -font /usr/share/fonts/dejavu/DejaVuSans-Bold.ttf \
			-pointsize 52 -gravity center -annotate +0+2 "$5" -resize 48x48 \
			"$tmp/usr/share/icons/hicolor/48x48/apps/cherrystone-$1.png" ||
			echo "warning: could not make the $2 icon" >&2
	fi
}
webapp youtube "YouTube" "https://www.youtube.com" "#d81e3c" "Y" youtube
webapp gmail "Gmail" "https://mail.google.com" "#3b6fd6" "M" gmail
webapp docs "Docs" "https://docs.google.com" "#2e9e5b" "D" google-docs
webapp wikipedia "Wikipedia" "https://www.wikipedia.org" "#5a5a64" "W" wikipedia

# ===================================================== install to disk

makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-install <<'EOF'
#!/bin/sh
# cherrystone-install /dev/sdX : erase the disk and install Cherrystone on it.
# The installer's choices come on stdin as key=value lines (see
# cherrystone-setup-account); with none, it's set up like the USB stick.
# Prints "# message" lines and percentages (the installer screen shows them).
set -e
die() { echo "# Error: $*"; echo "ERROR: $*" >&2; exit 1; }
disk="$1"
case "$disk" in
	/dev/sd[a-z]|/dev/hd[a-z]|/dev/vd[a-z]) esp="${disk}1"; part="${disk}2" ;;
	/dev/nvme[0-9]n[0-9]|/dev/mmcblk[0-9]) esp="${disk}p1"; part="${disk}p2" ;;
	*) die "$disk is not a whole disk" ;;
esac
[ -b "$disk" ] || die "$disk not found"
boot="$(awk '$2 == "/media/.boot" { print $1 }' /proc/mounts)"
case "$boot" in "$disk"*) die "Cherrystone is running from $disk" ;; esac
src=/media/.boot
[ -f "$src/cherrystone.sfs" ] || die "can't find the Cherrystone system image"
settings=""
[ -t 0 ] || settings="$(cat)"

echo 3; echo "# Preparing the disk"
for m in $(awk -v d="$disk" 'index($1, d) == 1 { print $2 }' /proc/mounts); do umount "$m" || true; done
swapoff -a 2>/dev/null || true
dd if=/dev/zero of="$disk" bs=1M count=4 conv=fsync 2>/dev/null
# 1: a small FAT partition for UEFI computers (and Chromebooks with UEFI
# firmware), 2: the system, which older BIOS computers start from directly
printf 'label: dos\nstart=2048, size=128MiB, type=ef\ntype=83, bootable\n' | sfdisk -q "$disk"
sleep 2; mdev -s; [ -b "$part" ] || sleep 3
[ -b "$esp" ] && [ -b "$part" ] || die "the new partitions didn't appear"

echo 10; echo "# Formatting"
# syslinux can't boot from ext4 with the 64bit or metadata_csum features
mkfs.ext4 -q -F -L CHERRYSTONE -O ^64bit,^metadata_csum "$part"
mkfs.vfat -F 32 -n CHERRYBOOT "$esp" >/dev/null
mkdir -p /mnt/cherrystone-install
mount -t ext4 "$part" /mnt/cherrystone-install
t=/mnt/cherrystone-install

echo 15; echo "# Copying Cherrystone"
mkdir -p "$t/boot/syslinux" "$t/persist/upper"
cp "$src/boot/vmlinuz" "$src/boot/initramfs" "$t/boot/"
# the big copy, with how far it's got (sizes in 100ths so 32-bit sums fit)
size="$(stat -c %s "$src/cherrystone.sfs")"
cp "$src/cherrystone.sfs" "$t/cherrystone.sfs" &
cpid=$!
while kill -0 "$cpid" 2>/dev/null; do
	sleep 1
	now="$(stat -c %s "$t/cherrystone.sfs" 2>/dev/null || echo 0)"
	echo $(( 15 + 60 * (now / (size / 100 + 1)) / 100 ))
done
wait "$cpid" || die "copying didn't work (is the disk all right?)"
sync
echo 78

echo 80; echo "# Setting up your account"
if [ -n "$settings" ]; then
	printf '%s\n' "$settings" | cherrystone-setup-account "$t/persist/upper" \
		|| die "couldn't set up your account"
fi
# Wi-Fi networks joined from the USB stick, so it's online straight away
if [ -d /etc/NetworkManager/system-connections ]; then
	mkdir -p "$t/persist/upper/etc/NetworkManager"
	cp -a /etc/NetworkManager/system-connections "$t/persist/upper/etc/NetworkManager/" 2>/dev/null || true
fi

echo 86; echo "# Installing the boot loader"
for f in ldlinux.c32 libutil.c32 libcom32.c32 menu.c32 vesamenu.c32; do
	cp /usr/share/syslinux/$f "$t/boot/syslinux/"
done
cherrystone-bootcfg > "$t/boot/syslinux/syslinux.cfg"
cp "$src/boot/syslinux/back.png" "$t/boot/syslinux/back.png" 2>/dev/null || true
extlinux --install "$t/boot/syslinux" >/dev/null 2>&1
dd if=/usr/share/syslinux/mbr.bin of="$disk" bs=440 count=1 conv=notrunc 2>/dev/null
cherrystone-efiboot "$esp" || die "couldn't set up starting on UEFI computers"

echo 95; echo "# Finishing"
sync
umount "$t"
echo 100; echo "# Done"
EOF

# cherrystone-setup-account UPPER [CLEAN]: put the installer's choices into a
# new installation's saved stuff (UPPER: its /persist/upper, laid over the
# system image when it starts). CLEAN is an untouched Cherrystone system to
# take the account files from (default /media/.ro, the system image).
# Reads key=value lines on stdin:
#   lang=de_DE.UTF-8  keyboard=de  timezone=Europe/Berlin  name=Your Name
#   user=yourname  host=yourname-pc  autologin=1  password=... (may be empty)
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-setup-account <<'EOF'
#!/bin/sh
set -e
die() { echo "ERROR: $*" >&2; exit 1; }
up="$1"; lo="${2:-/media/.ro}"
[ -d "$up" ] && [ -f "$lo/etc/passwd" ] || die "usage: cherrystone-setup-account UPPER [CLEAN]"
lang=""; kb=""; tz=""; name=""; user=""; host=""; auto=""; pw=""
while IFS= read -r line; do
	case "$line" in
		lang=*) lang="${line#*=}" ;;
		keyboard=*) kb="${line#*=}" ;;
		timezone=*) tz="${line#*=}" ;;
		name=*) name="${line#*=}" ;;
		user=*) user="${line#*=}" ;;
		host=*) host="${line#*=}" ;;
		autologin=*) auto="${line#*=}" ;;
		password=*) pw="${line#*=}" ;;
	esac
done
matches() { printf '%s' "$1" | grep -Eqx "$2"; }

# check everything first, so a bad choice doesn't leave half a setup
[ -n "$user" ] || user=cherrystone
matches "$user" '[a-z_][a-z0-9_-]{0,31}' || die "the username can only have small letters, numbers, - and _"
if [ "$user" != cherrystone ] && cut -d: -f1 "$lo/etc/passwd" | grep -qx "$user"; then
	die "the username $user is already used by the system"
fi
[ -n "$host" ] || host=cherrystone
matches "$host" '[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?' || die "the computer name can only have small letters, numbers and -"
[ -z "$lang" ] || matches "$lang" '[a-z]{2,3}(_[A-Z]{2})?\.UTF-8' || die "unknown language $lang"
[ -z "$kb" ] || matches "$kb" '[a-z]{2,6}(,[a-z]{2,6})?' || die "unknown keyboard layout $kb"
if [ -n "$tz" ]; then
	case "$tz" in *..*|/*) die "bad time zone" ;; esac
	[ -f "$lo/usr/share/zoneinfo/$tz" ] || die "unknown time zone $tz"
fi
name="$(printf '%s' "$name" | tr -d ':,\n\r' | cut -c1-40)"
uid="$(awk -F: '$1 == "cherrystone" { print $3 }' "$lo/etc/passwd")"
gid="$(awk -F: '$1 == "cherrystone" { print $4 }' "$lo/etc/passwd")"
[ -n "$uid" ] && [ -n "$gid" ] || die "the system image has no cherrystone account"
hash=""
if [ -n "$pw" ]; then
	hash="$(printf '%s\n' "$pw" | cryptpw -P 0 -m sha512)"
	case "$hash" in '$6$'*) ;; *) die "couldn't make the password" ;; esac
fi

# a folder in UPPER with the same owner and permissions as in CLEAN (the
# upper copy decides them for the folder you see)
dir() {
	[ -d "$up/$1" ] && return 0
	mkdir -p "$up/$1"
	chmod "$(stat -c %a "$lo/$1")" "$up/$1"
	chown "$(stat -c %u:%g "$lo/$1")" "$up/$1"
}
dir etc

# computer name
echo "$host" > "$up/etc/hostname"
printf '127.0.0.1\t%s localhost\n::1\t\tlocalhost\n' "$host" > "$up/etc/hosts"

# time zone
if [ -n "$tz" ]; then
	ln -sf "/usr/share/zoneinfo/$tz" "$up/etc/localtime"
	echo "$tz" > "$up/etc/timezone"
fi

# language (/etc/profile.d/cherrystone-lang.sh sets LANG from it)
[ -n "$lang" ] && echo "$lang" > "$up/etc/cherrystone-lang"

# the account: "cherrystone" renamed to your username (same number, so
# files and the "cherrystone" group, which gets the permissions, stay)
for f in passwd group shadow; do cp -p "$lo/etc/$f" "$up/etc/$f"; done
awk -F: -v OFS=: -v u="$user" -v n="${name:-Cherrystone}" \
	'$1 == "cherrystone" { $1 = u; $5 = n; $6 = "/home/" u } { print }' \
	"$lo/etc/passwd" > "$up/etc/passwd.new"
awk -F: -v OFS=: -v u="$user" \
	'{ n = split($4, m, ","); s = ""; for (i = 1; i <= n; i++) s = s (i > 1 ? "," : "") (m[i] == "cherrystone" ? u : m[i]); $4 = s; print }' \
	"$lo/etc/group" > "$up/etc/group.new"
awk -F: -v OFS=: -v u="$user" -v h="$hash" \
	'$1 == "cherrystone" { $1 = u; $2 = h } $1 == "root" { $2 = h } { print }' \
	"$lo/etc/shadow" > "$up/etc/shadow.new"
for f in passwd group shadow; do cat "$up/etc/$f.new" > "$up/etc/$f"; rm -f "$up/etc/$f.new"; done
echo "$user" > "$up/etc/cherrystone-user"
if [ "$auto" = 1 ]; then touch "$up/etc/cherrystone-autologin"; fi
# sudo asks for the password only when there is one (as cherrystone-setpass)
if [ -n "$hash" ]; then
	dir etc/doas.d
	echo "permit persist :cherrystone as root" > "$up/etc/doas.d/sudo.conf"
	chmod 0600 "$up/etc/doas.d/sudo.conf"
fi

# home folder: /home/USERNAME, with /home/cherrystone pointing to it (some
# things look there)
dir home
h="$up/home/$user"
if [ "$user" != cherrystone ]; then
	cp -a "$lo/home/cherrystone" "$h"
	ln -s "$user" "$up/home/cherrystone"
else
	dir home/cherrystone
fi
mkdir -p "$h/.config/cherrystone"
[ -n "$name" ] && echo "$name" > "$h/.config/cherrystone/name"
[ -n "$kb" ] && echo "$kb" > "$h/.config/cherrystone/keyboard"
# the installer asked everything the welcome screen would
touch "$h/.config/cherrystone/welcomed"
chown -R "$uid:$gid" "$h"
[ -d "$h/.config" ] && chmod 0755 "$h/.config"
exit 0
EOF

# cherrystone-efiboot PARTITION: put the UEFI boot files (GRUB, its menu,
# the kernel) on an installed computer's CHERRYBOOT partition
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-efiboot <<'EOF'
#!/bin/sh
set -e
esp="$1"; src=/media/.boot; m=/run/cherrystone-esp
efi="$(ls "$src"/boot/grub/disk-*.efi 2>/dev/null | head -n1)"
[ -n "$efi" ] || exit 0          # an older stick without them: BIOS only
mkdir -p "$m"
mount -t vfat "$esp" "$m"
mkdir -p "$m/EFI/BOOT" "$m/boot/grub"
name="$(basename "$efi" | sed 's/^disk-//' | tr '[:lower:]' '[:upper:]')"
cp "$efi" "$m/EFI/BOOT/$name"
cp "$src/boot/grub/disk.cfg" "$m/boot/grub/grub.cfg"
cp "$src/boot/grub/unicode.pf2" "$m/boot/grub/" 2>/dev/null || true
cp -r "$src/boot/grub/theme" "$m/boot/grub/" 2>/dev/null || true
cp "$src/boot/vmlinuz" "$src/boot/initramfs" "$m/boot/"
sync; umount "$m"
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-installer <<'EOF'
#!/bin/sh
# Install Cherrystone on this computer's disk (a screen in cherrystone-ui;
# the work is done by /usr/local/sbin/cherrystone-install)
exec cherrystone-ui install
EOF

# ===================================================== save my stuff

makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-make-save <<'EOF'
#!/bin/sh
# cherrystone-make-save /dev/sdX|/dev/sdXN : erase it and use it to keep
# Cherrystone's settings and files. Copies this session's changes onto it.
set -e
die() { echo "ERROR: $*" >&2; exit 1; }
dev="$1"
[ -b "$dev" ] || die "$dev not found"
boot="$(awk '$2 == "/media/.boot" { print $1 }' /proc/mounts)"
case "$boot" in "$dev"*) die "Cherrystone is running from $dev" ;; esac
for m in $(awk -v d="$dev" 'index($1, d) == 1 { print $2 }' /proc/mounts); do umount "$m" || true; done
target="$dev"
case "$dev" in
	/dev/sd[a-z]|/dev/hd[a-z]|/dev/vd[a-z]|/dev/mmcblk[0-9])
		case "$dev" in /dev/mmcblk*) target="${dev}p1" ;; *) target="${dev}1" ;; esac
		dd if=/dev/zero of="$dev" bs=1M count=4 conv=fsync 2>/dev/null
		printf 'label: dos\nstart=2048, type=83\n' | sfdisk -q "$dev"
		sleep 2; mdev -s; [ -b "$target" ] || sleep 3 ;;
esac
[ -b "$target" ] || die "the new partition didn't appear"
mkfs.ext4 -q -F -L CHERRYSAVE "$target"
mkdir -p /mnt/cherrystone-save
mount -t ext4 "$target" /mnt/cherrystone-save
mkdir -p /mnt/cherrystone-save/upper /mnt/cherrystone-save/work
if [ -d /media/.rw/upper ]; then
	cp -a /media/.rw/upper/. /mnt/cherrystone-save/upper/ 2>/dev/null || true
fi
sync
umount /mnt/cherrystone-save
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-save <<'EOF'
#!/bin/sh
# Settings > Save my stuff (a screen in cherrystone-ui; the work is done by
# /usr/local/sbin/cherrystone-make-save)
exec cherrystone-ui save
EOF

makefile root:root 0644 "$tmp"/usr/share/applications/cherrystone-installer.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=Install Cherrystone
Exec=cherrystone-installer
Icon=cherrystone
Categories=System;
EOF
echo "Install|system-software-install|cherrystone-installer" >> "$tmp"/usr/share/cherrystone/apps

# ===================================================== permissions

cat >> "$tmp"/etc/doas.d/cherrystone.conf <<'EOF'
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-setpass
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-install
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-make-save
EOF
