#!/bin/sh
set -e
# Writes Cherrystone's configuration into the system image: services,
# autologin, X session, and a browser-first desktop. Called by mkiso.sh.
# Usage: rootfs-config.sh <rootfs dir> <branding dir>

tmp="$1"
BRAND="$2"
[ -d "$tmp" ] && [ -d "$BRAND" ] || { echo "usage: $0 rootfs-dir branding-dir" >&2; exit 1; }
HOSTNAME=cherrystone

makefile() {
	OWNER="$1"; PERMS="$2"; FILENAME="$3"
	cat > "$FILENAME"
	chown "$OWNER" "$FILENAME"
	chmod "$PERMS" "$FILENAME"
}
rc_add() {
	mkdir -p "$tmp"/etc/runlevels/"$2"
	ln -sf /etc/init.d/"$1" "$tmp"/etc/runlevels/"$2"/"$1"
}

mkdir -p "$tmp"/etc/apk "$tmp"/etc/skel/.config/openbox \
	"$tmp"/usr/local/bin

echo "$HOSTNAME" > "$tmp"/etc/hostname
# Let the hostname resolve (xauth complains otherwise)
printf '127.0.0.1\t%s localhost\n::1\t\tlocalhost\n' "$HOSTNAME" > "$tmp"/etc/hosts

# Autologin straight into the session on tty1; tty2 is a rescue login.
# Boot messages go to tty12 (Ctrl+Alt+F12) so the splash screen stays clean.
makefile root:root 0644 "$tmp"/etc/inittab <<'EOF'
::sysinit:/sbin/openrc sysinit >/dev/tty12 2>&1
::sysinit:/sbin/openrc boot >/dev/tty12 2>&1
::wait:/sbin/openrc default >/dev/tty12 2>&1
tty1::respawn:/usr/local/bin/cherrystone-session
tty2::respawn:/sbin/getty 38400 tty2
::ctrlaltdel:/sbin/reboot
::shutdown:/usr/local/sbin/cherrystone-bye
EOF

# Shutting down or restarting: close the desktop and show a plain
# Cherrystone screen instead of the system's messages
mkdir -p "$tmp"/usr/local/sbin "$tmp"/usr/local/bin
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-bye <<'EOF'
#!/bin/sh
pkill -x Xorg 2>/dev/null
sleep 1
chvt 1 2>/dev/null
# the same black screen with the cherry as when it starts (the goodbye
# screen before this already said "shutting down")
if [ -e /dev/fb0 ] && [ -f /run/fbsplash.cfg ] && [ -f /usr/share/cherrystone/splash.ppm ]; then
	printf '\033[2J\033[?25l' >/dev/tty1 2>/dev/null
	grep -v '^BAR_' /run/fbsplash.cfg > /run/fbsplash-bye.cfg
	fbsplash -c -s /usr/share/cherrystone/splash.ppm -i /run/fbsplash-bye.cfg >/dev/null 2>&1
	exec /sbin/openrc shutdown >/dev/tty12 2>&1
fi
{
	printf '\033]P1ffffff\033]P73a3a3a\033]PF3a3a3a\033]P2c0182f\033]PAc0182f'
	printf '\033[?25l\033[0;1;37;41m\033[2J\033[H'
	set -- $(stty size </dev/tty1 2>/dev/null)
	rows=${1:-25}; cols=${2:-80}
	i=$(( rows / 2 - 1 )); while [ "$i" -gt 0 ]; do echo; i=$((i - 1)); done
	printf "%$(( (cols - 11) / 2 ))s\033[1;32m%s\033[1;37m\n\n" "" "Cherrystone"
	printf "%$(( (cols - 11) / 2 ))s%s\n" "" "One moment."
} >/dev/tty1 2>/dev/null
exec /sbin/openrc shutdown >/dev/tty12 2>&1
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-session <<'EOF'
#!/bin/sh
# Starts the desktop on tty1; init starts it again whenever it ends (signing
# out). Normally as the cherrystone user. "Browse as guest" on the sign-in
# screen leaves /run/cherrystone-guest, and the next start is a guest one,
# whose home folder is in RAM so nothing they do is kept.
# The account's name: "cherrystone" unless the installer gave it yours
# (/etc/cherrystone-user). Auto-login (/etc/cherrystone-autologin, a switch
# in the installer) skips the sign-in screen the first time after starting,
# not after signing out.
# Installed for someone else: the account they made in the first-start
# setup is made now, before anyone signs in
[ -f /etc/cherrystone-oem-pending ] && /usr/local/sbin/cherrystone-oem-apply >/dev/tty12 2>&1
user="$(cat /etc/cherrystone-user 2>/dev/null)"
grep -q "^$user:" /etc/passwd 2>/dev/null && [ -n "$user" ] || user=cherrystone
auto=""
if [ -f /etc/cherrystone-autologin ] && [ ! -f /run/cherrystone-started ]; then auto=1; fi
touch /run/cherrystone-started
# Classroom/Library mode: every session is a fresh guest one, so nothing
# carries over from the person before. CHERRYSTONE_CLASSROOM is the idle
# time in minutes (see cherrystone-classroom-admin).
classroom=""
if /usr/local/sbin/cherrystone-classroom-admin status 2>/dev/null | grep -qx mode=classroom; then
	classroom="$(/usr/local/sbin/cherrystone-classroom-admin status | sed -n 's/^idle_minutes=//p')"
	touch /run/cherrystone-guest
fi
if [ -f /run/cherrystone-guest ]; then
	rm -f /run/cherrystone-guest
	user=guest
	umount -l /home/guest 2>/dev/null
	mount -t tmpfs -o mode=0700,size=50%,uid="$(id -u guest)",gid="$(id -g guest)" tmpfs /home/guest
	cp -a /etc/skel/. /home/guest/
	chown -R "guest:$(id -g guest)" /home/guest
fi
# After an update: the session's own files in their home are still the old
# version's
[ "$user" = guest ] || su -l "$user" -s /bin/sh -c cherrystone-refresh >/dev/tty12 2>&1
# X runs unprivileged, so the user must own the console it starts on
chown "$user" /dev/tty1
# (X's startup chatter goes to a log instead of over the splash screen)
su -l "$user" -c "CHERRYSTONE_AUTOLOGIN=$auto CHERRYSTONE_CLASSROOM=$classroom exec startx -- -nolisten tcp vt1 >/tmp/startx-\$USER.log 2>&1"
if [ "$user" = guest ]; then
	pkill -u guest; sleep 1; pkill -9 -u guest
	umount -l /home/guest
fi
EOF

# Updating Cherrystone keeps your home folder, and with it the old version's
# copies of the files that start the desktop. The first sign-in with a new
# version swaps those for the new ones. They're Cherrystone's own (Settings
# keeps your choices in ~/.config/cherrystone); the old ones stay as .old.
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-refresh <<'EOF'
#!/bin/sh
now="$(cat /etc/cherrystone-release /etc/cherrystone-version 2>/dev/null | tr '\n' ' ')"
f=~/.config/cherrystone/home-version
[ "$(cat "$f" 2>/dev/null)" = "$now" ] && exit 0
mkdir -p "${f%/*}"
old=""
for p in .xinitrc .config/openbox/autostart .config/openbox/rc.xml .config/openbox/menu.xml .config/dunst/dunstrc; do
	[ -f "/etc/skel/$p" ] || continue
	cmp -s "/etc/skel/$p" ~/"$p" && continue
	old=1
	mkdir -p "$(dirname ~/"$p")"
	[ -f ~/"$p" ] && cp ~/"$p" ~/"$p.old"
	cp "/etc/skel/$p" ~/"$p.new" && mv ~/"$p.new" ~/"$p"
done
# what Settings had changed in them
[ "$(cat ~/.config/cherrystone/theme 2>/dev/null)" = dark ] &&
	sed -i "/<theme>/,/<\/theme>/ s|<name>Cherrystone</name>|<name>Cherrystone-Dark</name>|" ~/.config/openbox/rc.xml
case "$(cat ~/.config/cherrystone/tablet 2>/dev/null)" in full|windows)
	sed -i '/<application class="Cherry\*">/ s|<layer>above</layer>|<layer>normal</layer>|' ~/.config/openbox/rc.xml ;;
esac
# the windows' and the browser's looks, in the colours you picked
[ -n "$old" ] && cherrystone-theme >/dev/null 2>&1
echo "$now" > "$f"
EOF

# One mode now (Cherrystone needs about 1 GB of memory). Kept for
# the scripts that ask.
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-mode <<'EOF'
#!/bin/sh
echo normal
EOF

# Cherrystone or Cherrystone Bloom, picked in setup. Plain hides the Bloom apps
# (bloom-apps) unless you added them in Add apps (~/.config/cherrystone/extras).
#   cherrystone-edition            plain or bloom
#   cherrystone-edition has CMD    exit 0 if that app is on for you
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-edition <<'EOF'
#!/bin/sh
e="$(cat /etc/cherrystone-edition 2>/dev/null)"
[ "$e" = plain ] || e=bloom            # the USB stick and installs from before 1.0 are Bloom
case "$1" in
has)
	[ "$e" = bloom ] && exit 0
	grep -qxF "$2" /usr/share/cherrystone/bloom-apps 2>/dev/null || exit 0
	grep -qxF "$2" ~/.config/cherrystone/extras 2>/dev/null
	exit ;;
menu)	# plain: the desktop's right-click menu without the widget items, unless you added widgets
	[ "$e" = plain ] || exit 0
	m=~/.config/openbox/menu.xml
	mkdir -p ~/.config/openbox
	if cherrystone-edition has cherrystone-widgets; then cat /etc/skel/.config/openbox/menu.xml
	else grep -v cherrystone-widgets /etc/skel/.config/openbox/menu.xml; fi > "$m.new"
	if cmp -s "$m.new" "$m"; then rm -f "$m.new"
	else mv "$m.new" "$m"; [ -n "$DISPLAY" ] && openbox --reconfigure 2>/dev/null; fi
	exit 0 ;;
esac
echo "$e"
EOF
# the Bloom apps, by their command (the launcher, Add apps and the rest check it)
mkdir -p "$tmp"/usr/share/cherrystone
makefile root:root 0644 "$tmp"/usr/share/cherrystone/bloom-apps <<'EOF'
cherrystone-paint
cherrystone-media
cherrystone-screenshot-app
cherrystone-phone
cherrystone-backup-app
cherrystone-widgets
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-browser <<'EOF'
#!/bin/sh
# Opens a browser window: Firefox on Cherrystone Bloom, Badwolf (much
# lighter) on plain Cherrystone. From the USB stick, before setup has picked
# an edition, Firefox needs 1.5 GB of memory or more. ~/.config/cherrystone/browser
# ("firefox" or "badwolf") picks one by hand. Each falls back to the other.
# With --keep it reopens the browser whenever it is closed (kiosk style).
mem="$(awk '/^MemTotal/ { print int($2 / 1024) }' /proc/meminfo)"
case "$(cat ~/.config/cherrystone/browser 2>/dev/null)" in
	firefox) browsers="firefox-esr badwolf" ;;
	badwolf) browsers="badwolf firefox-esr" ;;
	*)	ed="$(cat /etc/cherrystone-edition 2>/dev/null)"
		if [ "$ed" = bloom ] || { [ -z "$ed" ] && [ "$(cherrystone-mode)" != lite ] && [ "${mem:-0}" -ge 1400 ]; }; then
			browsers="firefox-esr badwolf"
		else
			browsers="badwolf firefox-esr"
		fi ;;
esac
home="file://$HOME/.local/share/cherrystone/home.html"
[ -f "$HOME/.local/share/cherrystone/home.html" ] || cherrystone-home
# New tabs open the Cherrystone home page (Cherrystone's Badwolf reads this);
# spell checking in English
export CHERRYSTONE_HOME="file://$HOME/.local/share/cherrystone/home.html"
export BADWOLF_L10N="${BADWOLF_L10N:-en_US:en_GB}"
# History (Ctrl+H): the page lives next to the history the browser keeps;
# only the newest 3000 visits are kept
d="$HOME/.local/share/cherrystone"
mkdir -p "$d"
cp /usr/share/cherrystone/history.html "$d/history.html" 2>/dev/null
if [ -f "$d/history.js" ] && [ "$(wc -l < "$d/history.js")" -gt 4000 ]; then
	tail -n 3000 "$d/history.js" > "$d/history.js.new" && mv "$d/history.js.new" "$d/history.js"
fi
export CHERRYSTONE_HISTORY="file://$d/history.html"
# Touchscreens: Firefox scrolls with your finger only with this on
grep -qs 'ID_INPUT_TOUCHSCREEN=1' /run/udev/data/c13:* && export MOZ_USE_XINPUT2=1
open_browser() {
	[ $# -eq 0 ] && set -- "$home"   # no address given: the Cherrystone home page
	for b in $browsers; do
		if command -v "$b" >/dev/null 2>&1; then
			"$b" "$@"
			return
		fi
	done
}
# --preload (while the sign-in screen is up): read the browser's biggest
# files into memory, so it opens fast after signing in. Reading only, nothing
# runs, so nothing can show before you've signed in. (Memory used this way is
# given back whenever something else needs it.)
if [ "$1" = --preload ]; then
	for b in $browsers; do
		case "$b" in
			firefox-esr) set -- /usr/lib/firefox-esr/firefox-esr* /usr/lib/firefox-esr/libxul.so \
				/usr/lib/firefox-esr/omni.ja /usr/lib/firefox-esr/browser/omni.ja ;;
			badwolf) set -- /usr/bin/badwolf /usr/lib/libwebkit2gtk-4.1.so.0* \
				/usr/lib/libjavascriptcoregtk-4.1.so.0* /usr/libexec/webkit2gtk-4.1/WebKit* ;;
		esac
		[ -e "$1" ] || continue
		cat "$@" > /dev/null 2>&1
		exit 0
	done
	exit 0
fi
# Is a browser window up yet?
browser_window() {
	for w in $(xprop -root _NET_CLIENT_LIST 2>/dev/null | sed 's/.*#//; s/,/ /g'); do
		xprop -id "$w" WM_CLASS 2>/dev/null | grep -qi 'firefox\|badwolf' && return 0
	done
	return 1
}
if [ "$1" = --keep ]; then shift
	open_browser "$@"
	while sleep 1; do open_browser; done
elif [ $# -eq 0 ]; then
	# Opening the browser (shelf, launcher, after signing in): it can take a
	# while on an old computer, so say it's coming, and don't open a second
	# one if it's clicked again meanwhile
	lock="/tmp/cherrystone-browser-starting.$(id -u)"
	if [ -f "$lock" ] && [ -n "$(find "$lock" -mmin -1 2>/dev/null)" ] && ! browser_window; then
		notify-send -i web-browser -t 3000 -h string:x-dunst-stack-tag:browser \
			"Opening the browser..." "It's on its way." 2>/dev/null
		exit 0
	fi
	if ! browser_window; then
		touch "$lock"
		notify-send -i web-browser -t 4000 -h string:x-dunst-stack-tag:browser \
			"Opening the browser..." 2>/dev/null
		( i=0; while [ "$i" -lt 60 ] && ! browser_window; do sleep 1; i=$((i + 1)); done
		  rm -f "$lock" ) &
	fi
	open_browser
else
	open_browser "$@"
fi
EOF

# Let the desktop user power off and restart without a password
mkdir -p "$tmp"/etc/doas.d
makefile root:root 0600 "$tmp"/etc/doas.d/cherrystone.conf <<'EOF'
permit nopass :cherrystone as root cmd /sbin/poweroff
permit nopass :cherrystone as root cmd /sbin/reboot
permit nopass :cherrystone as root cmd /usr/bin/brightnessctl
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-settz
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-livesetup
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-checkpass
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-guest
permit nopass guest as root cmd /sbin/poweroff
permit nopass guest as root cmd /sbin/reboot
permit nopass guest as root cmd /usr/bin/brightnessctl
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-classroom-admin
permit nopass guest as root cmd /usr/local/sbin/cherrystone-classroom-admin
EOF
# sudo (doas-sudo-shim) for the desktop user, like other Linux: no password
# until you set one, then your password (cherrystone-setpass rewrites this).
# Guest doesn't get it.
makefile root:root 0600 "$tmp"/etc/doas.d/sudo.conf <<'EOF'
permit nopass :cherrystone as root
EOF

# Right-click desktop menu (replaces Openbox's default, which lists apps
# that are not installed)
makefile root:root 0644 "$tmp"/etc/skel/.config/openbox/menu.xml <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<openbox_menu xmlns="http://openbox.org/3.4/menu">
<menu id="root-menu" label="Cherrystone">
  <item label="Web browser"><action name="Execute"><command>cherrystone-browser</command></action></item>
  <item label="Files"><action name="Execute"><command>pcmanfm</command></action></item>
  <item label="Settings"><action name="Execute"><command>cherrystone-settings</command></action></item>
  <separator />
  <item label="Change wallpaper"><action name="Execute"><command>cherrystone-wallpaper</command></action></item>
  <item label="Display settings"><action name="Execute"><command>cherrystone-display</command></action></item>
  <item label="Notifications"><action name="Execute"><command>cherrystone-notifications</command></action></item>
  <item label="Widgets on/off"><action name="Execute"><command>cherrystone-widgets toggle</command></action></item>
  <item label="Add a widget"><action name="Execute"><command>cherrystone-widgets add</command></action></item>
  <separator />
  <item label="Take a screenshot"><action name="Execute"><command>cherrystone-snip</command></action></item>
  <separator />
  <item label="Lock"><action name="Execute"><command>cherrystone-lock</command></action></item>
  <item label="Sign out"><action name="Exit"><prompt>no</prompt></action></item>
  <item label="Restart"><action name="Execute"><command>cherrystone-power restart</command></action></item>
  <item label="Shut down"><action name="Execute"><command>cherrystone-power off</command></action></item>
</menu>
</openbox_menu>
EOF

# ---- One look everywhere: flat, dark, cherry-red accent (same as the panel)

# Window frames and the right-click menu: light and plain
mkdir -p "$tmp"/usr/share/themes/Cherrystone/openbox-3
makefile root:root 0644 "$tmp"/usr/share/themes/Cherrystone/openbox-3/themerc <<'EOF'
border.width: 1
padding.width: 8
padding.height: 6
window.handle.width: 0
window.client.padding.width: 0
window.label.text.justify: center

window.active.border.color: #c4c7cc
window.inactive.border.color: #d7d9dc
window.active.title.bg: flat solid
window.active.title.bg.color: #e8eaed
window.inactive.title.bg: flat solid
window.inactive.title.bg.color: #f1f3f4
window.active.title.separator.color: #e8eaed
window.inactive.title.separator.color: #f1f3f4
window.active.label.bg: parentrelative
window.inactive.label.bg: parentrelative
window.active.label.text.color: #202124
window.inactive.label.text.color: #80868b
window.active.handle.bg: flat solid
window.active.handle.bg.color: #e8eaed
window.inactive.handle.bg: flat solid
window.inactive.handle.bg.color: #f1f3f4
window.active.grip.bg: parentrelative
window.inactive.grip.bg: parentrelative

window.active.button.unpressed.bg: parentrelative
window.active.button.unpressed.image.color: #3c4043
window.active.button.hover.bg: flat solid
window.active.button.hover.bg.color: #d81e3c
window.active.button.hover.image.color: #ffffff
window.active.button.pressed.bg: flat solid
window.active.button.pressed.bg.color: #a81530
window.active.button.pressed.image.color: #ffffff
window.active.button.toggled.bg: parentrelative
window.active.button.toggled.image.color: #3c4043
window.active.button.disabled.bg: parentrelative
window.active.button.disabled.image.color: #bdc1c6
window.inactive.button.unpressed.bg: parentrelative
window.inactive.button.unpressed.image.color: #9aa0a6
window.inactive.button.hover.bg: parentrelative
window.inactive.button.hover.image.color: #3c4043
window.inactive.button.pressed.bg: parentrelative
window.inactive.button.pressed.image.color: #3c4043
window.inactive.button.toggled.bg: parentrelative
window.inactive.button.toggled.image.color: #9aa0a6
window.inactive.button.disabled.bg: parentrelative
window.inactive.button.disabled.image.color: #dadce0

menu.border.width: 1
menu.border.color: #dadce0
menu.overlap.x: 0
menu.overlap.y: 0
menu.title.bg: flat solid
menu.title.bg.color: #f1f3f4
menu.title.text.color: #202124
menu.title.text.justify: center
menu.items.bg: flat solid
menu.items.bg.color: #ffffff
menu.items.text.color: #202124
menu.items.disabled.text.color: #9aa0a6
menu.items.active.bg: flat solid
menu.items.active.bg.color: #fbe3e8
menu.items.active.text.color: #202124
menu.separator.color: #dadce0
menu.separator.width: 1
menu.separator.padding.width: 6
menu.separator.padding.height: 4

osd.border.width: 1
osd.border.color: #dadce0
osd.bg: flat solid
osd.bg.color: #ffffff
osd.label.bg: parentrelative
osd.label.text.color: #202124
osd.hilight.bg: flat solid
osd.hilight.bg.color: #d81e3c
osd.unhilight.bg: flat solid
osd.unhilight.bg.color: #dadce0
EOF

# Font: Cantarell for everything that asks for "sans" (shelf, menus, pages);
# DejaVu stays as the fallback for symbols and other alphabets
mkdir -p "$tmp"/etc/fonts/conf.d
# The Chinese font's own file puts DejaVu before Cantarell everywhere
rm -f "$tmp"/etc/fonts/conf.d/44-wqy-zenhei.conf
makefile root:root 0644 "$tmp"/etc/fonts/conf.d/60-cherrystone.conf <<'EOF'
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
  <alias><family>sans-serif</family><prefer><family>Cantarell</family><family>DejaVu Sans</family><family>WenQuanYi Zen Hei</family></prefer></alias>
  <alias><family>sans</family><prefer><family>Cantarell</family><family>DejaVu Sans</family><family>WenQuanYi Zen Hei</family></prefer></alias>
</fontconfig>
EOF

# Apps (all GTK 3): light theme with the cherry accent, flat icons (Papirus), modern cursor
mkdir -p "$tmp"/etc/skel/.config/gtk-3.0 "$tmp"/etc/skel/.icons/default
makefile root:root 0644 "$tmp"/etc/skel/.config/gtk-3.0/settings.ini <<'EOF'
[Settings]
gtk-theme-name=Adwaita
gtk-application-prefer-dark-theme=0
gtk-icon-theme-name=Papirus
gtk-cursor-theme-name=Cherrystone
gtk-font-name=Cantarell 10
EOF
makefile root:root 0644 "$tmp"/etc/skel/.config/gtk-3.0/gtk.css <<'EOF'
@define-color theme_selected_bg_color #d81e3c;
@define-color theme_selected_fg_color #ffffff;
selection, *:selected { background-color: #d81e3c; color: #ffffff; }
scale highlight, progressbar progress { background-color: #d81e3c; border-color: #d81e3c; }
checkbutton check:checked, radiobutton radio:checked, switch:checked { background-color: #d81e3c; border-color: #d81e3c; }
/* Flat, light toolbars and menus (Files, Photos) */
menubar, toolbar { background: #ffffff; border-bottom: 1px solid #e8eaed; }
toolbar { padding: 4px 6px; }
toolbar button { border-radius: 4px; }
statusbar { background: #f8f9fa; color: #5f6368; }
/* Plain dialogs (install, reset, save my stuff) in the same white look */
window.background, dialog { background-color: #ffffff; }
button { border-radius: 4px; }
button.suggested-action:hover { background: #b3122f; }
entry { border-radius: 4px; }
button.suggested-action { background: #d81e3c; background-image: none; color: #ffffff; border-color: #b3122f; }
button, row, menuitem { transition: background-color 150ms ease-out, color 150ms ease-out; }
button label, button image { transition: none; -gtk-icon-transform: none; }
/* A bit like Material: no bevels or gradients, slightly round corners, and a
   small shadow under buttons with words */
* { box-shadow: none; text-shadow: none; -gtk-icon-shadow: none; }
button, combobox button, tab {
	background-image: none; border-radius: 4px; }
headerbar, menubar, toolbar, notebook > header { background-image: none; border-radius: 0; }
button { background-color: #f1f3f4; border: 1px solid transparent; color: #202124; }
button:hover { background-color: #e8eaed; }
button:active, button:checked { background-color: #dadce0; }
button.flat, button.image-button.flat { background-color: transparent; }
button.suggested-action, button.suggested-action:hover { color: #ffffff; border-color: transparent; }
/* Text boxes: filled, with a line underneath that turns cherry while you type */
entry, spinbutton, combobox entry { background-image: none; background-color: #f1f3f4; border-radius: 4px 4px 0 0;
	border: none; border-bottom: 2px solid #dadce0; }
entry:focus, spinbutton:focus { background-color: #f1f3f4; border-bottom-color: #d81e3c; }
/* A little more room in buttons with words; lists light up under the mouse */
button.text-button { padding: 6px 16px; }
button.text-button:not(.flat):not(:disabled) { box-shadow: 0 1px 3px rgba(0, 0, 0, 0.24); }
button.text-button:not(.flat):hover:not(:disabled) { box-shadow: 0 2px 6px rgba(0, 0, 0, 0.30); }
toolbar button.text-button, headerbar button.text-button, combobox button { box-shadow: none; }
list row:hover:not(:selected) { background-color: #f1f3f4; }
check, radio { background-image: none; background-color: #ffffff; border: 2px solid #5f6368; border-radius: 2px; }
radio { border-radius: 100px; }
check:checked, radio:checked { border-color: #d81e3c; color: #ffffff; }
/* Switches: black outline and knob when off, solid cherry when on (easy to see) */
switch { background-image: none; border-radius: 100px; border: 2px solid #202124; background-color: #ffffff;
	min-width: 44px; min-height: 20px; }
switch slider { background-image: none; border-radius: 100px; border: none; background-color: #202124;
	min-width: 18px; min-height: 18px; margin: 1px; }
switch:checked { background-color: #d81e3c; border-color: #d81e3c; }
switch:checked slider { background-color: #ffffff; }
switch:disabled { border-color: #bdc1c6; }
switch:disabled slider { background-color: #bdc1c6; }
menu, popover, popover.background, .csd popover, tooltip, tooltip.background { border-radius: 0; }
popover, popover.background { border-radius: 8px; }
tooltip, tooltip.background { background-color: #ffffff; border-top: 2px solid #d81e3c; }
tooltip label { color: #202124; }
menu, popover { border: 1px solid #dadce0; }
headerbar, .titlebar { background-color: #ffffff; border-bottom: 1px solid #e8eaed; }
scrollbar slider { border-radius: 100px; min-width: 6px; min-height: 6px; background-color: #bdc1c6; }
progressbar trough, progressbar progress, scale trough, scale highlight { border-radius: 100px; }
scale slider { background-image: none; background-color: #d81e3c; border: none; border-radius: 100px;
	box-shadow: 0 1px 3px rgba(0, 0, 0, 0.24); }
EOF
# Animations (picom): windows grow in and fade, the launcher and the side
# bar popups slide out of the bar, notifications slide in from the right, and
# the side bar slides in after you sign in. No shadows or blur here: this one is
# for plain Cherrystone and old computers. Bloom uses picom-bloom.conf (made
# from this one below), which adds soft shadows. (No corner-radius:
# the start menu, the popups and the notifications round their own corners.)
# use-damage stays off, even if it would be faster: with it (picom 13, xrender),
# windows are left half drawn after others move, open or close, whatever else
# is set here.
# Big windows (the browser, videos) just appear, which keeps them fast.
# Settings > Display > Animations turns it off. cherrystone-picom starts it.
makefile root:root 0644 "$tmp"/etc/xdg/picom.conf <<'EOF'
backend = "xrender";
vsync = false;
use-damage = false;
unredir-if-possible = true;
shadow = false;
fading = true;
fade-in-step = 0.1;
fade-out-step = 0.12;
fade-delta = 10;
# Most windows grow in a little and fade
animations = (
  { triggers = ["open", "show"]; preset = "appear"; scale = 0.95; duration = 0.15; },
  { triggers = ["close", "hide"]; preset = "disappear"; scale = 0.95; duration = 0.1; }
);
rules = (
  # The launcher and the side bar popups slide out of the bar
  { match = "class_g = 'Rofi' || class_g = 'CherryQuick'";
    animations = (
      { triggers = ["open", "show"];
        opacity = { duration = 0.15; start = 0; end = 1; curve = "cubic-bezier(0.2, 0.8, 0.3, 1)"; };
        offset-x = { duration = 0.15; start = -24; end = 0; curve = "cubic-bezier(0.2, 0.8, 0.3, 1)"; }; },
      { triggers = ["close", "hide"];
        opacity = { duration = 0.1; start = 1; end = 0; };
        offset-x = { duration = 0.1; start = 0; end = -16; }; }
    ); },
  # Notifications slide in from the right
  { match = "class_g = 'Dunst'";
    animations = (
      { triggers = ["open", "show"];
        opacity = { duration = 0.18; start = 0; end = 1; };
        offset-x = { duration = 0.18; start = 40; end = 0; curve = "cubic-bezier(0.2, 0.8, 0.3, 1)"; }; },
      { triggers = ["close", "hide"];
        opacity = { duration = 0.15; start = 1; end = 0; };
        offset-x = { duration = 0.15; start = 0; end = 40; }; }
    ); },
  # The side bar slides in once, right after you sign in
  { match = "class_g = 'Tint2'";
    animations = (
      { triggers = ["open"];
        offset-x = { duration = 0.3; start = -60; end = 0; curve = "cubic-bezier(0.2, 0.8, 0.3, 1)"; }; }
    ); },
  # Big windows (the browser, videos) and the lock screen just appear: fast.
  # Tablet mode's bar and Start move by themselves
  { match = "class_g = 'Badwolf' || class_g = 'CherryTablet' || class_g = 'mpv' || class_g = 'CherrySignin' || class_g = 'CherrySnip' || window_type = 'desktop'";
    animations = (); fade = false; }
);
EOF
# Bloom: the same, plus soft shadows (not on the shelf, the desktop, the
# sign-in screen, the snipping tool's dimmed screen or anything full screen)
sed -e 's/^shadow = false;$/shadow = true;\
shadow-radius = 18;\
shadow-offset-x = -16;\
shadow-offset-y = -10;\
shadow-opacity = 0.28;\
shadow-color = "#12050a";/' \
    -e "s/^rules = ($/rules = (\\
  { match = \"class_g = 'Tint2' || class_g = 'CherryTablet' || class_g = 'CherrySignin' || class_g = 'CherrySnip' || window_type = 'desktop' || window_type = 'dock' || fullscreen\"; shadow = false; },/" \
    "$tmp"/etc/xdg/picom.conf > "$tmp"/etc/xdg/picom-bloom.conf
chmod 0644 "$tmp"/etc/xdg/picom-bloom.conf
grep -q '^shadow = true;' "$tmp"/etc/xdg/picom-bloom.conf && grep -q "class_g = 'Tint2' ||" "$tmp"/etc/xdg/picom-bloom.conf ||
	{ echo "error: picom-bloom.conf didn't come out right" >&2; exit 1; }

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-picom <<'EOF'
#!/bin/sh
# Starts the animations (picom) if they aren't running: with soft shadows on
# Cherrystone Bloom, without on plain Cherrystone
pgrep -x picom >/dev/null && exit 0
conf=/etc/xdg/picom.conf
[ "$(cherrystone-edition)" = bloom ] && conf=/etc/xdg/picom-bloom.conf
exec picom -b --config "$conf"
EOF

makefile root:root 0644 "$tmp"/etc/skel/.icons/default/index.theme <<'EOF'
[Icon Theme]
Inherits=Cherrystone
EOF

# Openbox settings: start from the stock rc.xml, then use the theme above,
# open browsers maximized (netbook screens are small) and add shortcuts.
# Just one desktop: with more, Ctrl+Alt+arrows or scrolling on the
# background switches to an empty one and it looks like everything vanished.
cat > "$tmp"/tmp/cs-keys.xml <<'EOF'
    <keybind key="Super_L"><action name="Execute"><command>cherrystone-superkey</command></action></keybind>
    <keybind key="W-e"><action name="Execute"><command>pcmanfm</command></action></keybind>
    <keybind key="W-Left"><action name="UnmaximizeFull"/><action name="MoveResizeTo"><x>0</x><y>0</y><width>50%</width><height>100%</height></action></keybind>
    <keybind key="W-Right"><action name="UnmaximizeFull"/><action name="MoveResizeTo"><x>-0</x><y>0</y><width>50%</width><height>100%</height></action></keybind>
    <keybind key="W-Up"><action name="MaximizeFull"/></keybind>
    <keybind key="W-Down"><action name="If"><maximized>yes</maximized><then><action name="UnmaximizeFull"/></then><else><action name="Iconify"/></else></action></keybind>
    <keybind key="Print"><action name="Execute"><command>cherrystone-snip</command></action></keybind>
    <keybind key="W-S-s"><action name="Execute"><command>cherrystone-snip</command></action></keybind>
    <keybind key="S-Print"><action name="Execute"><command>cherrystone-screenshot</command></action></keybind>
    <keybind key="A-Print"><action name="Execute"><command>cherrystone-screenshot window</command></action></keybind>
    <keybind key="C-A-t"><action name="Execute"><command>cherrystone-terminal</command></action></keybind>
    <keybind key="XF86AudioRaiseVolume"><action name="Execute"><command>cherrystone-volume up</command></action></keybind>
    <keybind key="XF86AudioLowerVolume"><action name="Execute"><command>cherrystone-volume down</command></action></keybind>
    <keybind key="XF86AudioMute"><action name="Execute"><command>cherrystone-volume mute</command></action></keybind>
    <keybind key="XF86MonBrightnessUp"><action name="Execute"><command>cherrystone-brightness up</command></action></keybind>
    <keybind key="XF86MonBrightnessDown"><action name="Execute"><command>cherrystone-brightness down</command></action></keybind>
    <keybind key="XF86WWW"><action name="Execute"><command>cherrystone-browser</command></action></keybind>
    <keybind key="XF86HomePage"><action name="Execute"><command>cherrystone-browser</command></action></keybind>
    <keybind key="C-A-l"><action name="Execute"><command>cherrystone-lock</command></action></keybind>
    <keybind key="C-A-slash"><action name="Execute"><command>cherrystone-shortcuts</command></action></keybind>
    <keybind key="F11"><action name="ToggleFullscreen"/></keybind>
    <keybind key="XF86ScreenSaver"><action name="Execute"><command>cherrystone-lock</command></action></keybind>
EOF
cat > "$tmp"/tmp/cs-apps.xml <<'EOF'
    <application class="Badwolf"><maximized>yes</maximized></application>
    <application class="badwolf"><maximized>yes</maximized></application>
    <application class="Netsurf*"><decor>no</decor><maximized>yes</maximized></application>
    <application class="Yad"><decor>yes</decor><focus>yes</focus><layer>above</layer></application>
    <application class="Cherry*"><focus>yes</focus><layer>above</layer></application>
EOF
if [ -f "$tmp"/etc/xdg/openbox/rc.xml ]; then
	sed -e 's|<name>Clearlooks</name>|<name>Cherrystone</name>|' \
	    -e 's|<number>[0-9]*</number>|<number>1</number>|' \
	    "$tmp"/etc/xdg/openbox/rc.xml |
	awk -v keys="$tmp/tmp/cs-keys.xml" -v apps="$tmp/tmp/cs-apps.xml" '
		# stock Super+E starts KDE'"'"'s file manager, which is not here (ours is in keys)
		/<keybind key="W-e">/ { skip = 1 }
		skip { if (/<\/keybind>/) skip = 0; next }
		/<\/keyboard>/     { while ((getline l < keys) > 0) print l }
		/<\/applications>/ { while ((getline l < apps) > 0) print l }
		{ print }' > "$tmp"/etc/skel/.config/openbox/rc.xml
fi
rm -f "$tmp"/tmp/cs-keys.xml "$tmp"/tmp/cs-apps.xml

# Start menu: a grid of app tiles with a search box, opened from the cherry
# button or the Super key. Typing something that isn't an app searches the web.
mkdir -p "$tmp"/usr/share/cherrystone
makefile root:root 0644 "$tmp"/usr/share/cherrystone/apps <<'EOF'
Web Browser|web-browser|cherrystone-browser
Files|system-file-manager|pcmanfm
Notes|accessories-text-editor|cherrystone-notes
Calculator|accessories-calculator|cherrystone-calculator
Clock|gnome-clocks|cherrystone-clock
Photos|gpicview|cherrystone-photos
Media Player|mpv|cherrystone-media
Paint|applications-graphics|cherrystone-paint
Screenshot|accessories-screenshot|cherrystone-screenshot-app
Phone transfer|phone|cherrystone-phone
Backup|drive-removable-media|cherrystone-backup-app
Settings|preferences-system|cherrystone-settings
Add apps|system-software-install|cherrystone-gallery
EOF

# Linux tools, shown only after Settings > Advanced > Advanced tools (like the
# Linux switch, off by default)
makefile root:root 0644 "$tmp"/usr/share/cherrystone/apps-linux <<'EOF'
Terminal|utilities-terminal|lxterminal
Task Manager|utilities-system-monitor|lxterminal -e htop
EOF

# Files > Tools > "Open as root": only with Advanced tools on, and it asks
# for the password in a terminal (if there is one)
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-asroot <<'EOF'
#!/bin/sh
if [ -f ~/.config/cherrystone/linux-apps ]; then exec lxterminal -e su -c "$*"; fi
notify-send -i dialog-password "Advanced tools are off" "Turn them on in Settings > Advanced > Advanced tools."
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-terminal <<'EOF'
#!/bin/sh
if [ -f ~/.config/cherrystone/linux-apps ]; then exec lxterminal "$@"; fi
notify-send -i utilities-terminal "Advanced tools are off" "Turn them on in Settings > Advanced > Advanced tools."
EOF

makefile root:root 0644 "$tmp"/usr/share/cherrystone/launcher.rasi <<'EOF'
configuration { icon-theme: "Papirus"; show-icons: true; }
/* Start menu, a bit like Material: a card with a cherry header with
   your greeting, then round-cornered app tiles that fill with cherry when picked.
   Opens next to the side bar, beside the cherry button. */
* {
    bg: #ffffff; field: #f1f3f4; fg: #202124; dim: #5f6368; hover: #fde4e8; cherry: #d81e3c;
    background-color: transparent; text-color: @fg; font: "Cantarell 10";
}
window {
    location: north west; anchor: north west; x-offset: 68px; y-offset: 8px;
    width: 500px; height: 520px; background-color: @bg; border: 0; padding: 0;
}
mainbox { children: [ message, inputbar, listview, textbox-hint ]; spacing: 0; }
message { background-color: @cherry; padding: 20px 22px 18px; }
textbox { text-color: #ffffff; font: "Cantarell Light 20"; }
/* Material-style search: filled box, cherry line underneath */
inputbar {
    children: [ icon-search, entry ]; spacing: 10px; margin: 16px 20px 12px;
    background-color: @field; padding: 10px 14px 8px; border: 0 0 2px 0; border-color: @cherry;
}
icon-search { expand: false; filename: "system-search-symbolic"; size: 16px; vertical-align: 0.5; }
entry { placeholder: "Search apps or the web"; placeholder-color: @dim; vertical-align: 0.5; }
/* The tiles: four across, round corners, big enough to hit on a touchpad */
listview {
    columns: 4; lines: 4; fixed-columns: true; fixed-height: false; dynamic: true;
    spacing: 8px; padding: 0 20px; scrollbar: false; flow: horizontal;
}
element {
    orientation: vertical; padding: 12px 4px 10px; spacing: 7px;
    background-color: @field; border-radius: 8px;
}
element normal.normal, element alternate.normal, element normal.active, element alternate.active {
    background-color: @field; text-color: @fg;
}
element selected.normal, element selected.active { background-color: @cherry; text-color: #ffffff; }
element-icon { size: 34px; horizontal-align: 0.5; }
element-text { horizontal-align: 0.5; text-color: inherit; font: "Cantarell 9.5"; }
textbox-hint {
    expand: false;
    content: "Not an app? Press Enter to search the web.";
    font: "Cantarell 8";
    text-color: @dim;
    horizontal-align: 0.5;
    padding: 10px 0 12px;
}
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-launcher <<'EOF'
#!/bin/sh
# (cherrystone-launcher --list: just the apps, one "Name|icon|command" a line)
if [ "$1" != --list ]; then
	# Tablet mode, full screen: Start instead
	[ "$(cherrystone-tablet status)" = full ] && exec cherrystone-tablet start
	# Pressing the button again closes the launcher
	pkill -x rofi && exit 0
fi
apps="/tmp/cherrystone-apps.$(id -u)"
if [ "$(cherrystone-edition)" = bloom ]; then
	cat /usr/share/cherrystone/apps > "$apps"
else                                   # plain: Bloom apps only if you added them
	while IFS= read -r l; do
		cherrystone-edition has "${l##*|}" && printf '%s\n' "$l"
	done < /usr/share/cherrystone/apps > "$apps"
fi
# Install is only for the USB stick
grep -qw cherrystone.live /proc/cmdline || sed -i '/|cherrystone-installer$/d' "$apps"
# Classroom/Library mode: nothing to add or install, nothing to copy off
[ -n "$CHERRYSTONE_CLASSROOM" ] && sed -i -e '/|cherrystone-gallery$/d' -e '/|cherrystone-phone$/d' \
	-e '/|cherrystone-backup-app$/d' -e '/|cherrystone-installer$/d' "$apps"
[ -f ~/.config/cherrystone/linux-apps ] && cat /usr/share/cherrystone/apps-linux >> "$apps"
# web apps added in Add apps
[ -f ~/.config/cherrystone/apps-user ] && cat ~/.config/cherrystone/apps-user >> "$apps"
[ "$1" = --list ] && exec cat "$apps"
# "Good evening, Sam" at the top
h="$(date +%H)"
case "$h" in 0[5-9]|1[01]) hi="Good morning" ;; 1[2-7]) hi="Good afternoon" ;; *) hi="Good evening" ;; esac
name="$(head -n1 ~/.config/cherrystone/name 2>/dev/null | sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g')"
[ "$USER" = guest ] && name=""
greeting="$hi${name:+, $name}"
dark=""
[ "$(cat ~/.config/cherrystone/theme 2>/dev/null)" = dark ] &&
	dark="* { bg: #18181a; field: #26262a; fg: #ececef; dim: #a0a0a6; hover: #4a1a26; }"
# the accent colour (Personalize): a recoloured copy of the theme
rasi=/usr/share/cherrystone/launcher.rasi
[ -s ~/.config/cherrystone/launcher.rasi ] && rasi=~/.config/cherrystone/launcher.rasi
[ -n "$dark" ] && [ -s ~/.config/cherrystone/accent.sed ] && dark="$(echo "$dark" | sed -f ~/.config/cherrystone/accent.sed)"
# Settings > Display > Size (and big screens): every size times the scale
s="${CHERRYSTONE_SCALE:-1.00}"
if [ "$s" != 1.00 ]; then
	scaled="/tmp/cherrystone-launcher.$(id -u).rasi"
	awk -v s="$s" -v sh="${CHERRYSTONE_SCREEN_H:-768}" '
		function r(x) { return int(x * s + 0.5) }
		{
			out = ""
			while (match($0, /[0-9.]+px/)) {
				n = substr($0, RSTART, RLENGTH - 2)
				if (/height:/ && n == 520 && r(n) > sh - r(40) - 10) v = sh - r(40) - 10; else v = r(n)
				out = out substr($0, 1, RSTART - 1) v "px"
				$0 = substr($0, RSTART + RLENGTH)
			}
			$0 = out $0
			if (match($0, /font: "[^"]* [0-9.]+"/)) {
				f = substr($0, RSTART, RLENGTH - 1); k = f
				sub(/ [0-9.]+$/, "", k); sub(/^.* /, "", f)
				$0 = substr($0, 1, RSTART - 1) k " " sprintf("%g", f * s) "\"" substr($0, RSTART + RLENGTH)
			}
			print
		}' "$rasi" > "$scaled" && rasi="$scaled"
fi
# round corners need the animations (picom) on; without them they'd be black
round=""
pgrep -x picom >/dev/null && round="window { border-radius: 8px; } message { border-radius: 8px 8px 0 0; }"
# the cherry on the side bar turns the accent colour while this is open
cherry="/tmp/cherrystone-cherry.$(id -u)/pipe"
[ -p "$cherry" ] && { echo open > "$cherry" & }
choice="$(while IFS='|' read -r name icon cmd; do
		printf '%s\0icon\037%s\n' "$name" "$icon"
	done < "$apps" |
	rofi -dmenu -i -p "" -kb-cancel "Escape,Control+g,Super_L" -mesg "$greeting" -theme "$rasi" ${dark:+-theme-str "$dark"} ${round:+-theme-str "$round"})"
[ -p "$cherry" ] && { echo shut > "$cherry" & }
[ -n "$choice" ] || exit 0
cmd="$(awk -F'|' -v n="$choice" '$1 == n { print $3; exit }' "$apps")"
[ -n "$cmd" ] && exec sh -c "$cmd"
# Not an app: open it as a web address, or search for it
case "$choice" in
	*://*) url="$choice" ;;
	*' '*) url="" ;;
	*.*) url="https://$choice" ;;
	*) url="" ;;
esac
if [ -z "$url" ]; then
	q="$(printf '%s' "$choice" | sed -e 's/%/%25/g' -e 's/&/%26/g' -e 's/#/%23/g' \
		-e 's/+/%2B/g' -e 's/?/%3F/g' -e 's/ /+/g')"
	if [ "$(cherrystone-mode)" = lite ]; then
		url="https://www.google.com/search?q=$q"
	else
		url="https://www.google.com/search?q=$q"
	fi
fi
exec cherrystone-browser "$url"
EOF

# Tapping the Super key opens the launcher; holding it for a shortcut
# (Super+D, Super+arrows) doesn't. Openbox runs this when the key goes down,
# so it waits to see what happens next.
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-superkey <<'EOF'
#!/bin/sh
ids="$(xinput list --short 2>/dev/null | grep 'slave  *keyboard' | grep -v 'Power Button\|Sleep Button\|Video Bus' |
	sed 's/.*id=\([0-9]*\).*/\1/')"
i=0
while [ $i -lt 100 ]; do
	down="$(for d in $ids; do xinput query-state "$d" 2>/dev/null; done | sed -n 's/.*key\[\([0-9]*\)\]=down.*/\1/p' | tr '\n' ' ')"
	case " $down" in
		" 133 "|" 134 "|" 115 ") ;;                # still only Super
		*" 133 "*|*" 134 "*|*" 115 "*) exit 0 ;;   # with another key: a shortcut
		*) break ;;                                # let go: a tap (any other key is you typing already)
	esac
	i=$((i + 1))
	sleep 0.03
done
[ $i -lt 100 ] && exec cherrystone-launcher
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-cherry <<'EOF'
#!/bin/sh
# The cherry at the top of the side bar, for tint2 (one icon path per line).
# Two pictures, both centred: the cherry on the bar, and a white cherry on the
# accent colour (a red cherry on red is hard to see). The launcher says
# "open" and "shut" through a pipe and the picture follows.
d="/tmp/cherrystone-cherry.$(id -u)"
mkdir -p "$d" && rm -f "$d/pipe" && mkfifo "$d/pipe" || exit 1
accent="$(sed -n 's|^s/#d81e3c/#\([0-9a-fA-F]\{6\}\)/gI$|\1|p' ~/.config/cherrystone/accent.sed 2>/dev/null | head -n 1)"
python3 - "$d" "${accent:-d81e3c}" "${CHERRYSTONE_SCALE:-1.00}" <<'PY'
import sys, cairo
d, accent, scale = sys.argv[1], sys.argv[2], float(sys.argv[3])
w, h, size = round(60 * scale), round(56 * scale), 30 * scale
icon = cairo.ImageSurface.create_from_png("/usr/share/icons/hicolor/128x128/apps/cherrystone.png")
for name, bg in (("shut", None), ("open", accent)):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(s)
    if bg:
        c.set_source_rgb(*(int(bg[i:i + 2], 16) / 255 for i in (0, 2, 4)))
        c.paint()
    c.translate((w - size) / 2, (h - size) / 2)
    c.scale(size / icon.get_width(), size / icon.get_height())
    pattern = cairo.SurfacePattern(icon)
    pattern.set_filter(cairo.FILTER_BEST)
    if bg:
        c.set_source_rgb(1, 1, 1)
        c.mask(pattern)
    else:
        c.set_source(pattern)
        c.paint()
    s.write_to_png("%s/%s.png" % (d, name))
PY
echo "$d/shut.png"
while :; do
	while read -r state; do
		case "$state" in open|shut) echo "$d/$state.png" ;; esac
	done < "$d/pipe"
done
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-power <<'EOF'
#!/bin/sh
# Your picture on the shelf: lock, sign out, restart, shut down (part of cherrystone-ui)
exec cherrystone-ui power
EOF

# Hide menu entries that only confuse: the raw browser entries (the
# "Web Browser" entry picks the right one) and settings tools for the panel/WM
mkdir -p "$tmp"/usr/local/share/applications
for app in mpv firefox firefox-esr badwolf netsurf tint2 tint2conf openbox feh rofi rofi-theme-selector gcr-prompter gcr-viewer \
		libfm-pref-apps lxshortcut pcmanfm-desktop-pref org.xfce.mousepad-settings \
		xfce4-about nm-applet nm-connection-editor arandr yad-icon-browser yad-settings \
		dunst lxterminal-preferences; do
	printf '[Desktop Entry]\nType=Application\nName=%s\nNoDisplay=true\n' "$app" \
		> "$tmp"/usr/local/share/applications/"$app".desktop
done

makefile root:root 0644 "$tmp"/etc/skel/.xinitrc <<'EOF'
export XCURSOR_THEME=Cherrystone
# 600-pixel-tall netbook screens (like the Aspire One's 1024x600): a bit
# smaller text and controls so more of the page fits. Big screens (1080p and
# up): bigger, so things aren't tiny. Settings > Display > Text size changes
# it on top of that.
# Settings > Display > Resolution: "OUTPUT WIDTHxHEIGHT", put back at sign-in
res="$(cat ~/.config/cherrystone/resolution 2>/dev/null)"
[ -n "$res" ] && xrandr --output "${res%% *}" --mode "${res#* }" 2>/dev/null
# Night light (Settings > Display)
[ -f ~/.config/cherrystone/nightlight ] && cherrystone-nightlight apply
# Keyboard layout picked in setup or Settings ("us,ru": two, Alt+Shift switches)
kb="$(cat ~/.config/cherrystone/keyboard 2>/dev/null)"
case "$kb" in
	*,*) setxkbmap -layout "$kb" -option grp:alt_shift_toggle 2>/dev/null ;;
	?*) setxkbmap -layout "$kb" 2>/dev/null ;;
esac
h="$(xrandr --current 2>/dev/null | awk '/\*/ { split($1, a, "x"); print a[2]; exit }')"
scale=100
[ "${h:-768}" -le 640 ] && scale=90
[ "${h:-768}" -ge 1000 ] && scale=125
[ "${h:-768}" -ge 1400 ] && scale=150
[ "${h:-768}" -ge 2000 ] && scale=200
size="$(cat ~/.config/cherrystone/textsize 2>/dev/null)"
case "$size" in [5-9][0-9]|1[0-9][0-9]|200) scale=$(( scale * size / 100 )) ;; esac
# CHERRYSTONE_SCALE sizes everything: GTK text (GDK_DPI_SCALE), and the
# shelf, Start menu, window titles and Firefox (each reads it at start)
CHERRYSTONE_SCALE="$(awk -v s="$scale" 'BEGIN { printf "%.2f", s / 100 }')"
CHERRYSTONE_SCREEN_H="${h:-768}"
export CHERRYSTONE_SCALE CHERRYSTONE_SCREEN_H
[ "$scale" != 100 ] && export GDK_DPI_SCALE="$CHERRYSTONE_SCALE"
# Window titles and the right-click menu: Openbox's font sizes, scaled
# (tablet mode: taller title bars, the same as in cherrystone-tablet)
title=8
case "$(cat ~/.config/cherrystone/tablet 2>/dev/null)" in full|windows) title=14 ;; esac
if [ -f ~/.config/openbox/rc.xml ]; then
	awk -v s="$CHERRYSTONE_SCALE" -v title="$title" '
		/<font place="(Active|Inactive)Window">/ { base = title }
		/<font place="(MenuHeader|MenuItem|ActiveOnScreenDisplay|InactiveOnScreenDisplay)">/ { base = 9 }
		base && /<size>/ { sub(/<size>[0-9.]*<\/size>/, "<size>" int(base * s + 0.5) "</size>"); base = 0 }
		{ print }' ~/.config/openbox/rc.xml > ~/.config/openbox/rc.xml.new &&
		mv ~/.config/openbox/rc.xml.new ~/.config/openbox/rc.xml
fi
# The cursor grows with everything else (it comes in 24, 32, 48 and 64)
XCURSOR_SIZE=24
[ "$scale" -ge 150 ] && XCURSOR_SIZE=32
[ "$scale" -ge 200 ] && XCURSOR_SIZE=48
[ "$scale" -ge 300 ] && XCURSOR_SIZE=64
export XCURSOR_SIZE
xsetroot -cursor_name left_ptr
# Old computers (2 GB or less, or no 3D graphics driver, like the Aspire
# One's GMA 950): the browser draws pages itself instead of through OpenGL,
# which there means slow software 3D. Games and scrolling go from ~7 to 30
# frames a second.
mem="$(awk '/^MemTotal:/ { print $2; exit }' /proc/meminfo)"
if [ "${mem:-0}" -le 2100000 ] || [ ! -e /dev/dri/renderD128 ]; then
	export WEBKIT_DISABLE_COMPOSITING_MODE=1
fi
# Animations start off (Settings > Display) only on really old computers:
# 2 GB or less, or one processor core. They're simple enough for any newer
# CPU to draw, even without a graphics driver (like a VirtualBox VM).
if [ "${mem:-0}" -le 2100000 ] || [ "$(nproc 2>/dev/null || echo 1)" -le 1 ]; then
	export CHERRYSTONE_OLD_PC=1
fi
# A private folder for this session's sockets (PipeWire's sound needs one)
if [ -z "$XDG_RUNTIME_DIR" ]; then
	XDG_RUNTIME_DIR="/tmp/runtime-$(id -u)"
	mkdir -p "$XDG_RUNTIME_DIR" && chmod 0700 "$XDG_RUNTIME_DIR"
	export XDG_RUNTIME_DIR
fi
# A session message bus: notifications and USB-stick mounting need it
exec dbus-run-session openbox-session
EOF

makefile root:root 0755 "$tmp"/etc/skel/.config/openbox/autostart <<'EOF'
# Started from the boot menu's Recovery entry: just the Recovery app
if grep -qw cherrystone.recovery /proc/cmdline; then
	# White and light, like the early-boot recovery screens
	export GTK_THEME=Adwaita
	feh --no-fehbg --bg-fill /usr/share/backgrounds/cherrystone-white.png
	dunst &
	pcmanfm --daemon-mode &
	while :; do cherrystone-recovery; sleep 1; done
fi
# "Install for someone else (OEM)" in the stick's boot menu: just the installer
if grep -qw cherrystone.oem /proc/cmdline; then
	feh --no-fehbg --bg-fill /usr/share/backgrounds/cherrystone/arc.png
	dunst &
	while :; do cherrystone-installer; sleep 1; done
fi
# Installed for someone else, and they haven't made their account yet: the
# full-screen setup and nothing else. It ends by signing out, and
# cherrystone-session makes the account before starting again.
if [ -f /etc/cherrystone-oem ]; then
	feh --no-fehbg --bg-fill /usr/share/backgrounds/cherrystone-plain.png
	dunst &
	cherrystone-welcome --oem
	openbox --exit
	exit 0
fi
# How long the computer took to start (shown in Settings > About)
[ -f /tmp/cherrystone-started ] || cut -d. -f1 /proc/uptime > /tmp/cherrystone-started
# Sound server (64-bit only: newer laptops and Chromebooks need it for
# their speaker profiles); the startup sound waits a moment for it
if [ -x /usr/libexec/pipewire-launcher ]; then
	/usr/libexec/pipewire-launcher &
	(sleep 2; cherrystone-chime) &
elif command -v pipewire >/dev/null 2>&1; then
	(pipewire & sleep 1; wireplumber & pipewire-pulse &) &
	(sleep 2; cherrystone-chime) &
else
	cherrystone-chime &
fi
cherrystone-touchpad apply &
# Animations: Settings > Display turns them on or off. Until you choose,
# they're on with Cherrystone Bloom and off with plain Cherrystone (and on
# old computers, where every moving thing, like games, videos and scrolling,
# would pay for them).
anim="$(cat ~/.config/cherrystone/animations 2>/dev/null)"
[ -f ~/.config/cherrystone/no-animations ] && anim=off
if [ -z "$anim" ]; then
	if [ -n "$CHERRYSTONE_OLD_PC" ] || [ "$(cherrystone-edition)" = plain ]; then anim=off; else anim=on; fi
fi
[ "$anim" = on ] && cherrystone-picom
# Get the browser ready while you sign in (just its files read into memory:
# nothing opens yet), so it's quick to come up afterwards
nice -n 19 cherrystone-browser --preload >/dev/null 2>&1 &
# Sign-in screen with a big clock, on your wallpaper or a plain background
# (guests skip it)
if [ "$USER" != guest ]; then
	wall="$(cat ~/.config/cherrystone/wallpaper 2>/dev/null)"
	[ "$wall" = none ] && wall=/usr/share/backgrounds/cherrystone-plain.png
	[ -f "$wall" ] || wall=/usr/share/backgrounds/cherrystone/arc.png
	feh --no-fehbg --bg-fill "$wall"
	# Skipped with auto-login (installer) and from the USB stick: there's no
	# account to protect there, so no password
	if [ -z "$CHERRYSTONE_AUTOLOGIN" ] && ! grep -qw cherrystone.live /proc/cmdline; then
		until cherrystone-signin; do sleep 1; done
	fi
fi
# your wallpaper, Plain, or Arc (also if the one you picked isn't there
# anymore, like the gradients from before 0.5)
wall="$(cat ~/.config/cherrystone/wallpaper 2>/dev/null)"
if [ "$wall" = none ]; then feh --no-fehbg --bg-fill /usr/share/backgrounds/cherrystone-plain.png
elif [ -f "$wall" ] && [ -x ~/.fehbg ]; then ~/.fehbg; else feh --no-fehbg --bg-fill /usr/share/backgrounds/cherrystone/arc.png; fi
cherrystone-shelf &
dunst &
cherrystone-home
# Desktop widgets (right-click the desktop > Widgets on/off). Until you
# choose, on, except on old computers.
wg="$(cat ~/.config/cherrystone/widgets 2>/dev/null)"
[ -n "$wg" ] || { [ -n "$CHERRYSTONE_OLD_PC" ] && wg=off || wg=on; }
[ "$wg" = on ] && cherrystone-edition has cherrystone-widgets && cherrystone-widgets &
# Tablet mode: the keyboard waits for you to tap a text box, and holding your
# finger still is a right click
if [ "$(cherrystone-tablet status)" != off ]; then
	cherrystone-keyboard wait &
	cherrystone-press &
fi
# plain Cherrystone: no widget items in the right-click menu unless you added them
cherrystone-edition menu
# The browser opens after signing in (after the welcome screen, the first
# time). ~/.config/cherrystone/open-browser saying "off" stops that. The
# welcome screen only shows until it has been answered once (which is every
# boot unless your stuff is being saved). The tour is linked from the home
# page (no pop-up).
# From the USB stick: setup's answers from last time (kept on the stick by
# cherrystone-livesetup), so setup doesn't come back every start
if grep -qw cherrystone.live /proc/cmdline && [ "$USER" != guest ] && [ ! -f ~/.config/cherrystone/welcomed ]; then
	kept="$(doas /usr/local/sbin/cherrystone-livesetup load 2>/dev/null)"
	if [ -n "$kept" ]; then
		kv() { echo "$kept" | sed -n "s/^$1=//p" | head -n1 | tr -cd 'A-Za-z0-9_/+-'; }
		mkdir -p ~/.config/cherrystone
		kb="$(kv keyboard)"; tz="$(kv timezone)"; th="$(kv theme)"; ac="$(kv accent)"
		[ -n "$kb" ] && { echo "$kb" > ~/.config/cherrystone/keyboard; setxkbmap -layout "$kb" 2>/dev/null; }
		[ -n "$tz" ] && doas /usr/local/sbin/cherrystone-settz "$tz" >/dev/null 2>&1
		[ -n "$ac" ] && echo "$ac" > ~/.config/cherrystone/accent
		cherrystone-theme "${th:-light}" >/dev/null 2>&1
		touch ~/.config/cherrystone/welcomed
	fi
fi
# A new computer: a USB stick with Classroom settings on it gets an offer to use them
[ "$USER" != guest ] && [ ! -f ~/.config/cherrystone/welcomed ] && cherrystone-classroom firstrun >/dev/null 2>&1 &
# picked "Classroom or library" in the setup after an install for someone else
if [ -f ~/.config/cherrystone/classroom-next ]; then
	rm -f ~/.config/cherrystone/classroom-next
	cherrystone-classroom setup --classroom &
fi
(if [ "$USER" != guest ] && [ ! -f ~/.config/cherrystone/welcomed ]; then cherrystone-welcome; fi
 [ "$(cat ~/.config/cherrystone/open-browser 2>/dev/null)" = off ] || cherrystone-browser) &
# The rest can wait: on a single-core netbook the desktop gets the
# processor to itself while it starts
(sleep 10
 pcmanfm --daemon-mode &
 cherrystone-watch &
 ls /sys/class/bluetooth/hci* >/dev/null 2>&1 && blueman-applet &
 # Cherrystone Bloom: a tip from Stony, once a day
 [ "$(cherrystone-edition)" = bloom ] && (sleep 50; cherrystone-tips) &
 wait) &
if [ -n "$CHERRYSTONE_CLASSROOM" ]; then
	# Start over after a few minutes with nobody here (a warning first)
	cherrystone-classroom idle "$CHERRYSTONE_CLASSROOM" &
	notify-send -i cherrystone -t 10000 "Welcome" \
		"Nothing you do here is kept. When you're done, sign out (power button) or just walk away."
elif [ "$USER" = guest ]; then
	notify-send -i cherrystone -t 10000 "You're browsing as a guest" \
		"Nothing you do is kept. Sign out (power button) when you're done."
fi
EOF

# Branding: icon theme entries, wallpaper, launcher entry, panel config
for s in 16 24 32 48 64 128 256 512; do
	mkdir -p "$tmp"/usr/share/icons/hicolor/${s}x${s}/apps
	cp "$BRAND"/cherrystone-$s.png \
		"$tmp"/usr/share/icons/hicolor/${s}x${s}/apps/cherrystone.png
done
# Your picture until you pick one (Settings > Name and picture)
install -D -m 0644 "$BRAND"/avatar-default.png "$tmp"/usr/share/cherrystone/avatar-default.png
mkdir -p "$tmp"/usr/share/icons/hicolor/scalable/apps \
	"$tmp"/usr/share/backgrounds "$tmp"/usr/share/applications \
	"$tmp"/etc/skel/.config/tint2
cp "$BRAND"/cherrystone.svg "$tmp"/usr/share/icons/hicolor/scalable/apps/cherrystone.svg
cp "$BRAND"/wallpaper-small.png "$tmp"/usr/share/backgrounds/cherrystone.png

makefile root:root 0644 "$tmp"/usr/share/applications/cherrystone-browser.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=Web Browser
Exec=cherrystone-browser %u
Icon=web-browser
Categories=Network;WebBrowser;
MimeType=x-scheme-handler/http;x-scheme-handler/https;text/html;
EOF

# Files on the shelf, with an icon the icon theme has
makefile root:root 0644 "$tmp"/usr/share/applications/cherrystone-files.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=Files
Exec=pcmanfm
Icon=system-file-manager
NoDisplay=true
EOF

makefile root:root 0644 "$tmp"/usr/share/applications/cherrystone-power.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=Power
Exec=cherrystone-power
Icon=cherrystone-shutdown
NoDisplay=true
EOF

# The side bar along the left: the cherry (apps and search) at the top, then
# pinned apps and open windows; network, volume, battery, the clock (quick
# settings) and your picture (power, sign out) at the bottom.
makefile root:root 0644 "$tmp"/usr/share/cherrystone/shelf.tint2rc <<'EOF'
# background 1: the side bar
rounded = 0
border_width = 0
background_color = #18181a 97
border_color = #000000 0

# background 2: the window you're using (cherry line on the left)
rounded = 0
border_width = 3
border_sides = L
background_color = #ffffff 12
border_color = #d81e3c 100

# background 3: other open windows (grey line on the left)
rounded = 0
border_width = 3
border_sides = L
background_color = #000000 0
border_color = #8a8a90 100

# background 4: the cherry button and the Install button (cherry red)
rounded = 0
border_width = 0
background_color = #d81e3c 100
border_color = #000000 0

# background 5: the labels when you hover over something (flat white, cherry line on the left)
rounded = 0
border_width = 2
border_sides = L
background_color = #ffffff 100
border_color = #d81e3c 100

tooltip_background_id = 5
tooltip_font = Cantarell 10
tooltip_font_color = #202124 100
tooltip_padding = 10 6
tooltip_show_timeout = 0.4
tooltip_hide_timeout = 0.1

# For a side bar, panel_size is the length, then the width, and every
# padding is the space above and below first, then the space at the sides
panel_items = ELTSEEEEECE
panel_size = 100% 60
panel_position = top left vertical
panel_background_id = 1
panel_padding = 0 0 0
panel_layer = top
mouse_effects = 1
mouse_hover_icon_asb = 100 0 15

# The cherry: apps and search (or the Super key)
# (an executor, not a button: tint2 doesn't centre a button's icon in a
# side bar, and this one turns the accent colour only while the launcher
# is open; cherrystone-cherry draws it)
execp = new
execp_command = cherrystone-cherry
execp_continuous = 1
execp_has_icon = 1
execp_icon_w = 60
execp_icon_h = 56
execp_padding = 0 0
execp_tooltip = Apps and search
execp_lclick_command = cherrystone-launcher

# Pinned apps
launcher_icon_size = 30
launcher_icon_theme = Papirus
launcher_icon_theme_override = 1
launcher_padding = 10 0 12
launcher_tooltip = 1
launcher_item_app = /usr/share/applications/cherrystone-browser.desktop
launcher_item_app = /usr/share/applications/cherrystone-gmail.desktop
launcher_item_app = /usr/share/applications/cherrystone-docs.desktop
launcher_item_app = /usr/share/applications/cherrystone-youtube.desktop
launcher_item_app = /usr/share/applications/cherrystone-files.desktop
launcher_item_app = /usr/share/applications/cherrystone-settings.desktop

# Open windows: icons, under the pinned apps
taskbar_padding = 0 0 2
task_icon = 1
task_text = 0
task_tooltip = 1
task_maximum_size = 60 48
task_padding = 15 8 0
task_background_id = 3
task_active_background_id = 2
task_iconified_background_id = 3

# Status icons: network (click for Wi-Fi), volume (scroll to change,
# click to mute), battery (nothing on machines without one)
# On-screen keyboard (only on touchscreens): click to show or hide it
execp = new
execp_command = cherrystone-status kbd
execp_interval = 30
execp_has_icon = 1
execp_icon_w = 18
execp_icon_h = 18
execp_padding = 7 0
execp_tooltip = On-screen keyboard
execp_lclick_command = cherrystone-keyboard

# Bluetooth (nothing on computers without it): click for Bluetooth settings
execp = new
execp_command = cherrystone-status bt
execp_interval = 10
execp_has_icon = 1
execp_icon_w = 18
execp_icon_h = 18
execp_padding = 7 0
execp_tooltip = Bluetooth
execp_lclick_command = cherrystone-bluetooth

execp = new
execp_command = cherrystone-status net
execp_interval = 5
execp_has_icon = 1
execp_icon_w = 18
execp_icon_h = 18
execp_padding = 7 0
execp_tooltip = Wi-Fi
execp_lclick_command = cherrystone-wifi

execp = new
execp_command = cherrystone-status vol
execp_interval = 2
execp_has_icon = 1
execp_icon_w = 18
execp_icon_h = 18
execp_padding = 7 0
execp_tooltip = Scroll to change the volume, click to mute
execp_lclick_command = cherrystone-volume mute
execp_uwheel_command = cherrystone-volume up
execp_dwheel_command = cherrystone-volume down

execp = new
execp_command = cherrystone-status bat
execp_interval = 30
execp_has_icon = 1
execp_icon_w = 18
execp_icon_h = 18
execp_padding = 7 0
execp_tooltip = Battery
execp_lclick_command = cherrystone-quick

# Install (only while running from the USB stick; cherrystone-shelf
# removes this block otherwise)
#INSTALL{
button = new
button_text = Install
button_font = sans bold 8
button_font_color = #ffffff 100
button_background_id = 4
button_lclick_command = cherrystone-installer
button_tooltip = Put Cherrystone on this computer: it starts faster and keeps your stuff
button_padding = 10 0
#}INSTALL

systray_padding = 6 0 6
systray_icon_size = 18
# blueman's own coloured tray icon is hidden (the white Bluetooth icon replaces it)
systray_name_filter = lueman

time1_format = %H:%M
time1_font = sans bold 10
time2_format = %a %-d
time2_font = sans 8
clock_font_color = #ffffff 100
clock_padding = 8 0
clock_tooltip = %A, %B %-d, %Y
clock_lclick_command = cherrystone-quick

# Your picture: power, restart, sign out (an executor, like the cherry, so
# it's centred; cherrystone-shelf draws it)
execp = new
execp_command = echo @AVATAR@
execp_interval = 0
execp_has_icon = 1
execp_icon_w = 60
execp_icon_h = 48
execp_padding = 0 0
execp_tooltip = Shut down, restart or sign out
execp_lclick_command = cherrystone-power
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-shelf <<'EOF'
#!/bin/sh
# Tablet mode, full screen: no side bar, the one you drag out instead
[ "$(cherrystone-tablet status)" = full ] && exec cherrystone-tablet run
# Starts the shelf, with your picture (Settings > Your name and picture) at
# the right end, or the power symbol if you haven't set one
face=/usr/share/cherrystone/avatar-default.png
[ -f "$HOME/.face" ] && face="$HOME/.face"
d=~/.config/tint2
mkdir -p "$d"
# drawn round and in the middle of a picture as wide as the side bar (tint2
# doesn't centre icons in a side bar)
python3 - "$face" "$d/face.png" "${CHERRYSTONE_SCALE:-1.00}" <<'PY' && face="$d/face.png"
import io, math, sys
import cairo, gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf
src, out, scale = sys.argv[1], sys.argv[2], float(sys.argv[3])
w, h, size = round(60 * scale), round(48 * scale), round(28 * scale)
pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(src, size, size, False)   # any picture type
pic = cairo.ImageSurface.create_from_png(io.BytesIO(pb.save_to_bufferv("png", [], [])[1]))
s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
c = cairo.Context(s)
c.arc(w / 2, h / 2, size / 2, 0, 2 * math.pi)
c.clip()
c.set_source_surface(pic, (w - size) // 2, (h - size) // 2)
c.paint()
s.write_to_png(out)
PY
# From the USB stick: a red Install button above the status icons
if grep -qw cherrystone.live /proc/cmdline && [ "$USER" != guest ]; then
	edit='s/^panel_items = ELTS/panel_items = ELTPS/'
else
	edit='/^#INSTALL{$/,/^#}INSTALL$/d'
fi
sed -e "s#@AVATAR@#$face#" -e "$edit" /usr/share/cherrystone/shelf.tint2rc > "$d/shelf.tint2rc"
[ "$(cherrystone-clockstyle)" = 12 ] && sed -i 's/^time1_format = .*/time1_format = %-I:%M/' "$d/shelf.tint2rc"
[ -s ~/.config/cherrystone/accent.sed ] && sed -i -f ~/.config/cherrystone/accent.sed "$d/shelf.tint2rc"
# Settings > Display > Size (and big screens): sizes, gaps and text times the scale
s="${CHERRYSTONE_SCALE:-1.00}"
if [ "$s" != 1.00 ]; then
	awk -v s="$s" '
		function r(x) { return int(x * s + 0.5) }
		/^(panel_size|task_maximum_size|[a-z0-9_]*padding|[a-z0-9_]*icon_size|execp_icon_[wh]) = / {
			n = split($0, a, " "); out = a[1] " ="
			for (i = 3; i <= n; i++) out = out " " (a[i] ~ /%$/ ? a[i] : r(a[i]))
			print out; next
		}
		/^[a-z0-9_]*font = / {
			n = split($0, a, " "); a[n] = sprintf("%g", a[n] * s); out = a[1]
			for (i = 2; i <= n; i++) out = out " " a[i]
			print out; next
		}
		{ print }' "$d/shelf.tint2rc" > "$d/shelf.tint2rc.new" && mv "$d/shelf.tint2rc.new" "$d/shelf.tint2rc"
fi
pkill -x tint2
exec tint2 -c "$d/shelf.tint2rc"
EOF

# Badwolf: block ads and trackers (a big speed-up on old computers). The
# EasyList content-blocker list is downloaded while building; without
# network the build carries on without it.
mkdir -p "$tmp"/etc/skel/.config/badwolf "$tmp"/etc/skel/.local/share/badwolf
if wget -q -T 60 -O "$tmp"/etc/skel/.config/badwolf/content-filters.json \
		https://easylist-downloads.adblockplus.org/easylist_min_content_blocker.json; then
	chmod 0644 "$tmp"/etc/skel/.config/badwolf/content-filters.json
else
	rm -f "$tmp"/etc/skel/.config/badwolf/content-filters.json
	echo "warning: couldn't download the ad-block list; building without it" >&2
fi
makefile root:root 0644 "$tmp"/etc/skel/.local/share/badwolf/interface.css <<'EOF'
/* Badwolf in Cherrystone: light, roomy tabs and address bar */
/* same corners, greys and cherry as the rest of Cherrystone */
notebook > header { background: #f1f3f4; border: none; padding: 4px 6px 0; box-shadow: none; }
notebook > header tab { padding: 6px 12px; margin: 0 2px; border: none; border-radius: 8px 8px 0 0;
                        background: transparent; color: #5f6368; box-shadow: none; min-height: 0; }
notebook > header tab:hover { background: #e8eaed; }
notebook > header tab:checked { background: #ffffff; color: #202124; box-shadow: none; }
notebook > header tab button { padding: 0; min-width: 18px; min-height: 18px; border-radius: 4px;
                               background: transparent; border: none; box-shadow: none; }
notebook > header tab button:hover { background: #dadce0; }
/* the "+" for a new tab, at the end of the tabs */
notebook > header > button { margin: 2px 6px; padding: 4px; min-width: 24px; min-height: 24px; border-radius: 4px;
                             color: #5f6368; background: transparent; border: none; box-shadow: none; }
notebook > header > button:hover { background: #dadce0; color: #202124; }
notebook > stack { border: none; }
box > box > button { border-radius: 4px; border: none; background: transparent; box-shadow: none; }
box > box > button:hover { background: #f1f3f4; }
entry { border-radius: 100px; padding: 5px 14px; background: #f1f3f4; border: 1px solid transparent;
        box-shadow: none; }
entry:focus { background: #ffffff; border-color: #d81e3c; }
entry progress { background: none; border-bottom: 2px solid #d81e3c; border-radius: 0; }
EOF

# ------------------------------------------------------------- dark mode
# Settings > Personalize > Dark mode runs cherrystone-theme, which copies one of
# these sets into place. The dark set is the light one with its colours swapped.
T="$tmp"/usr/share/cherrystone/theme
mkdir -p "$T/light" "$T/dark" "$tmp"/usr/share/themes/Cherrystone-Dark/openbox-3
makefile root:root 0644 "$T/dark.sed" <<'EOF'
# Cherrystone: light colours -> dark (white text on cherry stays white)
s/\([ {;]\)color: #ffffff/\1color: @KEEPWHITE@/g
s/image\.color: #ffffff/image.color: @KEEPWHITE@/g
s/fg_color #ffffff/fg_color @KEEPWHITE@/g
s/foreground = "#ffffff"/foreground = "@KEEPWHITE@"/g
s/#ffffff/@C0@/gI
s/#f8f9fa/@C1@/gI
s/#f1f3f4/@C2@/gI
s/#e8eaed/@C3@/gI
s/#dadce0/@C4@/gI
s/#d7d9dc/@C5@/gI
s/#c4c7cc/@C6@/gI
s/#fde4e8/@C7@/gI
s/#fbe3e8/@C8@/gI
s/#f9c9d2/@C9@/gI
s/#202124/@C10@/gI
s/#3c4043/@C11@/gI
s/#5f6368/@C12@/gI
s/#80868b/@C13@/gI
s/#9aa0a6/@C14@/gI
s/#bdc1c6/@C15@/gI
s/@C0@/#18181a/g
s/@C1@/#1e1e21/g
s/@C2@/#26262a/g
s/@C3@/#303035/g
s/@C4@/#3c3c42/g
s/@C5@/#303035/g
s/@C6@/#3c3c42/g
s/@C7@/#4a1a26/g
s/@C8@/#4a1a26/g
s/@C9@/#5c1f2e/g
s/@C10@/#ececef/g
s/@C11@/#c8c8cc/g
s/@C12@/#a0a0a6/g
s/@C13@/#8a8a90/g
s/@C14@/#76767c/g
s/@C15@/#5a5a60/g
s/@KEEPWHITE@/#ffffff/g
EOF
cp "$tmp"/etc/skel/.config/gtk-3.0/gtk.css "$tmp"/etc/skel/.local/share/badwolf/interface.css "$T/light/"
sed -f "$T/dark.sed" "$tmp"/etc/skel/.config/gtk-3.0/gtk.css > "$T/dark/gtk.css"
sed -f "$T/dark.sed" "$tmp"/etc/skel/.local/share/badwolf/interface.css > "$T/dark/interface.css"
sed -f "$T/dark.sed" "$tmp"/usr/share/themes/Cherrystone/openbox-3/themerc \
	> "$tmp"/usr/share/themes/Cherrystone-Dark/openbox-3/themerc
chmod 0644 "$T"/light/* "$T"/dark/* "$tmp"/usr/share/themes/Cherrystone-Dark/openbox-3/themerc

# cherrystone-livesetup save|load: setup's answers (keyboard, time zone,
# light or dark, accent) in a small file on the USB stick Cherrystone runs
# from, so setup doesn't come back at every start. A stick made with Rufus is
# FAT and takes it directly; one made with balenaEtcher has a small FAT
# partition (for UEFI) where it fits. A CD, or no room: nothing is kept.
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-livesetup <<'EOF'
#!/bin/sh
F=cherrystone-setup.txt
M=/run/cherrystone-stick
grep -qw cherrystone.live /proc/cmdline || exit 1
boot="$(awk '$2 == "/media/.boot" { print $1; exit }' /proc/mounts)"
fs="$(awk '$2 == "/media/.boot" { print $3; exit }' /proc/mounts)"
[ -n "$boot" ] || exit 1
spot=""; mine=""
if [ "$fs" = vfat ]; then
	spot=/media/.boot
else
	case "$boot" in
		/dev/nvme*|/dev/mmcblk*) disk="${boot%p[0-9]*}" ;;
		*) disk="$(echo "$boot" | sed 's/[0-9]*$//')" ;;
	esac
	for p in $(lsblk -lpno NAME,FSTYPE "$disk" 2>/dev/null | awk '$2 == "vfat" { print $1 }'); do
		mkdir -p "$M"
		if mount -t vfat "$p" "$M" 2>/dev/null; then spot="$M"; mine=1; break; fi
	done
fi
[ -n "$spot" ] || exit 1
done_() { [ -n "$mine" ] && umount "$M" 2>/dev/null; exit "$1"; }
case "$1" in
load)
	[ -f "$spot/$F" ] && head -c 2048 "$spot/$F"
	done_ 0 ;;
save)
	# only simple key=value lines
	data="$(head -c 2048 | grep -E '^[a-z]+=[A-Za-z0-9_/+-]*$')"
	[ -n "$data" ] || done_ 1
	ro=""
	if [ -z "$mine" ] && ! touch "$spot/.cs-w" 2>/dev/null; then
		mount -o remount,rw "$spot" 2>/dev/null || done_ 1
		ro=1
	fi
	rm -f "$spot/.cs-w"
	printf '%s\n' "$data" > "$spot/$F.new" && mv "$spot/$F.new" "$spot/$F"
	sync
	[ -n "$ro" ] && mount -o remount,ro "$spot" 2>/dev/null
	done_ 0 ;;
esac
done_ 1
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-theme <<'EOF'
#!/bin/sh
# cherrystone-theme light|dark   (no argument: put the saved one back in place)
# cherrystone-theme accent NAME  (cherry blue green orange purple teal pink)
C=~/.config/cherrystone
mkdir -p $C ~/.config/gtk-3.0 ~/.local/share/badwolf
if [ "$1" = accent ]; then
	echo "${2:-cherry}" > $C/accent
	set --
fi
t="${1:-$(cat $C/theme 2>/dev/null)}"
[ "$t" = dark ] || t=light
D=/usr/share/cherrystone/theme/$t
echo "$t" > $C/theme

# The accent colour: which cherry reds become which colour. Apps read
# accent-map; the files below go through accent.sed.
accent="$(cat $C/accent 2>/dev/null)"
case "$accent" in
	blue)   map="d81e3c:2b6fd6 b3122f:245cb2 b8172f:255eb6 a81530:2257a7 8e0f26:1c488b fde4e8:e3ecfa fbe3e8:e3ecfa f9c9d2:cadbf5 ffd2d9:d5e2f7 fdf1f4:f2f6fd f8eef0:f0f5fc 4a1a26:1d304f 5c1f2e:1f3961" ;;
	green)  map="d81e3c:2e9b4f b3122f:268142 b8172f:278443 a81530:24793e 8e0f26:1e6533 fde4e8:e4f2e8 fbe3e8:e4f2e8 f9c9d2:cbe6d3 ffd2d9:d5ebdc fdf1f4:f2f9f4 f8eef0:f0f8f3 4a1a26:1e3d29 5c1f2e:204a2e" ;;
	orange) map="d81e3c:e0701c b3122f:ba5d17 b8172f:be5f18 a81530:af5716 8e0f26:924912 fde4e8:fbece1 fbe3e8:fbece1 f9c9d2:f7dbc6 ffd2d9:f9e2d2 fdf1f4:fdf6f1 f8eef0:fdf5ef 4a1a26:50311b 5c1f2e:64391b" ;;
	purple) map="d81e3c:6b4bc9 b3122f:593ea7 b8172f:5b40ab a81530:533a9d 8e0f26:463183 fde4e8:ece8f8 fbe3e8:ece8f8 f9c9d2:dad2f2 ffd2d9:e1dbf4 fdf1f4:f6f4fc f8eef0:f5f2fb 4a1a26:2f264b 5c1f2e:382b5c" ;;
	teal)   map="d81e3c:0f8f8a b3122f:0c7773 b8172f:0d7a75 a81530:0c706c 8e0f26:0a5d5a fde4e8:e0f0f0 fbe3e8:e0f0f0 f9c9d2:c3e3e2 ffd2d9:cfe9e8 fdf1f4:f1f8f8 f8eef0:eef7f7 4a1a26:153939 5c1f2e:154545" ;;
	pink)   map="d81e3c:c43e8a b3122f:a33373 b8172f:a73575 a81530:99306c 8e0f26:7f285a fde4e8:f7e6f0 fbe3e8:f7e6f0 f9c9d2:f0cfe2 ffd2d9:f3d8e8 fdf1f4:fbf3f8 f8eef0:fbf1f7 4a1a26:482339 5c1f2e:592645" ;;
	*)      accent=cherry; map="" ;;
esac
echo "$map" > $C/accent-map
: > $C/accent.sed
for p in $map; do echo "s/#${p%%:*}/#${p#*:}/gI" >> $C/accent.sed; done

sed -f $C/accent.sed "$D/gtk.css" > ~/.config/gtk-3.0/gtk.css
sed -f $C/accent.sed "$D/interface.css" > ~/.local/share/badwolf/interface.css
dark=0; ob=Cherrystone
[ "$t" = dark ] && { dark=1; ob=Cherrystone-Dark; }
# window borders: a recoloured copy of the theme in ~/.themes (or none)
rm -rf ~/.themes/Cherrystone ~/.themes/Cherrystone-Dark
if [ -n "$map" ]; then
	for n in Cherrystone Cherrystone-Dark; do
		mkdir -p ~/.themes/$n/openbox-3
		cp -r /usr/share/themes/$n/openbox-3/. ~/.themes/$n/openbox-3/
		sed -i -f $C/accent.sed ~/.themes/$n/openbox-3/themerc
	done
fi
# the launcher
sed -f $C/accent.sed /usr/share/cherrystone/launcher.rasi > $C/launcher.rasi
[ -f ~/.config/gtk-3.0/settings.ini ] &&
	sed -i "s/^gtk-application-prefer-dark-theme=.*/gtk-application-prefer-dark-theme=$dark/" ~/.config/gtk-3.0/settings.ini
[ -f ~/.config/openbox/rc.xml ] &&
	sed -i "/<theme>/,/<\/theme>/ s|<name>Cherrystone[^<]*</name>|<name>$ob</name>|" ~/.config/openbox/rc.xml
if [ -n "$DISPLAY" ]; then
	openbox --reconfigure 2>/dev/null
	cherrystone-home 2>/dev/null
	[ "$USER" = guest ] || (cherrystone-shelf >/dev/null 2>&1 &)   # the shelf picks up the colour
	# and so does the on-screen keyboard
	pgrep -u "$(id -u)" -x onboard >/dev/null && (cherrystone-keyboard restart >/dev/null 2>&1 &)
fi
exit 0
EOF


# ---------------------------------------------------------------- hardware keys

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-volume <<'EOF'
#!/bin/sh
# cherrystone-volume up|down|mute|status  (keys, panel indicator)
ctl=Master
amixer sget "$ctl" >/dev/null 2>&1 || ctl=PCM
amixer sget "$ctl" >/dev/null 2>&1 || exit 0     # no sound card
case "$1" in
	up)   amixer -q sset "$ctl" 5%+ unmute ;;
	down) amixer -q sset "$ctl" 5%- ;;
	mute) amixer -q sset "$ctl" toggle ;;
esac
info="$(amixer sget "$ctl")"
vol="$(echo "$info" | grep -o '[0-9]*%' | head -n1)"
if echo "$info" | grep -q '\[off\]'; then label="muted"; else label="$vol"; fi
if [ "$1" = status ]; then
	echo "♪ $label"
else
	v="${vol%\%}"
	if [ "$label" = muted ] || [ "${v:-0}" -eq 0 ]; then icon=audio-volume-muted
	elif [ "$v" -lt 34 ]; then icon=audio-volume-low
	elif [ "$v" -lt 67 ]; then icon=audio-volume-medium
	else icon=audio-volume-high; fi
	notify-send -a osd -i "$icon" -t 1500 -h string:x-dunst-stack-tag:volume \
		-h "int:value:${v:-0}" "Volume  $label" "
fi
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-brightness <<'EOF'
#!/bin/sh
# cherrystone-brightness up|down
case "$1" in
	up)   doas /usr/bin/brightnessctl -c backlight -q set 10%+ ;;
	down) doas /usr/bin/brightnessctl -c backlight -q -n 5% set 10%- ;;
esac
pct=$(( $(brightnessctl -c backlight get) * 100 / $(brightnessctl -c backlight max) ))
notify-send -a osd -i display-brightness -t 1500 -h string:x-dunst-stack-tag:brightness \
	-h "int:value:$pct" "Brightness  $pct%" "
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-screenshot <<'EOF'
#!/bin/sh
# cherrystone-screenshot [screen|area|window] [seconds]
# cherrystone-screenshot done FILE   (a picture from the snipping tool)
# Print Screen (or Super+Shift+S) opens the snipping tool (snip.py): part of
# the screen, a window or all of it. Shift+Print Screen: the whole screen at
# once. Alt+Print Screen: the window you're using. The Screenshot app
# (cherrystone-ui screenshot) picks these with a timer. Saved to Pictures
# and copied, so Ctrl+V pastes it right away.
mkdir -p "$HOME/Pictures/Screenshots"
f="$HOME/Pictures/Screenshots/Screenshot $(date '+%Y-%m-%d %H.%M.%S').png"
[ -n "$2" ] && [ "$2" -gt 0 ] 2>/dev/null && sleep "$2"
case "$1" in
	done)   mv "$2" "$f" || exit 0 ;;
	area)   exec cherrystone-snip area ;;
	window) scrot -u "$f" || exit 0 ;;
	*)      scrot "$f" || exit 0 ;;
esac
xclip -selection clipboard -t image/png -i "$f" 2>/dev/null
a="$(notify-send -i "$f" -t 15000 "Screenshot saved and copied" "Paste it with Ctrl+V, or find it in Pictures." \
	-A open=Open -A folder="Show in Files")"
case "$a" in
	open) xdg-open "$f" ;;
	folder) pcmanfm "$HOME/Pictures/Screenshots" ;;
esac
EOF

# Notifications (volume/brightness popups, screenshots) in the Cherrystone colours
mkdir -p "$tmp"/etc/skel/.config/dunst
makefile root:root 0644 "$tmp"/etc/skel/.config/dunst/dunstrc <<'EOF'
[global]
    width = 300
    height = 120
    origin = bottom-right
    offset = 8x8
    gap_size = 6
    padding = 12
    horizontal_padding = 14
    text_icon_padding = 12
    frame_width = 0
    frame_color = "#202124"
    separator_color = frame
    corner_radius = 8
    font = Cantarell 10
    format = "<span size='large' weight='light'>%s</span>\n<span foreground='#bdc1c6'>%b</span>"
    progress_bar = true
    progress_bar_height = 6
    progress_bar_frame_width = 0
    highlight = "#d81e3c"
    icon_position = left
    min_icon_size = 32
    max_icon_size = 32
    mouse_left_click = do_action, close_current
    icon_theme = "Papirus, Adwaita"
    enable_recursive_icon_lookup = true

[osd]
    appname = osd
    history_ignore = true

[nm-disconnected]
    summary = "Disconnected"
    skip_display = true
    history_ignore = true

[urgency_low]
    highlight = "#d81e3c"
    background = "#202124"
    foreground = "#ffffff"
    timeout = 3

[urgency_normal]
    background = "#202124"
    foreground = "#ffffff"
    highlight = "#d81e3c"
    timeout = 5

[urgency_critical]
    background = "#d81e3c"
    foreground = "#ffffff"
    format = "<span size='large' weight='light'>%s</span>\n%b"
    timeout = 0
EOF

# --------------------------------------------------------- welcome + settings

# Sets the system time zone. Runs as root through doas, so it only accepts
# zone names that exist in the tz database.
mkdir -p "$tmp"/usr/local/sbin
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-settz <<'EOF'
#!/bin/sh
zone="$1"
case "$zone" in ''|*..*|/*) echo "bad time zone" >&2; exit 1 ;; esac
[ -f "/usr/share/zoneinfo/$zone" ] || { echo "unknown time zone: $zone" >&2; exit 1; }
ln -sf "/usr/share/zoneinfo/$zone" /etc/localtime
echo "$zone" > /etc/timezone
EOF

# The language picked in the installer (/etc/cherrystone-lang): websites and
# the browser use it. Cherrystone's own screens are in English for now.
mkdir -p "$tmp"/etc/profile.d
makefile root:root 0644 "$tmp"/etc/profile.d/cherrystone-lang.sh <<'EOF'
l="$(cat /etc/cherrystone-lang 2>/dev/null | tr -cd 'A-Za-z0-9_.-')"
[ -n "$l" ] && export LANG="$l" LANGUAGE="${l%%.*}:${l%%_*}"
unset l
EOF

# First-run setup (OOBE): welcome.py, next to these scripts
install -m 0755 "$BRAND"/../welcome.py "$tmp"/usr/local/bin/cherrystone-welcome
# accent.py: Cherrystone's apps recolour themselves with it (Personalize > Accent colour)
mkdir -p "$tmp"/usr/lib/cherrystone
install -m 0644 "$BRAND"/../accent.py "$tmp"/usr/lib/cherrystone/accent.py
# Tablet mode (Settings > Tablet mode, off by default): the mode itself, and
# touch.py, which Cherrystone's own apps use to fill the screen in it
install -m 0755 "$BRAND"/../tablet.py "$tmp"/usr/local/bin/cherrystone-tablet
install -m 0755 "$BRAND"/../press.py "$tmp"/usr/local/bin/cherrystone-press
install -m 0644 "$BRAND"/../touch.py "$tmp"/usr/lib/cherrystone/touch.py
# Photos: pick a picture when opened without one (pick.py). Media Player:
# a simple window with big controls around mpv (media.py). Paint, a small
# drawing app
install -m 0755 "$BRAND"/../pick.py "$tmp"/usr/local/bin/cherrystone-photos
install -m 0755 "$BRAND"/../media.py "$tmp"/usr/local/bin/cherrystone-media
# Videos and songs opened from Files play in it too
makefile root:root 0644 "$tmp"/usr/share/applications/cherrystone-media.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=Media Player
Comment=Watch videos and listen to music
Exec=cherrystone-media %f
Icon=mpv
NoDisplay=true
MimeType=video/mp4;video/x-matroska;video/webm;video/quicktime;video/x-msvideo;video/mpeg;video/ogg;video/3gpp;audio/mpeg;audio/mp4;audio/x-m4a;audio/ogg;audio/flac;audio/x-flac;audio/wav;audio/x-wav;audio/aac;audio/opus;audio/webm;
EOF
install -m 0755 "$BRAND"/../paint.py "$tmp"/usr/local/bin/cherrystone-paint
# Desktop widgets: clock, weather, sticky note
install -m 0755 "$BRAND"/../widgets.py "$tmp"/usr/local/bin/cherrystone-widgets
# Start Page Maker (Classroom/Library mode): one offline page that makes the
# home page. Opens in the browser; saving puts startpage.html in Downloads.
install -m 0644 "$BRAND"/../startpage-maker.html "$tmp"/usr/share/cherrystone/startpage-maker.html
# Classroom/Library mode: the settings (as root) and the part you see
install -D -m 0755 "$BRAND"/../classroom-admin.py "$tmp"/usr/local/sbin/cherrystone-classroom-admin
install -m 0755 "$BRAND"/../classroom.py "$tmp"/usr/local/bin/cherrystone-classroom
# Media Player (mpv), made simple like the Windows one: click the video (or
# press Space) to pause and play, double-click for full screen, and a big
# control bar along the bottom (play, the time bar, volume) that shows when
# you move the mouse anywhere and hides after a few seconds. It stays open
# at the end instead of vanishing, and music gets a window too.
# O opens another file.
mkdir -p "$tmp"/etc/mpv/script-opts
cat >> "$tmp"/etc/mpv/input.conf <<'EOF'
o run "cherrystone-media" "--add"
O run "cherrystone-media" "--add"
MBTN_LEFT cycle pause
MBTN_LEFT_DBL cycle fullscreen
EOF
makefile root:root 0644 "$tmp"/etc/mpv/mpv.conf <<'EOF'
keep-open=yes
force-window=yes
title=${media-title} - Media Player
osd-font=Cantarell
osd-font-size=40
osd-bar-h=2
osd-border-size=1
EOF
makefile root:root 0644 "$tmp"/etc/mpv/script-opts/osc.conf <<'EOF'
layout=bottombar
seekbarstyle=bar
deadzonesize=0
hidetimeout=2500
fadeduration=150
scalewindowed=1.4
scalefullscreen=1.4
boxalpha=40
title=${media-title}
windowcontrols=no
timecode_color=#E8334F
EOF
makefile root:root 0644 "$tmp"/usr/share/applications/cherrystone-paint.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=Paint
Comment=Draw a picture
Exec=cherrystone-paint
Icon=applications-graphics
Categories=Graphics;
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-gallery <<'EOF'
#!/bin/sh
# Add apps: popular web apps as home page tiles (part of cherrystone-ui)
if [ -n "$CHERRYSTONE_CLASSROOM" ]; then
	notify-send -i cherrystone "Add apps is off" "This computer is in Classroom mode."
	exit 0
fi
exec cherrystone-ui gallery
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-about <<'EOF'
#!/bin/sh
# Settings > About (part of cherrystone-ui)
exec cherrystone-ui about
EOF

# Settings (and quick settings): a small Python GTK app, settings.py, next
# to these scripts. Same look as the sign-in screen.
install -m 0755 "$BRAND"/../settings.py "$tmp"/usr/local/bin/cherrystone-settings
# ui.py: all the other small screens (Wi-Fi, power, display, ...) in that look
install -m 0755 "$BRAND"/../ui.py "$tmp"/usr/local/bin/cherrystone-ui

makefile root:root 0644 "$tmp"/usr/share/applications/cherrystone-settings.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=Settings
Exec=cherrystone-settings
Icon=preferences-system
Categories=Settings;
EOF

# --------------------------------------------------------- USB sticks, SD cards

# Mount removable drives automatically and show them in Files
mkdir -p "$tmp"/etc/skel/.config/pcmanfm/default "$tmp"/etc/skel/.config/libfm
makefile root:root 0644 "$tmp"/etc/skel/.config/pcmanfm/default/pcmanfm.conf <<'EOF'
[volume]
mount_on_startup=1
mount_removable=1
autorun=0

[ui]
show_hidden=0
side_pane_mode=places
view_mode=icon
toolbar=navigation;home;
pathbar_mode_buttons=1
show_statusbar=1
splitter_pos=190
win_width=860
win_height=540
EOF
makefile root:root 0644 "$tmp"/etc/skel/.config/libfm/libfm.conf <<'EOF'
[config]
terminal=cherrystone-terminal -e %s
su_cmd=cherrystone-asroot %s
quick_exec=1
big_icon_size=64
small_icon_size=24
pane_icon_size=24
thumbnail_size=128
show_thumbnail=1

[places]
places_home=1
places_desktop=0
places_root=0
places_computer=0
places_trash=1
places_applications=0
places_network=0
places_unmounted=0
EOF
# The usual folders, and none of Alpine's default empty drive entries
mkdir -p "$tmp"/etc/skel/Documents "$tmp"/etc/skel/Pictures "$tmp"/etc/skel/Music "$tmp"/etc/skel/Videos
[ -f "$tmp"/etc/fstab ] && sed -i '/\/media\/\(cdrom\|floppy\|usb\)/d' "$tmp"/etc/fstab

# Let the desktop user mount drives and manage Wi-Fi without a password
mkdir -p "$tmp"/etc/polkit-1/rules.d
makefile root:root 0644 "$tmp"/etc/polkit-1/rules.d/50-cherrystone.rules <<'EOF'
polkit.addRule(function(action, subject) {
	if ((subject.isInGroup("cherrystone") || subject.user == "guest") &&
	    (action.id.indexOf("org.freedesktop.udisks2.") == 0 ||
	     action.id.indexOf("org.freedesktop.NetworkManager.") == 0 ||
	     action.id.indexOf("org.blueman.") == 0)) {
		return polkit.Result.YES;
	}
});
EOF

# ------------------------------------------------------ power button and lid

makefile root:root 0755 "$tmp"/etc/acpi/handler.sh <<'EOF'
#!/bin/sh
# acpid calls this with the event, e.g. "button/lid LID close" (and so does
# cherrystone-lidwatch, for laptops that don't tell acpid). What happened goes
# in /run/cherrystone-power.log (the last 50 lines), for when it doesn't work.
log() {
	echo "$(date '+%H:%M:%S') $*" >> /run/cherrystone-power.log
	tail -n 50 /run/cherrystone-power.log > /run/cherrystone-power.log.new &&
		mv /run/cherrystone-power.log.new /run/cherrystone-power.log
}
case "$1" in button/*) log "event: $*" ;; esac
case "$1" in
	button/power)
		# a press shows the power menu (on Chromebooks the power button is a
		# key, easy to hit by accident); a second press while it's open, or
		# a press with nobody signed in, shuts down
		user="$(stat -c %U /dev/tty1 2>/dev/null)"
		if [ -z "$user" ] || [ "$user" = root ] || [ ! -S /tmp/.X11-unix/X0 ]; then
			poweroff
		elif pgrep -f 'cherrystone-ui power' >/dev/null; then
			poweroff
		else
			su -l "$user" -s /bin/sh -c 'DISPLAY=:0 XAUTHORITY=$HOME/.Xauthority cherrystone-ui power' >/dev/null 2>&1 &
		fi ;;
	button/lid)
		if [ "$3" = close ]; then
			# some laptops send "close" twice: only sleep once. (A lock left
			# behind by a sleep that got interrupted doesn't count after a
			# minute, or the lid would never work again.)
			find /run/cherrystone-lid -maxdepth 0 -mmin +1 -exec rmdir {} \; 2>/dev/null
			mkdir /run/cherrystone-lid 2>/dev/null || { log "already going to sleep"; exit 0; }
			trap 'rmdir /run/cherrystone-lid' EXIT
			# don't sleep halfway through installing or saving
			pgrep -f 'cherrystone-ui install' >/dev/null && { log "installing: not sleeping"; exit 0; }
			pgrep -f 'cherrystone-ui save' >/dev/null && { log "saving: not sleeping"; exit 0; }
			# lock the screen first, so it's locked when the lid opens
			user="$(stat -c %U /dev/tty1 2>/dev/null)"
			if [ -n "$user" ] && [ "$user" != root ]; then
				su -l "$user" -s /bin/sh -c \
					'DISPLAY=:0 XAUTHORITY=$HOME/.Xauthority cherrystone-lock' >/dev/null 2>&1 &
				# wait (up to 8 seconds on a slow netbook) until it's on screen
				i=0
				while [ $i -lt 16 ] && ! ls /tmp/cherrystone-locked.* >/dev/null 2>&1; do
					sleep 0.5; i=$((i + 1))
				done
				[ $i -lt 16 ] || log "lock screen didn't come up in time"
			fi
			sleep 0.5
			sync
			# "mem" is real sleep; computers that can't do it get "freeze"
			# (lighter, but the screen and most things still switch off)
			how=freeze
			grep -qw mem /sys/power/state && how=mem
			log "sleeping ($how; can do: $(cat /sys/power/state), mem_sleep: $(cat /sys/power/mem_sleep 2>/dev/null))"
			if echo "$how" > /sys/power/state 2>/dev/null; then
				log "woke up"
			else
				log "sleep ($how) failed, trying freeze"
				echo freeze > /sys/power/state 2>/dev/null && log "woke up" || log "freeze failed too"
			fi
		fi ;;
esac
EOF

# Some laptops (Chromebooks with new firmware among them) never tell acpid
# the lid closed. This checks the lid every 2 seconds instead, with no extra
# programs (just the shell reading a file), and runs the same handler; the
# handler's lock stops it sleeping twice when acpid does hear it.
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-lidwatch <<'EOF'
#!/bin/sh
for f in /proc/acpi/button/lid/*/state; do break; done
[ -f "$f" ] || exit 0
last=open
while sleep 2; do
	read -r _ now < "$f" || continue
	if [ "$now" = closed ] && [ "$last" = open ]; then
		/etc/acpi/handler.sh button/lid LID close
		read -r _ now < "$f" || now=open
	fi
	last="$now"
done
EOF
makefile root:root 0755 "$tmp"/etc/local.d/lidwatch.start <<'EOF'
#!/bin/sh
start-stop-daemon -S -b -x /usr/local/sbin/cherrystone-lidwatch
EOF

# ------------------------------------------------- zram: compressed swap in RAM
# Old machines have little memory. Pages that are swapped out get compressed
# (2-3x) instead of being thrown away, so a 1 GB machine behaves like ~1.5 GB.

mkdir -p "$tmp"/etc/local.d "$tmp"/etc/sysctl.d
makefile root:root 0755 "$tmp"/etc/local.d/zram.start <<'EOF'
#!/bin/sh
modprobe zram num_devices=1 2>/dev/null || exit 0
[ -e /sys/block/zram0 ] || exit 0
grep -q zram0 /proc/swaps && exit 0
for alg in lz4 lzo-rle lzo zstd; do
	if grep -qw "$alg" /sys/block/zram0/comp_algorithm; then
		echo "$alg" > /sys/block/zram0/comp_algorithm
		break
	fi
done
kb="$(awk '/^MemTotal:/ {print $2}' /proc/meminfo)"
echo "$((kb * 1024))" > /sys/block/zram0/disksize
mkswap /dev/zram0 >/dev/null && swapon -p 100 /dev/zram0
EOF
makefile root:root 0644 "$tmp"/etc/sysctl.d/90-cherrystone.conf <<'EOF'
# Swap is compressed RAM (zram), which is cheap: use it readily
vm.swappiness = 100
vm.page-cluster = 0
EOF

# The rescue console (Ctrl+Alt+F2): the biggest Terminus font that fits,
# normal colours, a cursor (the splash hides it) and a clean screen, before
# its login prompt starts. Same font sizes as the "couldn't start" screen.
makefile root:root 0755 "$tmp"/etc/local.d/cursor.start <<'EOF'
#!/bin/sh
sz="$(cat /sys/class/graphics/fb0/virtual_size 2>/dev/null)"
fbw="${sz%,*}"; fbh="${sz#*,}"
if [ -n "$sz" ] && [ "$fbw" -gt 0 ] 2>/dev/null; then
	for f in 132:16:32 124:12:24 116:8:16; do
		n="${f%%:*}"; cw="${f#*:}"; cw="${cw%:*}"; ch="${f##*:}"
		if [ $((fbw / cw)) -ge 70 ] && [ $((fbh / ch)) -ge 28 ]; then
			setfont -C /dev/tty2 "/usr/share/cherrystone/fonts/ter-${n}b.psf" 2>/dev/null
			break
		fi
	done
fi
printf '\033]R\033[0m\033[?25h\033[2J\033[H' > /dev/tty2
EOF
makefile root:root 0644 "$tmp"/etc/issue <<'EOF'

  Cherrystone rescue console

  Type  root  and press Enter (then your password, if you set one).
  Ctrl+Alt+F1 goes back to the desktop.

EOF

# ---------------------------------------------------------------- fastfetch
# Not installed (apk add fastfetch), but if you add it, it shows the cherry
# and Cherrystone's name and version instead of Alpine's.
mkdir -p "$tmp"/usr/share/cherrystone "$tmp"/etc/xdg/fastfetch
makefile root:root 0644 "$tmp"/usr/share/cherrystone/fastfetch-logo.txt <<'EOF'
                      $5,@@@@@@
                   ,@@@@@@@@'
                 ,@@@@@@@'
               $1==$2+$5@'
             $1=====$2++++
          $1========$2+++++++
       $1===========$2++++++++++
    $1==============$2+++++++++++++
 $1=================$2++++++++++++++++
   $3xxx$1=============$2+++++++++++$4##
     $3xxxxxxxxx$1=====$2++++++$4#####
       $3xxxxxxxxxx$4###########
         $3xxxxxxxxx$4########
           $3xxxxxxx$4######
             $3xxxxx$4####
               $3xxx$4##
                 $3x
EOF
makefile root:root 0644 "$tmp"/etc/xdg/fastfetch/config.jsonc <<'EOF'
// Cherrystone's look for fastfetch: the cherry, and Cherrystone's name and version
{
  "$schema": "https://github.com/fastfetch-cli/fastfetch/raw/dev/doc/json_schema.json",
  "logo": {
    "source": "/usr/share/cherrystone/fastfetch-logo.txt",
    "type": "file",
    "padding": { "top": 1, "left": 1, "right": 3 },
    "color": { "1": "38;5;211", "2": "38;5;203", "3": "38;5;161", "4": "38;5;124", "5": "38;5;71" }
  },
  "display": {
    "separator": "  ",
    "color": { "keys": "38;5;161", "title": "38;5;203" },
    "key": { "width": 10 }
  },
  "modules": [
    "title",
    "separator",
    {
      "type": "command",
      "key": "System",
      "text": "r=$(tr - ' ' < /etc/cherrystone-release); [ \"$(cherrystone-edition 2>/dev/null)\" = bloom ] && r=\"$r, Bloom\"; echo \"Cherrystone $r\""
    },
    { "type": "host", "key": "Computer" },
    { "type": "kernel", "key": "Linux" },
    { "type": "uptime", "key": "On for" },
    { "type": "packages", "key": "Packages" },
    { "type": "display", "key": "Screen" },
    { "type": "cpu", "key": "CPU" },
    { "type": "gpu", "key": "Graphics" },
    { "type": "memory", "key": "Memory" },
    { "type": "disk", "key": "Disk", "folders": "/" },
    { "type": "battery", "key": "Battery" },
    "break",
    "colors"
  ]
}
EOF

# ------------------------------------------------------------- boot splash
# Just the cherry, in colour, in the middle of a black screen while the
# system starts (like a phone). Drawn as soon as a graphics driver is up;
# before that the screen is plain black.

makefile root:root 0755 "$tmp"/etc/init.d/cherrystone-splash <<'EOF'
#!/sbin/openrc-run
description="Cherrystone boot splash"

depend() {
	after udev-settle
	before hostname
}

start() {
	img=/usr/share/cherrystone/splash.ppm
	[ -e /dev/fb0 ] && [ -f "$img" ] || return 0
	# The visible screen size (the "U:1024x600p-60" line), not virtual_size:
	# some graphics drivers make that twice as tall, which pushed the logo
	# off the middle
	mode="$(head -n1 /sys/class/graphics/fb0/modes 2>/dev/null | sed -n 's/^[A-Z]*:\([0-9]*\)x\([0-9]*\).*/\1 \2/p')"
	if [ -n "$mode" ]; then
		w="${mode% *}"; h="${mode#* }"
	else
		size="$(cat /sys/class/graphics/fb0/virtual_size 2>/dev/null)"
		w="${size%,*}"; h="${size#*,}"
	fi
	set -- $(head -c 64 "$img" | tr -s ' \n' ' ' | cut -d' ' -f2,3)
	iw="$1"; ih="$2"
	left=$(( (w - iw) / 2 )); top=$(( (h - ih) / 2 ))
	[ "$left" -ge 0 ] && [ "$top" -ge 0 ] || return 0
	printf 'IMG_LEFT=%s\nIMG_TOP=%s\n' "$left" "$top" > /run/fbsplash.cfg
	# a thin cherry bar under the logo that fills up as it starts (if
	# there's room for it under the logo)
	bw=$(( iw - 40 )); bl=$(( left + 20 )); bt=$(( top + ih + 28 ))
	if [ $(( bt + 4 )) -lt "$h" ]; then
		# (fbsplash fills the done part light grey, and the rest in this colour)
		printf 'BAR_LEFT=%s\nBAR_TOP=%s\nBAR_WIDTH=%s\nBAR_HEIGHT=4\nBAR_R=52\nBAR_G=52\nBAR_B=56\n' \
			"$bl" "$bt" "$bw" >> /run/fbsplash.cfg
	fi
	printf '\033[2J\033[?25l' > /dev/tty1
	rm -f /run/fbsplash.fifo
	mkfifo /run/fbsplash.fifo || { fbsplash -c -s "$img" -i /run/fbsplash.cfg >/dev/null 2>&1; return 0; }
	fbsplash -c -s "$img" -i /run/fbsplash.cfg -f /run/fbsplash.fifo >/dev/null 2>&1 &
	# The bar shows how far starting up really is: how many of the boot and
	# desktop services have started (up to 95), then full and gone as soon
	# as the desktop's screen is up. It eases towards the real number
	# instead of jumping. (fbsplash takes a bare number, 0 to 100, or "exit".)
	(
		exec 3>/run/fbsplash.fifo
		set -- /etc/runlevels/boot/* /etc/runlevels/default/*
		total=$#
		shown=0; n=0
		while [ ! -e /tmp/.X0-lock ] && [ "$n" -lt 1500 ]; do
			n=$((n + 1))
			up=0
			for f in /etc/runlevels/boot/* /etc/runlevels/default/*; do
				[ -e "/run/openrc/started/${f##*/}" ] && up=$((up + 1))
			done
			target=$(( up * 95 / total ))
			[ "$target" -gt 95 ] && target=95
			if [ "$shown" -lt "$target" ]; then
				shown=$(( shown + (target - shown + 2) / 3 ))
				echo "$shown" >&3
			fi
			sleep 0.1
		done
		echo 100 >&3
		sleep 0.3
		echo exit >&3
	) >/dev/null 2>&1 &
	return 0
}
EOF

mkdir -p "$tmp"/usr/share/cherrystone
if command -v magick >/dev/null 2>&1; then
	# Black, with only the cherry (no words)
	magick -size 160x160 xc:black \
		\( "$BRAND"/cherrystone-256.png -resize 140x140 \) \
		-gravity center -composite \
		-alpha off -depth 8 "ppm:$tmp/usr/share/cherrystone/splash.ppm" \
		|| echo "warning: could not make the splash image; booting without one" >&2

	# Simple white symbols for menu entries the icon theme has no colour icon for
	for pair in "settings:⚙" "restart:↻"; do
		name="${pair%%:*}"; glyph="${pair#*:}"
		magick -background none -fill white \
			-font /usr/share/fonts/dejavu/DejaVuSans.ttf -size 48x48 -gravity center \
			"label:$glyph" "$tmp/usr/share/icons/hicolor/48x48/apps/cherrystone-$name.png" \
			|| echo "warning: could not make the $name icon" >&2
	done
	# The power symbol isn't in DejaVu, so draw it: an open ring and a bar
	magick -size 48x48 xc:none -stroke white -strokewidth 3 -fill none \
		-draw "arc 13,14 35,36 -55,235" -draw "line 24,9 24,24" \
		"$tmp/usr/share/icons/hicolor/48x48/apps/cherrystone-shutdown.png" \
		|| echo "warning: could not make the shutdown icon" >&2
	# Dark versions for light windows (the Recovery app)
	for name in restart shutdown; do
		magick "$tmp/usr/share/icons/hicolor/48x48/apps/cherrystone-$name.png" \
			-channel RGB -fill '#3a3a3a' -colorize 100 \
			"$tmp/usr/share/icons/hicolor/48x48/apps/cherrystone-$name-dark.png" \
			|| echo "warning: could not make the dark $name icon" >&2
	done
fi

# Hindi, Bengali, Tamil and Thai letters: just the plain and bold ones (the
# packages have every weight and width, 60 MB of them)
for d in "$tmp"/usr/share/fonts/noto; do
	[ -d "$d" ] || continue
	for f in "$d"/*; do
		case "${f##*/}" in
			NotoSansDevanagari-Regular.*|NotoSansDevanagari-Bold.*|NotoSansBengali-Regular.*|NotoSansBengali-Bold.*|\
			NotoSansTamil-Regular.*|NotoSansTamil-Bold.*|NotoSansThai-Regular.*|NotoSansThai-Bold.*) ;;
			*) rm -f "$f" ;;
		esac
	done
done

# Flat icons (Papirus), trimmed to the main set and the sizes Cherrystone uses
I="$tmp"/usr/share/icons
rm -rf "$I"/Papirus-Dark "$I"/Papirus-Light "$I"/ePapirus "$I"/ePapirus-Dark
for d in "$I"/Papirus/[0-9]*x[0-9]*; do
	case "${d##*/}" in 16x16|22x22|24x24|32x32|48x48|64x64) ;; *) rm -rf "$d" ;; esac
done

# White copies of the status icons for the (dark) shelf
mkdir -p "$tmp"/usr/share/cherrystone/shelf
for n in bluetooth-active bluetooth-disabled network-wireless-signal-excellent network-wireless-signal-good network-wireless-signal-ok 		network-wireless-signal-weak network-wireless-offline network-wired network-offline 		audio-volume-high audio-volume-medium audio-volume-low audio-volume-muted 		battery-level-0 battery-level-10 battery-level-20 battery-level-30 battery-level-40 		battery-level-50 battery-level-60 battery-level-70 battery-level-80 battery-level-90 		battery-level-100 battery-level-0-charging battery-level-10-charging 		battery-level-20-charging battery-level-30-charging battery-level-40-charging 		battery-level-50-charging battery-level-60-charging battery-level-70-charging 		battery-level-80-charging battery-level-90-charging; do
	f="$I"/Papirus/symbolic/status/$n-symbolic.svg
	[ -f "$f" ] && sed 's/#444444/#ffffff/g' "$f" > "$tmp"/usr/share/cherrystone/shelf/$n.svg
done
sed 's/#444444/#ffffff/g' "$I"/Papirus/symbolic/apps/system-software-install-symbolic.svg 	> "$tmp"/usr/share/cherrystone/shelf/install.svg
sed 's/#444444/#ffffff/g' "$I"/Papirus/symbolic/devices/input-keyboard-symbolic.svg 	> "$tmp"/usr/share/cherrystone/shelf/keyboard.svg 2>/dev/null
[ -f "$tmp"/usr/share/cherrystone/shelf/battery-level-100.svg ] &&
	cp "$tmp"/usr/share/cherrystone/shelf/battery-level-100.svg "$tmp"/usr/share/cherrystone/shelf/battery-level-100-charging.svg

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-status <<'EOF'
#!/bin/sh
# cherrystone-status kbd|bt|net|vol|bat: the icon for the shelf
d=/usr/share/cherrystone/shelf
case "$1" in
kbd)
	# the on-screen keyboard button, only on computers with a touchscreen
	grep -qs 'ID_INPUT_TOUCHSCREEN=1' /run/udev/data/c13:* && echo "$d/keyboard.svg" ;;
net)
	sig="$(nmcli -t -f active,signal dev wifi 2>/dev/null | awk -F: '$1 == "yes" { print $2; exit }')"
	if [ -n "$sig" ]; then
		if [ "$sig" -ge 75 ]; then n=excellent; elif [ "$sig" -ge 50 ]; then n=good
		elif [ "$sig" -ge 25 ]; then n=ok; else n=weak; fi
		echo "$d/network-wireless-signal-$n.svg"
	elif nmcli -t -f type,state dev 2>/dev/null | grep -q '^ethernet:connected'; then
		echo "$d/network-wired.svg"
	else
		echo "$d/network-wireless-offline.svg"
	fi ;;
vol)
	ctl=Master
	amixer sget "$ctl" >/dev/null 2>&1 || ctl=PCM
	info="$(amixer sget "$ctl" 2>/dev/null)" || exit 0     # no sound card: no icon
	v="$(echo "$info" | grep -o '[0-9]*%' | head -n1 | tr -d %)"
	if echo "$info" | grep -q '\[off\]' || [ "${v:-0}" -eq 0 ]; then n=muted
	elif [ "$v" -lt 34 ]; then n=low; elif [ "$v" -lt 67 ]; then n=medium; else n=high; fi
	echo "$d/audio-volume-$n.svg" ;;
bt)
	ls /sys/class/bluetooth/hci* >/dev/null 2>&1 || exit 0      # no Bluetooth: no icon
	if bluetoothctl show 2>/dev/null | grep -q "Powered: yes"; then
		echo "$d/bluetooth-active.svg"
	else
		echo "$d/bluetooth-disabled.svg"
	fi ;;
bat)
	for b in /sys/class/power_supply/BAT*; do
		[ -r "$b/capacity" ] || continue
		c=$(( ($(cat "$b/capacity") + 5) / 10 * 10 ))
		[ "$c" -gt 100 ] && c=100
		ch=""; [ "$(cat "$b/status" 2>/dev/null)" = Charging ] && ch=-charging
		echo "$d/battery-level-$c$ch.svg"
		exit 0
	done ;;
esac
EOF

# The on-screen keyboard (shelf button on touchscreens): show or hide it.
# Docked along the bottom, full width, in Cherrystone's own layout and look
# (the keyboard folder). In tablet mode it stays running and comes up when you
# tap a text box ("wait": start it like that, hidden).
for f in Cherrystone.onboard Cherrystone.svg; do
	install -m 0644 "$BRAND"/../keyboard/$f "$tmp"/usr/share/onboard/layouts/$f
done
for f in Cherrystone.theme Cherrystone.colors; do
	install -m 0644 "$BRAND"/../keyboard/$f "$tmp"/usr/share/onboard/themes/$f
done
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-keyboard <<'EOF'
#!/bin/sh
tablet="$(cherrystone-tablet status)"
if [ "$1" = restart ]; then      # new settings: stop it, and wait till it's really gone
	n=0
	while pkill -u "$(id -u)" -x onboard && [ $n -lt 30 ]; do sleep 0.1; n=$((n + 1)); done
fi
if pgrep -u "$(id -u)" -x onboard >/dev/null; then
	[ "$1" = wait ] && exit 0
	[ "$tablet" != off ] && exec dbus-send --type=method_call --dest=org.onboard.Onboard \
		/org/onboard/Onboard/Keyboard org.onboard.Onboard.Keyboard.ToggleVisible
	pkill -u "$(id -u)" -x onboard
	exit 0
fi
set_() { gsettings set "org.onboard$1" "$2" "$3" 2>/dev/null; }
set_ .window docking-enabled true
set_ .window force-to-top true
set_ .window.landscape dock-expand true
set_ .window.portrait dock-expand true
# no edges to drag: a finger near the top of it would make it smaller
set_ .window window-handles "''"
# as wide as the screen, whatever its shape
set_ .window docking-aspect-change-range "[0.0, 10.0]"
set_ "" show-status-icon false
set_ "" show-tooltips false
set_ "" start-minimized false
# our look, not the one that goes with the GTK theme
set_ "" system-theme-tracking-enabled false
# a big letter over your finger, so you can see what you typed
set_ .keyboard touch-feedback-enabled true
set_ .keyboard long-press-delay 0.4
# through GTK, or the first tap after typing gets lost while cherrystone-press
# runs. That needs the fix in Onboard below, or keys stay stuck.
if grep -qs 'rsplit' /usr/lib/python3*/site-packages/Onboard/TouchInput.py; then
	set_ .keyboard input-event-source GTK
else
	set_ .keyboard input-event-source XInput
fi
# tall enough to hit the keys: about two fifths of the screen
h="${CHERRYSTONE_SCREEN_H:-768}"
set_ .window.landscape dock-height "$((h * 38 / 100))"
set_ .window.portrait dock-height "$((h * 28 / 100))"
# comes up by itself when you tap a text box (it finds out through GTK's and
# Firefox's accessibility support)
if [ "$tablet" = off ]; then auto=false; else auto=true; fi
set_ .auto-show enabled "$auto"
gsettings set org.gnome.desktop.interface toolkit-accessibility "$auto" 2>/dev/null
# dark mode and the accent colour
d=~/.local/share/onboard/themes
mkdir -p "$d"
cp /usr/share/onboard/themes/Cherrystone.theme /usr/share/onboard/themes/Cherrystone.colors "$d/"
[ "$(cat ~/.config/cherrystone/theme 2>/dev/null)" = dark ] &&
	sed -i -f /usr/share/cherrystone/theme/dark.sed "$d/Cherrystone.colors"
[ -s ~/.config/cherrystone/accent.sed ] && sed -i -f ~/.config/cherrystone/accent.sed "$d/Cherrystone.colors"
# letters that aren't Latin need more keys
case "$(cat ~/.config/cherrystone/keyboard 2>/dev/null)" in
	*ru*|*ua*|*by*|*bg*) layout=Phone ;;
	*gr*|*rs*|*il*|*ara*|*in*|*th*) layout=Compact ;;
	*) layout=Cherrystone ;;
esac
exec onboard --theme="$d/Cherrystone.theme" --layout="/usr/share/onboard/layouts/$layout.onboard"
EOF

# Onboard tells fingers apart by a name that newer PyGObject changes with every
# event, so it never saw a finger lift. The end of that name stays the same.
for f in "$tmp"/usr/lib/python3*/site-packages/Onboard/TouchInput.py; do
	[ -f "$f" ] && sed -i 's/id = str(touch\.sequence)$/id = str(touch.sequence).rsplit(" ", 1)[-1]/' "$f"
done

# Quick settings, Wi-Fi picker, notification history, lock screen, web apps,
# install to disk, "Save my stuff"
. "$(dirname "$0")/features.sh"
# Home page tiles, sign-in and guest, shortcuts, watcher,
# Bluetooth, startup sound
. "$(dirname "$0")/extras.sh"
# Reset, sign-in clock, tour, touchpad, wallpapers,
# shutdown sound
. "$(dirname "$0")/extras2.sh"
. "$(dirname "$0")/extras3.sh"
# New in 0.5: battery saver, Screenshot, Backup, Phone transfer, wallpapers
. "$(dirname "$0")/extras4.sh"

# doas reads /etc/doas.d in name order and the last rule that matches wins.
# The no-password rules (the password check, power off, time zone...) go
# last, after sudo.conf: once a password is set, its "permit persist" rule
# would otherwise make them ask for the password, which they can't do.
mv "$tmp"/etc/doas.d/cherrystone.conf "$tmp"/etc/doas.d/zz-cherrystone.conf

# Start services in parallel (faster boot)
sed -i 's/^#*rc_parallel=.*/rc_parallel="YES"/' "$tmp"/etc/rc.conf

rc_add devfs sysinit
rc_add dmesg sysinit
rc_add udev sysinit
rc_add udev-trigger sysinit
rc_add udev-settle sysinit

rc_add hwclock boot
rc_add modules boot
rc_add sysctl boot
rc_add hostname boot
rc_add bootmisc boot
rc_add syslog boot
rc_add cherrystone-splash boot

rc_add dbus default
rc_add seatd default
rc_add networkmanager default
rc_add acpid default
rc_add local default
rc_add udev-postmount default
# Bluetooth only starts on computers that have it (see bluetooth.start)
makefile root:root 0755 "$tmp"/etc/local.d/bluetooth.start <<'EOF'
#!/bin/sh
ls /sys/class/bluetooth/hci* >/dev/null 2>&1 && rc-service bluetooth start >/dev/null 2>&1
exit 0
EOF

rc_add mount-ro shutdown
rc_add killprocs shutdown
rc_add savecache shutdown
