# The programs. Needs libs.sh first.
# Everything is static, so configure has to be told what X11 and friends need
export XLIBS="-lXft -lfontconfig -lexpat -lfreetype -lXrender -lXfixes -lXext -lX11 -lxcb -lXau -lXdmcp -lpng16 -lz -lm"
XPATH="--x-includes=$P/include --x-libraries=$P/lib"
app_x() {
	cd "$W/tinyx-master"
	[ -x configure ] || { ACLOCAL_PATH="$P/share/aclocal" autoreconf -fi > auto.log 2>&1 || { tail auto.log; exit 1; }; }
	sed -i 's|X11/extensions/XTest.h|X11/extensions/xtestconst.h|' mi/miinitext.c
	sed -i '/^InitFonts/,/^}/{/#ifdef KDRIVESERVER/d;/#endif/d}' dix/dixfonts.c # always use the fonts built into libXfont
	sed -i '/^\tcase XK_Delete:$/d; /^\tcase XK_KP_Delete:$/d' kdrive/src/kinput.c # Ctrl+Alt+Delete opens Tasks, it doesn't end the desktop
	sed -i 's/k\[j\] = linux_to_x\[kval\];/k[j] = i == 99 ? XK_Print : linux_to_x[kval];/' kdrive/linux/keyboard.c # 99 is Print Screen
	conf tinyx-master --enable-kdrive --enable-xvesa --disable-xfbdev --disable-xdmcp --disable-xdm-auth-1 \
		--with-default-font-path=built-ins --with-int10=vm86
	# libtool needs its own word for a static program
	mv kdrive/vesa/Xvesa Xvesa.dynamic; make "LDFLAGS=-all-static $LDFLAGS" >> build.log 2>&1; cp kdrive/vesa/Xvesa "$P/bin/"
	cd "$W/fontconfig-2.15.0/fc-cache"; mv fc-cache fc-cache.dynamic; make "LDFLAGS=-all-static $LDFLAGS" fc-cache >> ../build.log 2>&1; cp fc-cache "$P/bin/"
}
app_fltk() {
	cd "$W/fltk-release-1.3.11"; [ -x configure ] || autoconf 2> /dev/null
	cp /usr/share/misc/config.guess /usr/share/misc/config.sub .
	LIBS="$XLIBS" ./configure --host=$H --prefix="$P" $XPATH --disable-gl --disable-threads --enable-xft --disable-xinerama --enable-xcursor=no \
		--with-abiversion=10311 --disable-localjpeg --disable-localpng --disable-localzlib > build.log 2>&1
	for d in src; do make -j$J -C $d >> build.log 2>&1 || { tail -20 build.log; exit 1; }; done
	mkdir -p "$P/include" "$P/bin"
	cp -r FL "$P/include/"; cp lib/*.a "$P/lib/"; cp fltk-config "$P/bin/"; echo built fltk
}
app_jwm() {
	cd "$W/jwm-2.3.7"; [ -x configure ] || { cp /usr/share/gettext/config.rpath . 2>/dev/null; aclocal > auto.log 2>&1; autoheader >> auto.log 2>&1; autoconf >> auto.log 2>&1; cp /usr/share/misc/config.guess /usr/share/misc/config.sub /usr/share/automake-1.16/install-sh .; }
	LIBS="$XLIBS" ./configure --host=$H --prefix="$P" $XPATH --sysconfdir=/etc --disable-nls --disable-fribidi --disable-cairo --disable-rsvg --disable-xinerama --disable-jpeg \
		--enable-xft --enable-png > build.log 2>&1
	make -j$J -C src LIBS="$XLIBS" LDFLAGS="$LDFLAGS -lXpm $XLIBS" >> build.log 2>&1 || { tail -20 build.log; exit 1; }
	cp src/jwm "$P/bin/"; echo built jwm
}
app_busybox() {
	cd "$W/busybox-1_36_1"; make -s defconfig > /dev/null 2>&1
	for o in TC FEATURE_IPV6 SELINUX PAM RPM DPKG FEATURE_MOUNT_NFS SHA1_HWACCEL SHA256_HWACCEL; do sed -i "s/^CONFIG_$o=y/# CONFIG_$o is not set/" .config; done
	sed -i 's/.*CONFIG_STATIC is not set/CONFIG_STATIC=y/; s/^CONFIG_PIE=y//; s/^CONFIG_CROSS_COMPILER_PREFIX=.*/CONFIG_CROSS_COMPILER_PREFIX="'$H'-"/; s/^CONFIG_EXTRA_LDFLAGS=.*/CONFIG_EXTRA_LDFLAGS="-no-pie"/; s/^CONFIG_EXTRA_CFLAGS=.*/CONFIG_EXTRA_CFLAGS="-march=i486 -fno-pie"/' .config
	yes '' | make -s oldconfig > /dev/null 2>&1 || true
	env -u CFLAGS -u CPPFLAGS -u LDFLAGS -u CC make -j$J busybox > build.log 2>&1 || { tail -20 build.log; exit 1; }
	cp busybox "$P/bin/"; echo built busybox
}
app_dillo() {
	cd "$W/dillo-3.2.0"; [ -x configure ] || NOCONFIGURE=1 ./autogen.sh > auto.log 2>&1
	sed -i "s/n_tries = 12;.*/n_tries = 120; \/* 30 seconds, for slow computers *\//" src/IO/dpi.c
	grep -q tiny_box src/dillo.cc || sed -i -f "$HERE/dillo-boxes.sed" src/dillo.cc # flat buttons
	LIBS="$XLIBS" PATH="$P/bin:$PATH" ./configure --host=$H --prefix=/usr --sysconfdir=/etc $XPATH --disable-openssl --disable-xembed \
		--disable-webp --with-ca-certs-file=/etc/ssl/certs/ca-certificates.crt > build.log 2>&1 &&
		make -j$J >> build.log 2>&1 && make install DESTDIR="$P/dillo" >> build.log 2>&1 || { grep -m5 "error" build.log; tail -20 build.log; exit 1; }
	echo built dillo
}
app_st() {
	cd "$W/stterm-0.9"; cp "$HERE/st-config.h" config.h
	# the usual way to set a title needs locale files, which aren't here
	grep -q 'tiny title' x.c || sed -i '/^xsettitle(char \*p)/,/^}/{s/^\tDEFAULT(p, opt_title);/&\n\tif (p) { \/* tiny title *\/ XStoreName(xw.dpy, xw.win, p); XChangeProperty(xw.dpy, xw.win, xw.netwmname, XInternAtom(xw.dpy, "UTF8_STRING", False), 8, PropModeReplace, (unsigned char *)p, strlen(p)); return; }/}' x.c
	$CC $CFLAGS -DVERSION='"0.9"' -D_XOPEN_SOURCE=600 -I"$P/include/freetype2" st.c x.c $LDFLAGS $XLIBS -lutil -o "$P/bin/st" && echo built st
}
app_wpa() {
	cd "$W/wpa-2.10/wpa_supplicant"
	printf '%s\n' CONFIG_DRIVER_WEXT=y CONFIG_CTRL_IFACE=y CONFIG_BACKEND=file CONFIG_TLS=internal CONFIG_INTERNAL_LIBTOMMATH=y \
		CONFIG_NO_CONFIG_BLOBS=y CONFIG_WEP=y CONFIG_CRYPTO=internal > .config
	unset CPPFLAGS; make -j$J LDFLAGS="$LDFLAGS" wpa_supplicant wpa_cli > build.log 2>&1 || { tail -20 build.log; exit 1; }
	cp wpa_supplicant wpa_cli "$P/bin/"; echo built wpa
}
app_ssh() { # only the part that logs in to other computers
	conf_only="--host=$H --prefix=/usr --disable-zlib --disable-syslog --disable-lastlog --disable-utmp --disable-utmpx --disable-wtmp --disable-wtmpx --disable-harden"
	cd "$W/dropbear-2022.83"; ./configure $conf_only > build.log 2>&1 && make -j$J PROGRAMS=dbclient >> build.log 2>&1 || { tail -20 build.log; exit 1; }
	cp dbclient "$P/bin/"; echo built ssh
}
app_tiny() {
	$CXX $CXXFLAGS -fno-exceptions "$HERE/tiny.cxx" $LDFLAGS -L"$P/lib" -lfltk_images -lfltk -ljpeg $XLIBS -o "$P/bin/tiny" && echo built tiny
}
app_mpg123() { # plays MP3s. Picks the fastest code for the processor by itself
	conf mpg123-1.32.5 --with-cpu=x86 --with-audio=oss --with-default-audio=oss --disable-modules --disable-components --enable-programs --enable-libmpg123 --enable-libout123 --enable-libsyn123 --enable-network=no --disable-ipv6
	cp "$W/mpg123-1.32.5/src/mpg123" "$P/bin/"
}
app_e2fs() { # makes and repairs the disk that an installed Cherrystone keeps files on
	cd "$W/e2fsprogs-1.47.0"; ./configure --host=$H --disable-nls --disable-elf-shlibs --disable-fuse2fs --disable-debugfs --disable-imager --disable-resizer --disable-defrag --disable-uuidd --disable-tdb --without-libarchive > build.log 2>&1
	make -j$J libs >> build.log 2>&1 && make -j$J -C misc mke2fs >> build.log 2>&1 && make -j$J -C e2fsck e2fsck >> build.log 2>&1 || { tail -20 build.log; exit 1; }
	cp misc/mke2fs e2fsck/e2fsck "$P/bin/"; echo built e2fsprogs
}
