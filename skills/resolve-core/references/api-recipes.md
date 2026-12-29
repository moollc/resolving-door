# API recipes: the answers to questions that kept coming back

Resolve Studio 21.1.2.10. Tags: [measured] seen on the real project, [inferred] not proven. Helpers live in `../scripts/resolve_util.py`. Where an older note disagrees with this file, this file wins (it was checked later); say so in the handoff and fix the old note.

## Resolve 21.1.0.14 API Differences vs 21.1.2.10+ [measured]
- Check `resolve.GetVersionString()` before calling newer SDK helpers: on **21.1.0.14**, `Timeline.MoveItems`, `TimelineItem.SetPosition`, `TimelineItem.SetRightOffset` and `Timeline.ExportFrame` are unavailable and return `None` (`TypeError: 'NoneType' object is not callable`).
- **Stills fallback on 21.1.0.14:** pass `--viewer` to `stills.py` (uses `Project.ExportCurrentFrameAsStill` on the Color page; warn/note viewer jump and restore page + playhead).
- **Zero-delete track workarounds on 21.1.0.14:** when placing storyboard/chapter blocks onto an existing timeline without `MoveItems`, disable the old items in place (`item.SetClipEnabled(False)`) and place the clean sequence via `AppendToTimeline` (`trackIndex` + `recordFrame`) on the next higher video track (`V3`/`V4`/`V5`), plus duplicate the timeline first as an immutable backup and restore `SetCurrentTimeline` back to the open target.
- **Exact-duration still cards via `AppendToTimeline`:** PNG/JPG stills imported into the Media Pool report `Frames=1` and `AppendToTimeline` clamps their duration to the project still default (`120` frames = `5s` @ `24 fps`) regardless of `endFrame`. Without `SetRightOffset`, render multi-second hold cards (>5s) cleanly via `ffmpeg -loop 1 -framerate 24 -i card.png -frames:v <N> -c:v libx264 -tune stillimage -crf 16 -pix_fmt yuv420p -r 24 card.mov` (use exact `-frames:v N`, zero 5s splice cuts).
- **Homebrew `ffmpeg` 9.x omits `drawtext`:** system Homebrew builds lack `libfreetype` (`No such filter: 'drawtext'`). Render text slates, storyboard cards, lower-third PNGs and labeled contact sheets via Headless Chrome (`--headless=new --default-background-color=00000000` for transparent overlays) or `PIL` instead.

## Which timeline am I writing to
- Fetch the target by name (`timeline_by_name`). The user can switch timelines in the GUI at any moment.
- [measured] Writes (enable states, locks, marks, inserts, version changes) are refused or read False on a timeline that is not open. `GetIsTrackEnabled` reads False for every track of a non-open timeline. Reads still work: items, gains (`AudioVolume`), node labels, versions.
- `Timeline.DuplicateTimeline(name)` copies items and grades, leaves the source untouched and makes the copy the open timeline. Prove the source is unchanged with `signature()` before and after [measured: 96 items, identical hash].
- A rename is done by duplicating under the new name; do not rename a user's timeline.
- To change a timeline that is not open (enable states, locks): switch to it, write, read back, then restore the user's timeline, marks and playhead. Only when the user's state has not changed meanwhile; details in `source-sync-and-cuts.md`.
- A dynamic API method that returns None is unavailable, not successful. Treat None or False from every write while `GetCurrentPage()` is None as Resolve refusing edits (a dialog in front): stop and ask, do not retry in a loop.

## AppendToTimeline end frame
- [measured, three sessions] `endFrame` is EXCLUSIVE for picture and audio: duration = endFrame - startFrame. A request for 130 frames with inclusive thinking comes out 129; `coverage-insert.md` described the same observation as "inclusive but one short". To place a clip to the end of a 2437 frame timeline, request `endFrame = 2437`.
- The returned list is not the proof; read the track back (see `timeline-assembly.md`, append returns less than it places).
- A new audio track: `AddTrack('audio','stereo')` then `SetTrackName`; append with `trackIndex` and `mediaType: 2`.

## Stills of the program (for judging a grade, a title or a cut)
- [measured, 21.1.2.10] **Default: `Timeline.ExportFrame(offset, {outputType:'file'|'encodedString', filePath, maxDimension, ...})`.** Offset is frames from the timeline start (a cut at 535 differs strongly from 534, not from 532). About 0.3 s per frame, no page change, no playhead move, works on a timeline that is not open, returns `{success,width,height}` (`data` is base64 for `encodedString`). `Timeline.ExportThumbnails` builds a labelled grid. Use `resolve-core/scripts/stills.py` (default route) or `resolve-tool view`. Not proven: that it carries the grade exactly as the Color-page viewer does; to JUDGE A GRADE use the older Color-page route below (`stills.py --viewer`) until a pixel comparison on a graded frame says otherwise. The notes below are that older route.
- [measured] `Project.ExportCurrentFrameAsStill(absolute_path)` works. It is a PROJECT method; an earlier note that it was "not callable" was looking for it on the timeline. A relative path writes into Resolve's working folder and returns False.
- It follows the playhead only on the Color page. On the Edit page the same frame comes back. The first export after switching pages can be stale: export once and discard it.
- It jumps the viewer: tell the editor, use one batch, restore page and playhead in `finally` (`grab_stills`). If the editor switched the viewer to a source clip the stills are raw source frames; compare one frame with a known timeline frame.
- `TimelineItem.ExportFrame(offset_from_item_start, ...)` and `MediaPoolItem.ExportFrame(source_frame, ...)` also exist; the first measured darker than the timeline composite on a multi-track frame, the media pool one is the raw source. Whether any of them is graded is unproven.
- Loudness: `TimelineItem.AnalyzeAudioLevels('EBU R128')` returns `{TruePeak, Integrated}` and returns -100 for both ("not measured") unless the timeline is the OPEN one. Valid standards come from `Timeline.GetNormalizeAudioModes()`. Fades: `TimelineItem.GetFades()` / `SetFades({'FadeIn':n,'FadeOut':n})` in frames; `SetProperty('AudioFadeIn')` does not exist and fails silently. **WARNING:** Never use abutting `FadeOut`/`FadeIn` on adjacent clips on the same track to transition volume levels: a fade-out drops to complete silence ($-\infty$ dB) and fade-in starts from complete silence, creating a jarring "V-dip" pothole into silence, NOT a level transition. To swell out of dialogue at the end, blend upward from the existing bed level using true crossfades (Constant Power) across the cut point where dialogue finishes.

## Moving an item to another track
- `Timeline.MoveItems([item], {'trackIndex': N})` (omit `startFrame` to keep the position). [measured] Moved a title from V5 to V6 with the V1 to V3 and audio signature unchanged.
- It does not ripple and markers do not follow.

## Clip gain
- `item.SetProperty('AudioVolume', dB)` returns True and reads back. [measured] The property name `Volume` returns False.
- Gain is readable on a timeline that is not open, so a reference timeline's mix levels can be dumped read-only (`dump_timeline.py`).
- The API has no gain keyframes or ducking. For a level that changes through a clip, either split into clips (a gain step is audible; cross-fade or use the Fairlight GUI) or say the level is flat for now.

## Marks and playhead
- Insert and append operations clear or move marks and the playhead. Read `GetMarkInOut()` and `GetCurrentTimecode()` first and restore afterwards. `Timeline.ClearMarkInOut('all')` exists on 21.1 and is the restore when there were no marks [measured: a failed insert left stray marks 292-381 until cleared].

## Fusion titles from installed templates
- [measured] `InsertFusionTitleIntoTimeline('<template name>')` lands on the lowest unlocked video track, over the timeline marks. Locking only the tracks below the target works when the target is the lowest free one. On the Promo timeline V5 inserts worked with V1-V4 locked; V6 inserts with V1-V5 locked returned None once V5 held items. Reliable route: insert on the work track, then `MoveItems` up. Each insert returns None without changing anything when it fails; check `signature()` and retry only after fixing the lock state.
- **[measured, Resolve 21.2] Tail-Insert + MoveItems Title Rule (Zero-Ripple):**
  In Resolve 21.2, locking V1 causes `InsertFusionTitleIntoTimeline` to fail immediately and return `False`/`None`. However, leaving V1 unlocked causes an insert on V1 to ripple all existing clips forward by the title's duration, breaking edit sync.
  **The Winning Formula:**
  1. Find timeline end on V1: `v1_end = max(it.GetEnd() for it in tl.GetItemListInTrack('video', 1))`
  2. Set In/Out past the tail: `tl.SetMarkInOut(v1_end - S + 10, v1_end - S + 10 + duration, 'video')`
  3. Call `it = tl.InsertFusionTitleIntoTimeline(template)`. Because it lands beyond existing media, V1 suffers zero ripple.
  4. Move directly to target track and position: `tl.MoveItems([it], {'trackIndex': target_track, 'startFrame': S + start_rel})`
  5. Clear marks: `tl.ClearMarkInOut('all')`
- Set a template's text by its published input names (`macro_inputs`, `set_macro_input`) or directly on the inner tools inside `comp.Lock()` / `comp.Unlock()`; read every value back. Colour channels show as repeated names ('Green 1'), so pick by index.
- Never delete and insert a title in one script (it crashed Resolve). Prefer mutating existing comps in memory (`comp.Lock()` / `SetInput`); when adding new published `InstanceInput`s to a `GroupOperator`, use `gfx_guard.replace_gfx_item_in_place` (which disables and parks the old clip on the backup track). More in `resolve-editing/references/fusion-title-macros.md`.

## Multi-slice Append from Same MediaPoolItem [measured]
- When creating a timeline from multiple sliced ranges of the same source file (`MediaPoolItem`), passing a list `CreateTimelineFromClips(name, [slice1, slice2, slice3])` silently drops slices 2 onwards and only appends the first slice.
- **Fix:** Call `tl = mp.CreateTimelineFromClips(name, [slice1])`, then append remaining slices sequentially:
  ```python
  for s in slices[1:]:
      mp.AppendToTimeline([s])
  ```

## Native Audio Transcription Polling [measured]
- `clip.TranscribeAudio()` triggers DaVinci Resolve Studio native neural audio transcription. Check `getattr(proj, 'GetTranscribeAudioStatus', None)`: in Resolve `21.1.0.14`, `GetTranscribeAudioStatus()` does not exist (`NoneType` not callable) and `clip.TranscribeAudio()` executes synchronously, returning `True` once `clip.GetTranscription()` is populated. (Earlier builds where it is async expose `proj.GetTranscribeAudioStatus()`, NOT `mp.GetTranscribeAudioStatus()`, polling until `{'status': 'Complete'}`).
- **Long multi-audio MP4 stall (`SpeechAnalyzer`):** on ~1h+ OBS MP4s with `AudioCh: 4`, `clip.TranscribeAudio()` can stall at `Failed to improve word timings`. Fallback: extract ONLY the live track (`ffmpeg -map 0:a:0`) into ~20-25m `16 kHz` WAV chunks and run cached `faster-whisper` (`int8`) in parallel.
- **Offline `faster-whisper` PyAV workaround:** In environments where `av.open(..., metadata_errors='ignore')` raises `TypeError`, pipe `16 kHz` `float32` mono PCM directly from `ffmpeg -ac 1 -ar 16000 -f f32le pipe:1` into `np.frombuffer(..., dtype=np.float32)` and pass the array to `WhisperModel('small', compute_type='int8', local_files_only=True).transcribe(arr)` to bypass `av.open` and HuggingFace network checks.
- `clip.GetTranscription()` (on `MediaPoolItem`, not `GetTranscript`) returns `{'language': ..., 'segments': [{'start': 'HH:MM:SS:FF', 'end': 'HH:MM:SS:FF', 'words': [{'start': 'HH:MM:SS:FF', 'end': 'HH:MM:SS:FF', 'text': '...'}]}]}`. Extracted `.wav` clips may have `Start TC = 00:00:00:00` while their transcript `words` carry camera timecodes. Use `dump_timeline.py "<timeline>" /abs/out.json --transcript` to map items.

## Edit Transcript panel vs pool metadata [measured, Documentary-v1, Resolve 21.2.2]
- **`GetTranscription()` on the pool file is not proof the Transcript panel shows it.** On a multi-lane interview cut (Dialogue ISO 1/2, boom, lav), the panel behaves like soloing the lane you care about and transcribing the clip under the playhead. Leaving boom/lav/backup ISO unmuted can hide or block the last speaker even when the dialogue WAV already has hundreds of words in the API.
- **Required before telling the user transcripts are ready on a dialogue timeline:** run `ensure_dialogue_transcripts.py audit "<timeline>"` (maps every dialogue-lane slice and V1 link state). If anything fails, run `apply` on the open timeline (links V1 to dialogue audio, temporarily disables other audio tracks while `TranscribeAudio()` runs, polls `GetTranscribeAudioStatus`, restores track enables, saves). Do not ask the user to solo and transcribe manually.
- **Separate ISO on A1:** transcribe the *assembly WAV* on the dialogue track, not only the camera MXF in the pool. Link picture to that dialogue audio per cut (`SetClipsLinked`) so the panel can follow the same clip the editor hears.

## CreateEmptyTimeline FPS Scaling & OBS Dual-Audio MP4s [measured]
- **`CreateEmptyTimeline` locks project FPS:** Calling `tl.SetSetting('timelineFrameRate', '29.97')` after `CreateEmptyTimeline` when project FPS is `30.0` leaves `timelineFrameRate = 30.0` and rescales appended `29.97` `startFrame`/`endFrame` spans (`5251 -> 5256`). Compute `AddMarker()` frame offsets using `float(tl.GetSetting('timelineFrameRate'))`, never source clip FPS.
- **OBS `AudioCh: 4` (dual stereo streams):** OBS recordings often write active mix on `0:a:0` and a `-91.0 dB` silent bus on `0:a:1`. Always probe every audio stream with `ffmpeg -map 0:a:k -af volumedetect` before transcription or audio stems and verify `tl.GetItemListInTrack('audio', k)` on newly built timelines so silent `A2` items are disabled (`SetClipEnabled(False)`) rather than mixed or exported.
- **`AppendToTimeline(..., trackIndex=2, recordFrame=...)` silent failure when `A2` is occupied:** When `V1`'s source carries `AudioCh: 4` (creating items on both `A1` and `A2`), appending a Cam 2 video+audio clip to `trackIndex: 2` without `"mediaType"` tries to occupy `A2` and silently returns `[]`/fails! Fix: pre-create tracks (`V2`, `A3`), append picture (`"mediaType": 1, "trackIndex": 2`) and audio (`"mediaType": 2, "trackIndex": 3`) separately at `"recordFrame"`, then link them via `tl.SetClipsLinked([v_item, a_item], True)` (measured: `17/17` succeeded on `21.1.0.14`).
- **Exact multi-hour `V2` sync rate on `30.0 fps` timelines:** Compute `tl_rate = v1_item.GetDuration() / real_src_seconds` (measured `29.999979 f/s` across `6h27m`) rather than `29.97` so `29.97 fps` B-cam clips do not drift `~10s` over 3 hours.

## Single-Camera Jump-Cut Punch-in / Virtual Multi-Cam [measured]
- When cutting jump cuts on a single-camera talking head (4K source in 1080p timeline):
  - Punch in 20% on alternating takes/cuts: `TimelineItem.SetProperty('ZoomX', 1.20)`, `SetProperty('ZoomY', 1.20)`.
  - To prevent the subject's forehead or eyes from riding up against the top edge, adjust tilt: `TimelineItem.SetProperty('Tilt', -35.0)` (negative tilt lowers the frame, restoring balanced headroom and eye-line).

## Project Save & Fast Audio Loudness Measurement [measured]
- **`SaveProject()` is on `ProjectManager`, NOT `Project`:** Call `resolve.GetProjectManager().SaveProject()` (`proj.GetProjectManager()` returns `None`).
- **Preserve user In/Out marks before `AppendToTimeline`:** Calling `mp.AppendToTimeline(...)` clears or moves timeline In/Out marks. Always read `tl.GetMarkInOut()` before appending clips if you need the user's marked range.
- **Fast EBU R128 loudness on 4K MP4 clips:** Always pass `-vn` before `-i` (`ffmpeg -vn -i clip.MP4 -af ebur128=peak=true -f null -`) so `ffmpeg` skips decoding 4K video frames (`<0.4s` instead of `15s+`).

## Guard every write
- Before: `signature()` of everything you will not touch, plus marks and playhead. After: the same signature must match. [measured] A single insert once coincided with 14 overlay clips disappearing from V4 and two more moving to V1 and being disabled; the cause was not established (it could have been the editor working at the same time), but only an after-diff could have shown it. Run the diff after every insert, not at the end.
- Whenever the item count changes unexpectedly, stop, report and do not "repair" items you did not create while the editor may be working.

## Markers, music and beats [measured, 21.2.0.6]
- Resolve holds ONE marker per frame: `Timeline.AddMarker(frame, color, name, note, duration, customData)` returns False when the frame already has one. The frame is an offset from the timeline start (0-based), not an absolute frame. Merge same-frame markers before writing; tag every marker with `customData` and remove by it. `guard.py` does not compare timeline markers. Markers are assistant bookkeeping. When a person needs to read what a bite says while editing, put the words in subtitle cues or a text overlay.
- A long Resolve session can keep playing the old sound for a clip whose channel mapping is already right (one interview: the track was the camera mic, the session still played the linked recorder). Quit and reopen the project before replacing or re-extracting audio. Do not treat a stale playback as proof the file is the wrong take.
- Music source range: `TimelineItem.GetLeftOffset()` is the source start in frames at the timeline rate (source seconds = left / fps). Two items of one file where the second's left offset is not the first's end are an edit seam in the music; `beat_markers.py plan` reports how far the beat is off across it.
- For audio analysis use the bundle Python (`@PYTHON@`). `beat_track` is reliable on drums and rhythmic cues and fails on soft strings (it flips between 20 and 120 bpm); for those, fit a steady period and phase to the strongest musical events (CQT flux plus RMS rise) and test it against the same events shifted at random (1.0 = chance, 0.35 or less is convincing).
- ffmpeg: `scale=4:108` (very small width) crashed ffmpeg twice with a malloc heap error; keep scaled analysis frames 16 pixels wide or more.

## Render and glitch diagnosis [measured, 21.2.0.6]
- API renders were unreliable: after the first job, queued jobs failed with "Unable to load project" (GUI renders at the same time worked) and `RenderWithQuickExport` answered "Failed to start render" off the Deliver page and "not supported on the current page" on it; Resolve crashed (new process) shortly after. Do not build a diagnosis on API renders while the user works. Ask the user to render, or use stills.
- `OpenPage` switches the user's page. Do not use it. After a Resolve restart `scriptapp('Resolve')` and `ExportFrame` return None for a few seconds: wait and retry once, do not conclude it crashed.
- `SetRenderSettings` with `MarkIn`/`MarkOut` was followed by timeline in/out marks reading 1440 to 1559. Read `GetMarkInOut()` before any render-range test and restore with `ClearMarkInOut('all')`.
- Fast way to narrow a glitch that is baked into a render (single-frame full-width colour bands): (1) decode the render and flag frames that differ from both neighbours across a full-width run of rows, or diff against a ProRes render of the same range; (2) `Timeline.ExportFrame` those exact frames (about 1 s each, no render, no page change, see `stills.py`) while flipping ONE variable at a time (`Graph.SetNodeEnabled` on the AI Magic Mask node, project setting `perfAutoRenderCacheEnable`, proxy and optimised media), restoring everything in a `finally`; (3) if the stills are clean the fault is in the render or encode path, so compare ProRes and H.264 on 3 to 5 seconds around a flagged frame. The log line "AVF is performing hardware accelerated encode" in `davinci_resolve.log` marks the Apple VideoToolbox H.264 path.
- [measured, 21.2.0.6] Deliver stops with "Full resolution media not found for <clip> at <timecode>" when an original is offline, even with `perfProxyMediaMode` '2' (proxies only when the source is not available) and a real proxy file on disk. Setting the mode to '0', '1' or '2', `perfProxyResolutionRatio` half or quarter and nine guessed render-setting keys changed nothing; no render preset carries it. The only switch is Deliver, Video tab, Advanced Settings, "Use proxy media" (GUI only, not in the API). Fast test of any fix: render 2 seconds across the failing timecode (`SetRenderSettings` MarkIn/MarkOut around it, about 5 s per try; this also sets the timeline in/out marks, so read them first and `ClearMarkInOut('all')` afterwards if they were empty). Count the exposure first: items whose `File Path` does not exist versus items that have a `Proxy Media Path` that does (here 92 of 92 missing had proxies).
- [measured, 21.2.0.6] "Original where it exists, proxy only where it does not" is not a Deliver option: with "Use proxy media" ticked every clip with a linked proxy renders from the proxy (measured: 4096x2160 original vs 1024x540 proxy, edge energy 7.0 vs 12.1). The if/then is made by unlinking the proxy on clips whose original is present (`resolve-core/scripts/proxy_if_missing.py status|apply|restore`, manifest written first, readback, proxy files untouched), leaving the proxy linked only where the original is missing. Verified: the 2 s test across the clip that stopped the render passed to 100% and the unlinked clip rendered from its original. Run `restore` afterwards. Test renders through the API overwrite the project's render TargetDir, CustomName and SelectAllFrames and cannot read them back: read the user's values from the job list (`GetRenderJobList`, an entry that is not yours) BEFORE the first test and put them back after.

## Checks taken from `davinci-resolve-mcp` (ideas, CRED-4)
- **Pre-append timeline-pin guard (`resolve_util.assert_current_timeline` / `safe_append_to_timeline`):** `MediaPool.AppendToTimeline` always writes to whatever timeline is current at the instant it runs. Re-check `GetCurrentTimeline().GetName() == expected_name` right before `AppendToTimeline` (especially in multi-step rebuilds) so concurrent timeline switches never land writes on the wrong timeline.
- **Track index validation (`resolve_util.validate_clip_infos`):** `AppendToTimeline` silently drops `clip_infos` with `trackIndex=0`, `"2"` (string), or `trackIndex > trackCount` onto **track 1** and returns the items as if it succeeded. Always validate `1 <= trackIndex <= GetTrackCount(...)` and `mediaType in (1, 2)` beforehand.
- **`Project.SetSetting` requires strings:** Numeric values like `3840` are silently refused (`False`); always `str(value)`.
- **`SetCDL` requires PascalCase keys:** `NodeIndex`, `Slope`, `Offset`, `Power`, `Saturation`. Lowercase/snake_case keys are ignored and replaced with identity defaults.
- **`SetCurrentTimecode` readback (`resolve_util.set_timecode_verified`):** `SetCurrentTimecode` can return `True` without moving the playhead; read back `GetCurrentTimecode()` and compare by frame number.
- **`TimelineItem.SetPosition` takes a dict:** Use `SetPosition({'startFrame': abs_frame, 'trackType': 'video', 'trackIndex': N})`, not a bare `int` (which returns `False`).
- **Preset exports treat `exportPath` as a folder:** `ExportRenderPreset(name, dir)` and `ExportBurnInPreset(name, dir)` create `<dir>/<name>.xml`.

## Additions from the promo graphics and interview audio work [measured, 21.1.0.14]
- **`TimelineItem.SetSourceAudioChannelMapping(json)`** needs the full wrapper: `{"track_mapping": {"1": {"channel_idx": [N], "mute": false, "type": "mono"}}}`. A bare `{"1": {...}}` is silently ignored. Channel numbers 1 to `embedded_audio_channels` are the camera's; the numbers after them are the linked recorder tracks in file order. Read it back and also read the item name (it becomes `<file> - <track name>`).
- **`AudioVolume` clamps at +30 dB** (set 40, read 30).
- **`MediaPool.AutoSyncAudio(items, settings)`** (settings keys are `resolve.AUDIO_SYNC_MODE`, `AUDIO_SYNC_CHANNEL_NUMBER`, `AUDIO_SYNC_RETAIN_EMBEDDED_AUDIO`, `AUDIO_SYNC_RETAIN_VIDEO_METADATA`) links a recorder file to a camera clip by waveform; items already on timelines need a project close and reopen before they play the new channels. `linked_audio.offset` is not seconds from the clip start; judge sync by a render.
- **`SetTrackEnable(True)` stopped working** after audio-lane render tests: it returns True, the readback stays False, also after reload. `SetTrackEnable(False)` had worked. Do not mute tracks through the API to test.
- **Audio-only renders do not start** (`StartRendering` returns without running, job stays Ready). Render a ProRes 422 Proxy with `ExportVideo` true instead and read the audio from it.
- **ProRes 422 HQ API render after an Audio-Only preset [measured, 21.1.0.14]:** If the project's Deliver page was previously left on `Audio Only`, calling `SetCurrentRenderFormatAndCodec("mov", "ProRes422HQ")` + `SetRenderSettings({"ExportVideo": True, ...})` still renders an **audio-only `.mov` (`0` video streams)** in ~2s while reporting `JobStatus: Complete`. Always call `proj.LoadRenderPreset("ProRes 422 HQ")` BEFORE `SetRenderSettings(...)` and always audit the rendered `.mov` with `ffprobe` to verify both `video` (`prores`) and `audio` (`pcm`) streams exist.
- **ProRes render comes out with sound and no picture [measured, 21.2.2]:** happened twice on the master (53 s, 368 MB, `JobStatus: Complete` and the job list said `Apple ProRes 422` and `IsExportVideo: True`). `SetRenderSettings` had put the codec back to `H264`: `GetCurrentRenderFormatAndCodec()` showed it. Opening the Deliver page first did not help. What worked: `SetCurrentRenderFormatAndCodec('mov','ProRes422')`, then `SetRenderSettings({...})`, then `SetCurrentRenderFormatAndCodec('mov','ProRes422')` AGAIN, then assert that `GetCurrentRenderFormatAndCodec()['codec']` is `ProRes422` before `AddRenderJob()`. Prove it on a 48 frame range before a long render and run `ffprobe` for a `prores` stream after it. A 21 minute HD master takes minutes and about 18 GB, so a fast, small result is a failed one.
- **`run_script` (the MCP runner) limits:** `import os` is refused, scripts are cut at 10 s by default (`timeout` up to 60) and its job runs inside Resolve: a long loop blocks everything.
- **Deadlocks and hangs (Resolve had to be killed and relaunched three times):** `GetInput` over every input of every tool in a Fusion comp, `GetInput(name, time)`, `GetConnectedOutput` in loops and `TimelineItem.ExportFusionComp` each froze Resolve's main thread (`Fusion::Input::GetSourceTagList` waiting on `MsgPort::Wait`). Read named non-image inputs only.
- **A long Resolve session can render Fusion Follower pops wrong** (whole text at full size from frame 0) while the comp reads identical to the reference; a restart fixed it. See `resolve-editing/references/fusion-title-macros.md`.

## Measured (Resolve 21.1): custom timeline size, Pan, stills
- Duplicate then resize: `tl = open.DuplicateTimeline(name)`, then `tl.SetSetting('useCustomSettings','1')`, `'timelineResolutionWidth'`, `'timelineResolutionHeight'` (all strings). Mismatch mapping is `tl.SetSetting('timelineInputResMismatchBehavior', 'scaleToCrop')` (default was `scaleToFit`). Read back with `GetSetting`.
- Item `Pan` is in fit-scale pixels (before the fill enlargement), so `Pan = (0.5 - x_frac) * fit_width`. Read from a timeline that is not open, it comes back scaled by project width / timeline width. Details: resolve-editing `references/vertical-reframe.md`.
- `Timeline.ExportFrame` is absent: use `tl.SetCurrentTimecode(tc)` then `project.ExportCurrentFrameAsStill(path)` on the Edit page (no page switch needed; `stills.py` does this automatically). 30 or more exports exceed the sandboxed `run_script` 10 s limit: run from your own python, or pass `timeout` (max 60) to `run_script_unsafe`.
- zsh does not word-split `$VAR`: pass lists to scripts as arrays (`X=(a=1 b=2); script --x $X`).

## Measured (Resolve 21.1): new project from timelines, deleting clips, colour settings
- Copy timelines into a new project: `tl.Export('/abs/x.drt', resolve.EXPORT_DRT)` (the folder must already exist; run_script cannot make it), `pm.CreateProject(name)` (loads it, the open project is saved and closed), then `mp.ImportTimelineFromFile('/abs/x.drt', {'importSourceClips': True})`. Compare item counts per track with the original afterwards. The source clips come with the timelines.
- `MediaPool.DeleteClips(clips)` on clips that timeline items use orphans those items (25 items lost media). Never filter media pool clips by file type and delete: delete only objects you created and kept a reference to. Repair that worked: rename the damaged timeline, re-import the .drt, delete the damaged copy.
- `pm.LoadProject(name)` opens that project's own last current timeline: set it back with `project.SetCurrentTimeline` before leaving it.
- Colour settings: `colorScienceMode` "davinciYRGBColorManagedv2" for managed, timeline-level SetSetting cannot change it (project wide). See resolve-color `references/red-ipp2.md` for the accepted strings. `Project.GetSetting('colorSpaceTimeline')` and friends read back to prove a write, because failed writes return False without changing anything.

## Trim in place from a Media Pool clip [measured, Resolve 21.2.2.9]
- `MediaPool.AppendToTimeline([{mediaPoolItem, startFrame, endFrame, mediaType: 2, trackIndex, recordFrame}])` on a clip that is already in the project places just that range. `startFrame` and `endFrame` are source frames, `endFrame` is exclusive. No import and no new file.
- Audio lands within one frame of the request (a 24 frame trim read back as 23 frames at source offset 23 on a 23.976 timeline). Check with `GetDuration()` and `GetLeftOffset()` and allow 2 frames.
- Every `AppendToTimeline` clears the timeline in/out marks and moves the playhead. `append_audio.py` now puts both back; your own scripts must.
- Find a clip already in the project by walking `GetRootFolder()` and its sub folders and comparing `GetClipProperty('File Path')` or the name; skip items whose `Type` is Timeline. `ImportMedia` of a path that is already imported makes a second Media Pool clip, so look before importing.
- `Timeline.DeleteClips(items, False)` then `Timeline.DeleteTrack('audio', n)` removes a throwaway test clip and its empty track.

## Calls that look right and are not
- Wrap changes to a Fusion comp in `comp.StartUndo('name')` and `comp.EndUndo(True)`. Without them a change can read back correctly and never render. [measured]
- Before you rely on a call, test `callable(getattr(obj, name, None))`. A missing one gives `'NoneType' object is not callable`.
- A `trackIndex` that is 0, text or above the track count lands on track 1 and still looks like success. `validate_clip_infos` refuses these.
- `CreateTimelineFromClips` with several ranges of one source keeps only the first. Create with the first, then append the rest one at a time. [measured]
- A still image is limited to the project's still length. For a longer card render an exact-length movie. [measured]
- `Project.SetSetting` needs text values: `'3840'`, not `3840`. `ExportRenderPreset` and `ExportBurnInPreset` treat the path as a folder.
- `SetCurrentTimecode` can return True without moving. `set_timecode_verified` reads it back.
- `SetTrackEnable(True)` did not always turn a track back on. Use a duplicate timeline for mute tests. [measured, 21.1.0.14]
- A timeline brought in from a `.drt` file played 3 dB louder and lost its limiter. Measure the level after every import. [measured, 21.1.0.14]
- Files over an hour with several audio streams can stall transcription. Extract the live stream and transcribe it in 20 minute parts. [measured]
