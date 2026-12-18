#!/usr/bin/env bash
# Headless installer for official CC0 MPFB2 (MakeHuman for Blender) + Realistic Human CC0 Asset Packs.
# Gives every character TRUE 1:7.8 adult human proportions with real 3D clothes (police/suits, shirts,
# jeans, jackets, shoes, low-poly hair01, hats/caps, glasses, natural male/female skins).
# Cached under ~/.config/blender on GitHub Actions so subsequent chunks & runs start instantly!
#
# Lookup order (installed ONCE, not once per video):
#   1. ~/.config/blender already has MPFB + the CC0 packs (actions/cache hit)       -> nothing to do
#   2. the repo's "engine" release: mpfb-config.tar.gz (built by engine.yml)         -> restore it
#   3. extensions.blender.org + files.makehumancommunity.org                          -> last resort
# Env: PSX_ENGINE_BASE_URL (see install_blender.sh), PSX_ENGINE_SOURCE=upstream skips step 2.
set -uo pipefail

SERIES="${BLENDER_SERIES:-5.2}"
if [ -z "${PSX_ENGINE_BASE_URL:-}" ] && [ -n "${GITHUB_REPOSITORY:-}" ]; then
  PSX_ENGINE_BASE_URL="https://github.com/${GITHUB_REPOSITORY}/releases/download/engine-blender-${SERIES}"
fi

if ! command -v blender >/dev/null 2>&1; then
  echo "[mpfb] blender binary not found yet; skipping."
  exit 0
fi

# 0. Restore the prebuilt MPFB2 + CC0 packs from the engine release (skipped when already present)
mpfb_ready() {
  local d
  d="$(find "$HOME/.config/blender" -maxdepth 6 -type d -path "*/mpfb/data" 2>/dev/null | head -n1 || true)"
  [ -n "$d" ] && [ -f "$d/.cc0_packs_v33_ready" ]
}
if ! mpfb_ready && [ "${PSX_ENGINE_SOURCE:-}" != "upstream" ] && [ -n "${PSX_ENGINE_BASE_URL:-}" ]; then
  echo "[mpfb] Trying engine release: ${PSX_ENGINE_BASE_URL}/mpfb-config.tar.gz"
  MPFB_TGZ="$(mktemp -t mpfb.XXXXXX.tar.gz)"
  if curl -fsSL --retry 3 --retry-delay 3 -o "$MPFB_TGZ" "${PSX_ENGINE_BASE_URL}/mpfb-config.tar.gz" 2>/dev/null \
     && mkdir -p "$HOME/.config" && tar -xzf "$MPFB_TGZ" -C "$HOME/.config"; then
    echo "[mpfb] Restored MPFB2 + CC0 packs from the engine release."
  else
    echo "[mpfb] Engine release has no MPFB bundle (yet): falling back to upstream downloads."
  fi
  rm -f "$MPFB_TGZ"
fi

# 1. Install official MPFB2 extension from extensions.blender.org.
#    The remote repo "blender_org" is built into Blender, so no repo-add is needed: sync, then install.
#    Blender blocks network access by default: --online-mode is required in background mode.
#    (The old `repo-add --enable <url>` call was invalid, failed silently, and MPFB never got installed.)
if ! find "$HOME/.config/blender" -maxdepth 6 -type d -name "mpfb" 2>/dev/null | grep -q "mpfb"; then
  echo "[mpfb] Installing official CC0 MPFB2 extension..."
  ext() { blender --background --online-mode --command extension "$@" 2>&1 | tail -n 12; return "${PIPESTATUS[0]}"; }
  ext sync || true
  ext install --sync --enable blender_org:mpfb \
    || ext install --sync --enable mpfb \
    || echo "[mpfb] WARNING: extension install failed (output above)."
else
  echo "[mpfb] Using cached MPFB2 Blender extension."
fi

# 2. Install official CC0 MakeHuman asset packs (verified URL structure: asset_packs/<pack>/<pack>_cc0.zip)
MPFB_DATA="$(find "$HOME/.config/blender" -maxdepth 6 -type d -path "*/mpfb/data" 2>/dev/null | head -n1 || true)"
if [ -n "$MPFB_DATA" ] && [ ! -f "$MPFB_DATA/.cc0_packs_v33_ready" ]; then
  echo "[mpfb] Syncing official CC0 MakeHuman realistic-human packs into $MPFB_DATA..."
  PACKS=(
    "makehuman_system_assets"
    "hair01"
    "suits01"
    "suits03"
    "shirts01"
    "shirts02"
    "pants01"
    "shoes01"
    "hats01"
    "hats02"
    "glasses01"
    "skins01"
    "skins02"
  )
  INSTALLED=0
  for p in "${PACKS[@]}"; do
    Z="/tmp/${p}_cc0.zip"
    rm -f "$Z"
    for host in "https://files2.makehumancommunity.org" "https://files.makehumancommunity.org"; do
      U="${host}/asset_packs/${p}/${p}_cc0.zip"
      if curl -fsSL -A "Mozilla/5.0 (X11; Linux x86_64) psxmatch-blender" -m 60 "$U" -o "$Z" 2>/dev/null && [ -s "$Z" ]; then
        TDIR="/tmp/unpack_${p}"
        rm -rf "$TDIR" && mkdir -p "$TDIR"
        if unzip -qo "$Z" -d "$TDIR" 2>/dev/null; then
          rm -rf "$TDIR/__MACOSX"
          # Flatten single nested folder if present
          if [ -d "$TDIR/$p" ]; then
            cp -rn "$TDIR/$p"/. "$MPFB_DATA"/ 2>/dev/null || true
          elif [ -d "$TDIR/${p}_cc0" ]; then
            cp -rn "$TDIR/${p}_cc0"/. "$MPFB_DATA"/ 2>/dev/null || true
          else
            cp -rn "$TDIR"/. "$MPFB_DATA"/ 2>/dev/null || true
          fi
          INSTALLED=$((INSTALLED + 1))
          echo "[mpfb] Installed CC0 pack: $p"
          rm -rf "$TDIR" "$Z"
          break
        fi
        rm -rf "$TDIR" "$Z"
      fi
    done
  done
  echo "[mpfb] Synced $INSTALLED/${#PACKS[@]} CC0 MakeHuman packs."
  [ "$INSTALLED" -gt 0 ] && touch "$MPFB_DATA/.cc0_packs_v33_ready"
fi
exit 0
