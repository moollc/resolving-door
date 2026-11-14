---
name: resolve-core
description: Mandatory first read before ANY task that reads or changes a DaVinci Resolve project: editing, cutting, titles, music, dialogue and audio, color, media or proxies. Gives the hard rules, the before-and-after-write checklist, the guarded scripts (snapshot and diff, gain, titles, audio, stills, disable), the stop-and-ask list and the report format. Read it, then the task skill (resolve-editing, resolve-color, resolve-fairlight, resolve-media-management).
---

# Resolve core: read this first

You are working inside the user's live project and they may be editing at the same time. Follow this page literally. When a step fails or is unclear, STOP and ask; do not improvise around it.

## Never
- Delete anything. Disable clips instead (`disable_item.py`); remove files only with `moved`.
- Touch buses or output routing, use unchecked keyboard shortcuts, or take GUI focus from the user.
- Switch the timeline or page the user has open. Writes only work on the open timeline: if it is not the one you were told, STOP.
- Edit the user's timeline in place when they asked for a version or a producer-note recut: duplicate it first.
- "Repair" anything you did not create. If item counts changed unexpectedly, report it.
- Retry a failed write in a loop. A script that prints STOP, CHECK FAILED or FAIL has changed nothing or told you what it changed: read it.
- Say something was listened to, played in motion or "done" because an API returned True. Say what you actually checked.
- Guess a project, timeline, track, format, timecode or camera setting from an example. Read it from the project.

## Before and after every write
1. If the project uses the team workflow (below), read its handoff file and take your editor claim. Solo: skip this step.
2. Name the target timeline exactly and confirm it is open: `guard.py snapshot "<timeline>" /abs/before.json`.
3. A plan request is not a build: write the plan file and stop.
4. Use the guarded scripts below (they check, write, read back and save). Run `--dry-run` first where it exists.
5. After EACH change: `guard.py diff "<timeline>" /abs/before.json --ignore-video N --ignore-audio N` naming only the tracks you meant to change. Exit 1 means STOP and report. For a duplicate or recut, also run `resolve-tool diff --left "<original>" --right "<new>"` as a second proof, and `resolve-tool lint --timeline "<new>"` before calling it ready (offline media, gaps, frame rates).
6. When the job is finished: release the claim if you took one, log what changed and what was not checked.

## Guarded scripts
All in `@SKILLS@/resolve-core/scripts/`, run with `@PYTHON@` (the bundle's Python environment). Absolute paths only. Each prints what it did and exits 1 on failure. Run `python3 <script>` with no arguments for its usage.

| Script | Does |
|---|---|
| `guard.py snapshot` / `diff` | Proves what changed and what did not (items, marks, playhead). |
| `dump_timeline.py` | Read-only dump of any timeline: items, tracks, gains, grade versions. For studying a reference. |
| `set_gain.py` | Flat clip gain in dB on matching audio items, with readback. |
| `append_audio.py` | Imports an audio file and lays it on a track (new track allowed), gain, readback. |
| `place_title.py insert` / `set` | Places an installed Fusion title template, then sets its text in a separate step. |
| `disable_item.py` | Disables (or re-enables) items; never deletes. |
| `beat_markers.py plan` / `apply` / `remove` | Marks every beat of the music on the open timeline (bar starts red), per piece, from the source audio. `plan` is read-only and prints each edit seam with how many frames the beat is off across the cut; `apply` merges same-frame beats, tags markers `beatgrid`, reads back; `remove` deletes only those. Needs librosa, which the bundle's Python environment has. |
| `proxy_if_missing.py status` / `apply` / `restore` | "Original where it exists, proxy only where it does not" for a render: unlinks the proxy on clips whose original file is present, keeps it where the original is missing. Manifest written first, readback, proxy files untouched; `restore` relinks. See API recipes, "Full resolution media not found". |
| `stills.py` | Stills at chosen frames plus a contact sheet via `ExportFrame`: no focus or viewer change, any timeline. `--viewer` = old Color-page route for judging a grade (jumps the viewer: warn first). |
| `resolve-tool` | Dialogue search, selects timelines, stills and the loudness audit. Details: `resolve-editing/references/selects-tools.md`. |
| `resolve_util.py` | Helpers for your own code (open timeline by name, signature, marks, stills, titles). |

Facts you will need are in [API recipes](references/api-recipes.md) (append end frame is exclusive, stills: use `Timeline.ExportFrame`, gain is `AudioVolume`, fades are `SetFades`, titles land on the lowest unlocked track). Where older notes disagree, that file wins.

## Team workflow (optional)
Use it when more than one person or agent works in the same project; skip it when you work alone. The guard scripts (`guard.py snapshot` and `diff`) apply either way.
- **Editor claims.** A file at the project root named `EDITORS.md`, one line per active claim: name, timeline, tracks and timecode range (or job), start time. Add your line before you write; remove it when the job is finished. If another line overlaps your timeline and tracks, stop and ask.
- **Handoff file.** A file such as `HANDOFF.md` where each finished job is logged: what changed, the proof, what was not checked, open questions. The next person starts there.
- **Order of work.** Read the handoff, take the claim, snapshot, write, diff, log, release the claim.

## Stop and ask (do not continue)
- The open timeline is not the one named, or someone else has changed the timeline since your snapshot.
- A script says STOP, CHECK FAILED or FAIL, or a diff shows items you did not touch.
- Resolve returns None or False on writes while no page is current (a dialog is in front).
- The task depends on something you cannot find after a bounded search (producer notes, script, music plan, reference timeline). Say what you searched, build the rest, mark the gap.
- The work would cost over 20% of an allowance or conflicts with a project rule.

## Words to use
Say which of these applies to each claim: read back from Resolve, looked at stills, measured from the file, not listened to, not played in motion, user approval pending.

## Final report (always, in this order)
1. What changed: timeline, tracks, frame ranges, files created.
2. Proof: the diff result and the readbacks.
3. What was not checked (listening, motion, calibrated monitor, rights).
4. Open questions and anything you stopped on.
5. Cost, if the project asks for it.

## Which skill next
Cutting, selects, producer notes, titles and music placement: `resolve-editing`. Mixing, dialogue lanes, music beds, ambience, SFX: `resolve-fairlight`. Grading and matching: `resolve-color`. Bins, imports, metadata, proxies: `resolve-media-management`.
