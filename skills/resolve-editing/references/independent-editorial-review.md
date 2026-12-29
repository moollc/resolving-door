# Independent documentary review

Proposed team process · Pilot pending

This is a manual playbook for a requested review. Reviewer selection, routing, marker creation and automated checks remain proposals for a pilot. This document grants no permission to run assistants, spend credits, send footage, add markers or change Resolve. Follow current project permissions, cost limits and the shared Resolve skills.

## Starting or resuming without chat history

The coordinator reads the current brief, producer decisions and latest project handoff. Look in the project workspace under review/<sequence>/<version>/ for a frozen screening copy, review brief, source map, notes and verification record. If absent, record what is available and which checks it supports. Confirm the actual timeline revision before relying on earlier notes. Keep each review revision separate. Preserve prior results.

For a new review, record the following in review-brief.md.

- Project, master, child timeline, revision ID, export date, screening file identity or checksum, duration, frame rate, timecode origin, drop-frame setting and master start of the chapter.
- Intended audience, purpose, stage, deliverable, languages and deadline. List provisional elements, known exceptions, off-record ranges, naming holds, rights and approved credits. Exclude sensitive material from screening copies.
- Builder and owners by sequence, track or task, assigned reviewer, tools and modalities available, review budget, status, unresolved questions and next action.
- Keep a minimal first-view brief separate from the edit rationale, transcript, previous findings and producer benchmark answers. Share safety and access constraints on every pass.

Freeze the version when the builder submits it. One designated writer owns live changes. Other reviewers work from the same frozen evidence. If the edit changes, record a new revision and reconcile notes before applying any corrections.

## Who does what

| Responsibility | Candidate | Selection principle |
|---|---|---|
| Creative direction and disputed choices | The editor | Owns intent and final approval |
| Coordinator | Designated coordinator | Check current roster, availability, fresh usage, cost and scope. Assign, consolidate and track |
| Lead editor | Assigned editor | Self-check, supply source map, implement accepted story notes and integrate |
| First viewing | Independent reviewer | Independent of the decisions under review. Prefer a fresh session with reliable audio and video access |
| Technical review | Technical operator | Run repeatable checks, report exceptions and verify source mapping |
| Sound | Qualified sound operator | Demonstrated ability to audition routed channels, stems and the mix |
| Colour | Qualified colour operator | Access to the actual pipeline, representative frames and appropriate scopes |

These are candidates, not standing assignments. Verify capability with a short known excerpt before a costly run. Test temporal precision, picture motion, audio access, comprehension of the dialects in the footage, reliable duration and cost. Assign missing modalities separately. If the builder performs the only review, mark it self-review. Do not represent a fresh prompt that still contains prior notes as blind.

Use scripts for repeatable checks. Use moderate reasoning for local edits and clear exceptions, higher reasoning for narrative structure, conflicting evidence, emotional delivery or changes to meaning. Allocate by demonstrated performance. Estimate elapsed effort separately from reasoning, confidence and severity.

## Review evidence

Keep the smallest sufficient set of aligned materials. Reuse existing files when they match the revision. Use a screening proxy with stereo mix and a stable frame reference. Mute it for picture review. Where available include aligned dialogue, ambience, music and effects stems, transcript, timeline snapshot, source map, colour audit and technical results. Record unavailable stems and checks. Verify synchronization, channel layout, first and last frames and that the screening mix reflects the submitted edit. Follow Resolve Fairlight permissions for audio inspection.

Record source-map entries with master and child in/out frames, source identity and range, track, channel, retime, beat, builder and owner. Use exclusive outs and identify the timebase for each range. Store notes.json and verification.json beside the brief. A project handoff should point to the active review directory and name the next owner. Never rely on an assistant remembering which version was screened.

## Passes and evidence limits

Compare the assembly with the interview source map. For each contributor used only for an introduction or fragment, check later answers for a stronger explanation or outcome. Cite the source range and what the omitted answer adds. Route omissions to editorial and disputed words to dialogue review. Recheck the revised passage with the previous and next speakers.

For every first appearance, record the outgoing idea, first audible word, first visible frame, first substantive contribution and first cutaway on the reviewed master. Flag a flash of a face, an orphan introduction or an unexplained change of subject even when the transcript reads smoothly. Route meaning and speaker order to editorial, early overlays to picture and audible joins to dialogue editing. Verify the correction in the combined cut.

Review the picture alone from the previous scene through the transition into the next. Describe the place, how participants assembled, the action and its result using only what is visible. Flag a jump into an activity already underway when its setup is needed, even if each insert matches the spoken words. Give picture editorial the exact join and any usable setup or arrival ranges. Recheck with location sound for continuity.

For demonstrations, trace the process in both muted picture and sound. Flag impossible reversals, misplaced travel, repeated footage, focus loss, filter changes and premature exits. Check the final word and the environmental tail into the next scene. Mark any pass lacking playback evidence as unverified.

1. **First viewing.** Screen the assembled film with sound before reading edit notes. Write down the story, lead, stakes, change, unclear moments, attention drops, most memorable image and whether the ending lands. Save this response before opening the detailed brief. Distinguish observed behaviour from predicted audience response.
2. **Dialogue alone.** Listen for duplicate starts, clipped consonants, unnatural rhythm, missing setup, changed meaning, room changes and wrong microphones. Check flagged words against the actual recording, alternate channels and surrounding answer. A transcript may hide repetitions. Preserve qualifications, consent and context.
3. **Muted picture.** Watch movement, geography, gestures, framing, focus and transitions. Check what each insert communicates, whether shots repeat and whether the visual sequence reads. Compare with dialogue afterwards for relevance and misleading associations.
4. **Ambience and effects.** Audition isolated layers and then the mix. Check changes in location, authentic incidental voices, unwanted crew, repeated sound patterns, gaps, effect attack against motion and doubled parent/child cues. For documentaries use production recordings for background people. See resolve-fairlight/references/audio.md.
5. **Music.** Compare entry, development, phrase endings, hit points, dialogue masking and breathing room against the emotional intent. Judge a temp cue for timing and function. Record deferred scoring separately.
6. **Colour and finish.** Watch adjacent cuts at speed, then investigate mismatches using capture metadata, signal path, scopes, matched frames and the approved look. Follow resolve-color. Record display and monitoring limits. Review titles, name spellings, funding attribution, safe margins and rights.
7. **Technical and delivery.** Inspect enabled nested ranges, offline sources, flash frames, gaps, clip links, audio routing, sync, loudness and peaks against the actual delivery specification. Verify the exported file separately from the timeline. Classify failed tools as unavailable checks. Silence and black may be intentional.
8. **Whole film.** At milestones screen the full feature for repetitive chapter shapes, reused statements, evidence of impact, geographical continuity, music fatigue and cumulative emotional progression. Check that the conclusion answers the opening.

For every pass record reviewer, revision, material examined, actual viewing or listening method, time ranges covered, findings and omissions. Stills support composition checks. Audio extracts support those excerpts. Neither proves uninterrupted mixed playback. Never mark an unavailable pass as passed.

## Match review to production stage

| Stage | Primary decision |
|---|---|
| Assembly | Are key voices, story beats and sources available? |
| Rough cut | Can the audience follow the story, stakes and progression? |
| Fine cut | Do delivery, coverage, timing and transitions work? |
| Picture lock | Are timing, facts, titles and picture decisions approved for finishing? |
| Sound and colour | Do the mix and look hold together across scenes? |
| Delivery | Does the actual export meet the spec and pass final screening? |

Record deferred work without treating it as an unexpected defect. Surface factual, consent and rights risks immediately at any stage.

## Notes, routing and closure

One actionable finding per ID. Use this illustrative record as a starting point.

~~~json
{
  "id": "EXAMPLE-001",
  "revision": "chapter-v2",
  "master_range": null,
  "child_range": null,
  "source_id_and_range": null,
  "beat": "opening",
  "category": "story",
  "observation": "The workshop appears before the town is introduced.",
  "impact": "The audience may not know where the workshop is.",
  "evidence": "Producer requested the town first.",
  "severity": "major",
  "confidence": "high",
  "owner_role": "lead editor",
  "assignee": null,
  "reasoning": "high",
  "effort_minutes": null,
  "dependencies": ["field interview"],
  "proposed_action": "Establish the town, then move to the workshop.",
  "acceptance": "A fresh viewer can say where the workshop is.",
  "status": "open",
  "verified_revision": null,
  "verifier": null
}
~~~

Fill missing positions from the reviewed version before dispatch. Record uncertainty explicitly. Merge duplicate observations, keep contradictory evidence and separate matters of taste from demonstrable faults. Assign by actual ownership and capability.

- Story, hidden context or speaker order goes to the lead editor. Shot choice, repetition and motion go to picture editorial. Dialogue wording goes to editorial and routing or sync to sound. Music timing involves both.
- Exposure or colour goes to the colourist. Missing media and broken nesting go to technical editorial. Facts, names, credits, consent and rights go to research or the producer. Escalate unresolved creative conflicts to the editor.
- Critical findings block affected delivery. Major findings merit correction or a documented producer decision before the next relevant screening. Moderate and minor findings go to their appropriate pass. Creative alternatives remain optional.
- Track open → assigned → corrected → independently verified. Also allow blocked, deferred, declined, superseded and reopened with reasons. A builder's correction report is evidence for recheck. Record who verified it, how and on which revision. Follow the current team rule for repeated unsuccessful corrections.
- If authorised, mirror IDs and owners in Resolve markers without disturbing existing markers. Suggested colours are red for critical, orange for editorial, yellow for dialogue, cyan for sound, purple for music, blue for colour and green for verified. The versioned log remains authoritative.

After a recut, locate findings by source, original range and meaning. Recalculate master positions from actual child placements. Recheck adjacent joins, transitions, downstream music, titles, captions and any parent using the changed child. Reopen affected approvals. Review only changed ranges with context for local corrections. Repeat the full screening after structural changes or before delivery.

## Pilot before assigning a permanent reviewer

Use an earlier cut with known producer notes. Give each candidate the same clean proxy and brief, independently. Withhold the answer key and prior conversations. Exclude a builder's own work from their independent score. Keep the following benchmark prompts private from candidates until they submit.

Compare detection of opening context, signage, premature speaker switches, dialogue restarts, repeated shots, distracting gestures, late map sound, story order and recycled ambience. Score supported findings, missed problems, false positives, timecode accuracy, useful new notes accepted by the editor, elapsed time and cost per reviewed minute. Compare like stages and modalities. Check results on an unseen sequence before generalising. Log accepted and rejected decisions with their context. Treat a single creative preference as project-specific unless the editor generalises it.
