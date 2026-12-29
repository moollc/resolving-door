# Catalog: what exists and what it needs

Look here before building anything or searching old sessions. Add a row the day a new method works.

## I need to...

| Need | Use | Notes |
|---|---|---|
| Fix a line that ends badly or is garbled | `resolve-editing/references/dialogue.md` (voice patch) | Real words from elsewhere in the interview first, F5 second |
| Find the same words said better | Transcribe the whole interview, then `resolve-tool` for other clips | List each phrase end with the pause and pitch after it |
| Make new words in a speaker's voice | `resolve-fairlight/scripts/f5_line.py` | Local. Speaker must agree |
| Cut to the word on the waveform | `resolve-editing/scripts/word_edges.py` | `check`, `joins`, `zoom` |
| Choose straight cut, crossfade or fade | `resolve-editing/references/dialogue.md` | Fades only for abrupt joins |
| Cover a jump cut | `resolve-editing/references/picture.md` | Two or three short process shots |
| Pick a moving aerial, or zoom safely | `resolve-editing/references/picture.md` | Steady means smooth, not still |
| Match dialogue levels | `resolve-fairlight/scripts/level_dialogue.py` | |
| Check lanes and audio edges | `resolve-fairlight/scripts/audio_lane_lint.py` | also `resolve-fairlight/scripts/audio_edge_lint.py` |
| Prove nothing else changed | `resolve-core/scripts/guard.py` | snapshot, diff, gaps |
| Check titles kept their controls | `resolve-core/scripts/gfx_guard.py` | `replace-in-place` needs `--registered-template`, a title Resolve already lists |
| Grade or match shots | `resolve-color/scripts/color_audit.py` | read the colour skill first |
| Copy a saved grade | `resolve-core/scripts/apply_drx.py` | new version only |
| Mark music beats | `resolve-core/scripts/beat_markers.py` | |
| Reframe to vertical | `resolve-editing/scripts/reframe_vertical.py` | |
| Place subtitles | `resolve-subtitling/scripts/place_srt.py` | |
| Export and check files | `resolve-core/scripts/deliver_and_qa.py` | |
| Make proxies or copy camera cards | `resolve-core/scripts/companions.py` | says whether Proxymity or DITCopy is there or may be offered once |
| Check what the API can do | `resolve-core/references/api-recipes.md` | |

<!-- GENERATED BELOW by catalog.py build. Do not edit by hand. -->

## Scripts


### resolve-color

| Script | Does | Python packages | Environment | Tools |
|---|---|---|---|---|
| `color_audit.py` | Audit every enabled picture clip across all video tracks and emit full-cut frames for stills.py. | none | bundle Python | none |
| `fit_reference_look.py` | Fit a 33-point cube LUT to paired source and approved stills. | PIL, numpy | bundle Python | none |
| `grade_conform_solver.py` | Snapshot-and-rank grade solver for one clip, one node (offset, warmth, saturation). | DaVinciResolveScript, PIL, numpy, scipy | bundle Python | none |
| `optimiser/chstats.py` | Colour averages and clipping of still images, printed as JSON. | PIL, numpy | bundle Python | none |
| `optimiser/clipopt.py` | (no description in the file) | none | bundle Python | none |
| `optimiser/drive.py` | (no description in the file) | none | bundle Python | none |
| `optimiser/measure.py` | Measures brightness, clipping and colour patches in stills. | PIL, numpy | bundle Python | none |
| `score_vs_ref.py` | Score every cut of a regrade against the approved look, from exported stills. | PIL, numpy | bundle Python | none |
| `skin_check.py` | Skin check on exported stills: luma %, vectorscope hue angle and saturation of a patch. | PIL, numpy | bundle Python | none |

### resolve-core

| Script | Does | Python packages | Environment | Tools |
|---|---|---|---|---|
| `append_audio.py` | Lay audio on an audio track, with gain, then prove it. | none | bundle Python | ffmpeg |
| `apply_360_reframe.py` | Put a flat reframe rig on a 360 (equirectangular) clip of the OPEN timeline. | none | bundle Python | none |
| `apply_drx.py` | Apply a saved grade (DRX) to the clip under the playhead as a NEW grade version. | none | bundle Python | none |
| `bcam_sync.py` | bcam_sync.py - Multi-camera AVCHD/MP4 audio-envelope sync against master recordings. | numpy, scipy | bundle Python | ffmpeg, ffprobe |
| `beat_markers.py` | beat_markers.py - assistant seam check. | DaVinciResolveScript, librosa, numpy, scipy | bundle Python | none |
| `catalog.py` | Build and check the portable script inventory. | none | bundle Python | REDline, cliclick, ffmpeg, ffprobe, osascript, resolve-tool, uvx, zstd |
| `companions.py` | Tell the assistant whether Proxymity (proxies, dailies reels) or DITCopy (camera cards) is installed, or may be offered to the user once. | none | bundle Python | ffmpeg |
| `compound_gui.py` | compound_gui.py: relink and grade the camera clips INSIDE compound clips, from the terminal. | none | bundle Python | osascript |
| `deliver_and_qa.py` | deliver_and_qa.py - One-command guarded DaVinci Resolve export, sequential Drive upload, old-file rotation, ffprobe audit and Homebrew-safe visual QA contact sheet. | DaVinciResolveScript | bundle Python | ffmpeg, ffprobe |
| `disable_item.py` | Disable (never delete) timeline items, so a replaced temp clip stays underneath as an alternative. | none | bundle Python | none |
| `drx_relight_position.py` | Modify one explicitly located parameter in a saved DRX, retaining all other bytes. | none | bundle Python | zstd |
| `dump_timeline.py` | Read-only dump of a timeline by name: every picture and audio item with track, record range, enabled state, grade version and node labels and clip gain (AudioVolume). | none | bundle Python | none |
| `ensure_dialogue_transcripts.py` | Make timeline Transcript panel show dialogue on the chosen lane (no manual solo + transcribe). | none | bundle Python | none |
| `gfx_guard.py` | Guard and lint Fusion motion graphics against control removal, hidden-control traps and user-edit regression. | none | bundle Python | none |
| `guard.py` | Prove what a change did and did not touch. | none | bundle Python | none |
| `gui_safe.sh` | Safe GUI driving for DaVinci Resolve. | none | macOS | cliclick, osascript |
| `inout_gate.py` | In/out gate for a shot, run BEFORE the shot is applied to any timeline. | none | bundle Python | ffmpeg |
| `learn.py` | Learn how this user likes to work from what they approve and reject. | none | bundle Python | none |
| `markers.py` | Assistant bookkeeping only. | none | bundle Python | none |
| `ocr.js` | names off the Resolve inspector and the Paste Attributes dialog (no tesseract on this machine). | none | macOS | osascript |
| `place_title.py` | Place an installed Fusion title template, then set its text, as two separate steps. | none | bundle Python | none |
| `proxy_if_missing.py` | proxy_if_missing.py - "use the original where it exists, the proxy only where it does not" for a render. | DaVinciResolveScript | bundle Python | none |
| `proxymity_scene_reel.py` | Make one dailies reel (burn-ins, from the R3D) for one scene bin with Proxymity's own worker. | proxymity | bundle Python | ffmpeg, ffprobe |
| `rerender_gate.py` | Gate for AI re-renders of an approved clip. | numpy | bundle Python | ffmpeg, ffprobe, uvx |
| `resize_preflight.py` | resize_preflight.py - Pre-export visual & structural gate for resized/adapted DaVinci Resolve timelines. | DaVinciResolveScript | bundle Python | ffmpeg |
| `resolve_util.py` | Shared DaVinci Resolve scripting helpers. | DaVinciResolveScript | bundle Python | ffmpeg, ffprobe |
| `review_grids.py` | Contact sheets from Proxymity scene reels for finding and judging a shot's beat (stills only, nothing is played). | none | bundle Python | ffmpeg |
| `set_gain.py` | Set clip gain (dB) on audio items and prove it. | none | bundle Python | none |
| `show_file.py` | Open a finished file or folder in the program the system uses for it, on macOS, Windows and Linux. | none | bundle Python | none |
| `stills.py` | Export stills of a timeline at chosen frames and a contact sheet. | none | bundle Python | ffmpeg |
| `timeline_review.py` | Review the cuts on the OPEN timeline in one pass: sample stills across every item, measure motion, build contact sheets. | none | bundle Python | ffmpeg |
| `updates.py` | Look for a newer Resolving Door once a week, only when the user has said yes to that. | certifi | bundle Python | none |

### resolve-editing

| Script | Does | Python packages | Environment | Tools |
|---|---|---|---|---|
| `build_trims.py` | Create a selects/trims timeline in a target Media Pool bin from clip specs, level audio and restore state. | none | bundle Python | none |
| `reframe_vertical.py` | Reframe a timeline to another aspect ratio (for example 1080x1440 vertical) and centre each shot on its subject. | none | bundle Python | none |
| `resolve_audio_auditor.py` | Resolve Audio Auditor: loudness and true-peak audit of the OPEN timeline, with an optional leveler. | none | bundle Python | resolve-tool |
| `resolve_audition.py` | Psychoacoustic and acoustic translation auditor for DaVinci Resolve (read-only). | numpy, pystoi, scipy, soundfile | bundle Python | ffmpeg, ffprobe |
| `resolve_cli.py` | Resolve Tool: one command for dialogue search, selects, stills and audio audit (installed as `resolve-tool` in the bundle's bin folder). | none | bundle Python | resolve-tool |
| `resolve_diff.py` | resolve_diff.py - Structural AST diffing for DaVinci Resolve timelines. | none | bundle Python | resolve-tool |
| `resolve_indexer.py` | Resolve Indexer: index Resolve's native transcripts into a local SQLite cache for instant phrase search. | none | bundle Python | resolve-tool |
| `resolve_lib.py` | Shared helpers for the resolve-tool commands: connection, timeline lookup, bin walking, timecode math. | DaVinciResolveScript | bundle Python | resolve-tool |
| `resolve_linter.py` | resolve_linter.py - Pre-flight validation for DaVinci Resolve projects and timelines. | none | bundle Python | resolve-tool |
| `resolve_music_cut.py` | resolve_music_cut.py - Splice-based musical retargeting for DaVinci Resolve. | librosa, numpy, soundfile | bundle Python | ffmpeg, resolve-tool |
| `resolve_search.py` | Resolve Search: instant phrase search over the indexed native transcripts. | none | bundle Python | resolve-tool |
| `resolve_stringout.py` | Resolve Stringout: build a selects timeline from a dialogue phrase (every take of a line on one timeline). | none | bundle Python | resolve-tool |
| `resolve_viewer.py` | Resolve Viewer: stills and contact sheets via Timeline.ExportFrame. | PIL | bundle Python | resolve-tool |
| `silence_cuts.py` | Read-only per-frame level around candidate cut times in an audio file, to place cuts in measured silence. | none | bundle Python | ffmpeg |
| `source_sync_map.py` | Read-only map between a camera clip and its linked external (recorder) audio. | none | bundle Python | ffprobe |
| `transcript_preflight.py` | Read-only per-clip Resolve transcript inventory. | none | bundle Python | none |
| `word_edges.py` | Check every dialogue cut against the waveform and look for false starts. | faster_whisper, matplotlib, numpy | bundle Python | ffmpeg |
| `words_vs_picture_sheet.py` | Build offline review pages from a source map and word timings. | PIL | bundle Python | ffmpeg |
| `words_vs_picture_transcribe.py` | Transcribe a source map locally. | faster_whisper, numpy | bundle Python | ffmpeg |

### resolve-fairlight

| Script | Does | Python packages | Environment | Tools |
|---|---|---|---|---|
| `audio_edge_lint.py` | Find cuts that start or end inside a word or phrase on dialogue lanes. | numpy | bundle Python | none |
| `audio_lane_lint.py` | Lint dialogue lanes (for example A1 = mic, A2 = boom) BEFORE telling anyone they are done. | numpy | bundle Python | ffmpeg |
| `audio_sync_fine_check.py` | Frame-accurate sync check for linked recorder audio. | numpy | bundle Python | ffmpeg, ffprobe |
| `audio_sync_render_check.py` | Prove what Resolve really PLAYS for one linked-recorder item: render only that lane for the item, then find the rendered audio inside the recorder file. | numpy | bundle Python | ffmpeg |
| `f5_line.py` | Finish a speaker's line in their own voice with F5 on the Mac GPU (local, free, nothing uploaded). | f5_tts_mlx, mlx, numpy, soundfile | uvx --from f5-tts-mlx | uvx |
| `level_dialogue.py` | Measure and level enabled dialogue clips on one or more audio tracks to a target LUFS. | none | bundle Python | ffmpeg |
| `loop_extend.py` | Extend a short music track to a target length by repeating a bar-aligned section, with a short crossfade. | none | bundle Python | ffmpeg, ffprobe |
| `match_vo_stem.py` | match_vo_stem.py - 4-step Real-Stem Isolation + Speaker Match VO pipeline. | DaVinciResolveScript | bundle Python | ffmpeg |
| `quiet_dialogue_ab.py` | Make A/B audition mixes that lift quiet dialogue in NAMED windows only and prove nothing else moved. | numpy, soundfile | bundle Python | ffmpeg |
| `ramp_audio.py` | Render a keyframed audio speed ramp using ffmpeg + rubberband R2 timemap. | none | bundle Python | ffmpeg, ffprobe |

### resolve-subtitling

| Script | Does | Python packages | Environment | Tools |
|---|---|---|---|---|
| `enable_subtitle_bg.py` | Enable Subtitle Track Background in DaVinci Resolve's Edit Page Inspector via GUI automation. | none | bundle Python | cliclick, osascript |
| `place_srt.py` | Import and place an .srt subtitle file onto an enabled Resolve subtitle track. | none | bundle Python | none |

## Dependencies

Use the installed bundle Python. Run catalog.py deps to check local tools and optional models.
The waveform sheets need matplotlib. Local speech recognition needs faster-whisper and a cached model.
F5 needs its own MLX environment. Proxymity reels require that application and its Python environment.
GUI tools require permission and a calibrated layout. The Resolve SDK is required for project access.
