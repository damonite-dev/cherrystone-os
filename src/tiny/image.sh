#!/bin/sh
# Puts everything together: root filesystem, start.gz and the ISO. Needs the kernel, libs and apps.
# Each build goes in a new folder, so nothing gets deleted here.
set -e
B=$(mktemp -d "$W/image.XXXXXX"); R=$B/root; K=$W/linux-6.12.60; BR="$HERE/../cherrystone/branding"
mkdir -p "$R" "$B/iso/cherry" "$B/iso/isolinux" "$B/tmp"
cd "$R"; mkdir -p bin sbin usr/bin usr/sbin usr/lib/dillo usr/share/fonts usr/share/tiny dev proc sys tmp run mnt root home/me var/cache/fontconfig etc/ssl/certs etc/dillo lib/firmware
cp -r "$HERE/root/." .; chmod 755 etc/start etc/stop sbin/hotplug usr/share/tiny/dhcp usr/bin/*
put() { i486-linux-musl-strip -o "$2" "$1"; chmod 755 "$2"; }
put "$P/bin/busybox" bin/busybox
for p in Xvesa jwm st tiny mpg123; do put "$P/bin/$p" usr/bin/$p; done
for p in wpa_supplicant wpa_cli; do put "$P/bin/$p" usr/sbin/$p; done
for p in mke2fs e2fsck; do put "$P/bin/$p" sbin/$p; done
put "$P/bin/dbclient" usr/bin/dbclient; ln -s dbclient usr/bin/ssh
for p in dillo dpid dpidc; do put "$P/dillo/usr/bin/$p" usr/bin/$p; done
for p in bookmarks/bookmarks.dpi cookies/cookies.dpi datauri/datauri.filter.dpi downloads/downloads.dpi file/file.dpi ftp/ftp.filter.dpi vsource/vsource.filter.dpi; do
	mkdir -p usr/lib/dillo/dpi/${p%/*}; put "$P/dillo/usr/lib/dillo/dpi/$p" usr/lib/dillo/dpi/$p; done
for f in hsts_preload domainrc keysrc dpidrc; do cp "$P/dillo/etc/dillo/$f" etc/dillo/; done
bin/busybox --list-full | while read -r a; do [ -e "$a" ] || [ -h "$a" ] || ln -s /bin/busybox "$a"; done
cp "$W"/fonts/selawk.ttf "$W"/fonts/selawkl.ttf "$W"/fonts/selawksb.ttf /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf /usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf usr/share/fonts/
cp "$BR/stony/stony-happy.png" usr/share/tiny/stony.png; cp "$BR/cherrystone-24.png" usr/share/tiny/cherry.png
cp /usr/lib/syslinux/mbr/mbr.bin usr/share/tiny/
cat /usr/share/ca-certificates/mozilla/*.crt $TEST_CA > etc/ssl/certs/ca-certificates.crt
cp -r "$W/fw/." lib/firmware/; date +%s > etc/built; cp "$HERE/VERSION" etc/tiny-version
make -s -C "$K" ARCH=i386 INSTALL_MOD_PATH="$R" INSTALL_MOD_STRIP=1 modules_install > /dev/null
# the font list is made now, so the old computer doesn't have to
cp "$P/bin/fc-cache" "$B/tmp/"; mkdir -p "$B/tmp/etc" "$B/tmp/usr/share" "$B/tmp/var"; cp -r etc/fonts "$B/tmp/etc/"; cp -rp usr/share/fonts "$B/tmp/usr/share/"
chroot "$B/tmp" /fc-cache -s; cp "$B"/tmp/var/cache/fontconfig/* var/cache/fontconfig/; touch -r "$B/tmp/usr/share/fonts" usr/share/fonts
[ -z "$TEST_CA" ] || { echo 'ttyS0::respawn:/bin/sh' >> etc/inittab; echo "http_proxy=\"$TEST_PROXY\"" >> etc/dillo/dillorc; } # only for tests, never in the real one
chown -R 0:0 .; chown -R 1000:1000 home/me
mksquashfs . "$B/iso/cherry/tiny.sfs" -comp gzip -b 128K -noappend -no-xattrs -quiet -no-progress -e lib/modules/6.12.60-tiny/build lib/modules/6.12.60-tiny/source
mkdir -p "$B/init/bin"; cd "$B/init"; mkdir -p proc sys dev; cp "$R/bin/busybox" bin/; ln -s busybox bin/sh; cp "$HERE/initramfs-init" init; chmod 755 init
find . | cpio -o -H newc -R 0:0 2>/dev/null | gzip -9 > "$B/iso/cherry/start.gz"
cp "$K/arch/x86/boot/bzImage" "$B/iso/cherry/kernel"
S=/usr/lib/syslinux/modules/bios; cp /usr/lib/ISOLINUX/isolinux.bin "$HERE/isolinux.cfg" $S/ldlinux.c32 $S/menu.c32 $S/libutil.c32 "$B/iso/isolinux/"
# what the installer writes to the start of a hard disk: a small partition that syslinux can start from
b="$B/boot.img"; mkfs.vfat -C -F 16 -s 4 -h 2048 -g 255/63 -n CHERRYTINY "$b" 65536 > /dev/null; syslinux --install "$b"
sed 's/^\( *APPEND .*\)/\1 nocopy disk=DISKID/; s/^TIMEOUT .*/TIMEOUT 30/' "$HERE/isolinux.cfg" > "$B/syslinux.cfg"
MTOOLS_SKIP_CHECK=1 mcopy -i "$b" "$B/syslinux.cfg" $S/menu.c32 $S/libutil.c32 ::; MTOOLS_SKIP_CHECK=1 mmd -i "$b" ::/cherry; gzip -9n < "$b" > "$B/iso/cherry/boot.gz"
O=${OUT:-$W/cherrystone-tiny.iso}
xorriso -as mkisofs -quiet -V CHERRYTINY -J -r -o "$O" -isohybrid-mbr /usr/lib/ISOLINUX/isohdpfx.bin -b isolinux/isolinux.bin -c isolinux/boot.cat -no-emul-boot -boot-load-size 4 -boot-info-table "$B/iso"
ls -l "$B/iso/cherry" "$O"
