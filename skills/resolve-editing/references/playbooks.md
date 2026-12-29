# Editing playbooks

Each playbook assumes you have read resolve-core. `CORE="@SKILLS@/resolve-core/scripts"` (keep the quotes and write `"$CORE/..."`, a folder name can have a space). Do the steps in order. If a step fails, stop and report; do not skip it. Items marked UNTESTED were written but have not been run against a live project: say so in your report.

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
2. Before editing, record the permitted change for each note and the evidence needed to verify it. Identify any existing elements whose timing, placement, size, framing, grade, or mix must be carried through the revision. For example, a request to shorten an end card and animate its background calls for retaining the existing title and logo layout.
3. Duplicate the timeline for the recut unless the user said to edit in place. Snapshot the affected clips, including the relevant Inspector properties and any source ranges, fades or keyframes that the ordinary timeline guard does not compare.
4. After each note, diff the actual change against its permitted scope. Before delivery, run both checks. Verify each note against live or rendered evidence and flag any unexpected change to clips or properties, including inside the edited range. Compare the reference and new composite for graphics. Leave checks that require a pickup, playback or listening open until there is evidence.
5. Report each note, its frame range and its verification status. Report any out-of-scope differences separately and preserve intervening user edits.

## 3. Cut a scene from a script or storyboard
1. Read the script. Make a shot list from it (shot number, line or action, who speaks).
2. For every spoken line run the transcript preflight in [dialogue](dialogue.md): find the take, check the full sentence around it and use that take's own sound.
3. Pick coverage with [picture](picture.md); take the performance first, then the angle.
4. Assemble by [timeline assembly](timeline-assembly.md) on a new timeline; keep dialogue by speaker on separate audio tracks.
5. Check every join in a composite frame, then report what you did not hear.

## 4. Add or update native titles
1. Take the wording from the script or brief. Use the installed template or `GroupOperator` `.setting` that matches the reference's role; templates and inputs are in [fusion title macros](fusion-title-macros.md).
2. For existing titles on the timeline where no new `InstanceInput` definitions are needed, mutate the live Fusion comp directly in memory (`comp.Lock()` → `SetInput` → `comp.Unlock()`) and verify with `gfx_guard.py diff`.
3. When inserting a new title clip: `python3 $CORE/place_title.py insert "<timeline>" "<template name>" <track> <in> <out_exclusive> --dry-run`, then without `--dry-run` and set inputs (`place_title.py set` or in-place `SetInput`).
4. `stills.py` at the start, middle and end of each title; check legibility against the picture behind it. Then run the motion and layout lint in [fusion title macros](fusion-title-macros.md) ("Motion and layout lint"): render the new item and the user's reference item the same way and compare contact sheets of frames 0 to 32 (frame 0 empty, letters pop in, strokes clear of the text, pill rises as it fades, title width 40 to 55 percent). Readbacks do not prove motion.
5. Never delete titles (disable superseded versions instead) or overwrite user edits without explicit request.

## 5. Add an alternate-angle coverage insert
Follow [coverage insert](coverage-insert.md). It names the track convention, marks and checks; use `guard.py` before and after.

## 6. Find every take of a line and string them out (read [selects tools](selects-tools.md) first)
1. `resolve-tool index --coverage`. If the footage you need has no transcript, say so and ask to transcribe it; do not conclude a line is missing.
2. `resolve-tool search "<the words in order>"`. For a paraphrase, search several likely wordings and check each hit's full sentence in [dialogue](dialogue.md).
3. Decide who speaks and which audio track holds that person's own mic. Confirm it on one take; never use a default.
4. Choose a NEW timeline name. `resolve-tool stringout "<words>" --timeline "<new name>" --mic-track N --speaker NAME --bin "<bin path>" --dry-run`; read the plan and the skipped list.
5. Tell the editor the open timeline will switch for about two seconds. `guard.py snapshot` the open timeline, run the same command with `--ok-to-switch` instead of `--dry-run`, then `guard.py diff` the original (it must show no change).
6. `resolve-tool view --timeline "<new name>" --contact-sheet`; look at the sheet. Report take count, frames, coverage, mic track used and that nothing was listened to.

## 7. Build an audition timeline from an active In/Out selection
Use when the editor sets In/Out marks on a cut and asks to audition alternative takes (e.g. wide shots, clean close-ups, alternate deliveries) without touching the active cut.
1. Inspect the active timeline's In/Out range: read `GetMarkInOut()`, identify which audio clip and video clip play in that window and transcribe/identify the exact spoken line and its duration.
2. Search candidate takes in the scene's camera bin. Account for regional accents / dialect transcription drift (one spoken word can appear as two or three different words).
3. Apply tight editorial handles: DO NOT include director prompts, slate calls ("Three, two, on"), pre-roll pauses, or trailing conversation. Cut tightly to word-level boundaries: 6 to 8 frames head handle (breath/action) and 8 to 10 frames tail handle.
4. Choose a descriptive NEW timeline name (e.g. `<Project> - <Character> <Line> Audition`). Create it from clips or append, preserving camera sync audio.
5. Label each take so the editor can read it while cutting: a subtitle cue or a text card with the take number, framing and the line. Markers are assistant bookkeeping, not that label.
6. Switch the active timeline to the new audition timeline, set the playhead to `01:00:00:00` and verify that the editor's original In/Out marks on the main cut were not disturbed.

## 8. Single-Camera Talking Head Edit (20% Punch-in & Lower Third Comps)
Use when cutting an interview, address, or presentation shot on a single wide/medium 4K setup into a polished delivery.
1. Check `clip.GetTranscription()`; if missing, transcribe with `clip.TranscribeAudio()` (synchronous on `21.1.0.14`, or poll `proj.GetTranscribeAudioStatus()` on builds where callable).
2. Read the transcript to isolate false starts, stumbles, teleprompter resets and speech pauses. Group valid speech into coherent editorial thoughts/sections.
3. If multiple sections come from the same source clip, assemble them onto a new timeline using the sequential append pattern (`CreateTimelineFromClips(name, [sec1])` followed by `AppendToTimeline([sec_n])` for each subsequent section) to prevent dropped slices.
4. Smooth jump cuts with a virtual 2-camera multi-cam effect:
   - Keep Section 1 at native scale (Medium shot).
   - Punch in 20% on Section 2: `TimelineItem.SetProperty('ZoomX', 1.20)`, `SetProperty('ZoomY', 1.20)`.
   - Correct headroom and eye-line: `TimelineItem.SetProperty('Tilt', -35.0)` (lowers the camera frame so the subject's forehead isn't cut off).
   - Alternate wide/close framing across subsequent speech sections to maintain visual interest.
5. Composite branded lower third titles on V2:
   - Place lower third at head: start at `S + 45` frames (1.5s after speech starts), duration 165 frames (5.5s).
   - Place lower third at tail: start at `v1_end - 180` frames, hold for 165 frames, clear 15 frames before fade-out.
   - Use the tail-insert + MoveItems technique to place onto V2 without rippling V1.
   - Set template inputs (Name, Title, Accent colors, Safe Area coordinates).
6. Verify edit with `ExportFrame` stills at the cut points and middle of each section, plus a contact sheet. Check that transitions appear intentional and eye-line stays level.

## 9. Long-Form Event / OBS Multi-Clip Assembly
Use when cutting continuous OBS recordings (keynotes, board sessions, multi-speaker blocks) onto a clean timeline.
1. Probe every source file's `Audio Ch` streams (`0:a:0`, `0:a:1`, ...) via `ffmpeg -af volumedetect` before transcribing or extracting audio; exclude silent `-91 dB` buses (`0:a:0` only).
2. Use Resolve `clip.TranscribeAudio()` on short clips (`<= ~5 min`) and split-chunk parallel `faster-whisper` (`int8`) on `1h+` recordings if Resolve `SpeechAnalyzer` stalls. Do not trust audio clustering alone for room mics: verify speaker handoffs with a low-res contact sheet across suspected boundaries.
3. Before trimming zero-transcript regions (where audio RMS still shows room sound), extract a `2x2` frame sheet inside those windows to separate live acts/performances (keep) from intermissions or empty-room pauses (trim cleanly via `AppendToTimeline` slice list).
4. For the assistant seam check, place `AddMarker()` cues using `float(tl.GetSetting('timelineFrameRate'))` and check `GetMarkers()` readback + `stills.py --viewer --sheet` across all splice points. If a person needs to read a splice while editing, put the words in subtitles or a text overlay.

## 10. B-Cam Multi-Clip Sync onto Existing Multi-Segment Timelines
Use when syncing external camera cards (`AVCHD/*.MTS`, `M4ROOT`, ISO cams) onto an existing master (`V1`) cut or session recording.
1. Run `resolve-core/scripts/bcam_sync.py` (with cached `50 Hz` master envelopes + `1000 Hz` `1 ms` per-clip refinement) to get exact source-to-master offsets and spanned-chunk overlaps (`r`, `z`), rather than rewriting correlation boilerplate.
2. Preserve the user's active timeline, page, bin, marks and playhead: build on a new synced version (`<Timeline>_MultiCam` or dedicated sync timeline) and restore the user's exact state in `finally`.
3. Map `V2`/`A3` dynamically across every `V1` slice via `vit.GetName()` and `vit.GetLeftOffset()` (never hardcoded slice indices, since live user blade cuts split `V1` items). Append `mediaType: 1` onto `V2` and `mediaType: 2` onto `A3` (avoiding occupied `A2` `-91 dB` OBS buses) mapped by `tl_rate = v1_dur / real_src_seconds`, trim spanned `.MTS` chunk tail overlaps (`0.14-0.19s`) before incoming chunks, link each pair with `tl.SetClipsLinked([v2, a3], True)` and disable scratch/silent audio tracks by default.
4. Prove sync across the full span with `guard.py diff`, `guard.py gaps`, `V2`/`A3` readback assertions and a side-by-side `V1` vs `V2` frame contact sheet at start, mid and end offsets.

## Try other takes of a marked section
1. Read the user's in and out marks and find the exact line and picture inside them.
2. Search every transcript for the line. Transcripts often mishear accents, so search several spellings.
3. Measure every audio stream and leave out silent ones. Do not trust automatic speaker labels in an echoing room.
4. Lay the takes out on a new timeline, trimmed to the words, so the user can compare them.
