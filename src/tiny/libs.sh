#!/bin/sh
# Builds the libraries, static, for a 486. Sourced by build.sh:
#   W = unpacked sources, P = where the results go
set -e
H=i486-linux-musl
export CC=$H-gcc CXX=$H-g++ AR=$H-ar RANLIB=$H-ranlib STRIP=$H-strip
export CFLAGS="-Os -march=i486 -mtune=pentium -fno-pie -ffunction-sections -fdata-sections -fno-asynchronous-unwind-tables -I$P/include"
export CXXFLAGS="$CFLAGS" CPPFLAGS="-I$P/include" LDFLAGS="-static -no-pie -Wl,--gc-sections -L$P/lib"
export PKG_CONFIG_LIBDIR=$P/lib/pkgconfig:$P/share/pkgconfig PKG_CONFIG="pkg-config --static"

J=${J:-4}

# conf <folder> [options]: the usual configure, make, make install
conf() {
	d=$1; shift
	cd "$W/$d"
	cp /usr/share/misc/config.sub /usr/share/misc/config.guess . 2>/dev/null || true
	./configure --host=$H --prefix="$P" --disable-shared --enable-static "$@" > build.log 2>&1 &&
		make -j$J >> build.log 2>&1 && make install >> build.log 2>&1 ||
		{ echo "FAILED $d"; tail -25 build.log; exit 1; }
	echo "built $d"
}
X="--enable-malloc0returnsnull --disable-specs --without-xmlto --without-fop"

libs_base() {
	cd "$W"/zlib-*; CHOST=$H ./configure --static --prefix="$P" > build.log && make -j$J libz.a >> build.log 2>&1 && make install >> build.log 2>&1
	conf libpng-1.6.43
	mkdir -p "$W/jpeg"; cd "$W/jpeg"
	cmake "$W"/libjpeg-turbo-* -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=i486 -DCMAKE_C_COMPILER=$H-gcc -DCMAKE_INSTALL_PREFIX="$P" \
		-DCMAKE_INSTALL_LIBDIR="$P/lib" -DENABLE_SHARED=0 -DWITH_SIMD=0 -DWITH_TURBOJPEG=0 -DCMAKE_BUILD_TYPE=MinSizeRel > build.log 2>&1
	make -j$J >> build.log 2>&1 && make install >> build.log 2>&1 && echo built jpeg
	cd "$W"/libexpat-*/expat; [ -x configure ] || ./buildconf.sh > /dev/null 2>&1
	cd "$W"; conf libexpat-R_2_6_1/expat --without-docbook --without-tests --without-examples
	mkdir -p "$W/freetype-2.13.2/objs"
	gcc -o "$W/freetype-2.13.2/objs/apinames" "$W/freetype-2.13.2/src/tools/apinames.c" # has to run here, not on the 486
	conf freetype-2.13.2 --without-harfbuzz --without-bzip2 --without-brotli --with-png=no
	conf fontconfig-2.15.0 --disable-docs --disable-nls --disable-cache-build --with-default-fonts=/usr/share/fonts \
		--sysconfdir=/etc --localstatedir=/var --with-cache-dir=/var/cache/fontconfig
}
libs_tls() {
	cd "$W"/mbedtls-3.6.2
	make -j$J lib > build.log 2>&1 && make install_static DESTDIR="$P" >> build.log 2>&1 || {
		mkdir -p "$P/include"; cp -r include/mbedtls include/psa "$P/include"; cp library/*.a "$P/lib"; }
	echo built mbedtls
}
libs_x11() {
	conf xorgproto-2023.2 --enable-legacy
	conf xtrans-1.4.0 $X; conf libXau-1.0.9; conf libXdmcp-1.1.3
	conf xcb-proto-1.16.0
	sed -i "2262,2280s/namecount\[tname\] > 1/namecount.get(tname, 0) > 1/" "$W/libxcb-1.15/src/c_client.py"  # only a comment, breaks with a newer xcb-proto
	conf libxcb-1.15 --disable-devel-docs --without-doxygen
	conf libX11-1.8.7 $X --disable-xkb --disable-loadable-i18n --disable-loadable-xcursor --disable-local-transport 
	conf libXext-1.3.4 $X; conf libXrender-0.9.10 $X; conf libXfixes-6.0.0; conf libXinerama-1.1.4 $X
	conf libXpm-3.5.17 --disable-open-zfile --without-localedir
}
libs_x11b() {
	conf libXft-2.3.6
	conf libfontenc-1.1.8; conf libXfont-1.5.1 --disable-freetype --disable-devel-docs --disable-fc --disable-ipv6
}
