#!/usr/bin/env bash
# Headless Blender LTS installer for GitHub Actions ubuntu-24.04 (cached in ~/.cache/psxmatch-blender).
# Automatically resolves the latest patch tarball for Blender 5.2 LTS (with fallback to 4.5 / 4.2 LTS)
# so workflows NEVER break when upstream releases a maintenance patch!
set -euo pipefail

DEST="${BLENDER_DIR:-$HOME/.cache/psxmatch-blender}"
SERIES="${BLENDER_SERIES:-5.2}"

# System libraries are installed on EVERY run (also on a cache hit: the cache only holds the Blender tarball content).
# libegl1 + libgl1-mesa-dri: Blender 5.x opens an EGL/GPU context for the compositor even in --background.
sudo apt-get update -qq
sudo apt-get install -y -qq --no-install-recommends \
  curl xz-utils ca-certificates libx11-6 libxi6 libxrender1 libxxf86vm1 \
  libxfixes3 libgl1 libglu1-mesa libsm6 libxkbcommon0 libgomp1 libegl1 libgl1-mesa-dri

if [ -x "$DEST/blender" ]; then
  echo "Using cached Blender: $("$DEST/blender" --version | head -n1)"
  sudo ln -sf "$DEST/blender" /usr/local/bin/blender
  exit 0
fi

resolve_url() {
  local s="$1"
  local idx="https://download.blender.org/release/Blender${s}/"
  local fname
  fname="$(curl -fsSL "$idx" 2>/dev/null | grep -oE "blender-${s}\.[0-9]+-linux-x64\.tar\.xz" | sort -V | tail -n1 || true)"
  if [ -n "$fname" ]; then
    echo "${idx}${fname}"
  fi
}

URL="${BLENDER_URL:-}"
for cand in "$SERIES" "4.5" "4.2"; do
  [ -n "$URL" ] && break
  URL="$(resolve_url "$cand")"
done

[ -n "$URL" ] || { echo "ERROR: Could not resolve Blender Linux x64 tarball URL" >&2; exit 1; }
echo "Downloading Blender: $URL"
mkdir -p "$DEST"
curl -fSL "$URL" -o /tmp/blender.tar.xz
tar -xf /tmp/blender.tar.xz -C "$DEST" --strip-components=1
rm -f /tmp/blender.tar.xz
sudo ln -sf "$DEST/blender" /usr/local/bin/blender
blender --version | head -n2
