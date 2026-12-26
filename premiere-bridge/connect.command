#!/bin/bash
# Loads the Premiere Bridge panel into Premiere. Safe to run again.
set -u
cd "$(dirname "$0")" || exit 1
NODE=""
for candidate in "$(command -v node || true)" "$HOME/.local/bin/node" /opt/homebrew/bin/node /usr/local/bin/node; do
  if [[ -n "$candidate" && -x "$candidate" ]]; then NODE="$candidate"; break; fi
done
if [[ -z "$NODE" ]]; then echo "Node.js was not found."; exit 1; fi
UXP="$PWD/node_modules/@adobe/uxp-devtools-cli/src/uxp.js"

if "$NODE" bridge.mjs status 2>/dev/null; then echo "Premiere is already connected."; exit 0; fi
if ! "$NODE" -e 'require("@adobe/uxp-devtools-helper")' 2>/dev/null; then
  echo "Adobe's connection helper does not run with this Node.js ($("$NODE" -p process.arch)): $NODE"
  echo "Run install-premiere-bridge.sh from the download again, then run this again."
  exit 1
fi
if ! /usr/sbin/lsof -nP -iTCP:14001 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Adobe's developer service is not running. In another Terminal window run:"
  printf '  %q %q service start\n' "$NODE" "$UXP"
  echo "Leave it running, open Premiere and run this again."
  exit 1
fi
if ! "$NODE" "$UXP" plugin load --manifest plugin/manifest.json --apps premierepro; then
  echo "The panel did not load. In Premiere, open Settings > Plugins and turn on Enable developer mode."
  echo "Restart Premiere, then run this again."
  exit 1
fi
echo "The Premiere Bridge panel is loaded. If it says disconnected, click Reconnect."
