Resolving Door (Windows)

1. Open "Install Resolving Door.cmd". Keep this folder's files together.
   To look first without changing anything, run it in a terminal with --check
2. In DaVinci Resolve Studio: Preferences > System > General > External scripting using: Local. Restart Resolve.
3. Open Workspace > Scripts > Audio QC with a timeline open, or point your coding assistant at the skills
   (the installer links them into the coding assistant skills folders in your user folder when those exist).

You need: 64-bit Windows 10 or 11 on an Intel or AMD processor, DaVinci Resolve Studio 21 or higher, Python 3.11 or newer,
ffmpeg and ffprobe. Missing one? The installer says which and prints the winget command.

It installs to .resolving-door in your user folder, needs no administrator rights and leaves the rest of the computer alone.
It never deletes: replaced files are renamed *.old-<time> and kept. To remove it, open "Uninstall Resolving Door.cmd",
which moves everything to the Recycle Bin.

Not on Windows yet: the scripts that click in Resolve's window and the Premiere bridge. Both need a Mac.

Licence: Apache 2.0 (LICENSE). Credits and third-party licences: NOTICE, CREDITS.md, THIRD_PARTY/.
