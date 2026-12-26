# Source sync, transcript time bases, multi-track appends and cutting on silence

Lessons from building interview selects from camera clips with externally recorded audio. Re-test after a Resolve or SDK upgrade. Every claim here was observed on one installed version; treat it as a starting hypothesis and verify per project.

## Acting on a timeline that is not current

The user can change the current timeline in the GUI at any time, so never assume `GetCurrentTimeline()` is the one you built or are checking. Find the target by name through `GetTimelineByIndex` and compare `GetName()`. Reads of structure (items, start and end, source ranges, mappings) worked on a non-current timeline. These did not:

- Setters such as `TimelineItem.SetClipEnabled` and `Timeline.SetTrackEnable` returned False when the timeline was not current.
- `Timeline.GetIsTrackEnabled` reported False for every track, including tracks that were on, so a False read is not evidence on a non-current timeline.
- The playhead and marks read from a non-current timeline can be those of the current one.

Pattern for a write that needs the timeline current: record the user's timeline name, marks and playhead; `SetCurrentTimeline` to the target; write; read back with the same timeline current; `SetCurrentTimeline` back to the user's timeline by name; restore marks and playhead. Keep that window to one short script and never in the middle of the user typing or dragging (check with the user if unsure). `CreateEmptyTimeline` and `DuplicateTimeline` also make the new timeline current, so the restore step applies to them too. Re-read the timeline just before a write that follows any pause, because the user may have edited it meanwhile; compare with your baseline and stop if items you did not touch changed.

## Which time base a transcript uses

A native transcript is attached to the Media Pool item it was generated on and the time base follows that item:

- A transcript on the recorder audio file runs in recorder time, usually from zero at the start of that file.
- A transcript on the camera clip runs in the camera clip's timecode and may cover only part of the clip.
- Do not assume the two agree. A passage that looks like it sits "inside the camera clip's timecode range" can be a coincidence of two unrelated clocks. One recorder file usually serves several consecutive camera clips and a camera clip covers only its own stretch of recorder time (offset to offset plus its duration). A recorder time past the end of one camera clip belongs to the next clip linked to the same file, so list the covering clips (`scripts/source_sync_map.py --covering RECORDER_FILE --time ...`) before choosing the clip; planning from the clip you read the transcript through is how a piece ends up with no picture. Match a distinctive phrase between the two transcripts, or read the linked offset, before using any time.

For a camera clip with linked external audio, `MediaPoolItem.GetAudioMapping()` returns `linked_audio` with an `offset` in samples and a `path`. Observed convention: `offset / sample rate` is the recorder time that sits at camera source frame 0. So camera source seconds = recorder seconds minus that value and camera timecode = clip Start TC plus camera source seconds. A negative offset means the recorder started after the camera. Probe the sample rate from the linked file instead of assuming it. `scripts/source_sync_map.py` prints the mapping and converts times; it is read-only.

Prove the map on every new pair of files with a picture check: export a frame from the proxy or the original at the computed source time and compare its timecode burn-in (or timecode overlay) with the computed camera timecode. If they agree at the first cut, the offset is right to the frame. If the camera media is offline, use the proxy (see the proxy reference in the media management skill). Correlating camera scratch audio against the recorder is a weaker check and was inconclusive on real clips, so do not rely on it alone.

## Appending a clip with a multi-track audio mapping

`AppendToTimeline` creates one audio item per track in the clip's `track_mapping`. A camera clip mapped as eight mono tracks appends as eight audio items on A1 to A8 and the recorder channel may be only one of them. Before appending:

- Read `track_mapping` and decide which track carries the wanted voice.
- Look at how the existing working timeline routes that same clip (the audio items' `GetSourceAudioChannelMapping()`); match it. Do not change the Media Pool item's mapping to make an append cleaner.

The recorder channel number differs by clip: a camera clip with 8 embedded channels carried the recorder lav as channel 9, one with 4 embedded channels as channel 5 and one clip mapped the same recorder channel on two tracks (an append then gives a duplicate that doubles the level if both stay on). Do not hard-code a channel; read each clip's `track_mapping`. Items from different clips in one append land on different tracks, so the wanted voice can be on several tracks at once.

Linked items toggle together: `SetClipEnabled` on a camera-audio item also changed its linked recorder-audio item, so you cannot keep the recorder item and disable only its camera partner and re-enabling one re-enables the other. Track-level `SetTrackEnable` did not cascade. Working pattern on a new timeline of your own: `AddTrack('audio','mono')`, `MoveItems([item], {'trackIndex': new, 'startFrame': item.GetStart()}, False)` for each wanted voice item (same start, link kept), then switch off every original track at track level and leave the new one on. Read back that each moved item kept its record range and source start and that picture is untouched.

When syncing B-cam clips (`V2`) onto a timeline whose `V1` clip occupies both `A1` and `A2` (e.g., OBS `AudioCh: 4` with a silent `-91 dB` track 2), `AppendToTimeline` on `trackIndex: 2` without `"mediaType"` silently returns `[]` because `A2` collides. Split picture (`"mediaType": 1, "trackIndex": 2`) and scratch audio (`"mediaType": 2, "trackIndex": 3`) at the same `"recordFrame"`, then link them with `tl.SetClipsLinked([v_item, a_item], True)` (measured `17/17` on Resolve `21.1.0.14`) and disable `A2`/`A3` if keeping `A1` as the master mix.

After appending, keep the wanted track and switch the others off at track level on the new timeline (`SetTrackEnable('audio', n, False)` with that timeline current, then read back with `GetIsTrackEnabled`). Switching off is reversible and removes nothing; say in the handoff which tracks were switched off. Item-level `SetClipEnabled` also needs the timeline to be current. Linked picture and audio from one append stay linked and have identical record ranges, which a readback should confirm.

## Cutting on measured silence

Transcript word times can lead or lag the audible word. Measured on two files in one project, one led by about five to seven frames and another was aligned, so the offset is per file, not a constant. Therefore:

- Take candidate cut times from the first and last word of each piece, then read the actual levels around them with `scripts/silence_cuts.py` (ffmpeg per-frame RMS, read-only).
- Judge the floor from the file. Recorders with gating drop to about -80 dB (digital silence) between phrases and the speech onset after such a gap can be quiet (about -50 dB). Ungated recorders sit near -55 to -60 dB room tone. A single fixed threshold is not universal.
- Put an in point two to six frames into the quiet before the first word and an out point at the end of the decay after the last word, at or after the frame where the level has fallen to the floor. Keep a final consonant: a word that ends in a soft fricative can decay below -55 dB while still audible, so prefer one or two frames more tail over clipping it.
- Energy shows where sound starts and stops. It cannot show that a word is whole or what it is. Record that the cuts have not been listened to.

## Where the picture comes from when originals are offline

An offline original with a linked proxy still plays in Resolve. For checks outside Resolve, read the `Proxy Media Path` clip property and extract frames with ffmpeg at source seconds from the proxy start. Confirm the burn-in timecode and that the same person is on camera at both ends of each piece. A contact sheet of the first and last frame of every piece is cheap and enough for that check.

## Planning before building

When the user asks for a plan, not a build, deliver a plan file and make no timeline or project writes. It should contain: the editorial job in one sentence; an ordered table of beats with source clip, linked audio file, time range in the time base stated, duration and the exact words; where each piece's meaning depends on an earlier bite (a pronoun or "this" with no antecedent); swap-in options with their durations; what the working timeline already uses from the same clips (list its items per source before proposing, so overlaps are known); the source-frame mapping method; and open checks. Estimate durations from first word to the end of the last word including the pauses actually present and say which long pauses could be tightened and which would be a jump cut inside a sentence. Record the plan location in the project handoff so a fresh session can execute it when the user says go.

## Do not stall on one missing item

If one requested element cannot be found after a bounded search (for example one shot among five), build the rest, mark the stand-in or gap plainly and report what was and was not found. Do not hold finished work waiting for the missing item.

## Bound waveform search from a sync anchor

Once one camera/recorder pair or recorder run is anchored, project the recorder start and end into the camera clock using the offset from the same event on both sources. Work backward and forward from the anchor. Keep only clips whose recorded spans overlap that window, with padding for timestamp precision and measured drift. Use a separate anchor after a clock reset or discontinuity.

Run sliding waveform or envelope normalized cross-correlation (NCC) only against the overlapping range. Check the strongest match against competing peaks and confirm it at more than one position when the clip allows. Widen the window or seek a new anchor when the match is ambiguous. Avoid a shoot-wide scan when the recorder window already bounds the search.
