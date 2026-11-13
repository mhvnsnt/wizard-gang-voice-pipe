#!/bin/bash
# setup-egl-shim.sh — fetch the EGL/GLES system libs MediaPipe needs.
# This VM has no libEGL.so.1 / libGLESv2.so.2 (apt lists are empty/broken),
# so we pull the official Ubuntu 24.04 (noble) .debs from archive.ubuntu.com
# and extract ONLY the libraries into tools/ai-qc/egl-libs/ (no install,
# no root, nothing committed to the repo — the .debs are verified by
# sha256 below, then deleted; the extracted .so files stay local only).
# Idempotent: re-run any time; skips downloads that already verify.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
DEST="$HERE/egl-libs"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
BASE="http://archive.ubuntu.com/ubuntu"
dl() { # url sha256 outfile
    local url="$1" sha="$2" out="$3"
    if [ -f "$out" ] && [ "$(sha256sum "$out" | cut -d' ' -f1)" = "$sha" ]; then
        echo "cached OK: $out"
        return
    fi
    curl -sL --fail -o "$out" "$url"
    echo "$sha  $out" | sha256sum -c -
}
dl "$BASE/pool/main/libg/libglvnd/libegl1_1.7.0-1build1_amd64.deb" \
   e549f7776216f7bd3b1c216729fb40a97a562e2eb7c563cde632b4931f9a4e57 "$TMP/libegl1.deb"
dl "$BASE/pool/main/libg/libglvnd/libgles2_1.7.0-1build1_amd64.deb" \
   9dec2d79a2eebb80522f7cce77995f7a8ded22f0e3916f13353d066c62f97fac "$TMP/libgles2.deb"
dl "$BASE/pool/main/m/mesa/libegl-mesa0_25.2.8-0ubuntu0.24.04.4_amd64.deb" \
   2b8363cb29868603c827cb569a19373a45bebb29bdca5cd34de42dce2f3c9419 "$TMP/libegl-mesa0.deb"
mkdir -p "$DEST"
for d in libegl1 libgles2 libegl-mesa0; do
    dpkg-deb -x "$TMP/$d.deb" "$DEST"
done
# keep only the libraries (drop docs/control files the .debs carried)
find "$DEST" -type f ! -name "*.so*" -delete
find "$DEST" -type d -empty -delete
echo "EGL shim ready: $DEST"
find "$DEST" -name "*.so*" | sort
echo "Use it via ./publish_gate.sh (sets LD_LIBRARY_PATH automatically),"
echo "or: LD_LIBRARY_PATH=$DEST/usr/lib/x86_64-linux-gnu python3 ..."
