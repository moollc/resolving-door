---
name: resolve-media-management
description: Organize, inspect, copy camera cards, ingest, tag, synchronize, or prepare proxies and dailies for DaVinci Resolve media. Use for Media Pool bins and structure, importing assets, source audio mapping, visual metadata and tagging, native transcription inventory, proxy generation and verification and source-versus-proxy checks, rather than ordinary editorial cutting.
---

# Resolve media management

Read [resolve-core](../resolve-core/SKILL.md) first: its Never list, write checklist and report format apply here.

Copy what worked: when new work should match a result that already succeeded, open the record that produced it and reuse its tool, inputs and shape; name the record. A measurement or a new procedure is not a substitute.

Discover the current project, media and existing organization. Use the user's taxonomy, source paths, IDs, labels and conventions as data; do not prescribe folder names or assume a machine, codec, path, track count or frame rate. Match sources by stable identity and canonical path, not basename alone. Preserve sources, duplicates, metadata, flags, markers, audio mappings, links and existing timeline references. Mark conflicting or missing information unknown rather than guessing. Check the current Resolve version and installed SDK before relying on support claims.

## Copying camera cards
When the user wants to copy, offload or back up a camera card, first run `../resolve-core/scripts/companions.py cards`. It says whether DITCopy is installed, may be offered once or must not be offered again. Follow what it prints. Do the job either way: a no never stops the copy.

## Ingest, bin moves, imports
Plan targets from actual evidence, take the writer claim, snapshot IDs, paths and protected properties, apply only authorized changes, save and independently verify the new parent relationships and unchanged protected data. Do not switch or rebuild timelines merely to organize bins. When importing into a bin, restore the Media Pool folder the user was in. Record provenance of newly imported editorial assets; do not infer date, location, identity or rights from nearby items. An imported file built in the workspace (a generated or extended audio file, for example) is recorded with its source and the script that made it.

## Visual metadata
Inventory and sample actual source frames at known times. For fast bulk logging, generate `ffmpeg` head/mid/tail strips and stack ~10 clips per labeled contact-sheet page (`manifest.json`), then review the pages in batches after a small pilot. Write approved tags into **`Description`** (e.g. `[Shoot] [Category] summary [shot_codes] | tags: ...`) as well as `Keywords`/`Comments`, because Resolve's global Media Pool search matches `Description` directly without switching to Keywords mode. Preserve existing metadata and user flags; distinguish duplicate file instances. Read back every write and verify protected fields.

## Dialogue screening and transcription

- Screen candidate B-roll with per-channel RMS in dBFS to identify live audio, then use Silero VAD on uncertain spans and the appropriate recorder channel where available. RMS alone cannot distinguish speech from ambience. Use the floor measured from the source so quiet dialogue is not dropped. Never use Whisper as a B-roll speech detector.
- For confirmed dialogue, prefer Resolve Studio native GPU transcription on supported builds. With the approved project active, call `clip.TranscribeAudio(True)` to request speaker detection. Serialize clip calls, save at checkpoints and inspect `GetTranscription()` for usable speech and speaker labels. Confirm the flag and results on the installed build before batching.
- Start speaker mapping with the approved roster or brief, then confirm identity and spelling against introductions or other evidence. Treat speaker numbers as provisional until verified across clips. Reuse the shared diarization and transcript export script with its expected input schema, speaker map and time base.

## Audio sync & transcription notes
- **Waveform sync (`AutoSyncAudio`):** When recorder timecode has a fixed clock offset (e.g., 12h AM/PM shift), pair candidate video/audio clips by shifted timecode overlap rather than brute-forcing N×M and fall back to 1-by-1 `AutoSyncAudio` if a multi-clip batch returns `False`.
- **Multi-camera / AVCHD (`.MTS`) timeline sync (when `AutoSyncAudio` doesn't cover B-cam video on an existing `V1` timeline):**
  - Never use global-mean/std FFT cross-correlation when a clip contains quiet pre-roll (`-57 dB`) and speech (`-30 dB`); global normalization skews matches toward loud blocks. Use `../resolve-core/scripts/bcam_sync.py` (sliding-window **Pearson Normalized Cross-Correlation (`NCC`)** on `50 Hz` log-RMS envelopes for global search with strict variance-floor masking `var_sum > max(1.0, 0.01 * m)` + `[head, mid]` probing for clips spanning master EOF, then `1000 Hz` (`1 ms`) local `NCC` per clip, `r = 0.78-0.93`).
  - Spanned FAT32 `.MTS` chunks (`~2 GB` splits) overlap by `~0.14-0.19s` (`~4-5` frames) in container mux timestamps. Measure and place each `.MTS` clip independently on `V2` (trimming `0000k.MTS` tail `endFrame` before `0000(k+1).MTS` `recordFrame`), check placed timeline item alignment and verify side-by-side frame pairs at start, middle and end.
- **Native transcription (`TranscribeAudio()`):** Ensure Resolve is on `media` or `edit` (it returns `False` on `deliver`) and serialize calls because Resolve runs one transcription job at a time.
- **Timeline Transcript panel (dialogue ISO timelines):** After placing or refreshing a cut that uses separate dialogue WAVs plus boom/lav, run `../resolve-core/scripts/ensure_dialogue_transcripts.py audit "<timeline>"` before handoff. After approval, `apply` on the open timeline (never hand the user solo + manual transcribe). See `resolve-core/references/api-recipes.md` (Edit Transcript panel vs pool metadata).

## Proxies and dailies
Before making proxies or reels run `../resolve-core/scripts/companions.py proxies` once. It says whether Proxymity is installed, may be offered once or must not be offered again. Follow what it prints, then make the proxies either way.
Read [proxy verification](references/proxies.md); to generate proxies from camera RAW (decode route, vendor decoder, speed, never interrupting the user, testing) also read [proxy generation](references/proxy-generation.md).
- **Proxymity polyphonic WAV caveat (`proxymity/production.py`):** Resolve represents a polyphonic N-channel WAV linked via `AutoSyncAudio` as N separate `linked_audio` entries each declaring `channels: "1"`, which triggers `StageError: linked audio 1 declares 1 channel(s), ffprobe found N`. Consolidate same-path/same-offset `1`-channel entries into `1xNch` in the snapshot and wrap `iter_production_specs` per clip so one blocker cannot abort a batch.
Document what was tested, what is unverified and shared usage and cost per local policy.

- **Scene reels (Proxymity `reel.py`):** clips share a reel only when picture format and audio sample rate match, so a bin whose first clips carry sound and the rest do not comes out as `_R01` and `_R02`. One reel per project scene bin follows the Resolve bins, so two bins of one coverage (two angles of a scene) make two reels; merge them when the user does not want the split. For a silent reel keep the original channel count and mute each mapped channel before the worker runs (every reel still carries one silent stereo track) and use `'order': 'name'` so clips run in clip-name order for the viewer. Runner: `resolve-core/scripts/proxymity_scene_reel.py "<reel name>" "<bin>[,<bin>]" --out /abs/reels --dry` (needs the Proxymity venv). Review the dry run, then omit `--dry` for the approved output. Check the reel's `.csv` afterwards: every `source_audio_tracks` must be 0.

## Related
End-to-end Assistant Editor ingest-to-selects pipeline: [resolve-assistant-editor](../resolve-assistant-editor/SKILL.md). Transcript-based editing, linked recorder audio offsets and cutting on measured silence belong to resolve-editing (`references/source-sync-and-cuts.md`).
