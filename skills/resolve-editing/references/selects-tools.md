# Dialogue search, selects and audit tools (`resolve-tool`)

One command for "every take of this line" work and for checks around a cut. It is an iteration: use it, note what slows you down, and change it through the same review (read the SDK, test read-only first, say what was not run). Code is in `scripts/resolve_*.py` here, helpers in `scripts/resolve_lib.py`. Run `resolve-tool <command> -h` for options; `resolve-tool` lives in the bundle's bin folder (the installer prints where).

| Command | What it does | Writes? |
|---|---|---|
| `resolve-tool index` | Caches native transcripts in `~/.resolving-door/cache/resolve_dialogue_<project>_v2.db` (override with `RESOLVE_TOOL_CACHE`); redoes only changed transcripts; `--coverage` shows what has no transcript | cache only |
| `resolve-tool search "words in order" [--all-media] [--ext r3d mxf]` | Exact phrase, instant, with source TC and clip-relative frames; may cross a segment break if words are under 1 s apart | no |
| `resolve-tool stringout "phrase" --timeline NEW --mic-track N --speaker NAME [--bin PATH] --dry-run` | Every take of a line on a new timeline with handles, markers, the speaker's mic enabled, 3 frame fades | new timeline |
| `resolve-tool view --timeline T --frames 0 100 --contact-sheet` | Labelled contact sheet or a single frame via `ExportFrame`; any timeline; no viewer jump | files in a temp folder |
| `resolve-tool audio --timeline OPEN [--tracks 3] [--target-lufs -24] [--apply]` | Loudness and true-peak audit of the OPEN timeline; plan; optional flat clip gain | only with `--apply` |
| `resolve-tool lint [--timeline T] [--all] [--json]` | Pre-flight: offline media, V1 gaps, frame-rate mix, empty or muted tracks, colour science (concept from dvr, CRED-2) | no |
| `resolve-tool diff --left A --right B` (or `--timeline T --snapshot file.json`, `--save-snapshot file.json`) | Structural diff of two timelines or against a saved snapshot: clips added, removed, shifted, trimmed, markers, gain. Use it as extra proof after a duplicate or recut | only the snapshot file you name |
| `resolve-tool music-cut --audio FILE --target SECONDS [--output /abs.wav] [--strategy seamless\|button\|tail] [--import-to-bin "A/B"]` | SHORTENS a track to length by removing whole matching bars and keeping the composed ending (derived from Apache-2.0 code, CRED-3). To lengthen, use resolve-fairlight `loop_extend.py` | a WAV (default folder `$RESOLVING_DOOR_OUTPUT_DIR/music-cuts/`, else `~/.resolving-door/music-cuts/`; never beside the source); a bin and an item only with `--import-to-bin` |
| `resolve-tool audition` (also `qc`, `audio-qc`) | Audio QC of the open timeline (read-only): stereo phase per source file (first 30 s), click hazards at cuts with no fade, speech intelligibility (STOI, no pass line) and phone-speaker masking against the music under each dialogue line (DMR below -3 dB warns). Dialogue with no music under it is NOT TESTED; clips it cannot read are listed under skipped. Does not measure loudness or true peak, and ignores fades, track volume, EQ and buses. `--tracks` lists the timeline's tracks and roles without reading audio; `--progress` prints progress lines to stderr. Also the Workspace > Scripts > Audio QC menu entry | no |

## Rules
- **Coverage first.** Every search prints "Transcript coverage: N of M footage clips". A line "not found" only means it is not in a transcribed clip. Transcribe the rest (resolve-media-management, in-app transcription) before concluding a take or line is missing.
- **Exact words only.** It is not a paraphrase search. Producer paraphrases and full-sentence boundary checks: [dialogue](dialogue.md). Check the sentence around every hit, and check the take's own sound, before it goes in a cut.
- **Mic track is a fact, not a default.** `--mic-track` and `--speaker` are required. Which channel carries which person differs per take; confirm by listening or by measuring each channel before trusting it.
- **Never deletes.** `stringout` stops if the timeline name exists. Choose a new name; remove old test timelines only with the user's say-so.
- **Timeline switching.** `stringout` (real run) switches the open timeline for about two seconds and restores it, and only with `--ok-to-switch`: tell the editor first. `audio` never switches: the timeline must already be open or it stops.
- **Levelling is a choice.** `-24 LUFS` is not a standard the user set. Per-take levelling removes performance dynamics; on a finished mix a plan (no `--apply`) shows why, for example a plan that asks for +14 dB on a quiet breath. Use `--apply` for selects reviews only, with the user's target.
- Wrap real writes in resolve-core `guard.py snapshot` and `diff` as for any other write.

## Credits and licences
Credits and licences are in `CREDITS.md`, `NOTICE` and `THIRD_PARTY/` at the root of the bundle. `resolve_music_cut.py` is a modified Apache-2.0 derivative: the credit line "Sam Wasserman (wassermanproductions.com)" must appear wherever this ships. Do not claim novelty or speed-ups beyond what CREDITS.md states.

## Test status (Resolve 21.1.2.10, 10 Nov 2026)
- Tested live, read-only or dry-run: `index` (coverage line), `search`, `stringout --dry-run` and its refusals (existing name, missing mic, missing bin, no `--ok-to-switch`), `view` single frame and contact sheet on a timeline that is not open, `stills.py` default route, `audio` refusal on a non-open timeline and a read-only audit and plan on the open timeline, `lint`, `diff` of two timelines, `music-cut` to a temp WAV (beats found, whole bars removed, composed ending kept). `ExportFrame` leaves page and playhead unchanged.
- Audio QC: engine tested on a synthetic timeline (music aligned to the overlap only, no-music lines NOT TESTED, disabled, offline, generator and short clips skipped, multichannel file marked INFO) and read-only on a real open timeline (1 s run). Known gap: audio inside camera containers (R3D, MP4) cannot be read by the audio library, so those clips are listed as skipped. Clicks still over-flag on loud material. The dialogue and music tracks are guessed unless given.
- NOT run since the last hardening: a real `stringout` run (fades, restore of timeline and bin, marker readback), `audio --apply` (first-clip re-measure logic), `music-cut --import-to-bin` (bin restore), `diff --snapshot`, `stills.py --viewer`. Treat those write paths as untested until one real run has been read back.
- Not proven: that `ExportFrame` carries the grade exactly as the Color-page viewer does. Nothing here was listened to; a music seam still needs a listen.
