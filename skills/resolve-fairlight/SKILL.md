---
name: resolve-fairlight
description: Audio in DaVinci Resolve (Fairlight and clip audio). Use for dialogue lanes per speaker, matching a mic or channel to a person, clip levels, music beds (choosing, looping a short track, matching a reference level), ambience and sound effects, voiceover and scratch VO, ducking under dialogue, and checking what actually reaches the output. Read resolve-core first.
---

# Resolve Fairlight (audio)

Read [resolve-core](../resolve-core/SKILL.md) first: its Never list and write checklist apply here. Audio rules: work with clips, timeline and the track mixer; do not inspect or change buses; a waveform, an enabled clip or a channel-map readback does not prove what is audible; nothing is "listened to" unless a person did it.

Copy what worked: when new sound should match a result that already succeeded (a reference timeline's music, ambience or SFX), dump that timeline with `dump_timeline.py` and reuse its structure and levels. Name the record you copied.

## Standard jobs
**A. Lay a music bed**
1. Read the project's music plan (cue map, shortlist) and name the line you follow. Stock files are auditions until approved.
2. Fit the track to the picture length. Too short: `python3 scripts/loop_extend.py <track.mp3> <target seconds> /abs/out.wav` (workspace output; never over the source; check the JSON it prints). Too long: `resolve-tool music-cut --audio <file> --target <seconds> --output /abs/out.wav` (removes whole matching bars, keeps the composed ending; Apache-2.0 derivative, see CREDITS.md; add `--import-to-bin` only with the user's go, it adds a bin and a Media Pool item). Either way the seam needs a listen: report it as not listened.
3. Level by loudness, not by gain number: measure the reference bed and your track (`ffmpeg -i f -af ebur128=peak=true -f null -`), then gain = reference LUFS - track LUFS.
4. `append_audio.py "<timeline>" /abs/out.wav <new track> 0 --to-end --gain <dB> --bin "Music" --track-name "Music · <name>"` (`--dry-run` first).
5. Disable the temp bed it replaces: `disable_item.py "<timeline>" audio <track> --match <temp name>`.
6. `guard.py diff` with `--ignore-audio` for the two tracks you touched. Report: level is flat (no keyframes via API), not listened.

**B. Set a level**: `set_gain.py "<timeline>" <track> <dB> --match <name>`; flat per clip. A level that changes through a clip needs a split into clips (audible step) or Fairlight by hand; say so.

**C. Dialogue per speaker**: identify the mic channel for each person by measuring their lines on each channel (their own channel is 10 to 15 dB stronger), keep lanes per person, use the take's own sound with its picture, keep room tone under cuts so there are no holes. See [audio](references/audio.md) and the dialogue reference in resolve-editing.

**D. Ambience and SFX**: named tracks (for example "Ambience · Porch Bed", "SFX · Chickens"); a sound follows the picture it belongs to; levels come from the reference dump.

**E. Check the output**: correlation or loudness against the source shows presence, not intelligibility or balance. Say not listened.

**F. Loudness audit**: the timeline must already be open. `resolve-tool audio --timeline "<open>" --tracks N` is read-only (EBU R128 integrated and true peak per clip; NOT MEASURED means no reading, not quiet). Add `--target-lufs X` for a plan. `--apply` writes flat clip gain and needs the user's target and explicit tracks; it flattens take dynamics, so use it for selects reviews, not a mix. Details: resolve-editing `references/selects-tools.md`.

**G. Music bed pacing & ducking**:
- **Steady dialogue bed**: Keep the ducked music bed (typically -26 to -28 dB, or -32 to -35 LUFS) continuous and unbroken through the dialogue scene. Never fader-pump or swell music in brief 3-5s pauses between lines (distracts from speech and destabilizes scene pacing).
- **No abutting V-dip fades**: Never place `FadeOut` on the tail of clip 1 and `FadeIn` on the head of clip 2 to change volume—this drops audio to $-\infty$ dB and back, creating an amateurish pothole into silence.
- **Outro swell**: When all dialogue concludes, ramp *upward* from the bed level into the louder outro using a true crossfade (Constant Power / Constant Gain) starting where speech finishes.

## Read when needed
[audio](references/audio.md): routing, leveling by source files, music beds, edit reviews. Script: `scripts/loop_extend.py`.
