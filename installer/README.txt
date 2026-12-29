Resolving Door (macOS)

1. Double-click "Install Resolving Door.command". Keep this folder's files together.
   To look first without changing anything: open Terminal and run  bash install.sh --check
2. In DaVinci Resolve Studio: Preferences > System > General > External scripting using: Local. Restart Resolve.
3. Open Workspace > Scripts > Audio QC with a timeline open, or point your coding assistant at the skills
   (the installer links them into the coding assistant skills folders when those exist).

You need: macOS, DaVinci Resolve Studio 21 or higher, Python 3.11 or newer, ffmpeg and ffprobe.
Missing one? The installer says which and prints the brew command.

It installs to ~/.resolving-door. It never deletes: replaced files are renamed *.old-<time> and kept in
~/.resolving-door, or in ~/.resolving-door-replaced if they came from Resolve's or your assistant's folders.
To remove it: bash uninstall.sh (moves everything to the Trash).

Licence: Apache 2.0 (LICENSE). Credits and third-party licences: NOTICE, CREDITS.md, THIRD_PARTY/.
