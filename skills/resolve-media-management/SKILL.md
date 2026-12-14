---
name: resolve-media-management
description: Organize, inspect, ingest, tag, synchronize, or prepare proxies and dailies for DaVinci Resolve media. Use for Media Pool bins and structure, importing assets, source audio mapping, visual metadata and tagging, native transcription inventory, proxy generation and verification, and source-versus-proxy checks, rather than ordinary editorial cutting.
---

# Resolve media management

Read [resolve-core](../resolve-core/SKILL.md) first: its Never list, write checklist and report format apply here.

Copy what worked: when new work should match a result that already succeeded, open the record that produced it and reuse its tool, inputs and shape; name the record. A measurement or a new procedure is not a substitute.

Discover the current project, media and existing organization. Use the user's taxonomy, source paths, IDs, labels and conventions as data; do not prescribe folder names or assume a machine, codec, path, track count or frame rate. Match sources by stable identity and canonical path, not basename alone. Preserve sources, duplicates, metadata, flags, markers, audio mappings, links and existing timeline references. Mark conflicting or missing information unknown rather than guessing. Check the current Resolve version and installed SDK before relying on support claims.

## Ingest, bin moves, imports
Plan targets from actual evidence, take the writer claim, snapshot IDs, paths and protected properties, apply only authorized changes, save, and independently verify the new parent relationships and unchanged protected data. Do not switch or rebuild timelines merely to organize bins. When importing into a bin, restore the Media Pool folder the user was in. Record provenance of newly imported editorial assets; do not infer date, location, identity or rights from nearby items. An imported file built in the workspace (a generated or extended audio file, for example) is recorded with its source and the script that made it.

## Visual metadata
Inventory and sample actual source frames at known times. Use sparse contact sheets for discovery and denser inspection for the brief or ambiguous actions; record evidence and uncertainty. A still proves an instant, not the interval. Review proposals, then a single controlled writer adds only approved tags. Preserve existing metadata and user flags; distinguish duplicate file instances. Read back every write and verify protected fields. Existing local metadata writers and project policy come first.

## Dialogue screening and transcription

- Screen candidate B-roll with per-channel RMS in dBFS to identify live audio, then use Silero VAD on uncertain spans and the appropriate recorder channel where available. RMS alone cannot distinguish speech from ambience. Use the floor measured from the source so quiet dialogue is not dropped. Never use Whisper as a B-roll speech detector.
- For confirmed dialogue, prefer Resolve Studio native GPU transcription on supported builds. With the approved project active, call `clip.TranscribeAudio(True)` to request speaker detection. Serialize clip calls, save at checkpoints and inspect `GetTranscription()` for usable speech and speaker labels. Confirm the flag and results on the installed build before batching.
- Start speaker mapping with the approved roster or brief, then confirm identity and spelling against introductions or other evidence. Treat speaker numbers as provisional until verified across clips. Reuse the shared diarization and transcript export script with its expected input schema, speaker map and time base.

## Proxies and dailies
Read [proxy verification](references/proxies.md); to generate proxies from camera RAW (decode route, vendor decoder, speed, never interrupting the user, testing) also read [proxy generation](references/proxy-generation.md). Document what was tested, what is unverified, and shared usage and cost per local policy.

## Related
Transcript-based editing, linked recorder audio offsets and cutting on measured silence belong to resolve-editing (`references/source-sync-and-cuts.md`).
