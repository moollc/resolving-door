#!/bin/bash
# Double-click to install Resolving Door.
cd "$(dirname "$0")" || exit 1
bash ./install.sh "$@"
status=$?
echo
echo "Press Return to close this window."
read -r _
exit $status
