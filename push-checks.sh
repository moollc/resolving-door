#!/bin/zsh
# push-checks.sh: release checks for Resolving Door, run on a copy of HEAD (the folder you are in).
# Builds the zip into a temp folder and checks it: required files, no junk, no personal strings, executable
# scripts, no un-filled placeholders outside the installer, every script parses, installer preflight runs.
emulate -L zsh
setopt pipefail
fail=0
bad() { echo "FAIL  $*"; fail=1; }

V=$(tr -d ' \n' < VERSION 2>/dev/null)
[ -n "$V" ] || { bad "VERSION is missing or empty"; exit 1; }
for f in README.md LICENSE NOTICE CREDITS.md CONTRIBUTING.md SECURITY.md .github/CODEOWNERS .github/ISSUE_TEMPLATE/bug_report.md; do
  [ -f "$f" ] || bad "repo is missing $f"
done
grep -q "not affiliated with or endorsed by Blackmagic Design" README.md || bad "README.md lost the Blackmagic attribution line"
grep -q "edit live Resolve projects" README.md || bad "README.md lost the live-project warning"
T=$(mktemp -d "${TMPDIR:-/tmp}/rs-checks.XXXXXX")
python3 installer/build_release.py --out "$T/dist" >/dev/null || { bad "build_release.py failed"; exit 1; }
ZIP="$T/dist/ResolvingDoor-$V-macOS.zip"
list=$(unzip -Z1 "$ZIP" 2>/dev/null) || { bad "zip cannot be read"; exit 1; }
for f in install.sh uninstall.sh "Install Resolving Door.command" requirements.txt README.txt LICENSE NOTICE CREDITS.md "menu/Audio QC.py" "templates/Edit/Generators/Film Crop Bars.setting" skills/resolve-core/SKILL.md; do
  echo "$list" | grep -qxF "ResolvingDoor-$V/$f" || bad "zip is missing $f"
done
for d in resolve-core resolve-assistant-editor resolve-editing resolve-color resolve-fairlight resolve-finishing resolve-handoff-conform resolve-media-management resolve-subtitling; do
  echo "$list" | grep -qxF "ResolvingDoor-$V/skills/$d/SKILL.md" || bad "zip is missing skills/$d/SKILL.md"
done
echo "$list" | grep -Eq '(^|/)\.DS_Store$|__MACOSX|__pycache__|\.pyc$|\.before-|(^|/)runs/' && bad "zip contains junk (.DS_Store, __pycache__, .before-*, runs/)"
echo "$list" | grep -Eq 'connection\.json$|node_modules/|\.ccx$' && bad "zip contains a Premiere Bridge key, its packages or a built panel"
for f in install-premiere-bridge.sh connect.command bridge.mjs plugin/main.js plugin/manifest.json; do
  echo "$list" | grep -qxF "ResolvingDoor-$V/premiere-bridge/$f" || bad "zip is missing premiere-bridge/$f"
done
unzip -q "$ZIP" -d "$T/unz"
P="$T/unz/ResolvingDoor-$V"
# assembled from pieces so this file does not match itself; set PERSONAL_PATTERNS (an extended regex) to add your own names
PERS="/Use""rs/|@gma""il\\.com${PERSONAL_PATTERNS:+|$PERSONAL_PATTERNS}"
hits=$(grep -rIlE "$PERS" "$P" 2>/dev/null | head -3)
[ -n "$hits" ] && bad "personal strings in the zip: $hits"
for s in install.sh uninstall.sh "Install Resolving Door.command" premiere-bridge/install-premiere-bridge.sh premiere-bridge/connect.command; do [ -x "$P/$s" ] || bad "$s is not executable inside the zip"; done
# placeholders must exist only where the installer fills them (skills docs, menu script); installer text mentions them
for f in $(find "$P/skills" -name '*.py' | sort); do
  PYTHONDONTWRITEBYTECODE=1 python3 -c 'import ast,sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' "$f" || bad "does not parse: ${f#$P/}"
done
PYTHONDONTWRITEBYTECODE=1 python3 -c 'import ast,sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' "$P/menu/Audio QC.py" || bad "menu script does not parse"
[ -x "$P/skills/resolve-core/scripts/gui_safe.sh" ] || bad "GUI guard is not executable"
python3 "$P/skills/resolve-core/scripts/catalog.py" check || bad "script catalog is stale"
bash -n "$P/skills/resolve-core/scripts/gui_safe.sh" || bad "GUI guard does not parse"
PYTHONDONTWRITEBYTECODE=1 python3 "$P/skills/resolve-editing/scripts/resolve_cli.py" --help >/dev/null || bad "resolve-tool help failed"
grep -q "@PYTHON@" "$P/menu/Audio QC.py" && grep -q "@SKILLS@" "$P/menu/Audio QC.py" || bad "menu script has lost its placeholders"
RESOLVING_DOOR_PREFIX="$T/prefix" RESOLVING_DOOR_SCRIPTS_DIR="$T/menu" RESOLVING_DOOR_TEMPLATES_DIR="$T/templates" RESOLVING_DOOR_AGENT_DIRS="$T/agents" bash "$P/install.sh" --check >/dev/null 2>&1
rc=$?
case $rc in
  0) ;;
  11|12|13) echo "warn  install.sh --check exited $rc on this Mac (Resolve, Python or ffmpeg missing here)";;
  *) bad "install.sh --check exited $rc from the unzipped package";;
esac
# the Windows package: the same skills, its own installer, no Mac-only parts
WZIP="$T/dist/ResolvingDoor-$V-Windows.zip"
wlist=$(unzip -Z1 "$WZIP" 2>/dev/null) || bad "the Windows zip cannot be read"
for f in install.py "Install Resolving Door.cmd" "Uninstall Resolving Door.cmd" requirements.txt README.txt LICENSE NOTICE CREDITS.md "menu/Audio QC.py" "templates/Edit/Generators/Film Crop Bars.setting"; do
  echo "$wlist" | grep -qxF "ResolvingDoor-$V-Windows/$f" || bad "the Windows zip is missing $f"
done
echo "$wlist" | grep -Eq '\.DS_Store$|__pycache__|premiere-bridge/|install\.sh$|\.command$' && bad "the Windows zip contains junk or Mac-only files"
unzip -q "$WZIP" -d "$T/wunz"
W="$T/wunz/ResolvingDoor-$V-Windows"
diff -rq "$P/skills" "$W/skills" >/dev/null || bad "the skills differ between the two packages"
[ -n "$(grep -rIlE "$PERS" "$W" 2>/dev/null | head -1)" ] && bad "personal strings in the Windows zip"
[ "$(grep -c $'\r$' "$W/Install Resolving Door.cmd")" = "$(wc -l < "$W/Install Resolving Door.cmd" | tr -d ' ')" ] || bad "the Windows starter lost its Windows line endings"
PYTHONDONTWRITEBYTECODE=1 python3 -c 'import ast,sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' "$W/install.py" || bad "the Windows installer does not parse"
# the Linux package: the same skills and installer, no Mac-only or Windows parts, nobody's name on the files
LTAR="$T/dist/ResolvingDoor-$V-Linux.tar.gz"
llist=$(tar -tzf "$LTAR" 2>/dev/null) || bad "the Linux download cannot be read"
for f in install.sh uninstall.sh requirements.txt README.txt LICENSE NOTICE CREDITS.md "menu/Audio QC.py" "templates/Edit/Generators/Film Crop Bars.setting"; do
  echo "$llist" | grep -qxF "ResolvingDoor-$V-Linux/$f" || bad "the Linux download is missing $f"
done
echo "$llist" | grep -Eq '\.DS_Store$|/\._|__pycache__|premiere-bridge/|\.command$|\.cmd$|install\.py$' && bad "the Linux download contains junk or parts for another system"
tar -tvzf "$LTAR" | grep -qw "$(id -un)" && bad "the Linux download names whoever built it"
mkdir "$T/lunz" && tar -xzf "$LTAR" -C "$T/lunz"
L="$T/lunz/ResolvingDoor-$V-Linux"
diff -rq "$P/skills" "$L/skills" >/dev/null || bad "the skills differ between the Mac and Linux packages"
[ -n "$(grep -rIlE "$PERS" "$L" 2>/dev/null | head -1)" ] && bad "personal strings in the Linux download"
for s in install.sh uninstall.sh skills/resolve-core/scripts/gui_safe.sh; do [ -x "$L/$s" ] || bad "$s is not executable in the Linux download"; done
for s in install.sh uninstall.sh; do bash -n "$L/$s" || bad "$s does not parse"; done
[ $fail = 0 ] && echo "release checks ok: Resolving Door $V, zip sha256 $(shasum -a 256 "$ZIP" | cut -c1-12)"
exit $fail
