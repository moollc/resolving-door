#!/bin/bash
# Resolving Door installer for macOS and Linux. Usage: bash install.sh [--check] [--agents claude,codex|none]
#
# What it does: copies the skills and scripts to ~/.resolving-door, builds one Python environment for them,
# adds the Audio QC entry to Resolve's Workspace > Scripts menu and links the skills into your coding agent's
# skills folder. It never deletes anything: files it replaces are moved aside with an .old-<time> suffix. Anything
# replaced in Resolve's or an agent's own folders goes to ~/.resolving-door-replaced, where neither can load it.
#
# Settings (all optional, environment variables):
#   RESOLVING_DOOR_PREFIX       install folder (default ~/.resolving-door; must not contain spaces)
#   RESOLVING_DOOR_SCRIPTS_DIR  Resolve's Utility scripts folder
#   RESOLVING_DOOR_AGENT_DIRS   colon-separated skills folders to link into (overrides --agents)
#   RESOLVING_DOOR_PYTHON       Python 3.11+ to build the environment with
#   RESOLVING_DOOR_RESOLVE_APP  path to DaVinci Resolve.app, on Linux to its program (default /opt/resolve/bin/resolve)
#   RESOLVING_DOOR_RESOLVE_MODULES  folder with DaVinciResolveScript.py
#   RESOLVING_DOOR_SEARCH_DIRS  extra folders searched for python and ffmpeg (default /opt/homebrew/bin:/usr/local/bin)
set -u

SYSTEM="$(uname -s)"

INSTALL_LOG=""
PRE_LOG=""
MODE="install"
AGENTS_ARG=""

say() {
  printf 'Resolving Door: %s\n' "$*"
  if [[ -n "$INSTALL_LOG" ]]; then
    printf 'Resolving Door: %s\n' "$*" >> "$INSTALL_LOG"
  else
    PRE_LOG="${PRE_LOG}Resolving Door: $*
"
  fi
}

open_log() {
  local log="$PREFIX/install.log"
  if [[ -s "$log" ]]; then printf '\n' >> "$log"; fi
  printf '%s' "$PRE_LOG" >> "$log"
  PRE_LOG=""
  INSTALL_LOG="$log"
}

# The command that gets python or ffmpeg on this computer.
say_how_to_get() {
  local v
  if [[ "$SYSTEM" == "Linux" ]]; then
    if command -v apt-get >/dev/null 2>&1; then
      if [[ "$1" == "ffmpeg" ]]; then say "In a terminal, run: sudo apt install ffmpeg"; return; fi
      for v in 3.13 3.12 3.11 3.14; do
        if apt-cache show "python${v}-venv" >/dev/null 2>&1; then say "In a terminal, run: sudo apt install python${v} python${v}-venv"; return; fi
      done
      say "In a terminal, run: sudo apt install python3 python3-venv"
    elif command -v dnf >/dev/null 2>&1; then
      if [[ "$1" == "ffmpeg" ]]; then
        say "In a terminal, run: sudo dnf install ffmpeg"
        say "On Rocky, Alma and Red Hat add the RPM Fusion repository first: https://rpmfusion.org/Configuration"
      else
        say "In a terminal, run: sudo dnf install python3.12"
      fi
    elif command -v pacman >/dev/null 2>&1; then
      say "In a terminal, run: sudo pacman -S ${1%@*}"
    else
      say "Install ${1%@*} with your system's package manager."
    fi
    return
  fi
  say "In Terminal, run: brew install $1"
  if ! command -v brew >/dev/null 2>&1; then
    say "If that command is not found, install Homebrew from https://brew.sh and run it again."
  fi
}

move_aside() {
  # A third argument moves the item into that folder instead of leaving it next to the new one.
  local target="$1" label="$2" into="${3:-}" base stamp dest n
  if [[ -e "$target" || -L "$target" ]]; then
    base="$target"
    if [[ -n "$into" ]]; then
      mkdir -p -- "$into" || { say "Could not create ${into}"; return 1; }
      base="$into/$(basename -- "$target")"
    fi
    stamp=$(date +%Y%m%d-%H%M%S)
    dest="${base}.old-${stamp}"
    n=0
    while [[ -e "$dest" || -L "$dest" ]]; do
      n=$((n + 1))
      dest="${base}.old-${stamp}-${n}"
    done
    if ! mv -- "$target" "$dest"; then
      say "Could not move the previous ${label} aside: ${target}"
      return 1
    fi
    say "Moved the previous ${label} aside to: ${dest}"
  fi
  return 0
}

list_candidates() {
  local name="$1" list="$2" dir
  local IFS=":"
  for dir in $list; do
    if [[ -n "$dir" && -x "$dir/$name" && ! -d "$dir/$name" ]]; then
      printf '%s\n' "$dir/$name"
    fi
  done
}

python_ok() {
  [[ -n "$1" && -x "$1" && ! -d "$1" ]] || return 2
  # Intel Macs need 3.13 or older: the audio packages have no ready-made Intel builds after that.
  # Debian and Ubuntu keep venv in a package of its own, so a Python without it is not usable yet (3).
  "$1" -c '
import platform, sys
v = sys.version_info
if v < (3, 11) or (sys.platform == "darwin" and platform.machine() == "x86_64" and v >= (3, 14)):
    raise SystemExit(1)
try:
    import ensurepip, venv
except ImportError:
    raise SystemExit(3)' >/dev/null 2>&1
}

copy_tree() {
  # The target never exists yet, so both make a copy with that name.
  if [[ "$SYSTEM" == "Darwin" ]]; then ditto "$1" "$2"; else cp -R -- "$1" "$2"; fi
}

choose_python() {
  local ver candidate status no_venv=""
  CHOSEN_PYTHON=""
  if [[ -n "${RESOLVING_DOOR_PYTHON+x}" ]]; then
    python_ok "$RESOLVING_DOOR_PYTHON"
    status=$?
    if [[ "$status" -eq 0 ]]; then CHOSEN_PYTHON="$RESOLVING_DOOR_PYTHON"; return 0; fi
    say "Python at ${RESOLVING_DOOR_PYTHON} is missing, could not be run, or cannot be used (3.11 or newer with venv, up to 3.13 on Intel Macs)."
    say_how_to_get "python@3.13"
    return 12
  fi
  # 3.13 and 3.12 first: the audio packages ship wheels for them earliest.
  # Plain python3 only on Linux: on a Mac without developer tools it opens an install window instead.
  for ver in python3.13 python3.12 python3.11 python3.14 $([[ "$SYSTEM" == "Linux" ]] && echo python3); do
    while IFS= read -r candidate; do
      [[ -n "$candidate" ]] || continue
      python_ok "$candidate"
      status=$?
      if [[ "$status" -eq 0 ]]; then CHOSEN_PYTHON="$candidate"; return 0; fi
      if [[ "$status" -eq 3 && -z "$no_venv" ]]; then no_venv="$candidate"; fi
    done < <(list_candidates "$ver" "${PATH-}"; list_candidates "$ver" "$SEARCH_DIRS")
  done
  if [[ -n "$no_venv" ]]; then
    say "Found Python at ${no_venv}, but its venv part is not installed."
    ver=$("$no_venv" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null)
    if command -v apt-get >/dev/null 2>&1; then say "In a terminal, run: sudo apt install python${ver}-venv"; else say_how_to_get "python@3.13"; fi
    return 12
  fi
  say "No suitable Python was found."
  say "Resolving Door needs Python 3.11 or newer (3.12 or 3.13 recommended, 3.14 does not work on Intel Macs). It looks on your PATH and in: ${SEARCH_DIRS}"
  say_how_to_get "python@3.13"
  return 12
}

choose_ffmpeg() {
  FFMPEG=""
  FFPROBE=""
  FFMPEG=$( { list_candidates ffmpeg "${PATH-}"; list_candidates ffmpeg "$SEARCH_DIRS"; } | head -1)
  FFPROBE=$( { list_candidates ffprobe "${PATH-}"; list_candidates ffprobe "$SEARCH_DIRS"; } | head -1)
  if [[ -n "$FFMPEG" && -n "$FFPROBE" ]]; then return 0; fi
  [[ -z "$FFMPEG" ]] && say "ffmpeg was not found."
  [[ -z "$FFPROBE" ]] && say "ffprobe was not found."
  say "Resolving Door needs ffmpeg and ffprobe (loudness measurement, audio reading). They are looked up on your PATH and in: ${SEARCH_DIRS}"
  say_how_to_get "ffmpeg"
  return 13
}

preflight() {
  local os_version py_ver
  case "$SYSTEM" in
    Darwin)
      os_version=$(sw_vers -productVersion 2>/dev/null || true)
      say "This Mac is running macOS ${os_version:-?}." ;;
    Linux)
      os_version=$(. /etc/os-release 2>/dev/null && printf '%s' "${PRETTY_NAME:-}")
      say "This computer is running ${os_version:-Linux}." ;;
    *)
      say "This installer runs on macOS and Linux. On Windows use the Windows download."
      return 10 ;;
  esac
  if [[ "$PREFIX" == *" "* ]]; then
    say "The install folder must not contain spaces (agents run the scripts from it): ${PREFIX}"
    return 16
  fi
  if [[ ! -e "$RESOLVE_APP" ]]; then
    say "DaVinci Resolve was not found at: ${RESOLVE_APP}"
    say "Install DaVinci Resolve Studio 21 or higher, or set RESOLVING_DOOR_RESOLVE_APP, then run this installer again."
    return 11
  fi
  say "Found DaVinci Resolve at: ${RESOLVE_APP}"
  choose_python || return $?
  py_ver=$("$CHOSEN_PYTHON" -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])' 2>/dev/null || true)
  say "Found Python ${py_ver:-?} at: ${CHOSEN_PYTHON}"
  choose_ffmpeg || return $?
  say "Found ffmpeg at: ${FFMPEG}"
  say "Found ffprobe at: ${FFPROBE}"
  return 0
}

# Fill @SKILLS@ and @PYTHON@ in every text file under the given folders / files.
substitute() {
  "$CHOSEN_PYTHON" -c '
import pathlib, sys
skills, python = sys.argv[1], sys.argv[2]
exts = {".md", ".py", ".txt", ".json", ".sh", ".in"}
for arg in sys.argv[3:]:
    root = pathlib.Path(arg)
    files = [root] if root.is_file() else [p for p in root.rglob("*") if p.is_file()]
    for p in files:
        if p.suffix not in exts:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        new = text.replace("@SKILLS@", skills).replace("@PYTHON@", python)
        if new != text:
            p.write_text(new, encoding="utf-8")
' "$SKILLS_DIR" "$VENV_PY" "$@"
}

agent_dirs() {
  local d
  if [[ -n "${RESOLVING_DOOR_AGENT_DIRS+x}" ]]; then
    local IFS=":"
    for d in $RESOLVING_DOOR_AGENT_DIRS; do [[ -n "$d" ]] && printf '%s\n' "$d"; done
    return 0
  fi
  case "$AGENTS_ARG" in
    none) return 0 ;;
    "") [[ -d "$HOME/.claude" ]] && printf '%s\n' "$HOME/.claude/skills"; [[ -d "$HOME/.codex" ]] && printf '%s\n' "$HOME/.codex/skills" ;;
    *)
      local IFS=","
      for d in $AGENTS_ARG; do
        case "$d" in
          claude) printf '%s\n' "$HOME/.claude/skills" ;;
          codex) printf '%s\n' "$HOME/.codex/skills" ;;
          *) say "Unknown agent '${d}' (use claude, codex or none)." ;;
        esac
      done ;;
  esac
  return 0
}

# ---------------------------------------------------------------- arguments
while [[ $# -gt 0 ]]; do
  case "$1" in
    --check) MODE="check"; shift ;;
    --agents) [[ $# -ge 2 ]] || { echo "Usage: bash install.sh [--check] [--agents claude,codex|none]"; exit 1; }; AGENTS_ARG="$2"; shift 2 ;;
    *) echo "Usage: bash install.sh [--check] [--agents claude,codex|none]"; exit 1 ;;
  esac
done

SOURCE=$(cd "$(dirname "$0")" && pwd)
PREFIX="${RESOLVING_DOOR_PREFIX:-$HOME/.resolving-door}"
if [[ "$SYSTEM" == "Linux" ]]; then
  FUSION="$HOME/.local/share/DaVinciResolve/Fusion"
  RESOLVE_APP="${RESOLVING_DOOR_RESOLVE_APP:-/opt/resolve/bin/resolve}"
  RESOLVE_ROOT="$(dirname "$(dirname "$RESOLVE_APP")")"
  RESOLVE_MODULES="${RESOLVING_DOOR_RESOLVE_MODULES:-$RESOLVE_ROOT/Developer/Scripting/Modules}"
  STARTER="install.sh"
else
  FUSION="$HOME/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion"
  RESOLVE_APP="${RESOLVING_DOOR_RESOLVE_APP:-/Applications/DaVinci Resolve/DaVinci Resolve.app}"
  RESOLVE_MODULES="${RESOLVING_DOOR_RESOLVE_MODULES:-/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules}"
  STARTER="Install Resolving Door.command"
fi
SCRIPTS_DIR="${RESOLVING_DOOR_SCRIPTS_DIR:-$FUSION/Scripts/Utility}"
TEMPLATES_DIR="${RESOLVING_DOOR_TEMPLATES_DIR:-$FUSION/Templates/Edit/Generators}"
if [[ -z "${RESOLVING_DOOR_SEARCH_DIRS+x}" ]]; then SEARCH_DIRS="/opt/homebrew/bin:/usr/local/bin"; else SEARCH_DIRS="$RESOLVING_DOOR_SEARCH_DIRS"; fi
while [[ "$PREFIX" != "/" && "$PREFIX" == */ ]]; do PREFIX="${PREFIX%/}"; done
while [[ "$SCRIPTS_DIR" != "/" && "$SCRIPTS_DIR" == */ ]]; do SCRIPTS_DIR="${SCRIPTS_DIR%/}"; done

SKILLS_DIR="${PREFIX}/skills"
REPLACED="${PREFIX}-replaced"
VENV_DIR="${PREFIX}/venv"
VENV_PY="${VENV_DIR}/bin/python"
BIN_DIR="${PREFIX}/bin"
MENU_SCRIPT="${SCRIPTS_DIR}/Audio QC.py"

if [[ "$MODE" == "install" ]]; then
  if [[ ! -d "$SOURCE/skills" || ! -f "$SOURCE/requirements.txt" || ! -f "$SOURCE/menu/Audio QC.py" ]]; then
    say "This installer cannot see the skills next to it."
    say "Unzip the download again, keep the files together and run ${STARTER} from that folder."
    exit 1
  fi
fi

preflight || exit $?

if [[ "$MODE" == "check" ]]; then
  say "Check finished. Nothing was changed."
  exit 0
fi

if [[ -e "$PREFIX" && ! -d "$PREFIX" ]]; then
  say "The install location exists and is not a folder: ${PREFIX}"
  exit 1
fi
mkdir -p -- "$PREFIX" || { say "Could not create the install folder: ${PREFIX}"; exit 1; }
open_log
say "Installing into: ${PREFIX}"

# ---------------------------------------------------------------- skills and scripts
UPDATES="$SKILLS_DIR/resolve-core/scripts/updates.py"
if [[ -x "$VENV_PY" && -f "$UPDATES" ]]; then
  EDITED=$(RESOLVING_DOOR_PREFIX="$PREFIX" PYTHONDONTWRITEBYTECODE=1 "$VENV_PY" "$UPDATES" changed 2>/dev/null)
  if [[ "$EDITED" == */* ]]; then
    say "You changed these skill files since the last install. Your versions are kept in the old skills folder, ask your agent to carry them over:"
    while IFS= read -r f; do say "  $f"; done <<< "$EDITED"
  fi
fi
move_aside "$SKILLS_DIR" "skills folder" || exit 1
if ! copy_tree "$SOURCE/skills" "$SKILLS_DIR"; then
  say "Could not copy the skills into: ${SKILLS_DIR}"
  exit 1
fi
for f in LICENSE NOTICE CREDITS.md README.txt VERSION; do
  [[ -f "$SOURCE/$f" ]] && cp -- "$SOURCE/$f" "$PREFIX/$f"
done
[[ -d "$SOURCE/THIRD_PARTY" ]] && { move_aside "$PREFIX/THIRD_PARTY" "third-party licences" && copy_tree "$SOURCE/THIRD_PARTY" "$PREFIX/THIRD_PARTY"; }
say "Copied the skills and scripts."

# ---------------------------------------------------------------- Python environment
move_aside "$VENV_DIR" "Python environment" || exit 1
if ! "$CHOSEN_PYTHON" -m venv "$VENV_DIR" >>"$INSTALL_LOG" 2>&1; then
  say "Could not create the Python environment with: ${CHOSEN_PYTHON}"
  say "Details are in: ${INSTALL_LOG}"
  exit 14
fi
say "Created a Python environment."
say "Installing the Python packages (numpy, scipy, librosa and others). This can take a few minutes."
if ! "$VENV_PY" -m pip install --disable-pip-version-check --no-input -r "$SOURCE/requirements.txt" >>"$INSTALL_LOG" 2>&1; then
  say "Could not install the Python packages."
  say "Details are in: ${INSTALL_LOG}"
  exit 14
fi
if [[ "$SYSTEM" == "Linux" ]]; then
  # Lets every script find Resolve's scripting module and library, wherever Resolve is installed.
  "$VENV_PY" -c '
import os, sys, sysconfig
modules, lib = sys.argv[1:]
with open(os.path.join(sysconfig.get_paths()["purelib"], "resolving_door.pth"), "w", encoding="utf-8") as f:
    f.write(modules + "\n")
    if os.path.isfile(lib):
        f.write("import os; os.environ.setdefault(%r, %r)\n" % ("RESOLVE_SCRIPT_LIB", lib))
' "$RESOLVE_MODULES" "$RESOLVE_ROOT/libs/Fusion/fusionscript.so" || { say "Could not finish the Python environment."; exit 14; }
fi
say "Installed the Python packages."

# ---------------------------------------------------------------- fill in paths, command, menu script
substitute "$SKILLS_DIR" >>"$INSTALL_LOG" 2>&1
RESOLVING_DOOR_PREFIX="$PREFIX" PYTHONDONTWRITEBYTECODE=1 "$VENV_PY" "$UPDATES" record >>"$INSTALL_LOG" 2>&1 || say "Could not note the installed files. Updates still work."
mkdir -p -- "$BIN_DIR"
move_aside "$BIN_DIR/resolve-tool" "resolve-tool command" || exit 1
printf '#!/bin/bash\nexec "%s" "%s/resolve-editing/scripts/resolve_cli.py" "$@"\n' "$VENV_PY" "$SKILLS_DIR" > "$BIN_DIR/resolve-tool"
chmod +x "$BIN_DIR/resolve-tool"
say "Installed the resolve-tool command: ${BIN_DIR}/resolve-tool"

if [[ -e "$SCRIPTS_DIR" && ! -d "$SCRIPTS_DIR" ]]; then
  say "The Resolve scripts location exists and is not a folder: ${SCRIPTS_DIR}"
  exit 1
fi
mkdir -p -- "$SCRIPTS_DIR" || { say "Could not create the Resolve scripts folder: ${SCRIPTS_DIR}"; exit 1; }
move_aside "$MENU_SCRIPT" "Audio QC script" "$REPLACED/scripts" || exit 1
cp -- "$SOURCE/menu/Audio QC.py" "$MENU_SCRIPT" && substitute "$MENU_SCRIPT" >>"$INSTALL_LOG" 2>&1
chmod +x "$MENU_SCRIPT" 2>/dev/null || true
say "Installed the Resolve menu entry: Workspace > Scripts > Audio QC"

if [[ -d "$SOURCE/templates/Edit/Generators" ]]; then
  mkdir -p -- "$TEMPLATES_DIR" || { say "Could not create the Resolve generators folder: ${TEMPLATES_DIR}"; exit 1; }
  for tmpl in "$SOURCE/templates/Edit/Generators"/*.setting; do
    [[ -f "$tmpl" ]] || continue
    tname=$(basename -- "$tmpl")
    move_aside "$TEMPLATES_DIR/$tname" "generator template ${tname}" "$REPLACED/generators" || exit 1
    cp -- "$tmpl" "$TEMPLATES_DIR/$tname" || { say "Could not copy ${tname} into: ${TEMPLATES_DIR}"; exit 1; }
    say "Installed the Resolve generator template: Effects > Toolbox > Generators > ${tname%.setting}"
  done
fi

# ---------------------------------------------------------------- link into agents
LINKED=0
while IFS= read -r adir; do
  [[ -n "$adir" ]] || continue
  mkdir -p -- "$adir" || { say "Could not create ${adir}"; continue; }
  for s in "$SKILLS_DIR"/*/; do
    name=$(basename "$s")
    link="$adir/$name"
    if [[ -L "$link" && "$(readlink "$link")" == "$SKILLS_DIR/$name" ]]; then
      continue
    fi
    move_aside "$link" "skill ${name}" "$REPLACED/${adir#/}" || continue
    ln -s "$SKILLS_DIR/$name" "$link" && LINKED=$((LINKED + 1))
  done
  say "Linked the skills into: ${adir}"
done < <(agent_dirs)
if [[ "$LINKED" -eq 0 ]]; then
  say "No agent skills folder was linked. To use the skills, point your agent at: ${SKILLS_DIR}"
fi

[[ "$SYSTEM" == "Darwin" ]] && xattr -dr com.apple.quarantine "$PREFIX" >>"$INSTALL_LOG" 2>&1

# ---------------------------------------------------------------- install check
if ! "$VENV_PY" -c '
import sys
import numpy, scipy, soundfile, librosa, pystoi, PIL, matplotlib
' >>"$INSTALL_LOG" 2>&1; then
  say "The install check failed: a Python package does not load."
  say "Details are in: ${INSTALL_LOG}"
  exit 15
fi
BAD=""
while IFS= read -r f; do
  PYTHONDONTWRITEBYTECODE=1 "$VENV_PY" -c 'import ast,sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' "$f" >>"$INSTALL_LOG" 2>&1 || BAD="$BAD $f"
done < <(find "$SKILLS_DIR" -name '*.py')
if [[ -n "$BAD" ]]; then
  say "The install check failed: these scripts do not parse:${BAD}"
  exit 15
fi
if ! PYTHONDONTWRITEBYTECODE=1 "$BIN_DIR/resolve-tool" -h >>"$INSTALL_LOG" 2>&1; then
  say "The install check failed: resolve-tool does not start."
  exit 15
fi
if grep -rIl '@SKILLS@\|@PYTHON@' "$SKILLS_DIR" "$MENU_SCRIPT" >/dev/null 2>&1; then
  say "The install check failed: some paths were not filled in."
  exit 15
fi
say "Checked the Python packages, every script, the resolve-tool command and the menu script."

# Optional: is Resolve reachable right now? (informational only)
if PYTHONPATH="$RESOLVE_MODULES" PYTHONDONTWRITEBYTECODE=1 "$VENV_PY" -c '
import DaVinciResolveScript as d
raise SystemExit(0 if d.scriptapp("Resolve") else 1)
' >>"$INSTALL_LOG" 2>&1; then
  say "Resolve answered over its scripting interface."
else
  say "Resolve did not answer. That is fine if it is closed. In Resolve, set Preferences > System > General > External scripting using to Local before using the scripts."
fi
say "Done. Restart Resolve or reopen Workspace > Scripts to see Audio QC."
say "Add this to your PATH to use resolve-tool in a terminal: ${BIN_DIR}"
exit 0
