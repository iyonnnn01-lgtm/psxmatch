#!/usr/bin/env bash
# Headless Blender LTS installer for GitHub Actions ubuntu-24.04.
#
# Lookup order (the engine is installed ONCE, not once per video):
#   1. $DEST already holds Blender (actions/cache hit or a previous step)       -> use it
#   2. the repo's own "engine" release  (built by .github/workflows/engine.yml)  -> download ~400 MB from GitHub
#      Releases are NOT branch-scoped and never expire, unlike actions/cache, which a fresh proj-* branch
#      cannot read from a sibling branch.
#   3. download.blender.org (latest patch of the LTS series, fallback 4.5 / 4.2)  -> last resort
#
# Env:
#   BLENDER_DIR              install dir            (default ~/.cache/psxmatch-blender)
#   BLENDER_SERIES           LTS series             (default 5.2)
#   BLENDER_URL              force one tarball URL  (skips 2 and 3's resolution)
#   PSX_ENGINE_BASE_URL      engine release URL prefix (default: this repo's release engine-blender-<series>)
#   PSX_ENGINE_SOURCE=upstream   skip step 2 (used by engine.yml when it builds the bundle)
#   BLENDER_TARBALL_OUT      keep the downloaded tarball at this path (engine.yml uploads it)
set -euo pipefail

DEST="${BLENDER_DIR:-$HOME/.cache/psxmatch-blender}"
SERIES="${BLENDER_SERIES:-5.2}"
SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"

if [ -z "${PSX_ENGINE_BASE_URL:-}" ] && [ -n "${GITHUB_REPOSITORY:-}" ]; then
  PSX_ENGINE_BASE_URL="https://github.com/${GITHUB_REPOSITORY}/releases/download/engine-blender-${SERIES}"
fi
ENGINE_BASE="${PSX_ENGINE_BASE_URL:-}"

# A cached Blender still needs its shared libraries: a fresh runner does not have them.
ensure_runtime_libs() {
  local need=() p
  for p in curl xz-utils ca-certificates libx11-6 libxi6 libxrender1 libxxf86vm1 \
           libxfixes3 libgl1 libegl1 libglu1-mesa libsm6 libxkbcommon0 libgomp1; do
    dpkg -s "$p" >/dev/null 2>&1 || need+=("$p")
  done
  if [ "${#need[@]}" -gt 0 ]; then
    echo "Installing runtime libraries: ${need[*]}"
    $SUDO apt-get update -qq
    $SUDO apt-get install -y -qq --no-install-recommends "${need[@]}"
  fi
}

link_blender() { $SUDO ln -sf "$DEST/blender" /usr/local/bin/blender; }

blender_works() { [ -x "$DEST/blender" ] && "$DEST/blender" --version >/dev/null 2>&1; }

ensure_runtime_libs

if blender_works; then
  echo "Using cached Blender: $("$DEST/blender" --version | head -n1)"
  link_blender
  exit 0
fi

TMP_TAR="$(mktemp -t blender.XXXXXX.tar.xz)"
trap 'rm -f "$TMP_TAR"' EXIT

unpack() {   # unpack <tarball>  -> returns 0 only if the result starts
  rm -rf "$DEST"; mkdir -p "$DEST"
  tar -xf "$1" -C "$DEST" --strip-components=1 && blender_works
}

# --- 2. engine release on this repo ---------------------------------------------------------
if [ "${PSX_ENGINE_SOURCE:-}" != "upstream" ] && [ -z "${BLENDER_URL:-}" ] && [ -n "$ENGINE_BASE" ]; then
  echo "Trying engine release: $ENGINE_BASE/blender-linux-x64.tar.xz"
  if curl -fSL --retry 3 --retry-delay 3 -o "$TMP_TAR" "$ENGINE_BASE/blender-linux-x64.tar.xz" 2>/dev/null \
     && unpack "$TMP_TAR"; then
    echo "Blender from engine release: $("$DEST/blender" --version | head -n1)"
    [ -n "${BLENDER_TARBALL_OUT:-}" ] && cp "$TMP_TAR" "$BLENDER_TARBALL_OUT"
    link_blender
    exit 0
  fi
  echo "Engine release not available (yet): falling back to download.blender.org"
fi

# --- 3. upstream ----------------------------------------------------------------------------
resolve_url() {
  local s="$1" idx fname
  idx="https://download.blender.org/release/Blender${s}/"
  fname="$(curl -fsSL "$idx" 2>/dev/null | grep -oE "blender-${s}\.[0-9]+-linux-x64\.tar\.xz" | sort -V | tail -n1 || true)"
  [ -n "$fname" ] && echo "${idx}${fname}"
  return 0
}

URL="${BLENDER_URL:-}"
for cand in "$SERIES" "4.5" "4.2"; do
  [ -n "$URL" ] && break
  URL="$(resolve_url "$cand")"
done
[ -n "$URL" ] || { echo "ERROR: Could not resolve Blender Linux x64 tarball URL" >&2; exit 1; }

echo "Downloading Blender: $URL"
curl -fSL --retry 3 --retry-delay 3 "$URL" -o "$TMP_TAR"
unpack "$TMP_TAR" || { echo "ERROR: downloaded Blender does not start" >&2; exit 1; }
if [ -n "${BLENDER_TARBALL_OUT:-}" ]; then
  cp "$TMP_TAR" "$BLENDER_TARBALL_OUT"
  basename "$URL" > "${BLENDER_TARBALL_OUT}.version"
fi
link_blender
blender --version | head -n2
