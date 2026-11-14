# Dialogue, routing and music

Identify the intended speakers and actual source channels, linked recorder offsets and coverage; compare candidate sources where possible without stacking duplicate microphones. Work with source clips, timeline items and the track mixer; preserve existing mappings unless the task requires an authorized change. Check source channel, clip and track enable, gain and mute/solo as relevant. A multichannel source appended by default can land with only its first embedded channel mapped (verified for an eight-channel source on 21.1.2.10), so read the item mapping after every append and set it deliberately. A visible waveform, enabled clip or matching channel-map readback does not by itself prove audible output; one Resolve configuration output the first embedded channel despite a different per-item map. Where authorized, compare actual output with physical source channels and use a verified non-destructive source-audio alternative if needed. Read back changes on the applicable Resolve page, and avoid claiming a cause from levels or API success alone.

Do not inspect, diagnose, reassign, create, reset or otherwise alter buses as a routine part of editorial or audio work. Bus and output setup belong to a separate setup task. If the user specifically asks to repair a broken setup or a bus mistake, that instruction authorizes the necessary scoped diagnosis and repair: capture the current state, make only the needed changes and verify the result. A multi-speaker arrangement by itself is not authorization. Never undo a user-prohibited change or invent an additional approval gate after explicit authorization.

Use actual output or bounded authorized isolation checks to verify each intended voice, music and VO reaches the mix. Preserve the pretest track states, marks and playhead; restore only if user activity has not changed them. Correlation and loudness can support source presence but do not prove subjective intelligibility, a good mix or mic quality. Avoid clipped word tails and forced VO overlap; examine actual timing and allow natural pauses. If a user is actively working, do not seize focus for routing dialogs.

Choose music by actual sound and narrative function rather than filename, tempo detection or a flattened composite alone. Consider opening, dialogue clearance, bridges, transitions and ending; keep cues, handles and mix editable when practical. Treat AI voices and temporary music as provisional until user acceptance and relevant permissions. Full human listening remains necessary for subjective pacing, pronunciation and balance.

A new synthetic voice that must match an accepted line follows the skill rule for copying a result that already succeeded: open the request that produced that line and reuse it. Do not invent a different provider, voice, or procedure in its place.

When reordering dialogue, audit existing music across the resulting joins: unrelated source sections can become adjacent and continuous beds can turn into holes or abrupt cue changes. Where a suitable existing cue has verified contiguous source handles, an extension with its established gain and appropriate fades may preserve continuity; retain editable original material and verify source adjacency and placement. Do not assume every silent interval requires music, repeat a cue indiscriminately, or claim automatic fades solve musical timing. Identify unresolved gaps, cue changes and balance for actual listening, and recheck music and markers when later clips are rippled.

For edit reviews, inspect audio clip start and end positions against visible picture cuts and, where accessible without interrupting the user, capture the timeline waveforms. Identify J-cuts, L-cuts, overlaps and pauses in context. Track placement and waveform shape show arrangement, not whether the join sounds natural or whether the signal is audible; check actual playback or output when authorized.

## Non-Destructive Source Dialogue Leveling & Peak Measurement

Resolve's Python API does not expose waveform sample data or loudness measurement methods. Do not render or bounce the timeline to measure levels. Measure directly from the original source files on disk:

1. **Source Span Identification:**
   For each timeline item, read the clip duration, FPS, and source boundaries:
   `s = it.GetSourceStartFrame()`, `e = it.GetSourceEndFrame()`, `t0 = s / fps`, `dur = (e - s) / fps`.
2. **Channel Mapping & Source Paths:**
   Inspect `it.GetSourceAudioChannelMapping()`. Resolve maps embedded audio channels `1` through `embedded_audio_channels`, and linked audio files (`linked_audio`) to subsequent channel indices (`embedded_audio_channels + 1`, etc.). For camera scratch (e.g. RED proxies), map directly to proxy audio streams.
3. **Instantaneous True Peak Measurement:**
   Execute a zero-render audio pass directly on the source media on disk using `ffmpeg`:
   ```bash
   ffmpeg -v info -ss <t0> -t <dur> -i <source_path> -map 0:<stream> -af volumedetect -f null -
   ```
   *(Note: `-v info` is required; `-v error` suppresses the `max_volume` metric emitted by `volumedetect`.)*
4. **Gain Calculation & Speaker Take Smoothing:**
   Calculate target adjustment to achieve broadcast true peak target (`-1.0 dBFS`):
   `gain = round(-1.0 - source_peak, 2)`.
   Continuous cuts from the same speaker take or interview scene must share a unified gain setting to preserve room tone and prevent noise pumping during natural pauses. Tiny cutaways (<12 frames) take the neighboring speaker gain.
5. **Timeline Property Application:**
   Apply non-destructively directly to the timeline item: `it.SetProperty('AudioVolume', gain)`.
6. **Timeline Visual Capture:**
   Only when the user is not working: `screencapture -x <path>.png` captures whatever is in front, and the capture shows the timeline only if Resolve is already frontmost. Do not run `osascript ... activate` on Resolve: that takes focus from the user. If Resolve is not in front, say the waveform view was not captured and rely on item readback.
7. **Project Saving:**
   Save via `resolve.GetProjectManager().SaveProject()`. (Do not call `proj.Save()`, which is unavailable on the project instance). If the project uses editor claims, release yours when done.

## Music beds (tested on a real project, 9 Nov 2026)
- Start from the project's music plan (cue map and shortlist) and name the line you followed. Stock files in the project folder are auditions until the owners approve the track and licence.
- A track shorter than the picture: `scripts/loop_extend.py track.mp3 <target seconds> out.wav`. It finds the loop length (whole bars), puts the seam at a quiet moment that is also quiet one loop earlier, and crossfades 50 ms. The output goes in the workspace; the source is never touched. [measured: 81.8 s track to 102.9 s, loop 21.10 s = 8 bars at about 91 BPM, seam 58.25 s, no spike in the 20 ms RMS around the seam.] This checks the waveform only: a person must listen to the seam. Do not time-stretch a track to fit.
- Level by loudness, not by gain number. Measure the source (`ffmpeg -i f -af ebur128=peak=true -f null -`) and compute LUFS + clip gain for the reference bed. [measured: a reference bed -16.4 LUFS at -4.7 dB = about -21 LUFS under dialogue; a -11.5 LUFS track needed -9.6 dB for the same bed.] Then judge against the actual dialogue; levels alone do not prove the mix.
- Place on a new named music track with `AppendToTimeline` (`endFrame` is exclusive), set `AudioVolume`, read back start, end and gain, save. Disable, never delete, the temp bed it replaces.
- Shaping to the cue map (pull back at the conflict, lift at the end) needs level changes inside a clip. The API has no gain keyframes: split into clips (the step is audible) or use Fairlight by hand. Until then report the bed as flat.
- Keep a track's natural ring-out for the ending; the closing card should not cut the cue off.

## Dialogue Music Bed Pacing & The "V-Dip" Anti-Pattern (Hard Rules)
1. **Never use abutting FadeIn/FadeOut for volume changes:**
   Setting a `FadeOut` on the tail of clip 1 and a `FadeIn` on the head of abutting clip 2 on the same track fades clip 1 to complete silence ($-\infty$ dB) and fades clip 2 up from complete silence. This creates an audible, jarring "V-dip" pothole into silence, NOT a smooth volume transition.
2. **Keep dialogue beds steady and continuous across pauses:**
   Do NOT fader-pump or swell the music during 3-to-5 second pauses between sentences. Speech requires acoustic continuity; swelling music during brief pauses makes the audience think the scene is over and creates an erratic mix. Keep the low bed (e.g. -28 dB) steady and unbroken all the way through the talking scene until all dialogue genuinely concludes.
3. **Transitioning upward at the end (Outro Swell):**
   When dialogue ends and the music swells for the credits or end cards, the transition must ramp *upwards* from the existing bed level into the incoming louder audio using a true crossfade (Constant Power / Constant Gain) starting where the dialogue ends, blending seamlessly without ever dipping to silence.

