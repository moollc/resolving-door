# Conform clips to a reference grade and a skin target

Read with [node workflow](color-node-workflow.md) when clips were added to a timeline after a grade pass, or when a clip must be graded "like that one". Written for Resolve 21.1. Tags: [measured] seen on the real timeline, [inferred] a conclusion, check it before you rely on it. Worked example of the solver: `grade-conform-solver-example.py` (hard-coded example clips and numbers; copy and edit, do not run as is).

## Best practices (the short list)
1. Observe read-only first; group items by node structure; find why a clip does not match.
2. Work only in NEW colour versions. The old version is the rollback.
3. Copy the reference grade (CopyGrades), then trim on ONE clean node (node 4 on the test chain). Never write CDL to a node that holds values.
4. Get the target from the user's eye: ask which clip has the right look, or read what sits next to the overlay on the timeline. The named mask reference is the recipe for NODES; the look target may be a different clip.
5. Measure the unmasked median of a tight fixed box in Lab (L, a*, b*), plus background chroma and p99. Never filter pixels by hue first.
6. Solve offset, warmth and saturation together with a small optimiser and a cap on iterations.
7. Save, re-export fresh stills, re-measure, then look at one sheet: the clips beside the target clips, start, middle and end frames.
8. Record values, version names, ids and rollback in the handoff. Take an editors claim; restore playhead, page and marks.
9. Say plainly who checked what. If one assistant measured and also judged, ask the user (or a second reviewer) to look at the sheet.

## Mistakes seen and the guard against each
| Mistake [measured] | Why it happened | Guard |
|---|---|---|
| Face target too bright, milky, blue | Skin colour mask also caught warm clothing and props, inflating the A-roll face band | Fixed face box per clip, bars cropped, never a colour mask |
| Grey-lilac face passed the check | Median taken only over pixels already filtered to skin hues, which drops the cool pixels that make the cast; luma, R/G, B/G and saturation looked fine separately | Unmasked median of the box in Lab (L, a*, b*); look at the picture |
| Skin too cool next to the A-roll | Target copied the reference clip (a* 4, b* 2), which is cooler than the A-roll (a* 7, b* 4) and much cooler than the best skin clip (a* 13 to 15, b* 14 to 16) | Use the user's best-looking skin clip as the target; compare against it on the sheet |
| Warm skin bought with an electric blue background | Saturation raised to reach the warmth target | Include background chroma in the cost (the solver calls that box `tarp`; C* 14 to 15 in the A-roll) and cap it; use warmth, not saturation |
| Wrong still compared (first pass instead of saved) | Several similarly named stills in one folder | Export fresh stills after SaveProject into a new tag name; log which file each number came from |
| Whole-node wipe | `SetCDL` replaces the whole CDL and there is no `GetCDL`; identity written to node 2 or 3 erased exposure | Probe on a test version; write only to a node proven identity (nodes 4, 5 on the copied chain); restore by copying the reference grade again |
| Copied Magic Mask hit 93% of the frame | A copied mask has no valid track on the new clip | Keep the copied mask node DISABLED until a subject is seeded in the GUI |
| Clip got darker after copy | Its old version held an exposure move | Measure after copying; roll back with `LoadVersionByName('Version 1', 0)` |
| Optimiser oscillated | One finite-difference step on a nonlinear knob (saturation) | Nelder-Mead on offset, warmth, saturation with a cost; keep best, apply best at the end |
| Tested one frame only | Fixed box and one frame per clip | Export start, middle, end; look at all three on one sheet; use per-frame boxes if numbers are wanted |
| Moved the user's playhead | Export needs the playhead | Read the timecode first; restore in a `finally` |
| Used an Event as first argument and similar slips in tooling | Not colour, but the same habit: no one reread the scripts | Dry-run the script on a test version and read the first measurement before the loop |

## 1. Observe before touching anything (read-only)
- Dump every picture item: track, range, enabled, current version and version list, node count and per node the label, `GetToolsInNode`, LUT. Group items by structure. [measured] On the test timeline 20 of 24 items shared one skeleton (ACES in, trim, LMT slot, ACES out Rec709, print LUT); the odd ones were an older 4-node build, clips with the user's own extra node (curves, a Magic Mask) and one empty ungraded clip.
- `GetToolsInNode` DOES list `AI Magic Mask`, Custom Curves and Log Grade. It shows what exists, not values.
- Find why a clip does not match: [measured] every overlay added after the match pass sat on "Version 1" only (defaults, or a single empty node), while the A-roll had the matched version.
- Identify the reference the user names. Its node structure and values are the recipe; do not invent a chain.

## 2. Replicate the reference
1. `target.AddVersion('<name> 01', 0)` (new local version).
2. `reference.CopyGrades([target])` copies graph, tools and values, including a Magic Mask node, into the new version only.
3. Read the structure back for every target (node count, labels, tools).

## 3. Measure and aim at the right level
- Export graded frames: set the timecode, `Project.ExportCurrentFrameAsStill(absolute path)` (a relative path writes into Resolve's working folder), restore the playhead. Crop letterbox bars first.
- Measure an unmasked tight face box (forehead and cheek, no hair, eyes, teeth or on-screen text) in Lab. Add background chroma and p99. Keep the box fixed per clip while solving.
- Pick the target from the user's best skin clip. Numbers from that scene: best skin clip a* 13 to 15, b* 14 to 16, L* 39 to 48; the A-roll a* 7, b* 4; the cool reference a* 4, b* 2. A face that sits darker in the shot looked right at a* 11, b* 11, Y 0.27.
- Look at the sheet beside the target frames before declaring done.

## 3b. Which node causes a blue or over-saturated look
[measured] Ablation on one clip (switch a node off, re-measure, switch it on): the print LUT node (Kodak 2383 D60) was the main source of face over-saturation (R/G 1.154 to 1.363) and of bluer mids with warmer shadows; the trim node tamed the face. Do not touch them; correct on node 4. Do the ablation before choosing a knob.

## 4. The trim knob
- `SetCDL({'NodeIndex':'4','Slope':'r 1 b','Offset':'o o o','Power':'1 1 1','Saturation':'s'})` replaces node 4's CDL. Slope R up and B down warms (warmth w: R = 1+w, B = 1-w); w negative cools.
- Find a clean node first: write an identity CDL on a test version and re-measure; if nothing changes, it was identity [measured: nodes 4 and 5 of the copied chain].
- Solve (offset, warmth, saturation) with Nelder-Mead (`scipy.optimize.minimize`) on a cost of face Y, a*, b*, background chroma and p99, 36 to 44 evaluations, keep the best. Final values (node 4 offset, warmth, saturation): clip 1 -0.0524, +0.0175, 1.12; clip 2 -0.0656, -0.006, 0.99; clip 3 left at +0.0225, 0, 1.0.
- Never write CDL to the reference's own nodes (trim, LMT) or to IDT, ODT or print LUT slots that carry values.

## 5. Magic Mask limits
- A copied Magic Mask node arrives without a valid track: it changed 93% of the frame and washed the background [measured]. Keep it DISABLED.
- `RegenerateMagicMask()` returned False; `CreateMagicMask(mode)` only takes a tracking direction. Seeding the subject is a GUI step. When the face is already lit correctly for the scene (close-ups), balance with node 4 and leave masks to the user.

## 5b. Keep the solver quiet (the editor sees every playhead jump)
- [measured] Stills need the playhead, so every try is a visible jump in the editor's viewer. A solve with three frames per try, 30 tries, a probe and a final check made the timeline jump about 100 times while the editor was working; the grade had looked right well before the end because the stop tolerance was far tighter than the eye.
- Before starting, tell the editor the viewer will jump and for roughly how long.
- One frame per try during the search; check the other frames once at the end.
- Stop at a visible tolerance, not a numeric one: face or frame level within 0.01, a* and b* within 0.5, saturation within 0.02. Cap at about 12 tries. Do not print only the tail of the log; watch the cost and stop early.
- Restore the playhead after the run (use `finally`) and again if the run is interrupted.

## 5c. Snapshot-and-rank solver (scripts/grade_conform_solver.py)
- `search config.json` logs every try (settings, measures, a uniquely named still), stops at a visible tolerance (score under 3) or after `max_tries`, restores the original settings and writes `sheet.jpg`: the reference crop beside the best four tries. A person or the visual assistant looks at the sheet, then `apply config.json N` writes that try and saves. Nothing is overwritten, so any try can be restored later. If the editor has re-cut the timeline, the clip is no longer at the configured start and the run stops: update the config first. Run it on a copy of the timeline and look at `sheet.jpg` before you apply a try.
- Guard: before any solve, confirm the exported stills are the TIMELINE. [measured] After the editor switched the viewer to a source clip, `ExportCurrentFrameAsStill` returned raw source frames (flat, ungraded) for every timecode. Compare one exported frame with a known timeline frame; if they differ, ask the editor to click the timeline viewer, or read items with `MediaPoolItem.ExportFrame` (ungraded, no playhead move) for editorial judgements only.
- Re-read the item list (start frame, track, name) right before each run; the editor may have moved clips since.

## 6. Verify, record, roll back
- Save (`ProjectManager.SaveProject()`), re-export fresh stills (start, middle, end), re-measure, build one sheet with the target clips beside them, look at it.
- Record item ids, version names, node, values, before and after numbers and who checked what. Restore playhead, page and marks; remove the editors claim.
- Rollback: `LoadVersionByName('Version 1', 0)` per clip.

## 6b. Across takes and cameras
- [measured] The same copied chain gave one RED take twice the brightness of another (whole-frame median 0.68 against 0.28): different take exposure. After CopyGrades, compare whole-frame median, p90, saturation and p99 with the neighbour and trim on a clean node. Solved with node 5 (ACES out; the chain has an extra Log Grade node 3 so numbers shift by one): offset -0.173, saturation 0.75, giving 0.29, 0.51 and 0.31.
- [measured] Do not solve an insert against whole-frame statistics. Two takes matched on whole-frame median and saturation, yet the face was a* 3 to 4, b* 2 and Y 0.18 (grey, cool, dark) because a large blue background and a pale prop balanced it; the editor saw it as too blue. Solve on the face box (Y, a*, b*) with a background chroma cap, one frame per try; it converged in one try at node 5 offset -0.130, warmth +0.040, saturation 1.00 (face Y 0.262, a* 11.9, b* 11.0, background C 9.6). Boxes must follow the face, so check other frames by eye, not with a fixed box.
- Always read node labels before choosing a node number and probe it with an identity CDL (unchanged means clean).

## 7. What a runner may do
Observe, export and measure are mechanical and read-only: a runner can run them. Writes go through the same script with a claim and a dry run. Choosing the target and the visual judgement stay with the editor or the assistant that looks at the sheet and the user has the last say. Do not send frames of children or client projects to free third-party endpoints (numbers only).
