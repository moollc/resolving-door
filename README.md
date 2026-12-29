# Resolving Door

*Skills and guarded scripts for DaVinci Resolve.* Website: [resolving-door.moo.llc](https://resolving-door.moo.llc)

Skills and guarded scripts that let an AI coding agent (Claude Code, Codex and similar) work in DaVinci Resolve Studio 21 or higher without breaking the editor's project. Everything here has no window of its own: the agent reads the skill, runs the script and reports what it checked.

- **Skills** (plain Markdown the agent reads): assistant editing, storytelling, colour, Fairlight audio, subtitling, finishing and media management.
- **Guarded scripts** (Python): snapshot and diff around every write, flat clip gain, titles, stills, beat markers, "original where it exists, proxy only where it does not", transcript search, selects timelines, loudness and Audio QC.
- **One menu entry**: Workspace > Scripts > Audio QC in Resolve.
- **Edit Generator template (Resolve 18 to 21+)**: `Film Crop Bars` (`templates/Edit/Generators/Film Crop Bars.setting`), providing 14 film/social aspect ratio presets (`2.39:1` through `9:16`) plus `Custom Ratio`, `Frame Offset`, `Corner Radius`, `Edge Softness`, `Bar Opacity` and `Bar Color`. Standalone cross-platform installers (`templates/install-film-crop-bars.sh` for macOS/Linux, `templates/install-film-crop-bars.ps1` for Windows) are included.

**Warning: these scripts edit live Resolve projects.** Save and duplicate your project before running anything that writes. The guard scripts snapshot before and diff after every write so you can see what changed, but nothing here is guaranteed. It is offered as is, without warranty (see `LICENSE`).

Runs on macOS, Windows and Linux. **Windows and Linux are in beta:** the installer and scripts are tested there without Resolve, not yet inside Resolve. All need Resolve Studio (external scripting is not in the free version), Python 3.11 or newer (up to 3.13 on Intel Macs) and ffmpeg.

## Install
Ready-made downloads for this version are not posted yet. Get the files from the [repo](https://github.com/moollc/resolving-door) and build the installer. The live public release is still the earlier Mac download, [ResolvingDoor-0.1.0-macOS.zip](https://github.com/moollc/resolving-door/releases/download/v0.1.0/ResolvingDoor-0.1.0-macOS.zip). That zip is not this version.

1. Get the files and build the installer:
   ```
   git clone https://github.com/moollc/resolving-door.git
   cd resolving-door
   python3 installer/build_release.py --out ~/resolving-door-build
   ```

### Mac
1. Open the built Mac package in `~/resolving-door-build`.
2. Double-click `Install Resolving Door.command` (or run `bash install.sh`). Add `--check` first to see what it would use without changing anything.
3. In Resolve: Preferences > System > General > External scripting using: Local. Restart Resolve.

The installer copies everything to `~/.resolving-door`, builds one Python environment there, links the skills into `~/.claude/skills` and `~/.codex/skills` when those folders exist (`--agents claude,codex|none` to choose) and adds the Audio QC menu script. For another agent, set `RESOLVING_DOOR_AGENT_DIRS` to its skills folder. It never deletes: files it replaces are renamed `*.old-<time>` and kept in `~/.resolving-door`, or in `~/.resolving-door-replaced` if they came from Resolve's or an agent's own folders.

### Windows (beta)
Needs 64-bit Windows 10 or 11 on an Intel or AMD processor.
1. Get Python and ffmpeg. In PowerShell: `winget install Python.Python.3.13 Gyan.FFmpeg`
2. Open the built Windows package from the repo build above, then open `Install Resolving Door.cmd`. A Windows download is not posted yet.
3. Set External scripting using: Local in Resolve, as above.

 `Uninstall Resolving Door.cmd` moves everything to the Recycle Bin.

It installs to `.resolving-door` in your user folder and needs no administrator rights. The scripts that click in Resolve's window (`compound_gui.py`, `enable_subtitle_bg.py`, `gui_safe.sh`) and the Premiere Bridge need a Mac.

### Linux (beta)
Needs Python 3.11 or newer with venv, ffmpeg and Resolve in `/opt/resolve`, where Blackmagic's installer puts it.
1. Unpack the built Linux package from the repo build above and open a terminal in its folder. A Linux download is not posted yet.
2. Run `bash install.sh`. When something is missing it prints the command that gets it on your system.
3. Set External scripting using: Local in Resolve, as above.

Everything goes into your home folder and needs no administrator rights. The same scripts as on Windows need a Mac.

### Uninstall on a Mac or Linux
`bash uninstall.sh` moves the install folder, the menu script and the agent links to the Trash.

## It learns how you work
What you approve and reject is noted on your own computer, in `~/.resolving-door/learned`. When the same choice was right three times in at least two jobs, the agent follows it from then on and tells you. When you change your mind it stops. Say "forget that" to undo one. What it learns is taste: it never loosens the safety rules.

**Nothing you teach it is collected.** We do not take your skills, preferences or projects. If you already use GitHub you can choose to share a way of working: the agent shows you the exact text, you open a pull request and the maintainers decide whether it goes into the skills. Without GitHub you are never asked.

**Updates:** with your permission it looks for a newer version once a week and tells you. It only asks GitHub for the newest version number. Nothing is installed without your yes and what it learned stays.

## Other tools it can suggest
When you want proxies it can suggest [Proxymity](https://github.com/moollc/proxymity). When you want to copy camera cards it can suggest [DITCopy](https://github.com/moollc/DITCopy). Only when they are not installed and only once: say no and the job goes on without them.

## Working from source

This repository contains the current skills. Run the installer from the checkout with `bash installer/install.sh --check` to preview the system requirements. To build a package locally, use `python3 installer/build_release.py --out /abs/new-folder` and run the installer in the resulting package. Release downloads follow their own schedule.

Start with the [script catalog](skills/resolve-core/references/catalog.md). Run `catalog.py deps` with the installed Python to see optional tools. Local transcription needs faster-whisper and a cached model. Scene reels need Proxymity. Review the GUI layout before granting permission for any screen automation.

## How the agent is kept safe
`resolve-core` is the first skill an agent reads. It sets the rules: never delete (disable instead), never switch the timeline or page the editor has open, duplicate before a recut, snapshot before and diff after every write, stop and ask when a script says STOP and never say something was listened to when only an API call returned True. Reports separate what was read back from Resolve, what was looked at in stills, what was measured from files and what a person still has to listen to.

### Team workflow (optional)
When several people or agents share one project, `resolve-core` describes an `EDITORS.md` claim file and a `HANDOFF.md` log. Working alone, skip them: the guard scripts apply either way.

## What is tested and what is not
**In Resolve, on macOS:**
- **Resolve Studio 21.2.2, Apple silicon, macOS 26.7.1, scratch project with test media:** the installer, snapshot and diff, timeline dump, clip gain, stills, subtitle placement, Audio QC, Film Crop Bars, transcript index, `stringout`, `audio --apply` and `music-cut --import-to-bin`.
- **Resolve Studio 21.1.0.14, 21.1.2.10 and 21.2.0.6:** the guard scripts, stills and markers, plus beat markers, proxy unlinking, clip gain, laying audio, dialogue levels, fades, trims timelines and the lane, edge and colour checks on one or more of them. Version 21.1.0.14 has no `MoveItems`, so title and subtitle placement stop there without changing anything.

**On Linux, without Resolve:** the installer and uninstaller, every script starting, snapshot and diff plus Audio QC with its message boxes, against a stand-in for Resolve on Debian 12.

**On Windows, without Resolve:** the installer and uninstaller, every script starting, snapshot and diff plus Audio QC with its message box, against a stand-in for Resolve on a Windows Server computer.

**In Premiere:** the [Premiere Bridge](premiere-bridge/README.md) was tested in Premiere Pro 26.3.0 on Apple silicon: the install, connecting, reading a timeline, splitting and undoing, audio effects and export.

**Not tested yet:**
- Anything inside Resolve on Windows or Linux.
- The Windows installer since learning and updates were added.
- This version on an Intel Mac.
- The bridge in a Premiere where developer mode was never on. It was already on when the final connection test ran.
- `placeMogrt` and transitions in the packaged bridge.
- Everything above since the last installer changes. The install, uninstall, Audio QC, the bridge connection and a split with undo were run again. The other scripts did not change and were not re-run.
- How anything sounds. Loudness and music cuts were measured, not listened to.
- Whether `ExportFrame` carries a grade exactly as the Color page does.

Each skill's reference files mark claims as [measured] or [inferred].

## Contents
| Skill | For |
|---|---|
| `resolve-core` | Rules, guard scripts, API facts. Read first. |
| `resolve-assistant-editor` | Ingest, channel mapping, dailies, metadata and themed selects. |
| `resolve-subtitling` | Proofing, cut-aware cue timing and placement on a separate track. |
| `resolve-editing` | Story assembly, coverage, waveform trims, independent review, titles and selects. |
| `resolve-color` | Input transforms, node trees, grade matching and conform. |
| `resolve-fairlight` | Dialogue lanes, sync, levels, music, ambience and audio QC. |
| `resolve-handoff-conform` | Handing graded footage to Premiere or a remote editor. |
| `resolve-finishing` | Routes finishing jobs to colour, audio and editing. |
| `resolve-media-management` | Bins, imports, metadata, proxies. |
| `premiere-bridge/` | Optional. Read and edit Premiere Pro timelines from an agent. Has its own installer and [README](premiere-bridge/README.md). |

## Credits and licence
Apache License 2.0 (`LICENSE`). `resolve_music_cut.py` is a modified derivative of Apache-2.0 code by Sam Wasserman (wassermanproductions.com); two other files use ideas from MIT-licensed projects. See `NOTICE`, `CREDITS.md` and `THIRD_PARTY/`. DaVinci Resolve is a registered trademark of Blackmagic Design Pty. Ltd. Resolving Door is an independent community project and is not affiliated with or endorsed by Blackmagic Design.

## Contributing
Forks and pull requests are welcome; read `CONTRIBUTING.md` first. Every merge is reviewed by the maintainer and Markdown changes to a `SKILL.md` get the same scrutiny as code because agents follow them. Report security problems privately (`SECURITY.md`).
