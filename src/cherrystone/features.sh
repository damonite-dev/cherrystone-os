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
# Lock the screen with the sign-in screen: the big clock first, then your
# picture and password. Without a lock password, Sign in unlocks it.
# /tmp/cherrystone-locked.<you> is there while the lock is on screen (the
# lid waits for it before the computer sleeps).
pgrep -f "cherrystone-signin --lock" >/dev/null && exit 0
ready="/tmp/cherrystone-locked.$(id -u)"
rm -f "$ready"
dunstctl set-paused true 2>/dev/null       # no notifications over the lock
# tablet mode: the bar and the keyboard stay away (this screen has its own keys)
tablet="$(cherrystone-tablet status)"
[ "$tablet" != off ] && { cherrystone-tablet lock; pkill -u "$(id -u)" -x onboard; }
until cherrystone-signin --lock; do sleep 1; done
rm -f "$ready"
[ "$tablet" != off ] && { cherrystone-tablet unlock; cherrystone-keyboard restart >/dev/null 2>&1 & }
dunstctl set-paused false 2>/dev/null
EOF

# Sets or removes the password (sign-in, lock screen). Reads the new password
# on stdin; an empty one removes it. The same password locks root too (the
# rescue console on Ctrl+Alt+F2 and the early-boot rescue shell), so it
# can't be got around from there.
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-setpass <<'EOF'
#!/bin/sh
IFS= read -r pw || pw=""
# Encrypted files: the same password opens the disk when the computer starts,
# so it changes there first
if [ -f /media/.boot/persist/encrypted ]; then
	printf '%s\n' "$pw" | cherrystone-crypt password || exit 1
fi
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

# Encrypted files (picked in the installer). The disk gets a third partition,
# locked with LUKS2, which has everything the overlay writes: files, settings,
# Wi-Fi passwords. The system next to it isn't secret and stays readable.
# /persist/encrypted on the system partition has the locked one's ID; early
# boot (initramfs-init) asks for the password and mounts it at /media/.save.
# Two password slots (0 and 1, so a change that's cut off leaves one that
# works) and slot 2 for a random key kept inside the locked partition, which
# lets root change the password without the old one.
#   format DEV      lock DEV with the password on stdin, and print its ID
#   open DEV NAME   password on stdin
#   password        a new password on stdin (this computer's own disk)
#   keyboard LAYOUT the keys early boot uses (this computer's own disk)
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-crypt <<'EOF'
#!/bin/sh
die() { echo "ERROR: $*" >&2; exit 1; }
boot=/media/.boot/persist; key=/media/.save/.key
fits() { # typed before Cherrystone starts, where only plain keys work
	[ -n "$1" ] || die "Your files are encrypted, so there has to be a password"
	[ -z "$(printf '%s' "$1" | LC_ALL=C tr -d ' -~')" ] ||
		die "With encrypted files, the password can only have plain letters (a to z), numbers and symbols"
}
# hard to guess, but never more memory than a 1 GB computer has to spare
slow="--pbkdf argon2id --pbkdf-memory 262144 --iter-time 1500"
fast="--pbkdf pbkdf2 --pbkdf-force-iterations 1000"        # for the random key: nobody can guess that
case "$1" in
format)
	IFS= read -r pw || [ -n "$pw" ] || pw=""
	fits "$pw"
	# processors without AES built in are a lot faster with Adiantum
	if grep -qw aes /proc/cpuinfo; then cipher="--cipher aes-xts-plain64 --key-size 512"
	else cipher="--cipher xchacha12,aes-adiantum-plain64 --key-size 256 --sector-size 4096"; fi
	modprobe -a -q dm-crypt aesni_intel adiantum 2>/dev/null
	printf '%s' "$pw" | cryptsetup luksFormat -q --type luks2 --label CHERRYLOCK $cipher $slow \
		--key-slot 0 --key-file - "$2" >&2 || die "couldn't encrypt the disk"
	cryptsetup luksUUID "$2" ;;
open)
	IFS= read -r pw || [ -n "$pw" ] || pw=""
	modprobe -a -q dm-crypt aesni_intel adiantum 2>/dev/null
	printf '%s' "$pw" | cryptsetup open --type luks2 --key-file - "$2" "$3" $4 >&2 ;;
key) # DEV FILE, password on stdin: make the random key
	IFS= read -r pw || [ -n "$pw" ] || pw=""
	( umask 377; head -c 64 /dev/urandom > "$3" ) || exit 1
	printf '%s' "$pw" | cryptsetup luksAddKey -q $fast --new-key-slot 2 --key-file - "$2" "$3" >&2 ;;
password)
	[ -f "$boot/encrypted" ] || exit 0
	IFS= read -r pw || [ -n "$pw" ] || pw=""
	fits "$pw"
	dev="$(blkid -t UUID="$(cat "$boot/encrypted")" -o device | head -n1)"
	[ -b "$dev" ] && [ -f "$key" ] || die "Couldn't find the encrypted disk"
	has() { cryptsetup luksDump "$dev" | grep -q "^  $1: luks2"; }
	if has 0 && has 1; then cryptsetup luksKillSlot -q --key-file "$key" "$dev" 1 >&2; fi
	if has 0; then new=1 old=0; else new=0 old=1; fi
	t="$(mktemp -p /run)" || exit 1
	trap 'rm -f "$t"' EXIT
	printf '%s' "$pw" > "$t"
	cryptsetup luksAddKey -q $slow --new-key-slot "$new" --key-file "$key" "$dev" "$t" >&2 ||
		die "Couldn't change the disk's password"
	if has "$old"; then
		cryptsetup luksKillSlot -q --key-file "$key" "$dev" "$old" >&2 || die "The old password still opens the disk"
	fi
	sync ;;
keyboard)
	[ -f "$boot/encrypted" ] || exit 0
	kb="${2%%,*}"                              # us,ru: the first one is what passwords are typed with
	case "$kb" in ""|*[!a-z]*) exit 1 ;; esac
	f="/usr/share/bkeymaps/$kb/$kb.bmap.gz"
	[ -f "$f" ] || f=/usr/share/bkeymaps/us/us.bmap.gz
	gunzip -c "$f" > "$boot/keymap.new" && mv "$boot/keymap.new" "$boot/keymap" ;;
*) die "unknown command" ;;
esac
EOF

# Anyone signed in can run this one (Settings > keyboard)
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-crypt-keyboard <<'EOF'
#!/bin/sh
exec /usr/local/sbin/cherrystone-crypt keyboard "$1"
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
# With keep=/dev/sdY1 (a USB drive), the files on the disk are copied there and
# checked first, and put back at the end (see keepfiles.py). If that goes wrong,
# it stops before the disk is touched. keepskip=1: leave out unreadable files.
# keepdone=1: they're on the USB drive already, from a try that stopped after that.
# encrypt=1: your files and settings go on a locked partition, opened with your
# password (see cherrystone-crypt).
set -e
die() { echo "# Error: $*"; echo "ERROR: $*" >&2; exit 1; }
disk="$1"
case "$disk" in
	/dev/sd[a-z]|/dev/hd[a-z]|/dev/vd[a-z]) esp="${disk}1"; part="${disk}2"; lock="${disk}3" ;;
	/dev/nvme[0-9]n[0-9]|/dev/mmcblk[0-9]) esp="${disk}p1"; part="${disk}p2"; lock="${disk}p3" ;;
	*) die "$disk is not a whole disk" ;;
esac
[ -b "$disk" ] || die "$disk not found"
boot="$(awk '$2 == "/media/.boot" { print $1 }' /proc/mounts)"
case "$boot" in "$disk"*) die "Cherrystone is running from $disk" ;; esac
src=/media/.boot
[ -f "$src/cherrystone.sfs" ] || die "can't find the Cherrystone system image"
settings=""
[ -t 0 ] || settings="$(cat)"
keep="$(printf '%s\n' "$settings" | sed -n 's/^keep=//p')"
skip=""; printf '%s\n' "$settings" | grep -qx keepskip=1 && skip=skip
encrypt=""; pw=""
if printf '%s\n' "$settings" | grep -qx encrypt=1; then
	encrypt=1
	pw="$(printf '%s\n' "$settings" | sed -n 's/^password=//p' | head -n1)"
	[ -n "$pw" ] || die "encrypting needs a password"
	[ -z "$(printf '%s' "$pw" | LC_ALL=C tr -d ' -~')" ] || die "the password can only have plain letters, numbers and symbols"
	# room for the system, twice (an update keeps the old one), and to grow
	mb=$(( $(cat "/sys/class/block/${disk##*/}/size") / 2048 ))
	if [ "$mb" -ge 100000 ]; then sys=8192; elif [ "$mb" -ge 28000 ]; then sys=6144; else sys=4096; fi
	[ "$mb" -ge 7000 ] || die "the disk is too small to encrypt (it needs 8 GB)"
fi
# How far the install itself has got (keeping files takes up part of the bar)
from=0; to=100
at() { echo $(( from + $1 * (to - from) / 100 )); }

if [ -n "$keep" ]; then
	from=45; to=70
	printf '%s\n' "$settings" | grep -qx keepdone=1 ||
		cherrystone-keepfiles save "$disk" "$keep" 0 "$from" $skip || exit 1
fi

at 3; echo "# Preparing the disk"
for m in $(awk -v d="$disk" 'index($1, d) == 1 { print $2 }' /proc/mounts); do umount "$m" || true; done
swapoff -a 2>/dev/null || true
if [ -e /dev/mapper/cherrystone-new ]; then      # left from a try that stopped
	umount /mnt/cherrystone-files 2>/dev/null || true
	cryptsetup close cherrystone-new
fi
# (on an SSD, this also clears what was on it before)
[ -z "$encrypt" ] || blkdiscard "$disk" 2>/dev/null || true
dd if=/dev/zero of="$disk" bs=1M count=4 conv=fsync 2>/dev/null
# 1: a small FAT partition for UEFI computers (and Chromebooks with UEFI
# firmware), 2: the system, which older BIOS computers start from directly
# 3, with encrypted files: your files and settings, locked
printf 'label: dos\nstart=2048, size=128MiB, type=ef\n%stype=83, bootable\n%s' \
	"${encrypt:+size=${sys}MiB, }" "${encrypt:+type=83
}" | sfdisk -q "$disk"
sleep 2; mdev -s; [ -b "$part" ] || sleep 3
[ -b "$esp" ] && [ -b "$part" ] && { [ -z "$encrypt" ] || [ -b "$lock" ]; } || die "the new partitions didn't appear"

at 10; echo "# Formatting"
# syslinux can't boot from ext4 with the 64bit or metadata_csum features
mkfs.ext4 -q -F -L CHERRYSTONE -O ^64bit,^metadata_csum "$part"
mkfs.vfat -F 32 -n CHERRYBOOT "$esp" >/dev/null
mkdir -p /mnt/cherrystone-install
mount -t ext4 "$part" /mnt/cherrystone-install
t=/mnt/cherrystone-install
up="$t/persist/upper"                      # where your files and settings go
if [ -n "$encrypt" ]; then
	mkdir -p "$t/persist" /mnt/cherrystone-files
	id="$(printf '%s\n' "$pw" | cherrystone-crypt format "$lock")" || die "couldn't encrypt the disk"
	printf '%s\n' "$pw" | cherrystone-crypt open "$lock" cherrystone-new || die "couldn't open the encrypted part"
	mkfs.ext4 -q -F -L CHERRYFILES /dev/mapper/cherrystone-new
	mount -t ext4 /dev/mapper/cherrystone-new /mnt/cherrystone-files
	printf '%s\n' "$pw" | cherrystone-crypt key "$lock" /mnt/cherrystone-files/.key || die "couldn't encrypt the disk"
	echo "$id" > "$t/persist/encrypted"
	up=/mnt/cherrystone-files/upper
	# the keys its password is typed with when it starts
	kb="$(printf '%s\n' "$settings" | sed -n 's/^keyboard=//p')"; kb="${kb%%,*}"
	map="/usr/share/bkeymaps/$kb/$kb.bmap.gz"
	[ -f "$map" ] || map=/usr/share/bkeymaps/us/us.bmap.gz
	gunzip -c "$map" > "$t/persist/keymap"
fi

at 15; echo "# Copying Cherrystone"
mkdir -p "$t/boot/syslinux" "$t/persist" "$up"
cp "$src/boot/vmlinuz" "$src/boot/initramfs" "$t/boot/"
# the big copy, with how far it's got (sizes in 100ths so 32-bit sums fit)
size="$(stat -c %s "$src/cherrystone.sfs")"
cp "$src/cherrystone.sfs" "$t/cherrystone.sfs" &
cpid=$!
while kill -0 "$cpid" 2>/dev/null; do
	sleep 1
	now="$(stat -c %s "$t/cherrystone.sfs" 2>/dev/null || echo 0)"
	at $(( 15 + 60 * (now / (size / 100 + 1)) / 100 ))
done
wait "$cpid" || die "copying didn't work (is the disk all right?)"
sync
at 78

at 80; echo "# Setting up your account"
if [ -n "$settings" ]; then
	printf '%s\n' "$settings" | cherrystone-setup-account "$up" \
		|| die "couldn't set up your account"
fi
# Wi-Fi networks joined from the USB stick, so it's online straight away
if [ -d /etc/NetworkManager/system-connections ]; then
	mkdir -p "$up/etc/NetworkManager"
	cp -a /etc/NetworkManager/system-connections "$up/etc/NetworkManager/" 2>/dev/null || true
fi

at 86; echo "# Installing the boot loader"
for f in ldlinux.c32 libutil.c32 libcom32.c32 menu.c32 vesamenu.c32; do
	cp /usr/share/syslinux/$f "$t/boot/syslinux/"
done
cherrystone-bootcfg > "$t/boot/syslinux/syslinux.cfg"
cp "$src/boot/syslinux/back.png" "$t/boot/syslinux/back.png" 2>/dev/null || true
extlinux --install "$t/boot/syslinux" >/dev/null 2>&1
dd if=/usr/share/syslinux/mbr.bin of="$disk" bs=440 count=1 conv=notrunc 2>/dev/null
cherrystone-efiboot "$esp" || die "couldn't set up starting on UEFI computers"

if [ -n "$keep" ]; then
	at 95
	cherrystone-keepfiles restore "$keep" "$up" "$to" 98 || true
	# for someone else, they stay put until there's an account
	# (cherrystone-setup-account does this then)
	user="$(cat "$up/etc/cherrystone-user" 2>/dev/null || echo cherrystone)"
	printf '%s\n' "$settings" | grep -qx oem=1 ||
		cherrystone-keepfiles settle "$up/home" "$up/home/$user" \
			$(awk -F: '$1 == "cherrystone" { print $3, $4 }' /media/.ro/etc/passwd) || true
	from=98; to=100
fi

at 95; echo "# Finishing"
sync
if [ -n "$encrypt" ]; then
	umount /mnt/cherrystone-files
	cryptsetup close cherrystone-new
fi
umount "$t"
at 100; echo "# Done"
EOF

# cherrystone-setup-account UPPER [CLEAN]: put the installer's choices into a
# new installation's saved stuff (UPPER: its /persist/upper, laid over the
# system image when it starts). CLEAN is an untouched Cherrystone system to
# take the account files from (default /media/.ro, the system image).
# Reads key=value lines on stdin:
#   lang=de_DE.UTF-8  keyboard=de  timezone=Europe/Berlin  name=Your Name
#   user=yourname  host=yourname-pc  autologin=1  password=... (may be empty)
#   hash=$6$...  the password already made into a hash (instead of password)
#   oem=1        an install for someone else: no account yet, and the first
#                start is the full-screen setup where they make it
#   inplace=1    UPPER is the running system (/): the setup session's home
#                folder becomes theirs (cherrystone-oem-apply)
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-setup-account <<'EOF'
#!/bin/sh
set -e
die() { echo "ERROR: $*" >&2; exit 1; }
up="$1"; lo="${2:-/media/.ro}"
[ -d "$up" ] && [ -f "$lo/etc/passwd" ] || die "usage: cherrystone-setup-account UPPER [CLEAN]"
lang=""; kb=""; tz=""; name=""; user=""; host=""; auto=""; pw=""
given=""; oem=""; inplace=""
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
		hash=*) given="${line#*=}" ;;
		oem=*) oem="${line#*=}" ;;
		inplace=*) inplace="${line#*=}" ;;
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
if [ -n "$given" ]; then
	case "$given" in '$6$'*) hash="$given" ;; *) die "bad password hash" ;; esac
elif [ -n "$pw" ]; then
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
if [ "$auto" = 1 ]; then touch "$up/etc/cherrystone-autologin"; else rm -f "$up/etc/cherrystone-autologin"; fi
# for someone else: straight into the setup where they make their account
if [ "$oem" = 1 ]; then
	touch "$up/etc/cherrystone-oem" "$up/etc/cherrystone-autologin"
fi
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
if [ "$user" != cherrystone ] && [ "$inplace" = 1 ]; then
	# the setup session's folder, with the choices made in setup (copied:
	# overlayfs can't rename a folder that comes from the system image)
	if [ ! -L "$up/home/cherrystone" ]; then
		cp -a "$up/home/cherrystone" "$h"
		rm -rf "$up/home/cherrystone"
	fi
	ln -sfn "$user" "$up/home/cherrystone"
elif [ "$user" != cherrystone ]; then
	cp -a "$lo/home/cherrystone" "$h"
	ln -s "$user" "$up/home/cherrystone"
else
	dir home/cherrystone
fi
mkdir -p "$h/.config/cherrystone"
[ -n "$name" ] && echo "$name" > "$h/.config/cherrystone/name"
[ -n "$kb" ] && echo "$kb" > "$h/.config/cherrystone/keyboard"
# the installer asked everything the welcome screen would (not for someone
# else: they get it the first time it starts)
[ "$oem" = 1 ] || touch "$h/.config/cherrystone/welcomed"
chown -R "$uid:$gid" "$h"
[ -d "$h/.config" ] && chmod 0755 "$h/.config"
# files kept from Windows, waiting for this account (keepfiles.py). If it can't,
# they stay in /home/.from-windows, and the account still works.
if [ "$inplace" = 1 ] && [ -d "$up/home/.from-windows" ]; then
	/usr/local/sbin/cherrystone-keepfiles settle "$up/home" "$h" "$uid" "$gid" || true
fi
exit 0
EOF

# cherrystone-oem-account: the new owner's account, from the full-screen
# setup after an install for someone else (key=value lines on stdin: name,
# user, host, autologin, password). Checked and kept, with the password as
# a hash, until the desktop next starts, where cherrystone-oem-apply makes it.
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-oem-account <<'EOF'
#!/bin/sh
set -e
die() { echo "ERROR: $*" >&2; exit 1; }
[ -f /etc/cherrystone-oem ] || die "this computer is already set up"
name=""; user=""; host=""; auto=""; pw=""
while IFS= read -r line; do
	case "$line" in
		name=*) name="${line#*=}" ;;
		user=*) user="${line#*=}" ;;
		host=*) host="${line#*=}" ;;
		autologin=*) auto="${line#*=}" ;;
		password=*) pw="${line#*=}" ;;
	esac
done
matches() { printf '%s' "$1" | grep -Eqx "$2"; }
matches "$user" '[a-z_][a-z0-9_-]{0,31}' || die "the username can only have small letters, numbers, - and _"
if [ "$user" != cherrystone ] && cut -d: -f1 /etc/passwd | grep -qx "$user"; then
	die "the username $user is already used by the system"
fi
[ -n "$host" ] || host="$user-pc"
matches "$host" '[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?' || die "the computer name can only have small letters, numbers and -"
name="$(printf '%s' "$name" | tr -d ':,\n\r' | cut -c1-40)"
hash=""
if [ -n "$pw" ]; then
	hash="$(printf '%s\n' "$pw" | cryptpw -P 0 -m sha512)"
	case "$hash" in '$6$'*) ;; *) die "couldn't make the password" ;; esac
fi
[ "$auto" = 1 ] || auto=0
umask 077
printf 'name=%s\nuser=%s\nhost=%s\nautologin=%s\nhash=%s\ninplace=1\n' \
	"$name" "$user" "$host" "$auto" "$hash" > /etc/cherrystone-oem-pending
EOF

# cherrystone-oem-apply: run by cherrystone-session before anyone signs in.
# Makes the account kept by cherrystone-oem-account: "cherrystone" renamed
# to theirs, their password, and the setup's choices in their home folder.
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-oem-apply <<'EOF'
#!/bin/sh
p=/etc/cherrystone-oem-pending
[ -f /etc/cherrystone-oem ] && [ -f "$p" ] || exit 0
# whatever the setup session left running (its home folder is about to move)
pkill -KILL -u cherrystone 2>/dev/null
if /usr/local/sbin/cherrystone-setup-account / < "$p"; then
	rm -f /etc/cherrystone-oem
	rm -f /run/cherrystone-started       # so "sign in automatically" counts now
fi
rm -f "$p"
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
# start the first copy (updates put the second one in /b: selfupdate.py)
rm -rf "$m/b"
{ printf '# GRUB Environment Block\nslot=a\nonce=\n'; head -c 1024 /dev/zero | tr '\0' '#'; } |
	head -c 1024 > "$m/boot/grub/grubenv"
sync; umount "$m"
EOF

# Keeping the files on a Windows disk (keepfiles.py). The installer screen only
# gets to look: copying and the rest is done by cherrystone-install.
install -m 0755 "$BRAND"/../keepfiles.py "$tmp"/usr/local/sbin/cherrystone-keepfiles
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-keepfiles-look <<'EOF'
#!/bin/sh
case "$1:$2" in
	scan:/dev/*|drives:/dev/*) exec /usr/local/sbin/cherrystone-keepfiles "$1" "$2" ;;
	# lsblk only sees what's on a partition when root runs it
	kinds:/dev/*) exec lsblk -lnpo NAME,TYPE,FSTYPE,LABEL "$2" ;;
esac
exit 1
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
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-crypt-keyboard
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-install
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-keepfiles-look
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-oem-account
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-make-save
EOF
