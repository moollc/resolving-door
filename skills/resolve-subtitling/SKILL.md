---
name: resolve-subtitling
description: Subtitles and captions in DaVinci Resolve. Use for running CreateSubtitlesFromAudio, proofing captions against a script or transcript, closing short timing gaps between cues, enforcing safe-area single-line wrapping without orphan words and placing proofed SRT tracks non-destructively onto a timeline. Read resolve-core first.
---

# Resolve Subtitling

Read [resolve-core](../resolve-core/SKILL.md) first: its Never list, write checklist, `guard.py` and report format apply here.

## Resolve 21 API facts (verified on 21.2.0.6)
- `Timeline.CreateSubtitlesFromAudio(...)` runs asynchronously; poll `Project.GetCreateSubtitlesFromAudioStatus()['JobStatus']` (the key is `'JobStatus'`, not `'state'`).
- Existing `Subtitle` `TimelineItem` text cannot be edited via API (`SetName()` returns `False`, `GetProperties()` is `{}`).
- `Timeline.Export(path, resolve.EXPORT_SRT)` and `Timeline.ImportIntoTimeline(srt_path)` return `False` for `.srt`.
- **Adding an `.srt` track via API (`scripts/place_srt.py`):**
  1. `tl.AddTrack('subtitle')` creates new subtitle tracks **disabled** (`enabled=False`) by default. You MUST call `tl.SetTrackEnable('subtitle', track_idx, True)` **before** `MediaPool.AppendToTimeline(...)`, otherwise `AppendToTimeline` returns `[None]`.
  2. `AppendToTimeline` appends the `.srt` at the end of the timeline rather than `recordFrame`. Immediately call `tl.MoveItems(items, {'trackIndex': track_idx, 'startFrame': S + first_cue_frame}, False)` to align all cues to their exact frames.
  3. Disable the raw auto-caption track (`SetTrackEnable('subtitle', 1, False)`) instead of deleting it.

See [cut-aware timing and handoff](../resolve-editing/references/subtitle-timing.md). For a background toggle, use `scripts/enable_subtitle_bg.py` only with GUI permission and verified coordinates.

## Standard workflow
1. **Snapshot:** `resolve-core/scripts/guard.py snapshot "<timeline>" /abs/before.json`.
2. **Generate raw captions (if none exist):** Call `tl.CreateSubtitlesFromAudio(...)` and poll `GetCreateSubtitlesFromAudioStatus()['JobStatus']` until `'Complete'`.
3. **Proof against script, spoken transcript & regional standard:** Fix mishearings and speaker/character names against **both** the script and the spoken dialogue's actual wording/transcript. When normalising dialect to standard English, preserve the speaker's actual lexical choices rather than substituting synonyms (e.g., `"lunch finish"` -> `"lunch is finished"`, not `"lunch is over"`). Identify the project/client region from the brief, URLs (e.g., `.co.uk`), or project context and use that region's standard English spelling and grammar by default (e.g., British spelling for the UK and much of the Commonwealth: `colour`, `organise`; American for the US), while preserving local or spoken family terms unless the brief says otherwise and unless dialect/verbatim captions are explicitly requested.
4. **Format & timing rules (unless the user specifies otherwise):**
   - **Track layout (when both deliverables are needed):** `ST2` = `Subtitles · Vertical 9:16` (`<= 38` chars/cue for vertical Title Safe); `ST3` = `Subtitles · HD Broadcast 16:9` (single-line broadcast safezone, up to ~60 chars/cue).
   - **Single lines only:** Zero `\n` or `\u2028` inside a cue.
   - **Safe-area width:** Keep every Vertical 9:16 cue `<= 38` characters so it stays cleanly inside Title Safe without wrapping.
   - **Natural phrase breaks:** Never split an article/preposition/org name onto an orphan cue (e.g. avoid leaving `'world.'` alone).
   - **Start on voice/waveform onset:** Measure the dialogue audio waveform (`ffmpeg` frame RMS) to find when the sentence or statement truly starts; a subtitle must never start before the speaker's voice begins (or before the audio clip starts).
   - **Close speech gaps:** Close short gaps (`<= 12` frames at 24 fps / `0.5s`) between consecutive cues by extending `prev.end` forward to `next.start` (never pull `next.start` earlier before voice onset); preserve real silent pauses.
   - **Incoming picture cut vs. reading time:** Extend every cue tail whose next subtitle does not start earlier directly to the incoming video edit point (`cut` where `e < cut <= next.start`) so subtitles always cut cleanly with the picture edit. Exception: if a cue's duration is still too short to read comfortably (e.g. `< 1.0s` or `> 18` chars/sec) and there is no incoming dialogue after the cut, extend its out-point across the cut until either the next dialogue begins or satisfactory reading time is reached.
5. **Place & verify:** Run `python3 scripts/place_srt.py "<timeline>" /abs/proofed.srt --track 2 --disable-track 1`, read back cue count and first/last frames and run `guard.py diff "<timeline>" /abs/before.json --ignore-subtitle 1 --ignore-subtitle 2`.

## If something fails
| Problem | Do |
|---|---|
| "already in the Media Pool" | Save the SRT under a new name. Resolve keeps the first version it imported. |
| "no Timeline.MoveItems" | Import the SRT by hand from the Media Pool on this build. |
| The caption count is different | Look for overlapping captions in the SRT. |
