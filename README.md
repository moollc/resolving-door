# Resolving Door

*Skills and guarded scripts for DaVinci Resolve.*

Skills and guarded scripts that let an AI coding agent (Claude Code, Codex and similar) work in DaVinci Resolve Studio 21 or higher without breaking the editor's project. Everything here has no window of its own: the agent reads the skill, runs the script, and reports what it checked.

- **Skills** (plain Markdown the agent reads): editing, colour, Fairlight audio, finishing and media management.
- **Guarded scripts** (Python): snapshot and diff around every write, flat clip gain, titles, stills, beat markers, "original where it exists, proxy only where it does not", transcript search, selects timelines, loudness and Audio QC.
- **One menu entry**: Workspace > Scripts > Audio QC in Resolve.
- **Edit Generator template (Resolve 18 to 21+)**: `Film Crop Bars` (`templates/Edit/Generators/Film Crop Bars.setting`), providing 14 film/social aspect ratio presets (`2.39:1` through `9:16`) plus `Custom Ratio`, `Frame Offset`, `Corner Radius`, `Edge Softness`, `Bar Opacity` and `Bar Color`. Standalone cross-platform installers (`templates/install-film-crop-bars.sh` for macOS/Linux, `templates/install-film-crop-bars.ps1` for Windows) are included.

**Warning: these scripts edit live Resolve projects.** Save and duplicate your project before running anything that writes. The guard scripts snapshot before and diff after every write so you can see what changed, but nothing here is guaranteed. It is offered as is, without warranty (see `LICENSE`).

macOS only. Needs Resolve Studio (external scripting is not in the free version), Python 3.11 or newer, and ffmpeg.

## Install
1. Download [ResolvingDoor-0.1.0-macOS.zip](https://github.com/moollc/resolving-door/releases/latest/download/ResolvingDoor-0.1.0-macOS.zip) from the [releases page](https://github.com/moollc/resolving-door/releases) and unzip it.
2. Double-click `Install Resolving Door.command` (or run `bash install.sh`). Add `--check` first to see what it would use without changing anything.
3. In Resolve: Preferences > System > General > External scripting using: Local. Restart Resolve.

The installer copies everything to `~/.resolving-door`, builds one Python environment there, links the skills into `~/.claude/skills` and `~/.codex/skills` when those folders exist (`--agents claude,codex|none` to choose), and adds the Audio QC menu script. It never deletes: anything it replaces is moved aside as `*.old-<time>`.

Uninstall: `bash uninstall.sh` moves the install folder, the menu script and the agent links to the Trash.

## How the agent is kept safe
`resolve-core` is the first skill an agent reads. It sets the rules: never delete (disable instead), never switch the timeline or page the editor has open, duplicate before a recut, snapshot before and diff after every write, stop and ask when a script says STOP, and never say something was listened to when only an API call returned True. Reports separate what was read back from Resolve, what was looked at in stills, what was measured from files, and what a person still has to listen to.

### Team workflow (optional)
When several people or agents share one project, `resolve-core` describes an `EDITORS.md` claim file and a `HANDOFF.md` log. Working alone, skip them: the guard scripts apply either way.

## What is tested, and what is not
Tested against Resolve Studio 21.1.2.10 and 21.2.0.6 on macOS: the guard scripts, stills, beat markers, proxy unlinking, transcript tools (read-only and dry-run), loudness audit. Not proven: that `ExportFrame` carries a grade exactly as the Color page does; real `stringout`, `audio --apply` and `music-cut --import-to-bin` runs since the last change. Nothing in this repository has been verified by listening. Each skill's reference files mark claims as [measured] or [inferred].

## Contents
| Skill | For |
|---|---|
| `resolve-core` | Rules, guard scripts, API facts. Read first. |
| `resolve-editing` | Cutting, selects, producer notes, titles, music and beat markers, `resolve-tool`. |
| `resolve-color` | Grade matching and conform. |
| `resolve-fairlight` | Music beds, levels, dialogue lanes. |
| `resolve-finishing` | Delivery pass. |
| `resolve-media-management` | Bins, imports, metadata, proxies. |

## Credits and licence
Apache License 2.0 (`LICENSE`). `resolve_music_cut.py` is a modified derivative of Apache-2.0 code by Sam Wasserman (wassermanproductions.com); two other files use ideas from MIT-licensed projects. See `NOTICE`, `CREDITS.md` and `THIRD_PARTY/`. DaVinci Resolve is a registered trademark of Blackmagic Design Pty. Ltd. Resolving Door is an independent community project and is not affiliated with or endorsed by Blackmagic Design.

## Contributing
Forks and pull requests are welcome; read `CONTRIBUTING.md` first. Every merge is reviewed by the maintainer, and Markdown changes to a `SKILL.md` get the same scrutiny as code because agents follow them. Report security problems privately (`SECURITY.md`).
