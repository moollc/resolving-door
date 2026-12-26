# Dialogue, routing and music

Identify the intended speakers and actual source channels, linked recorder offsets and coverage; compare candidate sources where possible without stacking duplicate microphones. Work with source clips, timeline items and the track mixer; preserve existing mappings unless the task requires an authorized change. Check source channel, clip and track enable, gain and mute/solo as relevant. A multichannel source appended by default can land with only its first embedded channel mapped (verified for an eight-channel source on 21.1.2.10), so read the item mapping after every append and set it deliberately. A visible waveform, enabled clip or matching channel-map readback does not by itself prove audible output; one Resolve configuration output the first embedded channel despite a different per-item map. Where authorized, compare actual output with physical source channels and use a verified non-destructive source-audio alternative if needed. Read back changes on the applicable Resolve page and avoid claiming a cause from levels or API success alone.

Do not inspect, diagnose, reassign, create, reset or otherwise alter buses as a routine part of editorial or audio work. Bus and output setup belong to a separate setup task. If the user specifically asks to repair a broken setup or a bus mistake, that instruction authorizes the necessary scoped diagnosis and repair: capture the current state, make only the needed changes and verify the result. A multi-speaker arrangement by itself is not authorization. Never undo a user-prohibited change or invent an additional approval gate after explicit authorization.

Use actual output or bounded authorized isolation checks to verify each intended voice, music and VO reaches the mix. Preserve the pretest track states, marks and playhead; restore only if user activity has not changed them. Correlation and loudness can support source presence but do not prove subjective intelligibility, a good mix or mic quality. Avoid clipped word tails and forced VO overlap; examine actual timing and allow natural pauses. If a user is actively working, do not seize focus for routing dialogs.

Choose music by actual sound and narrative function rather than filename, tempo detection or a flattened composite alone. Consider opening, dialogue clearance, bridges, transitions and ending; keep cues, handles and mix editable when practical. Treat AI voices and temporary music as provisional until user acceptance and relevant permissions. Full human listening remains necessary for subjective pacing, pronunciation and balance.

A new synthetic voice that must match an accepted line follows the skill rule for copying a result that already succeeded: open the request that produced that line and reuse it. Do not invent a different provider, voice, or procedure in its place.

When reordering dialogue, audit existing music across the resulting joins: unrelated source sections can become adjacent and continuous beds can turn into holes or abrupt cue changes. Where a suitable existing cue has verified contiguous source handles, an extension with its established gain and appropriate fades may preserve continuity; retain editable original material and verify source adjacency and placement. Do not assume every silent interval requires music, repeat a cue indiscriminately, or claim automatic fades solve musical timing. Identify unresolved gaps, cue changes and balance for actual listening and recheck music and markers when later clips are rippled.

For edit reviews, inspect audio clip start and end positions against visible picture cuts and, where accessible without interrupting the user, capture the timeline waveforms. Identify J-cuts, L-cuts, overlaps and pauses in context. Track placement and waveform shape show arrangement, not whether the join sounds natural or whether the signal is audible; check actual playback or output when authorized.

## Documentary location sound

### Storytelling through sound

- At each new voice, play the preceding line through the incoming person's first complete contribution. Check the first and final syllables on the active mic. Listen for leftover greetings, repeated conjunctions, clipped breaths or a fragment of the next sentence. Where transcripts disagree, re-transcribe a short disputed passage with context and check it against the recording. A quiet waveform helps locate a seam but cannot identify a word.
- After reordering a process, move the matching sounds with the action. Check that preparation, footsteps, tools and location changes happen in the right order. Check the tail after the last word through the next scene for unintended silence or repeated ambience. Distinguish continuous clip coverage from audible sound.

- For each scene, note what the audience should hear first, what changes and which sound carries us out. Decide where the listener stands. A distant game, a passing vehicle and a tool at work close by occupy different distances. Use those changes to reveal place. Check that a sound from the next location does not imply an event in the current one.
- Build the spoken exchange first. Listen without picture or music for a missing introduction, a repeated start, a clipped consonant, a change of room or a line that answers a question the audience never heard. Fix meaning and phrasing before reaching for dynamics. Keep breaths that carry emotion and use matching room tone for necessary joins.
- Give a significant action, pause or reaction time to register. Mark music entry, change, release and intentional silence against the dramatic turn. While scoring is pending, log cue intent and leave space for the real sound. Compare with music muted to expose dialogue or continuity problems.
- Check the complete mix on the intended listening device at a fixed realistic level. Can the listener follow the quietest words and tell when the setting changes? Check cue attacks and tails with adjacent scenes, including parent transitions. Report listening separately from meter readings and structural checks.

### Location recording and placement

1. For each new setup audition the available channels at the selected words. Match the speaker, check for crew talk, wind and clipping, then verify the placed channel and listen across the edit. The first isolated track may carry a different conversation. A quiet camera track may be silent on a slow-motion take. Check the selected range for gain decisions and inspect the full mix separately.
2. Describe the space from what was recorded there. Distinguish foreground action, distant activity and the underlying air. Check the actual transition from road to field, workshop or running water. Audition source handles for usable ambience and reject crew prompts, loud cues and recognisable repeated events. A quiet pause in an interview may still contain another voice.
3. For documentary work, use original production recordings for incidental people. Avoid generated voices and stock crowds. Keep rural scenes free of added speech unless the actual recorded activity belongs there. If no clean source exists, flag the missing sound and use clean room tone or leave space.
4. For a handoff give the chapter and master positions, source path, source frame rate, in and exclusive out, channel numbering convention, intended layer, gain, fades and what was heard. Keep original media editable. One person applies changes to the live timeline while others can audition sources offline.
5. For movement across chapter cuts, check the first audible attack against picture. Inspect any silence or slow rise inside the effect. When the master owns the transition, place the bridge there and check for duplicate sound in the child. Keep local details with their shots. Listen from before the outgoing cut through the first incoming words.
6. After timing changes, check enabled parent and child audio together. A nested item can span silence. A child can intentionally leave room for a parent effect. Confirm there is audible coverage where intended and that the same bed is not doubled. Check adjacent chapters for repeated textures and conspicuous loops. Report source auditions, timeline coverage and mixed playback separately.

## Non-Destructive Source Dialogue Leveling & Peak Measurement

Resolve's Python API does not expose waveform sample data or loudness measurement methods. Do not render or bounce the timeline to measure levels. Measure directly from the original source files on disk:

1. **Pre-Append Channel Mapping (Multichannel `.R3D` / Camera Clips):**
   Before calling `AppendToTimeline` with `mediaType: 2`, inspect `mpi.GetAudioMapping()`. Multichannel `.R3D` clips often default to `1:[1], 2:[2], 3:[3], 4:[4]`, which places camera scratch Channel 1 on the target track and spills tracks 2-4 across adjacent tracks. Call `mpi.SetAudioMapping(json.dumps({"track_mapping": {"1": {"channel_idx": [ch, ch], "mute": False, "type": "stereo"}}}))` *before* appending (verify which channel carries each speaker, e.g., Channel 3 vs Channel 4).
2. **Source Span Identification:**
   For each timeline item, read the clip duration, FPS and source boundaries:
   `s = it.GetSourceStartFrame()`, `e = it.GetSourceEndFrame()`, `t0 = s / fps`, `dur = (e - s) / fps` (or `lo = it.GetLeftOffset()` for audio items).
3. **Channel Mapping & Source Paths:**
   Inspect `mpi.GetAudioMapping()` (and `Proxy Media Path` when measuring `.R3D` audio via proxy `.mov` streams). Resolve maps embedded audio channels `1` through `embedded_audio_channels` and linked audio files (`linked_audio`) to subsequent channel indices.
4. **Loudness & True Peak Measurement:**
   Execute a zero-render audio pass directly on the source media (or proxy `.mov` stream `-map 0:a:<idx>`) on disk using `ffmpeg`:
   ```bash
   ffmpeg -nostdin -ss <t0> -t <dur> -i <source_path> -af ebur128=peak=true -f null -
   ```
   When measuring many clips from the same source file, batch or reuse one `ffmpeg` pass per source file where practical to avoid per-clip subprocess overhead. Use `scripts/level_dialogue.py` to automate track-wide LUFS leveling.
5. **Gain Calculation & Speaker Take Smoothing:**
   Target a consistent dialogue LUFS matching any existing reference VO (e.g., `-22.0 LUFS` for end-card VO, or `-1.0` to `-2.0 dBFS` true-peak ceiling) and cap maximum boost (e.g., `+18.0 dB`) so quiet pauses do not pump room noise:
   `gain = min(MAX_GAIN, target_lufs - measured_lufs)` clamped by `MAX_PEAK - measured_peak`.
   Continuous cuts from the same speaker take or interview scene should share consistent loudness. Tiny cutaways (<12 frames) take the neighboring speaker gain.
6. **Timeline Property Application:**
   Apply non-destructively directly to the timeline item in the same pass: `it.SetProperty('AudioVolume', round(gain, 2))`.
7. **Timeline Visual Capture:**
   Only when the user is not working: `screencapture -x <path>.png` captures whatever is in front and the capture shows the timeline only if Resolve is already frontmost. Do not run `osascript ... activate` on Resolve: that takes focus from the user. If Resolve is not in front, say the waveform view was not captured and rely on item readback.
8. **Project Saving:**
   Save via `resolve.GetProjectManager().SaveProject()`. (Do not call `proj.Save()`, which is unavailable on the project instance). Always release the writer claim in `EDITORS.md` when done.

## Music beds (tested on a test project)
- Start from the project's music plan (cue map and shortlist) and name the line you followed. Stock files in the project folder are auditions until the owners approve the track and licence.
- A track shorter than the picture: `scripts/loop_extend.py track.mp3 <target seconds> out.wav`. It finds the loop length (whole bars), puts the seam at a quiet moment that is also quiet one loop earlier and crossfades 50 ms. The output goes in the workspace; the source is never touched. [measured: 81.8 s track to 102.9 s, loop 21.10 s = 8 bars at about 91 BPM, seam 58.25 s, no spike in the 20 ms RMS around the seam.] This checks the waveform only: a person must listen to the seam. Do not time-stretch a track to fit.
- Level by loudness, not by gain number. Measure the source (`ffmpeg -i f -af ebur128=peak=true -f null -`) and compute LUFS + clip gain for the reference bed. [measured: Reference bed -16.4 LUFS at -4.7 dB = about -21 LUFS under dialogue; a -11.5 LUFS track needed -9.6 dB for the same bed.] Then judge against the actual dialogue; levels alone do not prove the mix.
- Place on a new named music track with `AppendToTimeline` (`endFrame` is exclusive), set `AudioVolume`, read back start, end and gain, save. Disable, never delete, the temp bed it replaces.
- **Pre-lay acoustic & waveform check:** Before calling `AppendToTimeline` on any generated or stock cue, run `volumedetect`, `ebur128=peak=true`, `librosa` beat/tempo tracking and a `250ms` sliding RMS scan plus visual waveform plot inspection. Verify actual BPM matches the scene brief, `first_sound` / `first_beat` timing (no silent intros), zero unintended interior dropouts (`> 14 dB` below median or `< -42 dBFS`) and expected section RMS movement (confirm credits swells do not invert). Note that an ElevenLabs key limited to music returns `HTTP 401` on `GET /v1/user/subscription` while `POST /v1/music` works; avoid `wide silence` or silent-intro phrasing in `composition_plan` prompts and separate quiet closing segments from loud credits swells.
- Shape to the cue map: pull back at conflict, lift at transitions and keep a track's natural ring-out for the ending.

## Dialogue Music Bed Pacing & The "V-Dip" Anti-Pattern (Hard Rules)
1. **Never use abutting FadeIn/FadeOut for volume changes:**
   Setting a `FadeOut` on the tail of clip 1 and a `FadeIn` on the head of abutting clip 2 on the same track fades clip 1 to complete silence ($-\infty$ dB) and fades clip 2 up from complete silence. This creates an audible, jarring "V-dip" pothole into silence, NOT a smooth volume transition.
2. **Keep dialogue beds steady and continuous across pauses:**
   Do NOT fader-pump or swell the music during 3-to-5 second pauses between sentences. Speech requires acoustic continuity; swelling music during brief pauses makes the audience think the scene is over and creates an erratic mix. Keep the low bed (e.g. -28 dB) steady and unbroken all the way through the talking scene until all dialogue genuinely concludes.
3. **Transitioning upward at the end (Outro Swell):**
   When dialogue ends and the music swells for the credits or end cards, the transition must ramp *upwards* from the existing bed level into the incoming louder audio using a true crossfade (Constant Power / Constant Gain) starting where the dialogue ends, blending seamlessly without ever dipping to silence.

## Mic and boom lanes with external recorder audio [measured, Resolve 21.1.0.14]
A request like "cleanest mic on A1, boom on A2" went wrong three times before it was right. Do it in this order and show the per-clip table before saying it is done.
1. **Name the sources from the files, then measure them.** A recorder WAV carries its own track names (iXML `TRACK_LIST`, `strings -n 3 file.WAV | grep -E "<NAME>|TRK"`): here `L01` (lav 1), `L02` (lav 2), `BOM` (boom). Once an item is mapped to a recorder channel Resolve renames it `<file> - <track name>`. A name is not proof of signal: `L01` was digital silence (-117 to -121 dBFS) on every file, `L02` existed only on the afternoon file. Measure every channel over the spans the cut actually uses.
2. **Camera XLR channels change from clip to clip.** FX6 ch1 was a hot close mic on some cuts and -104 dBFS on others of the same clip; ch2 was an on-camera shotgun; ch3 and ch4 were the same mono camera mic (waveform correlation 1.0). Never assume one channel number carries one mic across clips. Measure speech level (90th percentile of 50 ms RMS), noise floor (10th percentile) and the signal to noise gap per span (`scripts/audio_lane_lint.py`).
3. **Find which recorder file covers each camera clip by waveform, across ALL recorder files, not only the one Resolve linked.** Two of four clips had no linked recorder audio; one of them had a recorder file (the afternoon file) with a clean lav and a boom. The other was past the end of every recorder file, so it truly has none. Say which clips have no external audio and what substitutes for the boom there.
4. **Timecode is a rough reference when there was no timecode jammer; waveform sync is the final alignment.** Measured: timecode was off by 0.6 s, 1.3 s and 1.3 s on the three recorder files. Use the clock only to know where to look, then link with `MediaPool.AutoSyncAudio([video_clip, audio_clip], {AUDIO_SYNC_MODE: AUDIO_SYNC_WAVEFORM, AUDIO_SYNC_CHANNEL_NUMBER: AUDIO_SYNC_CHANNEL_AUTOMATIC, AUDIO_SYNC_RETAIN_EMBEDDED_AUDIO: True, AUDIO_SYNC_RETAIN_VIDEO_METADATA: True})`. It links one entry per recorder track (channel numbers 5, 6, 7 follow the file's track order) and agreed with a separate envelope correlation to 0.05 s (3.57 s against 3.60 to 3.64 s). Running it on a clip that is already linked changed nothing. Save the item mappings first.
5. **A link made after an item was placed is not heard until the project is closed and reopened.** After `AutoSyncAudio`, items already on the timeline accepted channel numbers 6 and 7 and even renamed themselves, but a render still played the camera channel. After `SaveProject`, `CloseProject`, `LoadProject` the same render was the recorder boom (correlation 1.00). Always render-check after the reload.
6. **Resolve's `linked_audio.offset` is not seconds from the clip start.** On a correctly playing clip it read +4.43 s against a true -60.33 s. Never judge sync from that field. Use `scripts/audio_sync_render_check.py` (renders one lane for one item and finds the audio inside the recorder file, link check within 0.3 s) on EVERY linked item, then `scripts/audio_sync_fine_check.py --dir <render dir>` for the real lag in ms (the one that decides lip sync). A "FAIL" can be the check's own reference: it prints INCONCLUSIVE when the camera-to-recorder match is weak (r under 0.5) and then you compare the render against the recorder directly.
7. **Lane purity.** A lane that plays different mics on different cuts sounds like a mix to the ear ("mixed for some and not for others"). `audio_lane_lint.py` raises MIXED LANE. Choose per clip and tell the user: strict lanes (silent where the source does not exist) or best available and list every substitution.
8. **Level from the right source.** `scripts/level_dialogue.py` reads the camera file's stream for a mapped channel and cannot level items that play a linked recorder channel. For those, measure the recorder file at the synced position with the right channel (`pan=mono|c0=cN`), then `SetProperty('AudioVolume', dB)`. Resolve clamps clip gain at +30 dB (40 reads back 30). A source this quiet (-55 LUFS) cannot reach -23 LUFS with clip gain: say how far short it lands.
9. **Do not mute tracks through the API to test.** `SetTrackEnable(False)` took effect and `SetTrackEnable(True)` later did not (A1 stayed off, readback False, across a project reload; A2 toggles stopped taking effect too), which silently turned the user's mic lane off. Run render checks on a duplicate timeline, or leave track states alone and read items. If a state will not come back, tell the user at once and name the track.
10. **Render tests overwrite the project's render settings** (target folder, custom name, range, format). Read them from the job list before the first test and restore all of them, not only the format and codec.


## Sync proof must be frame accurate
- `audio_sync_render_check.py` matches inside a +-0.3 s window. That is a link check, not lip sync. A user still heard it out of sync after it passed.
- Before saying audio is in sync, run `audio_sync_fine_check.py` on the renders: it reports the real lag in ms against the camera audio. Anything over about 42 ms (1 frame) is reported with its number, not as a pass.
- A timeline item can sit 1 to 1.6 frames late from frame rounding of the source start (clip 23.976 on a 24 timeline). The API cannot slip audio, so report it.
- If the user says sync is wrong and the numbers say otherwise, ask for the timecode where they see it. Do not defend the check.

## Speech Generator and Custom Voice (Resolve 21.1, measured)
- `Project.GenerateSpeech({...})` works for the built-in voices ('Male 1', about 19 s for a short line, WAV under `DaVinci Resolve Media/<project>/Audio Files/SpeechGenerator/`). With `VoiceModel: 'Custom Voice'` and `CustomVoiceFile` it returned None at once, even for a clean 15 s WAV. The dialog route worked: Timeline > AI Tools > Speech Generator, Voice Model > Custom Voice, Load, pick a WAV. A short sample (about 10 to 20 s, one clean speaker) is what the web guides say; 15 s worked. The generated clip is about 3 s of speech for a 55 character line.
- Build the sample from the real recording, not the scratch voice. Check which clips are text-to-speech scratch voices first: on one job two of the voice clips were and the real speaker was in the bin of original recordings. Cut the takes with `ffmpeg -ss/-to`, join with 0.3 s gaps, 48 kHz mono.
- Driving the dialog from a script: the dialog does not expose its controls to accessibility, so read it by capturing only its window region (`screencapture -R x,y,w,h`, never the full screen) and click by coordinates. Check the frontmost app is Resolve before every keystroke (`osascript` key codes go to the front app; they went to Terminal once). Popup list: click did not select, arrow keys plus Return did. Loading a custom voice imports the sample WAV into the current Media Pool folder; the generated clip lands there too (move both to the generated-voice bin with `MoveClips`). `AppendToTimeline` cleared the timeline In/Out marks: restore with `SetMarkInOut(rel_in, rel_out, 'all')` using timeline-relative frames and re-run `guard.py diff`.
- Generated speech is quiet (about -32 LUFS): gain it up and say it is not listened to.
- A stuck popup (a dropdown that ignores `System Events` clicks, keys and Escape and blocks all scripting: `GetCurrentPage()` returns None, imports return nothing) is cleared by a real mouse event: `cliclick c:X,Y` (installed at /opt/homebrew/bin) on the dialog title. The dialog does not open at a fixed position (it moved 31 px): read its bounds from `System Events` every time and compute click points from the capture.
- A custom voice copies words from its sample. A sample built from takes of one line made the generated line repeat the end of it. Check every generation with `MediaPoolItem.TranscribeAudio()` / `GetTranscription()` before placing it. The transcriber can mishear a word even in the original, so judge the other words. Fix without the dialog: cut the extra words out of the WAV with `ffmpeg atrim` + `acrossfade d=0.02`, trying a grid of join points and keeping one the transcript reads correctly (join at the loudness dip, not at the quietest point).

## Project media first, never a re-rendered copy
When the sound already exists in the project, that clip goes on the timeline, trimmed and shaped there. Do not cut a section out, concatenate, level and re-import a new wav.
1. Look first: list the Media Pool clips (camera audio, recorder files, music and SFX bins) and the audio under the timeline's own picture clips. Room tone and natural sound are usually already there.
2. Place the real clip: `append_audio.py "<open timeline>" "<project clip name>" <track> <record_rel> --src-in <frames into the clip> --length-frames <frames> [--channel N]`. Use `--channel` for recorder files where one channel is the mic and another is silent. It reuses the project clip and imports nothing.
3. Several beats or a longer bed: place several trimmed clips on one lane, overlap their ends a few frames and use `SetFades` or a crossfade. Level each clip with clip gain (`set_gain.py`) or `--target-lufs`. Do not render the join.
4. New material is allowed only when the project has no source: a synthetic voice, a library or synthesized effect, new music. Say in the report what was new and why.
5. A render is allowed only when the timeline cannot do it (keyframed speed ramp, looping a clip that is too short, voice isolation). Say which.
The mistake to avoid: cutting camera audio from shots already in the timeline, joining and levelling it, then importing the result as a new file.

## Camera clips play every channel: measure the output

An FX6 clip placed on a track can play all four camera channels together. Setting its gain from channel 1 alone put one line 5 dB over the rest of the scene. Render the section and measure each line in the output, then set the gain. Starting a render moves Resolve to the Deliver page, so put the page, marks and render settings back afterwards.

## Use the synced recorder audio, never a rendered copy
- A camera clip synced in the project already carries the field recorder channels: `GetAudioMapping()` lists them under `linked_audio`, with embedded camera channels first, recorder channels after. Append the camera clip with `mediaType: 2`, keep the item on the recorder channel you need and drop the others. Do not split, render, level or re-import a copy (`-iso1.wav`).
- Why: the copies tested were identical to the recorder channel, so they added nothing and placing them by hand put them up to 65 ms out of sync. The linked audio measured 0.0 ms against the camera on 50 clips.
- Not synced to a recorder file: use the camera channel with the clearest speech, chosen by measurement. Set gain on the clip.
- Before placing camera ambience, measure every channel. Channel 1 was empty (-100 dB) on seven clips and played as silence with no error.
- Do not render to check picture: `Timeline.ExportFrame` stills are enough. Render once per finished chapter, only to measure the mix.

## Location sound: right channel, no voices
- FX6 location clips can have an empty channel 1. Measure each channel and place the one with sound (often channel 2). A clip on the timeline is not proof of sound: measure the output.
- Before using any location sound, find a stretch with no speech (voice detection on the source). Off camera talk can carry swearing and speech recognition is unreliable on faint dialect, so avoid speech instead of trusting a transcript.
- Fill gaps between speakers with low room sound so the chapter never drops to digital silence.

## Voice and music house rule
1. **Voice level:** played voice peaks average -6 to -4 dB. Lift soft speakers with clip gain first, then the Dialogue Leveler (lift soft, output gain). Without a limiter, gain stops where the loudest word nears -1 dB. Report any clip that stays softer.
2. **Voice Isolation at 20** on the dialogue track (`Timeline.SetVoiceIsolationState(track, {'isEnabled': True, 'amount': 20})`). Go higher only on the clip that needs it (camera mic, no recorder take), with the clip properties.
3. **Music:** split the piece on the timeline and dissolve between the loud and low parts, or keyframe the dip. Low under speech, up in the pauses and end on the music's own ending.
4. **Never render a pre-levelled music, voice or ambience file.** The timeline is non-destructive, so the level stays editable there.
5. **Hiss is not ambience.** A rendered file under several scenes played as static. Replace such a file with the camera's own sound from a voice-free stretch at that place. Check the spectrum: even energy across all frequencies is hiss.
6. **Voices are mono and centred.** Bring each person's voice in as one mono source channel, never a stereo pair with two mics split left and right. Check `GetSourceAudioChannelMapping()`: `mono[n]`, or the same channel on both sides, is centred.
7. **Read waveforms from the source file, not a render.** Do not render the timeline to check a trim or a word. Read the linked recorder file at the clip's source time. The F6 recorder WAV is one stereo stream: L01 is the left channel, L02 the right. Test renders only when the editor says so.

## Birds come and go, they never loop
- A stock bird file sounded fake to the editor at once. It restarted from the same frame four times, called nearly nonstop and had no air underneath (almost nothing below 1 kHz).
- Before using a library ambience, list its calls second by second and check for a real bed under them. If it is only calls, use it as an accent, never as the ambience.
- Build the place from the camera's own voice-free air near -44 dB. Then add a few bird visits of about 4 seconds, each from a different part of the file, using faint calls that trail off. Put them in speech pauses or on a picture that suits them.
- Leave long stretches with no birds. Never start two pieces at the same source frame when the sound is recognisable.

## Before you report sync or lanes
- Measure every channel over the parts the cut uses. A track name does not prove there is signal and a channel can be live on one clip and silent on the next.
- Save, close and reopen the project after linking. Clips already on the timeline keep playing the camera sound until then.
- When the user hears a problem and the numbers look fine, ask for the timecode and look there.
- `audio_sync_render_check.py` changes the project's render settings. Read them first and put them back.
