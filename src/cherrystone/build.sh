#!/bin/sh
set -e
# Build the Cherrystone ISO inside a throwaway Alpine container.
# Usage: ./build.sh [x86|x86_64]      (default x86_64)
# Needs: docker (or podman aliased to docker) and internet access.
# No docker? Use ./build-wsl.sh instead.

ARCH="${1:-x86_64}"
ALPINE="${ALPINE_VERSION:-3.25}"      # change to a newer stable release if you like
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/out"
mkdir -p "$OUT"

TTY=""
[ -t 0 ] && TTY="-it"

# When it was built and from which commit, for Settings > About
commit="$(git -c safe.directory='*' -C "$HERE" rev-parse --short HEAD 2>/dev/null || true)"

# --privileged: the build mounts /proc and /dev inside the image it assembles
docker run --rm $TTY --privileged \
	-e ARCH="$ARCH" -e ALPINE="$ALPINE" \
	-e CHERRYSTONE_DATE="$(date +%Y%m%d)" -e CHERRYSTONE_BUILD="$(date +%H:%M) $commit" \
	-v "$HERE":/src:ro -v "$OUT":/out \
	alpine:"$ALPINE" sh /src/mkiso.sh
echo "Done. ISO is in $OUT"
