---
name: resolve-editing
description: Edit, recut or review a story, scene, interview, storyboard, timeline or dialogue in DaVinci Resolve. Use for cutting and recutting from a script or storyboard, applying producer notes, transcript-based selects, coverage inserts and cutaways, multi-track assembly and ripple, placing Fusion titles and music, timing dialogue captions, and matching a new timeline to an existing reference timeline. Read resolve-core first. Audio detail is resolve-fairlight, grading is resolve-color, ingest and proxies are resolve-media-management.
---

# Edit in DaVinci Resolve

Read [resolve-core](../resolve-core/SKILL.md) first: its Never list, write checklist, guarded scripts and report format govern everything here. Deliver the user's actual editorial objective. Discover the active project, timeline, sources and the project's own conventions; never infer a project, timeline, clip, bin, track, format or timecode from an example.

## Standard jobs
Step-by-step recipes with the exact commands: [playbooks](references/playbooks.md). Pick the one that fits, follow it in order.
1. Apply a reference timeline's practices to a new cut (the "do it like that timeline" request).
2. Apply producer notes to a timeline.
3. Cut a scene from a script or storyboard.
4. Add native titles.
5. Add an alternate-angle coverage insert.
6. Find every take of a line and string them out (`resolve-tool`; [selects tools](references/selects-tools.md)).
7. Mark the beats of the music so picture cuts land on them: `resolve-core/scripts/beat_markers.py plan`, read its seam report (a cut inside the music that is off the beat is the first thing to fix), then `apply`. Orchestral and soft-string pieces are fitted, not tracked: trust the printed confidence, and say "not listened to".

## Ground rules (editing)
- Read current instructions and the latest task state before older history. Honor the editor claim before any write. Preserve the user's concurrent work.
- Preserve originals; disable instead of deleting. A plan request is not a build.
- Copy what worked: when new work should match a result that already succeeded, open the record that produced it (`dump_timeline.py`) and reuse its tool, inputs and shape. Name the record copied.
- Read the skill, the script or brief, and the project's current handoff in full before acting; a summary is not enough. People say "read the script" for a reason: quote the script line each shot or title serves.

## Workflow
1. **Understand the story.** Read the script, storyboard, brief, music plan and producer notes; when one names the order, keep it. For a reference adaptation compare opening, first voice entry, bridges, music development and ending, not just style ([reference timeline study](references/reference-timeline-study.md)). For an interview or speech, the section is the unit of meaning ([dialogue](references/dialogue.md)).
2. **Inspect the actual sources.** Transcript preflight and speech selection: [dialogue](references/dialogue.md). Picture: [picture](references/picture.md). Metadata and transcripts navigate; they do not replace looking. Treat scripted takes as separate performances.
3. **Plan, then apply.** Baseline with `guard.py snapshot`. Duplicate for a producer-note recut or when the user asks ([timeline assembly](references/timeline-assembly.md)). Use the guarded scripts; no unchecked shortcuts.
4. **Verify the actual result.** `guard.py diff`, readbacks, composite frames at joins, gaps and slivers. A success return or a worker's report is not proof.
5. **Review and report.** Judge the assembled story against the brief; use the core report format; separate machine checks, stills looked at, and human playback.

## Where to read
- Dialogue, interview selects, source timecodes, transcription: [dialogue](references/dialogue.md).
- Coverage, storyboard scenes, motion and cuts: [picture](references/picture.md); alternate angle for a marked action: [coverage insert](references/coverage-insert.md).
- Multi-track assembly, group moves, offsets, transitions, ripple: [timeline assembly](references/timeline-assembly.md).
- Transcript time bases, recorder offsets, silence cuts, writing a plan: [source sync and cuts](references/source-sync-and-cuts.md) (`scripts/source_sync_map.py`, `scripts/silence_cuts.py`, `scripts/transcript_preflight.py`).
- Dialogue subtitle timing, replacement audio, and SRT handoff: [subtitle timing](references/subtitle-timing.md).
- Native Fusion titles (templates, inputs, the track rule): [fusion title macros](references/fusion-title-macros.md); place them with `place_title.py` in resolve-core.
- Study a reference timeline: [reference timeline study](references/reference-timeline-study.md).
- Search takes by line, build selects timelines, stills and loudness audit (`resolve-tool`): [selects tools](references/selects-tools.md).
- API facts: [API recipes](../resolve-core/references/api-recipes.md).
- Music beds, levels, dialogue lanes, ambience, SFX: `resolve-fairlight`. Grade: `resolve-color`.
