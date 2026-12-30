#!/bin/bash
# Builds Cherrystone Tiny from nothing. Needs Ubuntu 24.04, root and about 6 GB of space.
#   W=/some/folder bash build.sh        the ISO ends up in $W/cherrystone-tiny.iso
set -e
export HERE=$(cd "$(dirname "$0")" && pwd) W=${W:-$HOME/cherrystone-tiny} PATH=/opt/x:$PATH; export P=$W/out
mkdir -p "$P/lib"
sh "$HERE/fetch.sh"
step() { bash -c "set -e; . '$HERE/libs.sh'; . '$HERE/apps.sh'; $1"; }
(cd "$W/linux-6.12.60" && make -s ARCH=i386 allnoconfig && ./scripts/kconfig/merge_config.sh -m .config "$HERE/kernel.config" > /dev/null &&
	make -s ARCH=i386 olddefconfig && make -j4 ARCH=i386 bzImage modules > ../kernel.log 2>&1 && echo built kernel) & k=$!
step "libs_base"; step "libs_x11"; step "libs_x11b"; step "libs_tls"
for a in x fltk jwm busybox dillo st wpa tiny mpg123 e2fs ssh; do step "app_$a"; done
wait $k
sh "$HERE/image.sh"
