#!/bin/bash
# Install Film Crop Bars generator into DaVinci Resolve (18 to 21+) on macOS or Linux.
# Works both from a local checkout/zip AND via `curl -fsSL ... | bash`.
# Moves any existing copy aside as *.old-<timestamp>; never deletes.
set -euo pipefail

RAW_URL="${FILM_CROP_BARS_URL:-https://raw.githubusercontent.com/moollc/resolving-door/main/templates/Edit/Generators/Film%20Crop%20Bars.setting}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"
LOCAL_SRC="${SCRIPT_DIR}/Edit/Generators/Film Crop Bars.setting"
TMP_SRC=""
cleanup() { [[ -n "$TMP_SRC" && -f "$TMP_SRC" ]] && rm -f "$TMP_SRC"; }
trap cleanup EXIT

if [[ -n "$SCRIPT_DIR" && -f "$LOCAL_SRC" ]]; then
  SRC="$LOCAL_SRC"
else
  TMP_SRC="$(mktemp "${TMPDIR:-/tmp}/film-crop-bars.XXXXXX.setting")"
  echo "Downloading Film Crop Bars.setting..."
  curl -fsSL "$RAW_URL" -o "$TMP_SRC"
  SRC="$TMP_SRC"
fi

case "$(uname -s)" in
  Darwin)
    DEST_DIR="${RESOLVE_GENERATORS_DIR:-$HOME/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Templates/Edit/Generators}"
    ;;
  Linux)
    DEST_DIR="${RESOLVE_GENERATORS_DIR:-$HOME/.local/share/DaVinciResolve/Fusion/Templates/Edit/Generators}"
    ;;
  *)
    echo "Unsupported OS for .sh installer (use install-film-crop-bars.ps1 on Windows)." >&2
    exit 1
    ;;
esac

mkdir -p -- "$DEST_DIR"
DEST="${DEST_DIR}/Film Crop Bars.setting"
if [[ -e "$DEST" || -L "$DEST" ]]; then
  STAMP="$(date +%Y%m%d-%H%M%S)"
  mv -- "$DEST" "${DEST}.old-${STAMP}"
  echo "Moved previous template aside to: ${DEST}.old-${STAMP}"
fi

cp -- "$SRC" "$DEST"
echo "Installed: ${DEST}"
echo "Restart DaVinci Resolve, then find 'Film Crop Bars' under Effects > Toolbox > Generators."
