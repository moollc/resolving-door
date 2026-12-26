#!/bin/bash
# Premiere Bridge installer (macOS). Optional part of Resolving Door.
# Usage: bash install-premiere-bridge.sh [--check] [--at-login]
#
# Copies the bridge to ~/.resolving-door/premiere-bridge, installs its two Node packages and makes a new private
# key for this Mac. --at-login also starts the bridge when you log in. Never deletes: an earlier copy is moved
# aside with an .old-<time> suffix and its key is kept.
#
# Settings (optional): RESOLVING_DOOR_PREFIX, RESOLVING_DOOR_BRIDGE_PORT (default 47321),
#   RESOLVING_DOOR_NODE (path to node), RESOLVING_DOOR_LAUNCH_DIR (default ~/Library/LaunchAgents)
set -u
say() { printf 'Premiere Bridge: %s\n' "$*"; }

CHECK=0
AT_LOGIN=0
for arg in "$@"; do
  case "$arg" in
    --check) CHECK=1 ;;
    --at-login) AT_LOGIN=1 ;;
    *) say "Unknown option: ${arg}"; exit 2 ;;
  esac
done

SOURCE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd) || exit 1
DEST="${RESOLVING_DOOR_PREFIX:-$HOME/.resolving-door}/premiere-bridge"
PORT="${RESOLVING_DOOR_BRIDGE_PORT:-47321}"
LAUNCH_DIR="${RESOLVING_DOOR_LAUNCH_DIR:-$HOME/Library/LaunchAgents}"
LABEL="com.resolvingdoor.premierebridge"
PLIST="${LAUNCH_DIR}/${LABEL}.plist"

# Adobe's npm package only holds the Intel build of its connection helper. The Apple silicon build of the same version
# is in Adobe's own repository, so it is fetched from there at a fixed commit and checked before use.
ARM_HELPER_URL="https://raw.githubusercontent.com/adobe-uxp/devtools-cli/7b9fd6456148aecc63c002b73892df705df94267/packages/uxp-devtools-helper/scripts/native-libs/DevtoolsHelper-v1.0.0-node-darwin-arm64.tar.gz"
ARM_HELPER_SHA="7729821e46f213e62ddac1bdbd5a9359179047a714da1e8371d12ae236ca0029"

if [[ "$(uname -s)" != "Darwin" ]]; then say "This installer only runs on macOS."; exit 10; fi
if [[ ! "$PORT" =~ ^[0-9]+$ ]] || (( PORT < 1024 || PORT > 65535 )); then say "Not a usable port: ${PORT}"; exit 2; fi
NODE="${RESOLVING_DOOR_NODE:-}"
if [[ -z "$NODE" ]]; then
  for candidate in "$(command -v node || true)" "$HOME/.local/bin/node" /opt/homebrew/bin/node /usr/local/bin/node; do
    if [[ -n "$candidate" && -x "$candidate" ]]; then NODE="$candidate"; break; fi
  done
fi
if [[ -z "$NODE" ]] || ! "$NODE" -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 22 ? 0 : 1)' 2>/dev/null; then
  say "Node.js 22 or newer was not found. Install it from https://nodejs.org or run: brew install node"
  exit 12
fi
NODE_DIR=$(dirname "$NODE")
export PATH="${NODE_DIR}:${PATH}"
if ! command -v npm >/dev/null 2>&1; then say "npm was not found next to Node.js."; exit 12; fi
say "Found Node.js $("$NODE" --version) at: ${NODE}"
if /usr/sbin/lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  say "Port ${PORT} is already in use, perhaps by another copy of this bridge. Stop it or set RESOLVING_DOOR_BRIDGE_PORT."
  say "To stop a copy that starts at login, run: launchctl bootout gui/$(id -u)/${LABEL}"
  exit 13
fi
if [[ "$CHECK" -eq 1 ]]; then say "Check finished. Nothing was changed."; exit 0; fi
if [[ "$SOURCE" == "$DEST" ]]; then say "Run this from the download, not from the installed copy."; exit 2; fi

OLD=""
if [[ -e "$DEST" || -L "$DEST" ]]; then
  OLD="${DEST}.old-$(date +%Y%m%d-%H%M%S)"
  if [[ -e "$OLD" ]]; then say "Try again in a second: ${OLD} exists."; exit 1; fi
  mv -- "$DEST" "$OLD" || { say "Could not move the earlier copy aside."; exit 1; }
  say "Moved the earlier copy aside to: ${OLD}"
fi
mkdir -p -- "$DEST/plugin" || exit 1
for f in bridge.mjs package.json package-lock.json connect.command README.md plugin/index.html plugin/main.js plugin/manifest.json; do
  cp -- "$SOURCE/$f" "$DEST/$f" || { say "Missing file: ${f}"; exit 1; }
done
chmod +x "$DEST/connect.command"

say "Installing the Node packages."
# Package install scripts stay off: one of Adobe's builds a debugging app that is not in the published package and
# always fails. Only the step that unpacks Adobe's connection helper is needed, so it is run by name.
HELPER="$DEST/node_modules/@adobe/uxp-devtools-helper"
if ! (cd "$DEST" && npm ci --ignore-scripts --no-audit --no-fund) >"$DEST/install.log" 2>&1; then
  say "The Node packages could not be installed. Details: ${DEST}/install.log"
  exit 14
fi
if [[ "$("$NODE" -p process.arch)" == "arm64" ]]; then
  ARM_HELPER="$DEST/helper-arm64.tar.gz"
  if ! curl -fsSL --retry 2 -o "$ARM_HELPER" "$ARM_HELPER_URL" 2>>"$DEST/install.log"; then
    say "Could not download Adobe's Apple silicon connection helper. Check the internet connection and run this again."
    say "Details: ${DEST}/install.log"
    exit 14
  fi
  if [[ "$(shasum -a 256 "$ARM_HELPER" | cut -d' ' -f1)" != "$ARM_HELPER_SHA" ]]; then
    say "Adobe's Apple silicon connection helper is not the file this installer expects, so it was not used."
    exit 14
  fi
  mv -f -- "$ARM_HELPER" "$HELPER/scripts/native-libs/DevtoolsHelper-v1.0.0-node-darwin.tar.gz" || exit 1
fi
if ! (cd "$HELPER" && "$NODE" scripts/devtools_setup.js) >>"$DEST/install.log" 2>&1 \
   || ! (cd "$DEST" && "$NODE" -e 'require("@adobe/uxp-devtools-helper")') >>"$DEST/install.log" 2>&1; then
  say "Adobe's connection helper does not run with this Node.js ($("$NODE" -p process.arch)): ${NODE}"
  say "Details: ${DEST}/install.log"
  exit 14
fi

KEY_FILE="$DEST/plugin/connection.json"
if [[ -n "$OLD" && -f "$OLD/plugin/connection.json" && -z "${RESOLVING_DOOR_BRIDGE_PORT:-}" ]]; then
  (umask 077 && cp -- "$OLD/plugin/connection.json" "$KEY_FILE") || exit 1
  say "Kept this Mac's connection key."
else
  (umask 077 && "$NODE" -e '
    const [file, port] = process.argv.slice(1);
    const secret = require("crypto").randomBytes(32).toString("hex");
    require("fs").writeFileSync(file, JSON.stringify({endpoint: `ws://127.0.0.1:${port}/`, secret}) + "\n", {flag: "wx", mode: 0o600});
  ' "$KEY_FILE" "$PORT") || { say "Could not make the connection key."; exit 1; }
  say "Made a new connection key for this Mac."
fi
chmod 600 "$KEY_FILE"

if [[ "$AT_LOGIN" -eq 1 ]]; then
  mkdir -p -- "$LAUNCH_DIR" || exit 1
  if [[ -e "$PLIST" ]]; then mv -- "$PLIST" "${DEST}/login-item.old-$(date +%Y%m%d-%H%M%S).plist" || exit 1; fi
  "$NODE" -e '
    const [file, label, node, dir] = process.argv.slice(1);
    const x = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    require("fs").writeFileSync(file, `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>Label</key><string>${x(label)}</string>
	<key>ProgramArguments</key>
	<array><string>${x(node)}</string><string>${x(dir)}/bridge.mjs</string><string>serve</string></array>
	<key>WorkingDirectory</key><string>${x(dir)}</string>
	<key>StandardErrorPath</key><string>${x(dir)}/bridge-error.log</string>
	<key>RunAtLoad</key><true/>
	<key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
</dict>
</plist>
`);' "$PLIST" "$LABEL" "$NODE" "$DEST" || exit 1
  if [[ -z "${RESOLVING_DOOR_LAUNCH_DIR:-}" ]]; then
    launchctl bootout "gui/$(id -u)/${LABEL}" >/dev/null 2>&1
    launchctl bootstrap "gui/$(id -u)" "$PLIST" || { say "macOS did not start the login item: ${PLIST}"; exit 1; }
    for _ in $(seq 20); do
      /usr/sbin/lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1 && break
      sleep 0.5
    done
    if ! /usr/sbin/lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
      say "The bridge has not started yet. If it stays that way, look in: ${DEST}/bridge-error.log"
    fi
  fi
  say "The bridge starts when you log in: ${PLIST}"
else
  say "Start the bridge with: \"${NODE}\" \"${DEST}/bridge.mjs\" serve"
fi
say "In Premiere, open Settings > Plugins, turn on Enable developer mode and restart Premiere."
say "Done. With Premiere open, double-click: ${DEST}/connect.command"
