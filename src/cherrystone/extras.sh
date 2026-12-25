#!/bin/sh
# More Cherrystone, sourced by rootfs-config.sh after features.sh (same $tmp,
# $BRAND, helpers): the home page and its
# tiles, the sign-in screen and guest mode, the keyboard shortcut overlay,
# the session watcher (offline, low battery, USB sticks), Bluetooth, and the
# startup sound.

mkdir -p "$tmp"/usr/share/cherrystone "$tmp"/usr/local/sbin "$tmp"/usr/local/bin \
	"$tmp"/usr/share/applications "$tmp"/etc/skel/.config/cherrystone \
	"$tmp"/etc/skel/Downloads

# ================================================================ home page

# Default tiles: "Name|letter|colour|address|icon" (the letter and colour are
# used when there's no icon). People can change theirs in
# Settings > Home page (or the bar under the tiles on the home page).
makefile root:root 0644 "$tmp"/usr/share/cherrystone/tiles-normal <<'EOF'
Gmail|M|#3b6fd6|https://mail.google.com|gmail
YouTube|&#9654;|#d81e3c|https://www.youtube.com|youtube
Docs|D|#2e9e5b|https://docs.google.com|google-docs
Drive|&#9650;|#e0a020|https://drive.google.com|google-drive
Calendar|31|#3b6fd6|https://calendar.google.com|calendar
Maps|&#9673;|#2e9e5b|https://maps.google.com|google-maps
News|N|#5a5a64|https://news.google.com|com.gitlab.newsflash
Wikipedia|W|#5a5a64|https://www.wikipedia.org|wikipedia
EOF
makefile root:root 0644 "$tmp"/usr/share/cherrystone/tiles-lite <<'EOF'
Wikipedia|W|#5a5a64|https://en.m.wikipedia.org
News (NPR)|N|#3b6fd6|https://text.npr.org
CNN Lite|C|#d81e3c|https://lite.cnn.com
Weather|&#9728;|#e0a020|https://wttr.in
Hacker News|Y|#e06a20|https://news.ycombinator.com
Reddit|R|#d8501e|https://old.reddit.com
EOF

# Writes ~/.local/share/cherrystone/home.html from the tiles, with an
# "offline" bar when there's no network. Run at sign-in, when the tiles
# change and when the network comes or goes. Plain HTML + CSS 2 so NetSurf
# shows it too.
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-home <<'EOF'
#!/bin/sh
# Classroom/Library mode: the start page staff made instead
if [ -n "$CHERRYSTONE_CLASSROOM" ] && [ -f /etc/cherrystone/startpage.html ]; then
	mkdir -p ~/.local/share/cherrystone
	cp /etc/cherrystone/startpage.html ~/.local/share/cherrystone/home.html
	exit 0
fi
mode="$(cherrystone-mode)"
tiles=~/.config/cherrystone/tiles-$mode
[ -f "$tiles" ] || { mkdir -p ~/.config/cherrystone; cp /usr/share/cherrystone/tiles-$mode "$tiles"; }
out=~/.local/share/cherrystone/home.html
mkdir -p "${out%/*}"
stamp="$(date +%s)$$"                    # which page this is (see cherrystoneStatus)
if [ "$mode" = lite ]; then
	search="https://www.google.com/search"
	hint="Lite mode: simple websites work best. For YouTube, Gmail and other big sites, restart and pick Normal."
else
	search="https://www.google.com/search"
	hint="The cherry or the Super key: all apps &middot; Click the clock: Wi-Fi, volume and more &middot; Ctrl+Alt+/ : shortcuts"
fi
name="$(cat ~/.config/cherrystone/name 2>/dev/null)"
[ "$USER" = guest ] && name=""
name="$(printf '%s' "$name" | tr -d '"<>&\')"
title=Cherrystone
[ -n "$name" ] && title="Hi, $name"
# the same wallpaper as the desktop: yours, or Arc if you haven't picked one
# (not fixed in place: repainting it on every scroll is slow on old PCs)
wall="$(cat ~/.config/cherrystone/wallpaper 2>/dev/null)"
[ "$wall" = none ] || [ -f "$wall" ] || wall=/usr/share/backgrounds/cherrystone/arc.png
bg=""
[ -f "$wall" ] && bg="background: #1d0a10 url('file://$wall') center top / cover; min-height: 100vh;"
offline=""
case "$(nmcli -t -f STATE general 2>/dev/null)" in
	connected|connecting|"") ;;
	*) offline=1 ;;
esac
# HTML-escape (letters may already be entities like &#9654;, so not &)
esc() { printf '%s' "$1" | sed -e 's/</\&lt;/g' -e 's/>/\&gt;/g' -e 's/"/\&quot;/g'; }
{
cat <<HTML
<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Cherrystone</title>
<style>
body { background: #ffffff; color: #202124; font-family: Cantarell, "DejaVu Sans", sans-serif;
       margin: 0; text-align: center; $bg }
/* a soft cherry glow at the top so the page doesn't feel empty */
.top { background: #d81e3c; color: #ffffff; padding: 1px 0 28px; }
.top .date { color: #fbe3e8; }
.wall .top { background: #d81e3c; }
.wall .wrap { background: rgba(255, 255, 255, 0.94); width: 680px; margin: 30px auto; border-radius: 8px;
              overflow: hidden; box-shadow: 0 4px 16px rgba(0, 0, 0, 0.30);
              padding: 0 0 4px; }
.date { color: #5f6368; font-size: 14px; margin: -14px 0 20px; }
.off { background: #d81e3c; color: #fff; padding: 9px; font-size: 14px; }
.off a { color: #fff; font-weight: bold; margin-left: 10px; }
.logo { margin-top: 36px; width: 48px; height: 48px; padding: 8px; background: #ffffff; }
h1 { font-weight: 300; font-size: 34px; margin: 6px 0 22px; letter-spacing: -0.5px; }
input { width: 480px; padding: 12px 18px; font-size: 15px; color: #202124;
        background: #f1f3f4; border: 1px solid #f1f3f4; border-radius: 4px; outline: none;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.30); }
input { background: #ffffff; border-color: #ffffff; }
input:focus { background: #ffffff; border-color: #ffffff; outline: 3px solid #b3122f; }
/* Colour tiles with a small shadow: icon top left, name bottom left */
.apps { width: 600px; margin: 26px auto 0; text-align: left; font-size: 0; }   /* 0: no gaps from the spaces between tiles */
a.app { display: inline-block; position: relative; width: 138px; height: 102px; margin: 0 8px 8px 0;
        border-radius: 8px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.24);
        color: #ffffff; text-decoration: none; font-size: 15px; vertical-align: top;
        transition: opacity 150ms ease-out, box-shadow 150ms ease-out; }
a.app:hover, a.app:focus { opacity: 0.9; box-shadow: 0 3px 8px rgba(0, 0, 0, 0.32); outline: 3px solid #202124; outline-offset: -3px; }
a.app .t { position: absolute; left: 10px; bottom: 8px; right: 8px; }
/* alive in motion: the tiles turn in one after another (short, so old PCs don't wait) */
@keyframes in { from { opacity: 0; transform: translateX(24px); } to { opacity: 1; transform: none; } }
a.app { animation: in 260ms ease-out both; }
a.app:nth-child(2) { animation-delay: 30ms; } a.app:nth-child(3) { animation-delay: 60ms; }
a.app:nth-child(4) { animation-delay: 90ms; } a.app:nth-child(5) { animation-delay: 120ms; }
a.app:nth-child(6) { animation-delay: 150ms; } a.app:nth-child(7) { animation-delay: 180ms; }
a.app:nth-child(n+8) { animation-delay: 210ms; }
.i { position: absolute; left: 10px; top: 10px; width: 36px; height: 36px; line-height: 36px;
     font-size: 30px; font-weight: 300; color: #ffffff; text-align: left; }
/* Live tiles: weather and a clock, two tiles wide, updating by themselves */
a.live { width: 284px; overflow: hidden; }
a.live.weather { background: #2b6fd6; }
a.live.clock { background: #d81e3c; }
.big { position: absolute; left: 12px; top: 6px; font-size: 44px; font-weight: 300; letter-spacing: -1px; }
.glyph { position: absolute; right: 14px; top: 8px; font-size: 40px; line-height: 1; opacity: 0.95; }
a.live .t { font-size: 14px; }
a.live .t small { display: block; opacity: 0.85; font-size: 12px; }
.hint { color: #5f6368; font-size: 12px; margin: 30px 0 8px; }
/* under the tiles: the one place to add, move and remove them */
a.more { display: block; width: 560px; margin: 4px 0 0; padding: 12px; border-radius: 8px; background: #f1f3f4;
         color: #202124; font-size: 14px; text-align: center; text-decoration: none; }
a.more:hover, a.more:focus { background: #fde4e8; }
.edit { font-size: 12px; }
.edit a { color: #5f6368; }
/* Status strip: Wi-Fi, volume and battery at the top right; click one to change it */
.status { position: absolute; top: 0; right: 0; padding: 10px 14px; font-size: 13px; text-align: right; }
.status a { color: #ffffff; text-decoration: none; margin-left: 18px; font-weight: 300; }
.status a small { opacity: 0.75; margin-right: 6px; font-size: 11px; letter-spacing: 0.5px; }
.status a:hover, .status a:focus { text-decoration: underline; }
.status a.warn { font-weight: bold; }
.top { position: relative; }
HTML
[ "$(cat ~/.config/cherrystone/theme 2>/dev/null)" = dark ] && cat <<HTML
body { background-color: #18181a; color: #ececef; }
.hint, .edit a { color: #a0a0a6; }
input { color: #202124; }
.wall .wrap { background: rgba(24, 24, 26, 0.94); }
a.app:hover, a.app:focus { outline-color: #ececef; }
a.more { background: #26262a; color: #ececef; }
a.more:hover, a.more:focus { background: #4a1a26; }
HTML
cat <<HTML
</style></head><body${bg:+ class="wall"}><div class="wrap"><div class="top">
HTML
[ -n "$offline" ] && echo '<div class="off"><img src="file:///usr/share/cherrystone/stony/stony-sad-small.png" alt="" style="height:20px;vertical-align:-5px;margin-right:6px;image-rendering:pixelated">You&#39;re offline.<a href="cherrystone:wifi">Connect to Wi-Fi</a></div>'
[ "$mode" = lite ] || sed "s/\$stamp/$stamp/" <<'HTML'
<div class="status" id="status"></div>
<script>
// filled in from status.js (written every 15 seconds by cherrystone-homestatus)
function cherrystoneStatus(s) {
  // the page was made again (new tiles, back online): show the new one,
  // unless you're typing
  var q = document.querySelector("input[name=q]");
  if (s.page && s.page !== "$stamp" && !(q && q.value)) { location.reload(); return; }
  var html = "";
  function item(href, label, text, warn) {
    html += '<a href="' + href + '"' + (warn ? ' class="warn"' : '') + '><small>' + label + '</small>' + text + '</a>';
  }
  item("cherrystone:wifi", "WI-FI", s.net ? s.net.replace(/[<>&"]/g, "") : "Not connected", !s.net);
  if (s.vol !== null) item("cherrystone:quick", "VOLUME", s.mute ? "Muted" : s.vol + "%", false);
  if (s.bat !== null) item("cherrystone:quick", "BATTERY", s.bat + "%" + (s.charging ? " charging" : ""), !s.charging && s.bat <= 15);
  document.getElementById("status").innerHTML = html;
}
(function () {
  function load() {
    var sc = document.createElement("script");
    sc.src = "status.js?" + Date.now();
    sc.onload = sc.onerror = function () { sc.parentNode.removeChild(sc); };
    document.head.appendChild(sc);
  }
  load(); setInterval(load, 15000);
  addEventListener("focus", load);
})();
</script>
HTML
cat <<HTML
<img class="logo" src="file:///usr/share/icons/hicolor/128x128/apps/cherrystone.png" alt="">
<h1 id="hi">$title</h1>
<p class="date" id="date"></p>
<script>
var h = new Date().getHours(), n = "$name";
var part = h < 5 ? "Good evening" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
document.getElementById("hi").textContent = n ? part + ", " + n : part;
document.getElementById("date").textContent = new Date().toLocaleDateString(undefined,
  { weekday: "long", day: "numeric", month: "long" });
</script>
<form action="$search" method="get" onsubmit="var v=this.q.value.trim(); if(v.indexOf(' ')<0 &amp;&amp; /^[^\s]+\.[a-z]{2,}(\/.*)?\$/i.test(v)){location.href=(/^https?:/.test(v)?'':'https://')+v; return false;}"><input type="text" name="q" placeholder="Search Google or type a web address" autofocus></form>
</div>
<div class="apps">
HTML
twelve=false; [ "$(cherrystone-clockstyle)" = 12 ] && twelve=true
tz="$(cat /etc/timezone 2>/dev/null | tr -cd 'A-Za-z0-9_/+-')"
if [ "$mode" != lite ] && [ ! -f ~/.config/cherrystone/no-live-tiles ]; then
cat <<HTML
<a class="app live weather" id="wx" href="https://www.google.com/search?q=weather"><span class="big" id="wxt">&nbsp;</span><span class="glyph" id="wxg"></span><span class="t" id="wxd">Weather<small>Looking outside...</small></span></a><a class="app live clock" href="cherrystone:quick"><span class="big" id="clk">&nbsp;</span><span class="t" id="clkd">&nbsp;</span></a>
<script>
(function () {
  // the clock
  function tick() {
    var d = new Date();
    document.getElementById("clk").textContent = d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit", hour12: $twelve });
    document.getElementById("clkd").textContent = d.toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" });
  }
  tick(); setInterval(tick, 10000);

  // the weather: the city of your time zone (no exact location needed),
  // from Open-Meteo (free, no account); kept for 30 minutes
  var tz = "$tz", city = tz.split("/").pop().replace(/_/g, " ");
  var us = /^(America\/(New_York|Chicago|Denver|Los_Angeles|Phoenix|Anchorage|Detroit|Boise|Indiana|Kentucky|North_Dakota|Juneau|Sitka|Nome|Adak|Menominee|Metlakatla|Yakutat)|Pacific\/Honolulu)/.test(tz);
  var tile = document.getElementById("wx");
  if (!tz || tz === "UTC") { document.getElementById("wxd").innerHTML = "Weather<small>Pick your time zone in Settings</small>"; return; }
  tile.href = "https://www.google.com/search?q=" + encodeURIComponent("weather " + city);
  var KINDS = [[0, "Clear", "\u2600"], [2, "Partly cloudy", "\u26c5"], [3, "Cloudy", "\u2601"], [48, "Foggy", "\u2601"],
               [57, "Drizzle", "\u2602"], [67, "Rain", "\u2602"], [77, "Snow", "\u2744"], [82, "Showers", "\u2602"],
               [86, "Snow showers", "\u2744"], [99, "Thunderstorms", "\u26a1"]];
  function kind(code) { for (var i = 0; i < KINDS.length; i++) if (code <= KINDS[i][0]) return KINDS[i]; return KINDS[3]; }
  function show(w) {
    var k = kind(w.code), u = us ? "\u00b0" : "\u00b0";
    document.getElementById("wxt").textContent = Math.round(w.temp) + u;
    document.getElementById("wxg").textContent = k[2];
    document.getElementById("wxd").innerHTML = "";
    var t = document.getElementById("wxd");
    t.appendChild(document.createTextNode(k[1] + " in " + city));
    var sm = document.createElement("small");
    sm.textContent = "High " + Math.round(w.hi) + u + "  Low " + Math.round(w.lo) + u;
    t.appendChild(sm);
  }
  function fail() { document.getElementById("wxd").innerHTML = "Weather<small>Connect to the internet to see it</small>"; }
  var key = "cs-weather-" + tz + (us ? "-f" : "-c"), cached = null;
  try { cached = JSON.parse(localStorage.getItem(key)); } catch (e) {}
  if (cached && Date.now() - cached.at < 30 * 60 * 1000) { show(cached); return; }
  if (cached) show(cached);
  fetch("https://geocoding-api.open-meteo.com/v1/search?count=1&name=" + encodeURIComponent(city))
    .then(function (r) { return r.json(); })
    .then(function (g) {
      var p = g.results && g.results[0];
      if (!p) throw 0;
      return fetch("https://api.open-meteo.com/v1/forecast?latitude=" + p.latitude + "&longitude=" + p.longitude +
                   "&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min&forecast_days=1&timezone=auto" +
                   (us ? "&temperature_unit=fahrenheit" : ""));
    })
    .then(function (r) { return r.json(); })
    .then(function (f) {
      var w = { at: Date.now(), temp: f.current.temperature_2m, code: f.current.weather_code,
                hi: f.daily.temperature_2m_max[0], lo: f.daily.temperature_2m_min[0] };
      try { localStorage.setItem(key, JSON.stringify(w)); } catch (e) {}
      show(w);
    })
    .catch(function () { if (!cached) fail(); });
})();
</script>
HTML
fi
while IFS='|' read -r name letter colour url icon; do
	[ -n "$name" ] && [ -n "$url" ] || continue
	svg="/usr/share/icons/Papirus/64x64/apps/$icon.svg"
	if [ -n "$icon" ] && [ -f "$svg" ]; then
		pic="<img class=\"i\" src=\"file://$svg\" alt=\"\">"
	else
		pic="<span class=\"i\">$(esc "$letter")</span>"
	fi
	echo "<a class=\"app\" href=\"$(esc "$url")\" style=\"background: $(esc "$colour")\">$pic<span class=\"t\">$(esc "$name")</span></a>"
done < "$tiles"
[ "$mode" = lite ] || echo '<a class="more" href="cherrystone:tiles">+ Add or change tiles</a>'
echo "</div>"
echo "<p class=\"hint\">$hint</p>"
[ "$mode" = lite ] || echo '<p class="edit"><a href="file:///usr/share/cherrystone/tour.html">New here? Take the tour</a></p>'
# grow the whole page on big windows, so it fills the screen instead of
# sitting small in the middle (never smaller than normal)
echo '<script>(function () { function z() { var s = Math.min(innerWidth / 1150, innerHeight / 760);'
echo '  document.body.style.zoom = Math.max(1, Math.min(2, s)); } z(); addEventListener("resize", z); })();</script>'
echo "</div></body></html>"
} > "$out.new" && {
	# the accent colour (Personalize); the tiles keep their own colours
	[ -s ~/.config/cherrystone/accent.sed ] &&
		sed -i -e '/class="app"/!{' -e "$(cat ~/.config/cherrystone/accent.sed)" -e '}' "$out.new"
	mv "$out.new" "$out"
	echo "$stamp" > "${out%/*}/home.stamp"
}

# NetSurf's home page setting
ns=~/.config/netsurf/Choices
mkdir -p "${ns%/*}"
touch "$ns"
sed -i '/^homepage_url:/d' "$ns"
echo "homepage_url:file://$out" >> "$ns"
cherrystone-homestatus 2>/dev/null
EOF

# The home page's status strip (Wi-Fi, volume, battery): writes
# ~/.local/share/cherrystone/status.js, which the page loads every 15 seconds.
# Run by cherrystone-home and the session watcher.
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-homestatus <<'EOF'
#!/bin/sh
out=~/.local/share/cherrystone/status.js
mkdir -p "${out%/*}"
clean() { printf '%s' "$1" | tr -d '"\\<>&\r\n' | cut -c1-32; }
# network: the Wi-Fi name, "Wired", or nothing (offline)
net=""
nmcli -t -f NAME,TYPE con show --active 2>/dev/null > /tmp/cherrystone-net.$$
w="$(grep ':802-11-wireless$' /tmp/cherrystone-net.$$ | head -n1 | sed 's/:802-11-wireless$//; s/\\:/:/g')"
if [ -n "$w" ]; then net="$(clean "$w")"
elif grep -q ':802-3-ethernet$' /tmp/cherrystone-net.$$; then net="Wired"; fi
rm -f /tmp/cherrystone-net.$$
# volume
ctl=Master
amixer sget "$ctl" >/dev/null 2>&1 || ctl=PCM
info="$(amixer sget "$ctl" 2>/dev/null)"
vol="$(printf '%s' "$info" | grep -o '[0-9]*%' | head -n1 | tr -d %)"
mute=false
printf '%s' "$info" | grep -q '\[off\]' && mute=true
# battery (the first one)
bat=""; chg=false
for b in /sys/class/power_supply/BAT*; do
	[ -r "$b/capacity" ] || continue
	bat="$(tr -dc 0-9 < "$b/capacity")"
	case "$(cat "$b/status" 2>/dev/null)" in Charging|Full|"Not charging") chg=true ;; esac
	break
done
page="$(cat "${out%/*}/home.stamp" 2>/dev/null)"
printf 'cherrystoneStatus({ page: "%s", net: "%s", vol: %s, mute: %s, bat: %s, charging: %s });\n' \
	"$page" "$net" "${vol:-null}" "$mute" "${bat:-null}" "$chg" > "$out.new" && mv "$out.new" "$out"
EOF

# Settings > Home page: add, rename, move and remove tiles
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-tiles <<'EOF'
#!/bin/sh
mode="$(cherrystone-mode)"
tiles=~/.config/cherrystone/tiles-$mode
[ -f "$tiles" ] || cherrystone-home
colours="#3b6fd6 #d81e3c #2e9e5b #e0a020 #8a3bd6 #5a5a64 #e06a20 #1e9ec8"
# cherrystone-tiles add URL [TITLE]: the browser's Ctrl+D
if [ "$1" = add ]; then
	url="$(printf '%s' "$2" | tr -d ' <>"|')"
	case "$url" in http://?*|https://?*) ;; *) notify-send "Home page" "Only web pages can go on the home page."; exit 0 ;; esac
	if awk -F'|' -v u="$url" '$4 == u { f = 1 } END { exit !f }' "$tiles"; then
		notify-send -i cherrystone "Home page" "That page is already on your home page."; exit 0
	fi
	name="$(printf '%s' "${3:-}" | tr -d '<>"&|' | sed 's/ [-|·–—] .*//' | cut -c1-24)"
	[ -n "$name" ] || name="$(printf '%s' "$url" | sed 's#^https*://##; s#^www\.##; s#[/:].*##')"
	letter="$(printf '%s' "$name" | cut -c1 | tr '[:lower:]' '[:upper:]')"
	n="$(wc -l < "$tiles")"
	colour="$(echo $colours | cut -d' ' -f$(( n % 8 + 1 )))"
	echo "$name|$letter|$colour|$url" >> "$tiles"
	cherrystone-home
	notify-send -i cherrystone "Added to your home page" "$name"
	exit 0
fi
# cherrystone-tiles remove URL: the star clicked off again. Only tiles you
# added yourself (they have no icon name), not the ones that came with it.
if [ "$1" = remove ]; then
	awk -F'|' -v u="$2" '!($4 == u && NF == 4)' "$tiles" > "$tiles.new"
	if cmp -s "$tiles.new" "$tiles"; then rm -f "$tiles.new"; exit 0; fi
	mv "$tiles.new" "$tiles"
	cherrystone-home
	notify-send -i cherrystone "Taken off your home page" ""
	exit 0
fi
exec cherrystone-ui tiles
EOF

# cherrystone: links (from the home page) open Cherrystone things. Only these
# two, so a web page can't use it to run anything else.
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-url <<'EOF'
#!/bin/sh
case "$1" in
	cherrystone:wifi*) exec cherrystone-wifi ;;
	cherrystone:tiles*) exec cherrystone-tiles ;;
	cherrystone:gallery*) exec cherrystone-gallery ;;
	cherrystone:quick*) exec cherrystone-quick ;;
	cherrystone:clear-history*)
		: > "$HOME/.local/share/cherrystone/history.js"
		notify-send -i cherrystone "History cleared" "" ;;
esac
EOF
makefile root:root 0644 "$tmp"/usr/share/applications/cherrystone-url.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=Cherrystone
Exec=cherrystone-url %u
Icon=cherrystone
NoDisplay=true
MimeType=x-scheme-handler/cherrystone;
EOF
# Default apps: cherrystone: links, folders open in Files
makefile root:root 0644 "$tmp"/etc/skel/.config/mimeapps.list <<'EOF'
[Default Applications]
x-scheme-handler/cherrystone=cherrystone-url.desktop
inode/directory=pcmanfm.desktop
x-scheme-handler/http=cherrystone-browser.desktop
x-scheme-handler/https=cherrystone-browser.desktop
text/html=cherrystone-browser.desktop
video/mp4=cherrystone-media.desktop
video/x-matroska=cherrystone-media.desktop
video/webm=cherrystone-media.desktop
video/quicktime=cherrystone-media.desktop
video/x-msvideo=cherrystone-media.desktop
video/mpeg=cherrystone-media.desktop
video/ogg=cherrystone-media.desktop
video/3gpp=cherrystone-media.desktop
audio/mpeg=cherrystone-media.desktop
audio/mp4=cherrystone-media.desktop
audio/x-m4a=cherrystone-media.desktop
audio/ogg=cherrystone-media.desktop
audio/flac=cherrystone-media.desktop
audio/x-flac=cherrystone-media.desktop
audio/wav=cherrystone-media.desktop
audio/x-wav=cherrystone-media.desktop
audio/aac=cherrystone-media.desktop
audio/opus=cherrystone-media.desktop
EOF

# ======================================================= sign-in and guest

# Checks the desktop user's password (read from stdin). Exit 0 = right,
# or no password is set.
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-checkpass <<'EOF'
#!/bin/sh
IFS= read -r pw || pw=""
u="$(cat /etc/cherrystone-user 2>/dev/null)"
grep -q "^$u:" /etc/passwd 2>/dev/null && [ -n "$u" ] || u=cherrystone
hash="$(awk -F: -v u="$u" '$1 == u { print $2 }' /etc/shadow)"
[ -z "$hash" ] && exit 0
case "$hash" in '$'*) ;; *) exit 1 ;; esac
id="$(echo "$hash" | cut -d'$' -f2)"
salt="$(echo "$hash" | cut -d'$' -f3)"
case "$id" in 1) m=md5 ;; 5) m=sha256 ;; 6) m=sha512 ;; *) exit 1 ;; esac
sleep 1   # slows down guessing
[ "$(printf '%s\n' "$pw" | cryptpw -P 0 -m "$m" -S "$salt")" = "$hash" ]
EOF

# "Browse as guest": the next session (after this one ends) is a guest one
makefile root:root 0755 "$tmp"/usr/local/sbin/cherrystone-guest <<'EOF'
#!/bin/sh
touch /run/cherrystone-guest
EOF

# The sign-in screen: your picture and name, your password if you set one,
# and "Browse as guest". Shown when Cherrystone starts and after signing out.
makefile root:root 0644 "$tmp"/usr/share/cherrystone/signin.css <<'EOF'
window, dialog, .background { background-color: #2a0e16; color: #ffffff; }
button { background: #3d1822; color: #ffffff; border: 1px solid #4a2a32;
         box-shadow: none; text-shadow: none; border-radius: 4px; padding: 8px 18px; }
button:hover, button:focus { background: #d81e3c; border-color: #d81e3c; }
entry { background: #3d1822; color: #ffffff; border: 1px solid #4a2a32; border-radius: 4px; padding: 6px; }
entry:focus { border-color: #d81e3c; }
EOF
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-signin <<'EOF'
#!/usr/bin/env python3
# Cherrystone sign-in screen:
# your picture with your name and password under it in the middle, Browse
# as Guest and Shut down along the bottom, the time and battery in the
# top-right corner. Exits 0 when you've signed in.
# --lock: the lock screen (cherrystone-lock). The same screen, kept on top of
# everything with the keyboard and mouse to itself, and no Browse as Guest.
import os
import subprocess
import sys
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk
import cairo

GLib.set_prgname("CherrySignin")   # window class Cherry*: the window manager focuses it
HOME = os.path.expanduser("~")
CHECK = ["doas", "/usr/local/sbin/cherrystone-checkpass"]
LOCK = "--lock" in sys.argv[1:]
READY = "/tmp/cherrystone-locked.%d" % os.getuid()
try:                                       # 12-hour clock in US time zones
    _tz = open("/etc/timezone").read().strip()
except OSError:
    _tz = ""
US = _tz.startswith(("America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles",
                     "America/Phoenix", "America/Anchorage", "America/Detroit", "America/Boise",
                     "America/Indiana", "America/Kentucky", "America/North_Dakota", "Pacific/Honolulu"))


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


# From the USB stick there's nothing to protect: never ask for a password
try:
    LIVE = "cherrystone.live" in open("/proc/cmdline").read().split()
except OSError:
    LIVE = False
# Settings > Display > Animations (and old computers): no fade at all
ANIM = not (os.environ.get("CHERRYSTONE_OLD_PC")
            or os.path.exists(os.path.expanduser("~/.config/cherrystone/no-animations"))
            or read(os.path.expanduser("~/.config/cherrystone/animations")) == "off")


def password_ok(pw):
    return subprocess.run(CHECK, input=(pw + "\n").encode(),
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def battery():
    base = "/sys/class/power_supply"
    try:
        for d in sorted(os.listdir(base)):
            if d.startswith("BAT"):
                cap = read(f"{base}/{d}/capacity")
                if cap:
                    plug = " ⚡" if read(f"{base}/{d}/status") == "Charging" else ""
                    return f"{cap}%{plug}"
    except OSError:
        pass
    return ""


CSS = b"""
/* No box: your picture (or Stony), a greeting and your name, white on a
   soft dark wash over the wallpaper, so it reads on any picture */
.pod { padding: 20px 40px; }
.greet { color: rgba(255, 255, 255, 0.8); font-size: 13pt; font-weight: 300; }
.name { color: #ffffff; font-size: 30pt; font-weight: 300; }
.oops { color: #ffd2d9; font-size: 10pt; }
.pod entry { background: rgba(255, 255, 255, 0.95); color: #202124; border: none; border-radius: 4px;
             padding: 8px 14px; box-shadow: none; min-height: 24px; }
.pod entry:focus { box-shadow: inset 0 -3px #d81e3c; }
button.go, button.go:focus { background: #d81e3c; background-image: none; color: #ffffff; border: none;
            border-radius: 4px; font-weight: bold; padding: 8px 18px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.24); text-shadow: none;
            outline-color: transparent; }
button.go label { color: #ffffff; }
button.go:hover { background: #b3122f; background-image: none; }
button.go:active { background: #8e0f26; background-image: none; }
.bar { background-color: rgba(0, 0, 0, 0.45); border-radius: 8px; padding: 4px 8px; }
.bar button { background: transparent; color: #ffffff; border: none; border-radius: 4px;
              box-shadow: none; text-shadow: none; padding: 6px 12px; }
.bar button:hover, .bar button:focus { background: rgba(255, 255, 255, 0.14); }
.keys { background-color: rgba(0, 0, 0, 0.55); border-radius: 8px; padding: 8px; }
.keys button { background: rgba(255, 255, 255, 0.16); background-image: none; color: #ffffff; border: none;
               border-radius: 4px; box-shadow: none; text-shadow: none; padding: 0; font-size: 14pt; }
.keys button:active { background: #d81e3c; }
.status { color: #ffffff; font-size: 11pt; background-color: rgba(0, 0, 0, 0.45);
          padding: 5px 12px; border-bottom-left-radius: 0; }
"""


try:                                       # Personalize > Accent colour
    import sys as _sys
    _sys.path.insert(0, "/usr/lib/cherrystone")
    from accent import accent as _accent
except Exception:
    def _accent(css):
        return css


_sys.path.insert(0, "/usr/lib/cherrystone")
import touch

STONY = "/usr/share/cherrystone/stony/stony-%s.png"

# The keyboard on a tablet: letters (Shift: capitals), numbers and signs
LETTERS = ["1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm"]
SIGNS = ["1234567890", "!@#$%^&*()", "-_=+[]{}\\|", ";:'\",.<>/?`~"]


class SignIn(Gtk.Window):
    def __init__(self):
        super().__init__(title="Sign in")
        self.signed_in = False
        self.set_decorated(False)
        self.connect("delete-event", lambda *a: True)        # Alt+F4 does nothing
        screen = self.get_screen()
        geo = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        geo = geo.get_geometry()
        w, h = geo.width, geo.height
        self.set_default_size(w, h)
        self.move(0, 0)

        style = Gtk.CssProvider()
        style.load_from_data(_accent(CSS))
        Gtk.StyleContext.add_provider_for_screen(screen, style, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)

        overlay = Gtk.Overlay()
        self.add(overlay)

        # Background: your wallpaper, or plain cherry
        wall = read(HOME + "/.config/cherrystone/wallpaper")
        if wall == "none":
            wall = "/usr/share/backgrounds/cherrystone-plain.png"
        if not os.path.isfile(wall):
            wall = "/usr/share/backgrounds/cherrystone/arc.png"
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(wall)
            scale = max(w / pb.get_width(), h / pb.get_height())
            pb = pb.scale_simple(max(w, int(pb.get_width() * scale + 1)),
                                 max(h, int(pb.get_height() * scale + 1)), GdkPixbuf.InterpType.BILINEAR)
            # crop to exactly the screen, so the window is exactly the screen
            pb = pb.new_subpixbuf((pb.get_width() - w) // 2, (pb.get_height() - h) // 2, w, h)
        except GLib.Error:
            pb = None
        # The background is drawn twice, once, up front: as the lock screen
        # (a shade at the bottom for the clock) and as the sign-in (darker,
        # most at the edges). Unlocking just blends one into the other, which
        # is quick even with no graphics card. (Fading see-through layers
        # over the whole screen was what made it crawl on old laptops.)
        self.wall_pb, self.bg_size = pb, (w, h)
        self.bg_lock = self.bg_signin = None
        self.mix = 0.0
        bg = Gtk.DrawingArea()
        bg.set_size_request(w, h)
        bg.connect("draw", self.draw_bg)
        self.bg = bg
        overlay.add(bg)

        # Lock screen first, like Windows Phone: the wallpaper with a huge thin
        # clock and the date in the bottom-left corner. Click, swipe up or just
        # start typing: it slides up and away, and the password box shows.
        big = max(64, h // 7)
        self.lock_css = Gtk.CssProvider()
        self.lock_css.load_from_data((
            ".lockclock { color: #ffffff; font-size: %dpx; font-weight: 200; }"
            ".lockdate { color: #ffffff; font-size: %dpx; font-weight: 300; }"
            ".lockhint { color: rgba(255,255,255,0.75); font-size: %dpx; }"
            % (big, max(18, big // 4), max(12, big // 7))).encode())
        Gtk.StyleContext.add_provider_for_screen(screen, self.lock_css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 2)
        self.curtain = Gtk.EventBox()
        self.curtain.set_visible_window(False)
        self.curtain.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)
        self.curtain.connect("button-release-event", lambda *a: self.unlock())
        lock = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        lock.set_halign(Gtk.Align.START)
        lock.set_valign(Gtk.Align.END)
        lock.set_margin_start(max(32, w // 24))
        self.lock_bottom = max(40, h // 12)
        lock.set_margin_bottom(self.lock_bottom)
        self.clock = Gtk.Label(xalign=0)
        self.clock.get_style_context().add_class("lockclock")
        self.date = Gtk.Label(xalign=0)
        self.date.get_style_context().add_class("lockdate")
        lock.pack_start(self.clock, False, False, 0)
        lock.pack_start(self.date, False, False, 0)
        self.lock_box = lock
        hint = Gtk.Label(label="Click, swipe up or start typing to sign in")
        hint.get_style_context().add_class("lockhint")
        hint.set_halign(Gtk.Align.CENTER)
        hint.set_valign(Gtk.Align.END)
        hint.set_margin_bottom(18)
        self.hint = hint
        inner = Gtk.Overlay()
        filler = Gtk.Box()
        filler.set_size_request(w, h)
        inner.add(filler)
        inner.add_overlay(lock)
        inner.add_overlay(hint)
        self.curtain.add(inner)
        overlay.add_overlay(self.curtain)
        self.locked = True
        self.connect("key-press-event", self.key)

        # The pod: picture, name, password
        pod = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        pod.get_style_context().add_class("pod")
        pod.set_halign(Gtk.Align.CENTER)
        pod.set_valign(Gtk.Align.CENTER)
        self.photo = None
        # your picture, or the plain grey person until you pick one
        for pic in (HOME + "/.face", "/usr/share/cherrystone/avatar-default.png"):
            try:
                self.photo = GdkPixbuf.Pixbuf.new_from_file_at_scale(pic, 120, 120, False)
                break
            except GLib.Error:
                pass
        if self.photo is not None:
            face = Gtk.DrawingArea()           # your picture, cut round, with a thin white ring
            face.set_size_request(128, 128)
            face.connect("draw", self.draw_photo)
            self.stony = None
        else:
            # no picture: Stony keeps you company, and reacts to the password
            face = self.stony = Gtk.Image.new_from_file(STONY % "happy")
        face.set_halign(Gtk.Align.CENTER)
        pod.pack_start(face, False, False, 6)
        hour = time.localtime().tm_hour
        greet = Gtk.Label(label="Good morning," if 5 <= hour < 12 else
                          "Good afternoon," if 12 <= hour < 18 else "Good evening,")
        greet.get_style_context().add_class("greet")
        pod.pack_start(greet, False, False, 0)
        name = Gtk.Label(label=read(HOME + "/.config/cherrystone/name") or "Cherrystone")
        name.get_style_context().add_class("name")
        pod.pack_start(name, False, False, 0)

        self.has_password = not LIVE and not password_ok("")
        row = Gtk.Box(spacing=6)
        if self.has_password:
            self.entry = Gtk.Entry()
            self.entry.set_visibility(False)
            self.entry.set_placeholder_text("Password")
            self.entry.set_width_chars(18)
            self.entry.connect("activate", self.sign_in)
            # an eye at the end of the box: click to see what you typed
            self.entry.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "view-reveal-symbolic")
            self.entry.set_icon_tooltip_text(Gtk.EntryIconPosition.SECONDARY, "Show password")
            self.entry.connect("icon-press", self.peek)
            row.pack_start(self.entry, True, True, 0)
            go = Gtk.Button(label="→")
        else:
            self.entry = None
            go = Gtk.Button(label="Sign in  →")
        go.get_style_context().add_class("go")
        go.connect("clicked", self.sign_in)
        row.pack_start(go, not self.has_password, not self.has_password, 0)
        pod.pack_start(row, False, False, 4)
        self.oops = Gtk.Label(label="")
        self.oops.get_style_context().add_class("oops")
        pod.pack_start(self.oops, False, False, 0)
        # "Caps Lock is on" under the box, while it is
        self.caps = Gtk.Label(label="Caps Lock is on")
        self.caps.get_style_context().add_class("oops")
        self.caps.set_no_show_all(True)
        pod.pack_start(self.caps, False, False, 0)
        if self.has_password:
            km = Gdk.Keymap.get_for_display(Gdk.Display.get_default())
            km.connect("state-changed", lambda k: self.caps.set_visible(k.get_caps_lock_state()))
            GLib.idle_add(lambda: self.caps.set_visible(km.get_caps_lock_state()) and False)
        overlay.add_overlay(pod)
        self.pod = pod
        self.focus_me = self.entry or go

        # Bottom bar: Browse as Guest, Shut down
        bar = Gtk.Box(spacing=4)
        bar.get_style_context().add_class("bar")
        bar.set_valign(Gtk.Align.END)
        bar.set_halign(Gtk.Align.FILL)
        if not LOCK:                           # from the lock it would end your session
            guest = Gtk.Button(label="Browse as Guest")
            guest.connect("clicked", self.guest)
            bar.pack_start(guest, False, False, 0)
        off = Gtk.Button(label="Shut down")
        off.connect("clicked", lambda *a: subprocess.run(["cherrystone-power", "off"]))
        bar.pack_end(off, False, False, 0)
        overlay.add_overlay(bar)
        self.bar = bar

        # No keyboard on a tablet: one on the screen to type the password with
        self.keys = None
        if self.has_password and (touch.has_touchscreen() or touch.mode() != "off"):
            self.keys = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            self.keys.get_style_context().add_class("keys")
            self.keys.set_halign(Gtk.Align.CENTER)
            self.keys.set_valign(Gtk.Align.END)
            self.keys.set_no_show_all(True)
            self.key_size = min(76, (w - 100) // 12), min(56, h // 14)
            self.shift = self.signs = False
            self.fill_keys()
            overlay.add_overlay(self.keys)
            show = Gtk.Button(label="Keyboard")
            show.connect("clicked", lambda *a: self.show_keys(not self.keys.get_visible()))
            bar.pack_end(show, False, False, 0)

        # Top-right corner: battery and the time
        self.status = Gtk.Label()
        self.status.get_style_context().add_class("status")
        self.status.set_halign(Gtk.Align.END)
        self.status.set_valign(Gtk.Align.START)
        overlay.add_overlay(self.status)
        self.tick()
        GLib.timeout_add_seconds(5, self.tick)

    def show_keys(self, on):
        """The on-screen keyboard, above the bottom bar; the password box moves up for it."""
        if self.keys is None:
            return
        self.keys.set_margin_bottom(self.bar.get_preferred_height()[1] + 12)
        self.keys.set_visible(on)
        self.pod.set_margin_bottom(self.keys.get_preferred_height()[1] if on else 0)
        self.entry.grab_focus_without_selecting()

    def fill_keys(self):
        for c in self.keys.get_children():
            c.destroy()
        kw, kh = self.key_size

        def add(row, text, act, wide=1):
            b = Gtk.Button(label=text)
            b.set_size_request(int(kw * wide), kh)
            b.set_can_focus(False)                 # the password box keeps the cursor
            b.connect("clicked", lambda *a: act())
            row.pack_start(b, False, False, 0)

        def flip(what):
            setattr(self, what, not getattr(self, what))
            GLib.idle_add(self.fill_keys)

        rows = SIGNS if self.signs else LETTERS
        for i, letters in enumerate(rows):
            row = Gtk.Box(spacing=6)
            row.set_halign(Gtk.Align.CENTER)
            last = i == len(rows) - 1
            if last and not self.signs:
                add(row, "⇧", lambda: flip("shift"), 1.4)
            for ch in letters:
                ch = ch.upper() if self.shift and not self.signs else ch
                add(row, ch, lambda c=ch: self.press(c))
            if last and not self.signs:
                add(row, "⌫", lambda: self.press(None), 1.4)
            self.keys.pack_start(row, False, False, 0)
        row = Gtk.Box(spacing=6)
        row.set_halign(Gtk.Align.CENTER)
        add(row, "abc" if self.signs else "?!#", lambda: flip("signs"), 1.4)
        add(row, "", lambda: self.press(" "), 5)
        if self.signs:
            add(row, "⌫", lambda: self.press(None), 1.4)
        add(row, "→", self.sign_in, 1.4)
        self.keys.pack_start(row, False, False, 0)
        for row in self.keys.get_children():
            row.show_all()

    def press(self, ch):
        e = self.entry
        if e.get_selection_bounds():
            e.delete_selection()
            if ch is None:
                return
        at = e.get_position()
        if ch is None:
            if at > 0:
                e.delete_text(at - 1, at)
            return
        e.insert_text(ch, at)
        e.set_position(at + 1)
        if self.shift:                             # one capital, like on a phone
            self.shift = False
            GLib.idle_add(self.fill_keys)

    def tick(self):
        bat = battery()
        now = time.localtime()
        if US:                                 # 3:07 in the US (no am/pm, like a phone), 15:07 elsewhere
            hm = "%d:%02d" % (now.tm_hour % 12 or 12, now.tm_min)
        else:
            hm = "%d:%02d" % (now.tm_hour, now.tm_min)
        self.clock.set_text(hm)
        self.date.set_text(time.strftime("%A, %B ", now) + str(now.tm_mday))
        # the corner shows the time too once the big clock has slid away
        self.status.set_text((bat + "    " if bat else "") + ("" if self.locked else hm))
        self.status.set_visible(bool(self.status.get_text()))
        return True

    def draw_photo(self, area, cr):
        import math
        w, h = area.get_allocated_width(), area.get_allocated_height()
        r = min(w, h) / 2.0
        cr.arc(w / 2.0, h / 2.0, r, 0, 2 * math.pi)
        cr.set_source_rgba(1, 1, 1, 0.9)
        cr.fill()
        cr.arc(w / 2.0, h / 2.0, r - 4, 0, 2 * math.pi)
        cr.clip()
        Gdk.cairo_set_source_pixbuf(cr, self.photo, w / 2.0 - self.photo.get_width() / 2.0,
                                    h / 2.0 - self.photo.get_height() / 2.0)
        cr.paint()
        return False

    def make_bg(self, which):
        """The wallpaper with the lock screen's shade or the sign-in's darkening,
        as a surface the X server can copy quickly."""
        w, h = self.bg_size
        surf = self.get_window().create_similar_surface(cairo.CONTENT_COLOR, w, h)
        cr = cairo.Context(surf)
        if self.wall_pb is not None:
            Gdk.cairo_set_source_pixbuf(cr, self.wall_pb, 0, 0)
        else:
            cr.set_source_rgb(0.16, 0.05, 0.09)
        cr.paint()
        if which == "lock":                     # keeps the white clock readable
            g = cairo.LinearGradient(0, h, 0, h / 2.0)
            g.add_color_stop_rgba(0, 0, 0, 0, 0.5)
            g.add_color_stop_rgba(1, 0, 0, 0, 0)
            cr.rectangle(0, h / 2.0, w, h / 2.0)
        else:                                   # behind the password box
            r = max(w, h) * 0.75
            g = cairo.RadialGradient(w / 2.0, h / 2.0, 0, w / 2.0, h / 2.0, r)
            g.add_color_stop_rgba(0, 0, 0, 0, 0.25)
            g.add_color_stop_rgba(1, 0, 0, 0, 0.6)
            cr.rectangle(0, 0, w, h)
        cr.set_source(g)
        cr.fill()
        return surf

    def draw_bg(self, _area, cr):
        if self.bg_lock is None:
            self.bg_lock, self.bg_signin = self.make_bg("lock"), self.make_bg("signin")
        if self.mix < 1:
            cr.set_source_surface(self.bg_lock, 0, 0)
            cr.paint()
        if self.mix > 0:
            cr.set_source_surface(self.bg_signin, 0, 0)
            cr.paint_with_alpha(self.mix)
        return False

    def mood(self, name):
        if self.stony is not None:
            self.stony.set_from_file(STONY % name)

    def hold(self):
        """Lock mode: keep the keyboard and mouse (no Alt+Tab, no shortcuts,
        no clicking other windows). Tries again until it gets them."""
        win = self.get_window()
        if win is None:
            return True
        seat = Gdk.Display.get_default().get_default_seat()
        if seat.grab(win, Gdk.SeatCapabilities.ALL, True, None, None, None, None) != Gdk.GrabStatus.SUCCESS:
            return True
        try:
            open(READY, "w").close()           # the lid can sleep now
        except OSError:
            pass
        return False

    def after_show(self):
        if LOCK:
            self.set_keep_above(True)
            self.stick()
            GLib.timeout_add(100, self.hold)
        # the sign-in waits, invisible, behind the lock screen
        for wdg in (self.pod, self.bar):
            wdg.set_opacity(0.0)
            wdg.hide()                         # hidden, so clicks reach the lock screen
        self.pod_rise = 40
        self.pod.set_margin_top(self.pod_rise)
        self.tick()

    def unlock(self, first_key=None):
        if not self.locked:
            return
        self.locked = False
        steps = {"n": 0}
        lift = self.get_allocated_height() // 3

        # About a fifth of a second. Only small things fade (the clock, the
        # password box, the bottom bar); the background is a blend of two
        # ready-made pictures. With animations off it just switches.
        frames = 10 if ANIM else 1
        for wdg in (self.pod, self.bar):
            wdg.show()                         # still see-through; the steps fade them in

        def step():
            steps["n"] += 1
            t = steps["n"] / float(frames)
            ease = 1 - (1 - t) ** 3            # quick, then settles
            self.lock_box.set_margin_bottom(self.lock_bottom + int(lift * ease))
            for wdg in (self.lock_box, self.hint):              # the clock goes first...
                wdg.set_opacity(max(0.0, 1 - t * 1.6))
            self.mix = ease                                     # ...the background darkens...
            self.bg.queue_draw()
            self.bar.set_opacity(ease)                          # ...and the sign-in fades in
            self.pod.set_opacity(max(0.0, (t - 0.2) / 0.8))
            self.pod.set_margin_top(int(self.pod_rise * (1 - ease)))
            if steps["n"] < frames:
                return True
            self.curtain.hide()
            self.tick()
            self.focus_me.grab_focus()
            if not first_key:                      # opened by a tap, not by typing
                self.show_keys(True)
            if first_key and self.entry is not None:
                self.entry.set_text(first_key)
                self.entry.set_position(-1)
            return False
        GLib.timeout_add(20, step)

    def key(self, _w, event):
        if not self.locked:
            return False
        ch = chr(Gdk.keyval_to_unicode(event.keyval) or 0)
        typed = ch if ch.isprintable() and ch not in ("", " ") and not (
            event.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK)) else None
        self.unlock(typed)
        return True

    def fade_out(self):
        """Fade away into your desktop (needs Animations on; otherwise it just closes)."""
        self.signed_in = True
        steps = {"n": 0}

        def step():
            steps["n"] += 1
            self.set_opacity(max(0.0, 1 - steps["n"] / 12.0))
            if steps["n"] >= 12:
                # let go before the window is gone: the X server can crash on
                # the next touch if a window goes away while it has a grab
                Gdk.Display.get_default().get_default_seat().ungrab()
                self.hide()
                Gdk.Display.get_default().sync()
                Gtk.main_quit()
                return False
            return True
        GLib.timeout_add(25, step)

    def peek(self, entry, pos, event):
        show = not entry.get_visibility()
        entry.set_visibility(show)
        entry.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY,
                                      "view-conceal-symbolic" if show else "view-reveal-symbolic")
        entry.set_icon_tooltip_text(Gtk.EntryIconPosition.SECONDARY, "Hide password" if show else "Show password")

    def sign_in(self, *args):
        if not self.has_password:
            self.mood("excited")
            self.fade_out()
            return
        self.oops.set_text("")
        self.entry.set_sensitive(False)
        GLib.idle_add(self.check)

    def check(self):
        if password_ok(self.entry.get_text()):
            self.mood("excited")
            self.fade_out()
        else:
            self.mood("sad")
            GLib.timeout_add(1800, lambda: self.mood("happy") and False)
            self.entry.set_text("")
            self.entry.set_sensitive(True)
            self.entry.grab_focus()
            self.oops.set_text("That's not the password. Try again.")
        return False

    def guest(self, *args):
        if subprocess.run(["doas", "/usr/local/sbin/cherrystone-guest"]).returncode == 0:
            # The session ends and comes back as a guest one; wait for that
            # rather than letting the browser start meanwhile
            subprocess.run(["openbox", "--exit"])
            time.sleep(60)


win = SignIn()
win.show_all()
win.after_show()
win.present()
Gtk.main()
# 0 only when you've really signed in (the session asks again otherwise)
raise SystemExit(0 if win.signed_in else 1)
EOF

# Settings > Your name and picture (shown on the sign-in screen)
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-profile <<'EOF'
#!/bin/sh
# Settings > Name and picture (part of cherrystone-ui)
exec cherrystone-ui profile
EOF

# ==================================================== keyboard shortcuts

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-shortcuts <<'EOF'
#!/bin/sh
# The keyboard shortcuts list (Ctrl+Alt+/) (part of cherrystone-ui)
exec cherrystone-ui shortcuts
EOF
echo "Shortcuts|preferences-desktop-keyboard-shortcuts|cherrystone-shortcuts" >> "$tmp"/usr/share/cherrystone/apps

# ============================================== clock, alarms, night light

install -m 0644 "$BRAND"/../clockstyle.py "$tmp"/usr/lib/cherrystone/clockstyle.py
[ -f "$BRAND"/alarm.wav ] && install -m 0644 "$BRAND"/alarm.wav "$tmp"/usr/share/cherrystone/alarm.wav
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-clockstyle <<'EOF'
#!/bin/sh
# cherrystone-clockstyle: says 12 or 24 (clockstyle.py)
# cherrystone-clockstyle changed: start everything with a clock on it again
[ "$1" = changed ] || exec python3 /usr/lib/cherrystone/clockstyle.py
cherrystone-home
[ "$(cherrystone-tablet status)" = full ] && exit 0      # reads it every time
cherrystone-shelf >/dev/null 2>&1 &
f="/tmp/cherrystone-widgets-$(id -u).pid"
[ -f "$f" ] && kill -USR1 "$(cat "$f")" 2>/dev/null
exit 0
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-clock <<'EOF'
#!/bin/sh
# Alarms, timer and stopwatch (part of cherrystone-ui)
exec cherrystone-ui clock "$@"
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-alarm <<'EOF'
#!/bin/sh
# Rings, for the Clock app. Run by cherrystone-watch (and the open window).
#   cherrystone-alarm timer            the timer ran out
#   cherrystone-alarm alarm NAME       an alarm, now
#   cherrystone-alarm check HH:MM DAY  any alarms for this minute (DAY: 1 is Monday)
d=~/.config/cherrystone/clock
case "$1" in
timer)
	# whoever moves the file rings, so it only rings once
	mv "$d/timer" "$d/timer-rang" 2>/dev/null || exit 0
	rm -f "$d/timer-rang"
	cherrystone-ui ring timer >/dev/null 2>&1 & ;;
alarm)
	cherrystone-ui ring alarm "$2" >/dev/null 2>&1 & ;;
check)
	[ -f "$d/alarms" ] || exit 0
	while IFS='|' read -r at days on name; do
		[ "$at" = "$2" ] && [ "$on" = on ] || continue
		case "$days" in ""|*"$3"*) cherrystone-ui ring alarm "$name" >/dev/null 2>&1 & ;; esac
	done < "$d/alarms"
	# the ones that ring once are off from now on
	sed "s/^\($2||\)on|/\1off|/" "$d/alarms" > "$d/alarms.new" && mv "$d/alarms.new" "$d/alarms" ;;
esac
exit 0
EOF

# Night light (Settings > Display, quick settings): warmer colours on every
# screen. "auto" is only from 7 in the evening to 7 in the morning.
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-nightlight <<'EOF'
#!/bin/sh
# cherrystone-nightlight on|off|auto|toggle|apply|tick|status
f=~/.config/cherrystone/nightlight
shown="/tmp/cherrystone-nightlight.$(id -u)"
warm() {
	case "$(cat "$f" 2>/dev/null)" in
		on) echo on ;;
		auto) case "$(date +%H)" in 0[0-6]|19|2?) echo on ;; *) echo off ;; esac ;;
		*) echo off ;;
	esac
}
case "$1" in
	on|off|auto) mkdir -p "${f%/*}"; echo "$1" > "$f" ;;
	toggle) mkdir -p "${f%/*}"
		if [ "$(warm)" = on ]; then echo off > "$f"; else echo on > "$f"; fi ;;
	status) warm; exit 0 ;;
	tick) [ "$(cat "$f" 2>/dev/null)" = auto ] || exit 0
		[ "$(cat "$shown" 2>/dev/null)" = "$(warm)" ] && exit 0 ;;
esac
now="$(warm)"
echo "$now" > "$shown"
[ "$now" = on ] && g=1:0.82:0.64 || g=1:1:1
for o in $(xrandr --query 2>/dev/null | awk '/ connected/ { print $1 }'); do
	xrandr --output "$o" --gamma "$g" 2>/dev/null
done
exit 0
EOF

# ============================================== session watcher

# One small background loop: tells you when the network drops (with a
# Connect button), warns when the battery is low and shuts down safely
# before it runs out, and offers to open USB sticks when plugged in.
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-watch <<'EOF'
#!/bin/sh
media="/run/media/$USER"
list_media() { ls -1 "$media" 2>/dev/null | sort; }
known="$(list_media)"
net=""; warned=""; critical_since=""; memwarned=""
dl="$HOME/Downloads"
list_dl() { ls -1 "$dl" 2>/dev/null | grep -v -e '\.wkdownload$' -e '\.part$' -e '\.download$' | sort; }
dl_known="$(list_dl)"; dl_wait=""
tick=0; minute=""; clock=~/.config/cherrystone/clock
while sleep 3; do
	tick=$((tick + 1))

	# The Clock app: a timer that's run out, a snoozed alarm, and once a
	# minute the alarms and the evening's night light
	if [ -d "$clock" ]; then
		read -r end _ 2>/dev/null < "$clock/timer" && [ "${end:-0}" -gt 0 ] && [ "$(date +%s)" -ge "$end" ] &&
			cherrystone-alarm timer
		read -r end name 2>/dev/null < "$clock/snooze" && [ "${end:-0}" -gt 0 ] && [ "$(date +%s)" -ge "$end" ] &&
			{ rm -f "$clock/snooze"; cherrystone-alarm alarm "$name"; }
	fi
	now_minute="$(date +%H:%M)"
	if [ "$now_minute" != "$minute" ]; then
		minute="$now_minute"
		cherrystone-nightlight tick
		[ -s "$clock/alarms" ] && cherrystone-alarm check "$minute" "$(date +%u)"
	fi

	# Finished downloads (the browser saves them to Downloads): a popup once
	# a new file has stopped growing
	dl_now="$(list_dl)"
	printf '%s\n' "$dl_now" | while IFS= read -r f; do
		[ -n "$f" ] || continue
		printf '%s\n' "$dl_known" | grep -qxF "$f" && continue
		size="$(stat -c %s "$dl/$f" 2>/dev/null)"
		if printf '%s\n' "$dl_wait" | grep -qxF "$size/$f"; then
			( a="$(notify-send -a Downloads -i folder-download -t 15000 "Download finished" "$f" \
				-A open=Open -A folder="Show in Files")"
			  case "$a" in open) xdg-open "$dl/$f" ;; folder) pcmanfm "$dl" ;; esac ) &
			echo "done:$f"
		else
			echo "wait:$size/$f"
		fi
	done > /tmp/cherrystone-dl.$$
	dl_wait="$(sed -n 's/^wait://p' /tmp/cherrystone-dl.$$)"
	dl_known="$(printf '%s\n%s\n' "$dl_known" "$(sed -n 's/^done://p' /tmp/cherrystone-dl.$$)" | sed '/^$/d')"
	rm -f /tmp/cherrystone-dl.$$

	# USB sticks / SD cards (mounted by Files in the background)
	now="$(list_media)"
	if [ "$now" != "$known" ]; then
		echo "$now" | while IFS= read -r d; do
			[ -n "$d" ] || continue
			echo "$known" | grep -qxF "$d" && continue
			if [ -d "$media/$d/Cherrystone backup" ] && cherrystone-edition has cherrystone-backup-app; then
				# your backup stick: offer to bring the backup up to date
				( a="$(notify-send -a Files -i drive-removable-media -t 15000 \
					"Your backup stick is plugged in" "Back up what's new since last time?" \
					-A backup="Back up" -A open=Open)"
				  case "$a" in backup) cherrystone-backup-app ;; open) pcmanfm "$media/$d" ;; esac ) &
				continue
			fi
			( a="$(notify-send -a Files -i drive-removable-media -t 15000 \
				"USB drive connected: $d" "Click to open it in Files." -A open=Open)"
			  [ "$a" = open ] && pcmanfm "$media/$d" ) &
		done
		known="$now"
	fi

	# Network, every 9 seconds (first check after ~20 s, to let Wi-Fi connect)
	if [ $((tick % 3)) = 0 ] && [ "$tick" -ge 7 ]; then
		case "$(nmcli -t -f STATE general 2>/dev/null)" in
			connected) state=on ;;
			connecting) state="$net" ;;
			*) state=off ;;
		esac
		if [ -n "$state" ] && [ "$state" != "$net" ]; then
			cherrystone-home
			if [ "$state" = off ]; then
				( a="$(notify-send -a Network -i network-offline -t 15000 "You're offline" \
					"Click to connect to Wi-Fi." -A wifi="Connect to Wi-Fi")"
				  [ "$a" = wifi ] && cherrystone-wifi ) &
			fi
			net="$state"
		fi
	fi

	# Memory, every 15 seconds: warn before things start to crawl
	if [ $((tick % 5)) = 0 ]; then
		avail="$(awk '/^MemAvailable:/ { print int($2 / 1024) }' /proc/meminfo)"
		if [ "${avail:-999}" -lt 120 ] && [ -z "$memwarned" ]; then
			memwarned=1
			notify-send -u critical -a Memory -i dialog-warning "This computer is running out of memory" \
				"Close some tabs or apps to speed things up."
		elif [ "${avail:-0}" -gt 250 ]; then
			memwarned=""
		fi
	fi

	# The home page's status strip (Wi-Fi, volume, battery), every 15 seconds
	[ $((tick % 5)) = 1 ] && cherrystone-homestatus 2>/dev/null

	# Keep the screen on while something is playing (a video, music): the
	# screen only goes dark when nothing is happening
	if [ $((tick % 10)) = 0 ] && grep -qs RUNNING /proc/asound/card*/pcm*p/sub*/status; then
		xset s reset 2>/dev/null
	fi

	# Updates: once, about 2 minutes after starting (only says something
	# if there is a new Cherrystone)
	[ "$tick" = 40 ] && [ -z "$CHERRYSTONE_CLASSROOM" ] && cherrystone-update --quiet &

	# Battery, every 30 seconds
	if [ $((tick % 10)) = 0 ]; then
		for b in /sys/class/power_supply/BAT*; do
			[ -r "$b/capacity" ] || continue
			cap="$(cat "$b/capacity")"; st="$(cat "$b/status" 2>/dev/null)"
			if [ "$st" != Discharging ]; then
				warned=""; critical_since=""
				# Plugged in: battery saver off, everything back how it was
				cherrystone-batterysaver off
				continue
			fi
			# Battery saver (Settings > Battery): at 20% (low, the default),
			# as soon as it's unplugged (always), or never (off)
			mode="$(cat ~/.config/cherrystone/battery-saver 2>/dev/null)"
			case "${mode:-low}" in
				always) cherrystone-batterysaver on ;;
				low) [ "$cap" -le 20 ] && cherrystone-batterysaver on ;;
			esac
			if [ "$cap" -le 4 ]; then
				if [ -z "$critical_since" ]; then
					critical_since="$tick"
					notify-send -u critical -a Battery -i battery-caution "Battery almost empty" \
						"Cherrystone will shut down in 1 minute to keep your stuff safe. Plug in the charger to stop it."
				elif [ $((tick - critical_since)) -ge 20 ]; then
					sync; cherrystone-power off
				fi
			elif [ "$cap" -le 10 ] && [ "$warned" != 10 ]; then
				warned=10
				notify-send -u critical -a Battery -i battery-low "Battery low: $cap%" \
					"Plug in the charger soon."
			elif [ "$cap" -le 20 ] && [ -z "$warned" ]; then
				warned=20
				notify-send -a Battery -i battery-low "Battery at $cap%" ""
			fi
		done
	fi
done
EOF

# ============================================================= Bluetooth

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-bluetooth <<'EOF'
#!/bin/sh
if ! ls /sys/class/bluetooth/hci* >/dev/null 2>&1; then
	exec cherrystone-ui message "Bluetooth" "No Bluetooth found" "This computer doesn't have Bluetooth, or it's switched off. A small USB Bluetooth adapter works too."
fi
rfkill unblock bluetooth 2>/dev/null
# the service only starts at boot when Bluetooth was there already
doas /sbin/rc-service bluetooth start >/dev/null 2>&1
exec blueman-manager
EOF

# ======================================================== startup sound

# Plays branding/startup.wav when Cherrystone has started, if there is one.
# "touch ~/.config/cherrystone/no-sound" turns it off.
if [ -f "$BRAND"/startup.wav ]; then
	cp "$BRAND"/startup.wav "$tmp"/usr/share/cherrystone/startup.wav
fi
makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-chime <<'EOF'
#!/bin/sh
f=/usr/share/cherrystone/startup.wav
[ -f "$f" ] && [ ! -f ~/.config/cherrystone/no-sound ] && exec aplay -q "$f"
EOF

# ============================================================== Stony's tips
# Cherrystone Bloom: one tip a day from Stony, a minute after signing in,
# until they've all been shown once. Not from the USB stick (nothing is kept
# there, so it would be the first tip every time) and not for guests.
# ~/.config/cherrystone/tips-off stops them. (No button on the tip: clicking
# a notification runs its button, so closing it would turn them off.)
makefile root:root 0644 "$tmp"/usr/share/cherrystone/tips <<'EOF'
happy|Your apps are in the cherry menu|Press the cherry, or the Super key, and start typing an app's name. If it isn't an app, Enter searches the web.
wink|Screenshots|Print Screen lets you pick part of the screen, a window or all of it. It's copied too, so Ctrl+V pastes it.
cool|Every keyboard shortcut|Ctrl+Alt+/ shows them all. Ctrl+Alt+L locks the screen.
excited|Photos from your phone|Open Phone transfer and scan the code with your phone's camera. No cable or app needed.
thinking|Keep a copy of your files|Backup copies your files to a USB stick. Plug one in and Cherrystone asks if you want to.
love|Widgets|Right-click the desktop to turn the clock, weather and sticky note on or off.
happy|More apps|Add apps has Spotify, Discord, WhatsApp and more, or type in any website. Each gets a tile on the home page.
sleepy|Battery saver|Click the clock, then Battery saver. The screen dims and things slow down a little to make the battery last.
thinking|Too slow?|Settings > Display > Animations turns off the animations and shadows. Old computers feel quicker without them.
cool|Your history|Ctrl+H in the browser shows the pages you've visited.
EOF

makefile root:root 0755 "$tmp"/usr/local/bin/cherrystone-tips <<'EOF'
#!/bin/sh
# Shows the next tip from Stony, at most once a day
d=~/.config/cherrystone
[ "$USER" = guest ] && exit 0
grep -qw cherrystone.live /proc/cmdline && exit 0
[ -f "$d/tips-off" ] && exit 0
mkdir -p "$d"
today="$(date +%F)"
[ "$(sed -n 2p "$d/tips" 2>/dev/null)" = "$today" ] && exit 0
n="$(sed -n 1p "$d/tips" 2>/dev/null)"
case "$n" in ''|*[!0-9]*) n=0 ;; esac
n=$((n + 1))
line="$(sed -n "${n}p" /usr/share/cherrystone/tips)"
[ -n "$line" ] || exit 0
printf '%s\n%s\n' "$n" "$today" > "$d/tips"
face="${line%%|*}"; rest="${line#*|}"; title="${rest%%|*}"; body="${rest#*|}"
exec notify-send -a Stony -i "/usr/share/cherrystone/stony/stony-$face.png" -t 20000 "$title" "$body"
EOF
