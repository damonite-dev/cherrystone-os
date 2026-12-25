#!/bin/sh
# Cherrystone extras, part 4 (sourced by rootfs-config.sh, same $tmp, $BRAND
# and helpers): what's new in 0.5. Battery saver, the Screenshot app,
# Backup to USB, Phone transfer and the new wallpapers.
# (The tab saver is in the browser: badwolf-cherrystone.patch.)

# ============================================================ battery saver

# The root side: a slower, cooler processor while battery saver is on.
# cherrystone-cpusave on|off
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-cpusave <<'EOF'
#!/bin/sh
saved=/run/cherrystone-governor
case "$1" in
on)
	[ -f "$saved" ] && exit 0
	for g in /sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_governor; do
		[ -w "$g" ] || continue
		printf '%s %s\n' "$g" "$(cat "$g")" >> "$saved"
		grep -qw powersave "${g%/*}/scaling_available_governors" 2>/dev/null &&
			echo powersave > "$g" 2>/dev/null
	done
	# newer Intel and AMD processors: ask for power over speed too
	for e in /sys/devices/system/cpu/cpu[0-9]*/cpufreq/energy_performance_preference; do
		[ -w "$e" ] || continue
		printf '%s %s\n' "$e" "$(cat "$e")" >> "$saved"
		echo power > "$e" 2>/dev/null
	done
	touch "$saved" ;;
off)
	[ -f "$saved" ] || exit 0
	while read -r f v; do
		[ -w "$f" ] && echo "$v" > "$f" 2>/dev/null
	done < "$saved"
	rm -f "$saved" ;;
esac
exit 0
EOF
cat >> "$tmp"/etc/doas.d/cherrystone.conf <<'EOF'
permit nopass :cherrystone as root cmd /usr/local/sbin/cherrystone-cpusave
permit nopass guest as root cmd /usr/local/sbin/cherrystone-cpusave
EOF

# The user side. cherrystone-batterysaver on|off [manual] | toggle | status
# On: the screen dims to 40% (if it was brighter), animations stop, the
# processor slows down and the screen goes dark sooner when you're away.
# Off puts everything back how it was. The session watcher turns it on and
# off (Settings > Battery: when the battery is low, whenever it's unplugged,
# or never), and quick settings has a button for it.
# Turned off by hand, it stays off until the charger has been plugged in.
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-batterysaver <<'EOF'
#!/bin/sh
st="/tmp/cherrystone-saver.$(id -u)"
nope="/tmp/cherrystone-saver-off.$(id -u)"   # you turned it off yourself
case "$1" in
status)
	[ -f "$st" ] && echo on || echo off ;;
toggle)
	if [ -f "$st" ]; then exec "$0" off manual; else exec "$0" on manual; fi ;;
on)
	if [ "$2" = manual ]; then rm -f "$nope"; elif [ -f "$nope" ]; then exit 0; fi
	[ -f "$st" ] && exit 0
	bright=""
	max="$(brightnessctl -c backlight max 2>/dev/null)"; cur="$(brightnessctl -c backlight get 2>/dev/null)"
	if [ "${max:-0}" -gt 0 ] && [ -n "$cur" ]; then
		bright="$(( cur * 100 / max ))"
		[ "$bright" -gt 40 ] && doas /usr/bin/brightnessctl -c backlight -q set 40%
	fi
	anim=""
	pgrep -x picom >/dev/null && { pkill -x picom; anim=on; }
	printf 'bright=%s\nanim=%s\n' "$bright" "$anim" > "$st"
	doas /usr/local/sbin/cherrystone-cpusave on
	xset s 120 120 2>/dev/null
	cherrystone-homestatus 2>/dev/null
	[ "$2" = manual ] || notify-send -a Battery -i battery-low "Battery saver is on" \
		"The screen is dimmer and things slow down a little to make the battery last."
	;;
off)
	if [ "$2" = manual ]; then touch "$nope"; else rm -f "$nope"; fi
	[ -f "$st" ] || exit 0
	bright="$(sed -n 's/^bright=//p' "$st")"; anim="$(sed -n 's/^anim=//p' "$st")"
	rm -f "$st"
	# the screen back how it was (unless you've changed it yourself since)
	if [ -n "$bright" ]; then
		max="$(brightnessctl -c backlight max 2>/dev/null)"; cur="$(brightnessctl -c backlight get 2>/dev/null)"
		if [ "${max:-0}" -gt 0 ] && [ -n "$cur" ]; then
			cur="$(( cur * 100 / max ))"
			[ "$cur" -le 40 ] && [ "$bright" -gt "$cur" ] &&
				doas /usr/bin/brightnessctl -c backlight -q set "$bright%"
		fi
	fi
	[ "$anim" = on ] && cherrystone-picom
	doas /usr/local/sbin/cherrystone-cpusave off
	xset s 600 600 2>/dev/null
	cherrystone-homestatus 2>/dev/null
	;;
esac
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-battery <<'EOF'
#!/bin/sh
# Settings > Battery and memory (part of cherrystone-ui)
exec cherrystone-ui battery
EOF

# ============================================================ Backup to USB

# Settings > Backup (cherrystone-ui backup) and the launcher. Copies your
# folders and settings to "Cherrystone backup" on a USB stick, and back.
# Nothing on the stick is deleted, and the next backup only copies what's
# new or changed. Exit codes: 0 done, 3 not enough space, 23 or 24 done
# but some files were skipped, anything else went wrong.
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-backup <<'EOF'
#!/bin/sh
# cherrystone-backup save|restore DRIVE
what="Documents Pictures Music Videos Downloads Desktop"
d="$2/Cherrystone backup"
[ -d "$2" ] || exit 1
# USB sticks are usually FAT: no owners or permissions, and times only to
# the nearest 2 seconds
copy() { rsync -rt --modify-window=2 --no-perms --no-owner --no-group "$@"; }
worst=0
# the worst thing that happened: a real failure beats skipped files (23, 24)
note() { case "$1" in 0) ;; 23|24) [ "$worst" -eq 0 ] && worst="$1" ;; *) worst="$1" ;; esac; }
case "$1" in
save)
	mkdir -p "$d" || exit 1
	need=0
	for f in $what; do
		[ -d "$HOME/$f" ] && need=$(( need + $(du -sk "$HOME/$f" | cut -f1) ))
	done
	have="$(du -sk "$d" 2>/dev/null | cut -f1)"
	free="$(df -Pk "$2" | awk 'NR == 2 { print $4 }')"
	[ $(( need - ${have:-0} )) -gt "${free:-0}" ] && exit 3
	for f in $what; do
		[ -d "$HOME/$f" ] || continue
		copy --exclude='*.part' "$HOME/$f/" "$d/$f/"; note $?
	done
	mkdir -p "$d/Settings"
	copy "$HOME/.config/cherrystone/" "$d/Settings/cherrystone/"; note $?
	[ -f "$HOME/.face" ] && { cp "$HOME/.face" "$d/Settings/face"; note $?; }
	date +%s > "$d/.last-backup"
	;;
restore)
	[ -d "$d" ] || exit 1
	for f in $what; do
		[ -d "$d/$f" ] || continue
		mkdir -p "$HOME/$f"
		copy --update "$d/$f/" "$HOME/$f/"; note $?
	done
	if [ -d "$d/Settings/cherrystone" ]; then
		mkdir -p "$HOME/.config/cherrystone"
		copy "$d/Settings/cherrystone/" "$HOME/.config/cherrystone/"; note $?
	fi
	[ -f "$d/Settings/face" ] && cp "$d/Settings/face" "$HOME/.face"
	cherrystone-home 2>/dev/null
	;;
*)
	exit 1 ;;
esac
sync
# 23/24 (some files skipped or changed) are worth saying; other rsync
# trouble is a real failure
exit "$worst"
EOF

# =========================================================== Phone transfer

# cherrystone-ui phone: shows a QR code; the phone opens a little page from
# this computer to send photos and files over (to Downloads > From phone),
# or pick up files added on the computer. Only while the window is open, and
# only with the secret part of the address in the QR code.
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-phone <<'EOF'
#!/bin/sh
exec cherrystone-ui phone
EOF

# ======================================================= Screenshot app

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-screenshot-app <<'EOF'
#!/bin/sh
exec cherrystone-ui screenshot
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-backup-app <<'EOF'
#!/bin/sh
exec cherrystone-ui backup
EOF

# ============================================================== Firefox
# The main browser on computers with 1.5 GB or more (cherrystone-browser
# picks). Set up like the rest of Cherrystone: the home page on start and in
# new tabs, cherrystone: links (Wi-Fi, tiles...) open straight away, no
# first-run pages, ads, telemetry or "make me default", and gentle on memory.
FF="$tmp"/usr/lib/firefox-esr
if [ -d "$FF" ]; then
	mkdir -p "$FF"/defaults/pref "$FF"/distribution
	makefile root:root 0644 "$FF"/defaults/pref/cherrystone.js <<'EOF'
pref("general.config.filename", "cherrystone.cfg");
pref("general.config.obscure_value", 0);
pref("general.config.sandbox_enabled", false);
EOF
	makefile root:root 0644 "$FF"/cherrystone.cfg <<'EOF'
// Cherrystone's Firefox settings (the first line has to be a comment)
var home = "file://" + getenv("HOME") + "/.local/share/cherrystone/home.html";
defaultPref("browser.startup.homepage", home);
defaultPref("browser.startup.page", 1);
defaultPref("browser.aboutwelcome.enabled", false);
defaultPref("browser.shell.checkDefaultBrowser", false);
// (Settings > Display > Size reaches Firefox through GDK_DPI_SCALE by itself)
// no "security features may offer less protection" bar
defaultPref("security.sandbox.warn_unprivileged_namespaces", false);
// old computers: fewer background processes, tabs unload when memory runs low
defaultPref("dom.ipc.processCount", 2);
defaultPref("dom.ipc.processCount.webIsolated", 1);
defaultPref("browser.tabs.unloadOnLowMemory", true);
defaultPref("browser.sessionstore.interval", 60000);
defaultPref("browser.cache.disk.capacity", 102400);
// cherrystone: links go to Cherrystone without asking
defaultPref("network.protocol-handler.external.cherrystone", true);
defaultPref("network.protocol-handler.warn-external.cherrystone", false);
defaultPref("network.protocol-handler.expose.cherrystone", false);
// new tabs show the Cherrystone home page too
try {
  const { AboutNewTab } = ChromeUtils.importESModule("resource:///modules/AboutNewTab.sys.mjs");
  AboutNewTab.newTabURL = home;
} catch (e) {}
// the star (or Ctrl+D) puts a page on the home page, and taking the star
// off takes it away again. One at a time: importing bookmarks doesn't count.
try {
  const { PlacesUtils } = ChromeUtils.importESModule("resource://gre/modules/PlacesUtils.sys.mjs");
  const { Subprocess } = ChromeUtils.importESModule("resource://gre/modules/Subprocess.sys.mjs");
  PlacesUtils.observers.addListener(["bookmark-added", "bookmark-removed"], function (events) {
    if (events.length != 1) return;
    const e = events[0];
    if (e.source != PlacesUtils.bookmarks.SOURCES.DEFAULT || !/^https?:/.test(e.url)) return;
    const args = e.type == "bookmark-added" ? ["add", e.url, e.title || ""] : ["remove", e.url];
    Subprocess.call({ command: "/usr/local/bin/cherrystone-tiles", arguments: args, environmentAppend: true })
      .catch(function () {});
  });
} catch (e) {}
EOF
	makefile root:root 0644 "$FF"/distribution/policies.json <<'EOF'
{
  "policies": {
    "DisableTelemetry": true,
    "DisableFirefoxStudies": true,
    "DisablePocket": true,
    "DisableAppUpdate": true,
    "DontCheckDefaultBrowser": true,
    "OverrideFirstRunPage": "",
    "OverridePostUpdatePage": "",
    "ShowHomeButton": true,
    "DisplayBookmarksToolbar": "never",
    "NoDefaultBookmarks": true,
    "UserMessaging": { "WhatsNew": false, "ExtensionRecommendations": false, "FeatureRecommendations": false,
                       "UrlbarInterventions": false, "SkipOnboarding": true, "MoreFromMozilla": false },
    "FirefoxHome": { "SponsoredTopSites": false, "Pocket": false, "SponsoredPocket": false, "Snippets": false },
    "Handlers": { "schemes": { "cherrystone": { "action": "useSystemDefault", "ask": false } } }
  }
}
EOF
else
	echo "warning: Firefox isn't installed; only Badwolf will be there" >&2
fi

# ======================================================= snipping tool
# Print Screen: the screen freezes and dims, and a bar at the top picks part
# of it, a window or the whole screen (snip.py)
install -m 0755 "$BRAND"/../snip.py "$tmp"/usr/local/bin/cherrystone-snip-tool
# Plain Cherrystone without the Screenshot app: Print Screen saves the whole screen
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-snip <<'EOF'
#!/bin/sh
cherrystone-edition has cherrystone-screenshot-app || exec cherrystone-screenshot screen
exec cherrystone-snip-tool "$@"
EOF

# ========================================================== new wallpapers

# Drawn by wallpapers.py inside the new system (it has Python and cairo),
# next to the older gradient ones
cp "$BRAND"/../wallpapers.py "$tmp"/tmp/wallpapers.py
chroot "$tmp" python3 /tmp/wallpapers.py /usr/share/backgrounds/cherrystone ||
	echo "warning: could not draw the new wallpapers" >&2
rm -f "$tmp"/tmp/wallpapers.py

