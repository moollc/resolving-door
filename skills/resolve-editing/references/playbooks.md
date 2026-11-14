# Editing playbooks

Each playbook assumes you have read resolve-core. `CORE=@SKILLS@/resolve-core/scripts`. Do the steps in order. If a step fails, stop and report; do not skip it. Items marked UNTESTED were written but have not been run against a live project: say so in your report.

## 1. Apply a reference timeline's practices to a new cut
Use when asked to cut "like X". The reference is the timeline the user names (ask if not named).
1. Read the script and any producer notes first. If the notes are missing, search the project and workspace for them, then say exactly where you looked and carry on without them, marking the gap.
2. Study the reference read-only: `python3 $CORE/dump_timeline.py "<reference>" /abs/ref.json`. Record: shot lengths (median, longest), track layout and names, how many dialogue lanes, music clips and levels, SFX and ambience tracks, title styles and positions, grade chain per shot. Use [reference timeline study](reference-timeline-study.md) as the checklist.
3. Make the comparison honest: compare like with like (the same track, the same kind of shot). Write the gaps between the reference and the new cut as a short list in a plan file.
4. Duplicate the new timeline (never work in place): name it as the user said. Confirm it is open, `guard.py snapshot`.
5. Fix one layer at a time, in this order: story and cut, dialogue lanes, music bed, ambience and SFX, titles and graphics, grade. After each layer: `guard.py diff` ignoring only that layer's tracks, then stills of 3 frames from the layer.
6. Report with the core format: list each reference practice and whether it was applied, partly applied or not done.

## 2. Apply producer notes to a timeline
1. Get the notes as text from the user's named source. Split them into numbered items, each with a timeline position or shot if known. If an item is ambiguous, ask once for all ambiguous items together.
2. Duplicate the timeline for the recut (unless the user said to edit in place). Snapshot.
3. Do the items one at a time; after each, diff and write what changed next to the item number.
4. Report a table: note number, what was done, frames, state (done, partly, could not, needs you).

## 3. Cut a scene from a script or storyboard
1. Read the script. Make a shot list from it (shot number, line or action, who speaks).
2. For every spoken line run the transcript preflight in [dialogue](dialogue.md): find the take, check the full sentence around it, and use that take's own sound.
3. Pick coverage with [picture](picture.md); take the performance first, then the angle.
4. Assemble by [timeline assembly](timeline-assembly.md) on a new timeline; keep dialogue by speaker on separate audio tracks.
5. Check every join in a composite frame, then report what you did not hear.

## 4. Add native titles (UNTESTED as a combined flow; each script step was tested on 9 Nov)
1. Take the wording from the script or brief. Use the installed template that matches the reference's role (subtitle strip, center title, pop title); templates and inputs are in [fusion title macros](fusion-title-macros.md).
2. Insert, one title per call, on a free range of a track: `python3 $CORE/place_title.py insert "<timeline>" "<template name>" <track> <in> <out_exclusive> --dry-run`, then again without `--dry-run`.
3. In a separate run set the text: `python3 $CORE/place_title.py set "<timeline>" <track> <start frame> "Main Text=..."`.
4. `stills.py` at the start, middle and end of each title; check legibility against the picture behind it.
5. Never delete or restyle titles the user already placed.

## 5. Add an alternate-angle coverage insert
Follow [coverage insert](coverage-insert.md). It names the track convention, marks and checks; use `guard.py` before and after.

## 6. Find every take of a line and string them out (read [selects tools](selects-tools.md) first)
1. `resolve-tool index --coverage`. If the footage you need has no transcript, say so and ask to transcribe it; do not conclude a line is missing.
2. `resolve-tool search "<the words in order>"`. For a paraphrase, search several likely wordings and check each hit's full sentence in [dialogue](dialogue.md).
3. Decide who speaks and which audio track holds that person's own mic. Confirm it on one take; never use a default.
4. Choose a NEW timeline name. `resolve-tool stringout "<words>" --timeline "<new name>" --mic-track N --speaker NAME --bin "<bin path>" --dry-run`; read the plan and the skipped list.
5. Tell the editor the open timeline will switch for about two seconds. `guard.py snapshot` the open timeline, run the same command with `--ok-to-switch` instead of `--dry-run`, then `guard.py diff` the original (it must show no change).
6. `resolve-tool view --timeline "<new name>" --contact-sheet`; look at the sheet. Report take count, frames, coverage, mic track used, and that nothing was listened to.
