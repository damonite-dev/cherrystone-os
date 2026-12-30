#!/bin/sh
# Downloads and unpacks everything into $W. Run once. Sources come from GitHub, Ubuntu's source packages
# and gitlab.com, and the compiler from muslcc's Docker image (needs docker running).
set -e
D=$W/dl; mkdir -p "$D/u" "$W/fonts" "$W/fw/ath9k_htc" "$W/fw/rtlwifi"; cd "$D"
if [ ! -x /opt/x/i486-linux-musl-gcc ]; then
	mkdir -p /opt/i486 /opt/x; docker pull -q muslcc/x86_64:i486-linux-musl
	id=$(docker create muslcc/x86_64:i486-linux-musl); docker export "$id" | tar x -C /opt/i486; docker rm "$id" > /dev/null
	for t in gcc g++ c++ cpp ar as ld nm objcopy objdump ranlib readelf strip; do
		printf '#!/bin/sh\nexec /opt/i486/bin/%s "$@"\n' $t > /opt/x/i486-linux-musl-$t; chmod +x /opt/x/i486-linux-musl-$t; done
fi
g() { [ -s "$2" ] || curl -sfL --retry 5 -o "$2" "https://$1"; tar xf "$2" -C "$W"; }
c=codeload.github.com
g $c/gregkh/linux/tar.gz/refs/tags/v6.12.60 linux.tgz
g $c/tinycorelinux/tinyx/tar.gz/refs/heads/master tinyx.tgz
g $c/dillo-browser/dillo/tar.gz/refs/tags/v3.2.0 dillo.tgz
g $c/joewing/jwm/tar.gz/refs/tags/v2.3.7 jwm.tgz
g $c/fltk/fltk/tar.gz/refs/tags/release-1.3.11 fltk.tgz
g $c/mirror/busybox/tar.gz/refs/tags/1_36_1 busybox.tgz
g $c/madler/zlib/tar.gz/refs/tags/v1.3.1 zlib.tgz
g github.com/Mbed-TLS/mbedtls/releases/download/mbedtls-3.6.2/mbedtls-3.6.2.tar.bz2 mbedtls.tar.bz2
[ -s sel.zip ] || curl -sfL -o sel.zip https://github.com/microsoft/Selawik/releases/download/1.01/Selawik_Release.zip
python3 -m zipfile -e sel.zip "$W/fonts"
cd u # these need "deb-src" turned on for Ubuntu 24.04
for p in xorgproto xtrans libxau libxdmcp libxcb xcb-proto libx11 libxext libxrender xft libxfixes libxinerama freetype fontconfig expat libpng1.6 libjpeg-turbo libfontenc libxpm stterm wpa mpg123 e2fsprogs dropbear; do
	apt-get source --download-only -qq $p > /dev/null; done
[ -s libxfont1.orig.tar.gz ] || curl -sfL -o libxfont1.orig.tar.gz http://archive.ubuntu.com/ubuntu/pool/main/libx/libxfont/libxfont_1.5.1.orig.tar.gz
for f in *.orig.tar.*; do case $f in *.asc) ;; *) tar xf "$f" -C "$W";; esac; done
# files that some Wi-Fi chips need. gitlab only allows a few downloads at a time
f=https://gitlab.com/kernel-firmware/linux-firmware/-/raw/main; cd "$W/fw"
for n in rt73.bin rt2561.bin rt2561s.bin rt2661.bin rt2870.bin ath9k_htc/htc_9271-1.4.0.fw ath9k_htc/htc_7010-1.4.0.fw rtlwifi/rtl8192cufw_TMSC.bin rtlwifi/rtl8192cufw_A.bin \
	rtlwifi/rtl8192cufw_B.bin rtlwifi/rtl8723aufw_A.bin rtlwifi/rtl8188eufw.bin rtlwifi/rtl8192eu_nic.bin iwlwifi-3945-2.ucode iwlwifi-4965-2.ucode; do
	[ -s $n ] && continue; from=$n; case $n in iwl*) from=intel/iwlwifi/$n;; esac
	for t in 1 2 3 4 5 6; do curl -sfL -o $n "$f/$from" && break; sleep 10; done; [ -s $n ] || echo "missing $n"
done
