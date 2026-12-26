# Credits, provenance and licences (Resolving Door)

Reviewed 10 Nov 2026. Tags below are used in file headers and comments (`CRED-1` is our own work, `CRED-2` is the second source and so on). Upstream licence texts are in `THIRD_PARTY/` and must travel with any redistribution.

## Tag register

### CRED-1: moollc (Moo), in-house
Written by moollc (Moo).
- `resolve-core` guard scripts and the skills (`resolve-core`, `resolve-editing`, `resolve-color`, `resolve-fairlight`, `resolve-media-management`).
- `resolve-tool` suite: `index` and `search` (local transcript cache with coverage line), `stringout` (selects timelines), `view` (stills and contact sheets), `audio` (loudness audit and plan).

### CRED-2: mhadifilms/dvr, MIT, concept only
- Origin: https://github.com/mhadifilms/dvr (reviewed at commit dcc592b). Copyright (c) 2026 M Hadi.
- What we took: the idea of non-blocking pre-flight rules (`resolve-tool lint`) and of serialising a timeline then diffing it (`resolve-tool diff`).
- No code copied. A line comparison on 10 Nov 2026 found only boilerplate overlap (lint 14%, diff 6% of our lines).

### CRED-3: wassermanproductions/unofficial-davinci-mcp, Apache License 2.0, MODIFIED DERIVATIVE
- Origin: https://github.com/wassermanproductions/unofficial-davinci-mcp (reviewed at commit 22580fb). Copyright 2026 Sam Wasserman.
- **Required credit line (NOTICE, Apache-2.0 section 4(d)): "Sam Wasserman (wassermanproductions.com)". Show it in any documentation and any about or credits surface that ships this code.**
- Derived file: `resolve_music_cut.py` (splice-based music retargeting, beat and phrase matching). About 31% of its lines match upstream `engines/music_cut.py` exactly, so treat the whole file as a derivative work.
- Changes we made (section 4(b)): reduced to a single command, Resolve import restores the editor's current bin, no temp-file deletion, output defaults to the workspace and never over an existing file.
- Keep `THIRD_PARTY/unofficial-davinci-mcp/LICENSE` and `NOTICE` with any redistribution.

### CRED-4: samuelgursky/davinci-resolve-mcp, MIT, ideas only
- Origin: https://github.com/samuelgursky/davinci-resolve-mcp (reviewed at commit d32c850). Copyright (c) 2025-2026 DaVinci Resolve MCP Contributors and Bradford Operations LLC.
- Ideas adopted into our docs and the checks before `AppendToTimeline` in `resolve_util.py`, no code copied: a tool finds takes but cannot judge performance (the take that plays is often the least fluent one, because the hesitation is the acting) and first assemblies should run generous because trimming is fast and recovering discarded material is slow. See `resolve-editing/references/dialogue.md`.
- Prior art we did not use: a large media-analysis store with SQLite FTS5 tables for transcripts, markers and clips, inside an MCP server.

### CRED-5: nishanthsr7-eng/framewright, MIT, reviewed only
- Origin: https://github.com/nishanthsr7-eng/framewright (reviewed at commit 7a1c764). Copyright (c) 2026 Nishanth S.
- Nothing adopted yet. (An earlier version of this file listed it as Apache 2.0 with adopted pacing heuristics; both were wrong.)

### CRED-6: Blackmagic Design, DaVinci Resolve scripting API
- `Timeline.ExportFrame` (including `encodedString` output), `TimelineItem.AnalyzeAudioLevels`, `TimelineItem.SetFades` and `MediaPoolItem.GetTranscription` are Resolve SDK features documented in the installed 21.1 `Developer/Scripting` README, CHANGELOG and `.pyi`. We use them; we did not invent them.

## What is ours, stated carefully (prior-art check, 10 Nov 2026)
Searched the four upstream repos with ripgrep. This is "not found in these four", not a claim about the whole world.

| Ability | Status |
|---|---|
| Small standalone transcript cache with a coverage line ("35 of 283 clips transcribed") and refusal to treat "not found" as "not said" | In-house. Prior art for the general idea: CRED-4 keeps an FTS5 transcript store. Ours is plain SQLite tables, no FTS5. Query time measured here: 2 to 6 ms (excludes connecting to Resolve). No speed comparison with other tools was measured, so no "x times faster" claim. |
| In-memory contact sheets via `ExportFrame` `encodedString` (no temp files, no viewer jump) | SDK feature (CRED-6). `encodedString` appears in none of the four repos; one of them uses `ExportFrame` for files, others export stills through the Gallery. |
| Loudness audit and per-clip plan with a first-clip self-check before writing gain | `AnalyzeAudioLevels` is SDK (CRED-6) and is used in none of the four repos. The plan and self-check are in-house. Flat per-clip gain is an editorial choice, not a mix. |
| Selects builder with required mic track and speaker, handles from native transcripts, fades with readback, never deletes | In-house. CRED-4 has string-out tools, so the concept is not new. |
| Guard contract (snapshot and diff around every write, stop-and-ask list, report format) | In-house. Similar in spirit to plan, review, confirm in CRED-4. |

## File mapping (skills/resolve-editing/scripts/)
| File | Tag |
|---|---|
| `resolve_lib.py`, `resolve_indexer.py`, `resolve_search.py`, `resolve_stringout.py`, `resolve_viewer.py`, `resolve_audio_auditor.py`, `resolve_audition.py`, `resolve_cli.py` | CRED-1 (+ CRED-6 for SDK calls) |
| `resolve_linter.py`, `resolve_diff.py` | CRED-1 implementation, CRED-2 concept |
| `resolve_music_cut.py` | CRED-3 modified derivative (Apache-2.0), with CRED-1 changes |

## Redistribution checklist
1. Ship `THIRD_PARTY/` and this file.
2. Show "Sam Wasserman (wassermanproductions.com)" on the product's about or credits surface (CRED-3).
3. Keep the "Changes made" statement in `resolve_music_cut.py`.
4. MIT notices stay in `THIRD_PARTY/` for CRED-2, CRED-4, CRED-5.
5. Licence for the combined work: Apache License 2.0 (`LICENSE`). The Apache-2.0 obligations above apply to the music file whatever the rest is.
