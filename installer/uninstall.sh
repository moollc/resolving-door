#!/bin/bash
# Resolving Door uninstall for macOS and Linux. Moves the install folder, the Resolve menu script and the agent links to the Trash.
# Nothing is deleted. Files the installer replaced stay in ~/.resolving-door-replaced. Usage: bash uninstall.sh
set -u

say() { printf 'Resolving Door: %s\n' "$*"; }

PREFIX="${RESOLVING_DOOR_PREFIX:-$HOME/.resolving-door}"
TRASH_INFO=""
if [[ "$(uname -s)" == "Linux" ]]; then
  FUSION="$HOME/.local/share/DaVinciResolve/Fusion"
  TRASH="${XDG_DATA_HOME:-$HOME/.local/share}/Trash/files"
  [[ -z "${RESOLVING_DOOR_TRASH:-}" ]] && TRASH_INFO="${TRASH%/files}/info"
else
  FUSION="$HOME/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion"
  TRASH="$HOME/.Trash"
fi
TRASH="${RESOLVING_DOOR_TRASH:-$TRASH}"
SCRIPTS_DIR="${RESOLVING_DOOR_SCRIPTS_DIR:-$FUSION/Scripts/Utility}"
TEMPLATES_DIR="${RESOLVING_DOOR_TEMPLATES_DIR:-$FUSION/Templates/Edit/Generators}"
while [[ "$PREFIX" != "/" && "$PREFIX" == */ ]]; do PREFIX="${PREFIX%/}"; done
while [[ "$SCRIPTS_DIR" != "/" && "$SCRIPTS_DIR" == */ ]]; do SCRIPTS_DIR="${SCRIPTS_DIR%/}"; done
moved=0
failed=0

# The note a Linux desktop needs to list an item in its Trash and put it back.
trash_note() {
  local path="$1" note="$2" out="" i c LC_ALL=C
  for ((i = 0; i < ${#path}; i++)); do
    c="${path:i:1}"
    case "$c" in
      [a-zA-Z0-9/._~-]) out+="$c" ;;
      *) printf -v c '%%%02X' "'$c"; out+="%${c: -2}" ;;
    esac
  done
  printf '[Trash Info]\nPath=%s\nDeletionDate=%s\n' "$out" "$(date +%Y-%m-%dT%H:%M:%S)" > "$note"
}

move_to_trash() {
  local src="$1" base dest stamp n
  [[ -e "$src" || -L "$src" ]] || return 1
  base=$(basename -- "$src")
  dest="${TRASH}/${base}"
  if [[ -e "$dest" || -L "$dest" ]]; then
    stamp=$(date +%Y%m%d-%H%M%S)
    dest="${TRASH}/${base}-${stamp}"
    n=0
    while [[ -e "$dest" || -L "$dest" ]]; do n=$((n + 1)); dest="${TRASH}/${base}-${stamp}-${n}"; done
  fi
  if ! mv -- "$src" "$dest"; then
    say "Could not move ${src} to the Trash."
    return 2
  fi
  [[ -n "$TRASH_INFO" ]] && trash_note "$src" "$TRASH_INFO/$(basename -- "$dest").trashinfo"
  say "Moved ${src} to ${dest}"
  return 0
}

mkdir -p -- "$TRASH" || { say "Could not create the Trash folder: ${TRASH}"; exit 1; }
[[ -n "$TRASH_INFO" ]] && mkdir -p -- "$TRASH_INFO"

# Agent links first: only symlinks that point into this install are touched.
agent_dirs="$HOME/.claude/skills:$HOME/.codex/skills"
[[ -n "${RESOLVING_DOOR_AGENT_DIRS+x}" ]] && agent_dirs="$RESOLVING_DOOR_AGENT_DIRS"
IFS=":" read -r -a dirs <<< "$agent_dirs"
for d in "${dirs[@]}"; do
  [[ -d "$d" ]] || continue
  for link in "$d"/*; do
    [[ -L "$link" ]] || continue
    case "$(readlink "$link")" in
      "$PREFIX"/skills/*)
        move_to_trash "$link"; st=$?
        [[ $st -eq 0 ]] && moved=1; [[ $st -eq 2 ]] && failed=1 ;;
    esac
  done
done

# Only a menu script that this installer wrote (it names the install folder).
MENU="${SCRIPTS_DIR}/Audio QC.py"
if [[ -f "$MENU" ]] && grep -q "$PREFIX/" "$MENU" 2>/dev/null; then
  move_to_trash "$MENU"; st=$?
  [[ $st -eq 0 ]] && moved=1; [[ $st -eq 2 ]] && failed=1
elif [[ -f "$MENU" ]]; then
  say "Left ${MENU} in place, because this install did not write it."
fi

GEN_TMPL="${TEMPLATES_DIR}/Film Crop Bars.setting"
if [[ -f "$GEN_TMPL" ]]; then
  move_to_trash "$GEN_TMPL"; st=$?
  [[ $st -eq 0 ]] && moved=1; [[ $st -eq 2 ]] && failed=1
fi

# The optional Premiere Bridge login item, only if it points into this install.
BRIDGE_PLIST="${RESOLVING_DOOR_LAUNCH_DIR:-$HOME/Library/LaunchAgents}/com.resolvingdoor.premierebridge.plist"
if [[ -f "$BRIDGE_PLIST" && "$(plutil -extract WorkingDirectory raw -o - "$BRIDGE_PLIST" 2>/dev/null)" == "$PREFIX/premiere-bridge" ]]; then
  [[ -z "${RESOLVING_DOOR_LAUNCH_DIR:-}" ]] && launchctl bootout "gui/$(id -u)/com.resolvingdoor.premierebridge" >/dev/null 2>&1
  move_to_trash "$BRIDGE_PLIST"; st=$?
  [[ $st -eq 0 ]] && moved=1; [[ $st -eq 2 ]] && failed=1
fi

move_to_trash "$PREFIX"; st=$?
[[ $st -eq 0 ]] && moved=1; [[ $st -eq 2 ]] && failed=1

[[ -d "${PREFIX}-replaced" ]] && say "Files the installer replaced earlier are still in: ${PREFIX}-replaced"
[[ $failed -ne 0 ]] && exit 1
[[ $moved -eq 0 ]] && say "Nothing is installed, so nothing was moved."
exit 0
