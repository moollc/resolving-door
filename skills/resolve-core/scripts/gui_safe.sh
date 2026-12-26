#!/bin/bash
# Safe GUI driving for DaVinci Resolve. Needs the user's permission for GUI focus first.
# Every action first checks that Resolve is the frontmost app and refuses otherwise,
# so clicks and keystrokes never land in another app (a browser window took focus once).
# Usage: gui_safe.sh front | click X Y | dclick X Y | type TEXT | key CODE | drag X1 Y1 X2 Y2 | shot OUT.jpg
# X Y are screen points (image pixel / 1.111 for a 1900 px wide screenshot of a 1710 pt screen).
set -u
APP="DaVinci Resolve"
frontname() { osascript -e 'tell application "System Events" to get name of first application process whose frontmost is true'; }
need_front() {
  local n; n=$(frontname)
  if [ "$n" != "$APP" ] && [ "$n" != "Resolve" ]; then
    echo "REFUSED: frontmost app is '$n', not Resolve. Nothing sent." >&2; exit 3
  fi
}
cmd=${1:-}; shift || true
case "$cmd" in
  front) osascript -e "tell application \"$APP\" to activate"; sleep 1; need_front; echo "Resolve is frontmost" ;;
  rclick) need_front; cliclick rc:"$1,$2"; sleep 0.6 ;;
  click)  need_front; cliclick c:"$1,$2"; sleep 0.6 ;;
  dclick) need_front; cliclick dc:"$1,$2"; sleep 0.6 ;;
  drag)   need_front; cliclick dd:"$1,$2" dm:"$(( ($1+$3)/2 )),$(( ($2+$4)/2 ))" dm:"$3,$4" du:"$3,$4"; sleep 1 ;;
  type)   need_front; osascript -e "tell application \"System Events\" to keystroke \"$1\""; sleep 0.5 ;;
  key)    need_front; osascript -e "tell application \"System Events\" to key code $1"; sleep 0.5 ;;
  shot)   screencapture -x -t jpg "$1" && sips -Z 1900 "$1" >/dev/null && echo "$1" ;;
  *) echo "usage: gui_safe.sh front|click|dclick|drag|type|key|shot" >&2; exit 2 ;;
esac
