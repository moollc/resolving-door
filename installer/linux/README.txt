Resolving Door (Linux)

1. Unpack the download, open a terminal in its folder and run:  bash install.sh
   To look first without changing anything:  bash install.sh --check
2. In DaVinci Resolve Studio: Preferences > System > General > External scripting using: Local. Restart Resolve.
3. Open Workspace > Scripts > Audio QC with a timeline open, or point your coding assistant at the skills
   (the installer links them into the coding assistant skills folders when those exist).

You need: DaVinci Resolve Studio 21 or higher, Python 3.11 or newer with venv, ffmpeg and ffprobe.
Missing one? The installer says which and prints the command for your system.

It installs to ~/.resolving-door, needs no administrator rights and leaves the rest of the computer alone. It never deletes:
replaced files are renamed *.old-<time> and kept in ~/.resolving-door, or in ~/.resolving-door-replaced if they came from
Resolve's or your assistant's folders. To remove it: bash uninstall.sh (moves everything to the Trash).

Resolve somewhere else than /opt/resolve? Set RESOLVING_DOOR_RESOLVE_APP to its bin/resolve first.

Not on Linux: the scripts that click in Resolve's window and the Premiere bridge. Both need a Mac.

Licence: Apache 2.0 (LICENSE). Credits and third-party licences: NOTICE, CREDITS.md, THIRD_PARTY/.
