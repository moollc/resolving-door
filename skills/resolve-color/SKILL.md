---
name: resolve-color
description: Color in DaVinci Resolve. Use for grading, matching shots and cameras (RED, Sony, DJI), ACES and node chains, LUTs and print looks, contrast and skin-tone balance, conforming new clips to an already graded cut, and checking overlay text over a regraded picture. Read resolve-core first.
---

# Resolve color

Read [resolve-core](../resolve-core/SKILL.md) first: its Never list and write checklist apply here. Color rules that were broken before and cost the editor time: read the references below IN FULL before touching a node (a summary is not enough); new color versions only, never edit the user's version; do a few clips first and show them before scaling; never assume a camera's decode from how it looks.

Copy what worked: if the user names a graded clip or timeline as the standard, open it, dump its node labels (`dump_timeline.py`) and versions, and reuse that chain. Name the record you copied.

## Operational Standard: Dedicated Color Timeline & Pass 1 Benchmark Scorecard
1. **Single Master Timeline:** Work directly on the designated Color Grading Timeline. Do not bounce between timelines or create confusing version trees. That timeline is the deliverable.
2. **Pass 1 (Base Conform):** Standardize input transforms and base look across all camera families (e.g. RED IPP2 Rec.709, Sony LC-709).
3. **Contact Sheet & Autonomous Benchmark Scorecard:**
   - Group clips by **Camera Setup / Angle** rather than treating 40 cuts in isolation.
   - Extract representative viewer stills with `stills.py --viewer --sheet`.
   - Measure luminance ($Y$), shadow floor ($Y_{low}$), and chroma balance ($U, V$) against the approved benchmark reference shot.
   - Classify every setup:
     - **`PASS [LOCKED]`**: Within benchmark tolerance ($\pm 0.3$ EV exposure, $\pm 5$ chroma). Lock the grade to prevent over-processing.
     - **`TRIM PROPOSED`**: Diagnosed with specific defect (e.g. overexposed hot cut $\to$ Slope pull; cool shade $\to$ warm Offset trim).
4. **Editor Sign-Off:** Present the contact sheet and scorecard table for rapid, one-click validation before finalizing.

## Standard job: grade or match a set of clips
1. Read [color node workflow](references/color-node-workflow.md) and [conform to a reference](references/grade-conform-workflow.md) completely; then [picture finishing](references/picture-finishing.md).
2. Inventory the picture items: camera, version, node labels, which are already graded (leave those and anything with a Magic Mask alone). Different cameras need different input transforms; RED needs its own hand-built input node.
3. Pilot 2 or 3 clips only (one per camera plus the hardest). New version per clip, `CopyGrades` only within a camera, re-fetch the node graph after every version change (see the traps section).
4. `stills.py "<timeline>" /abs/dir tag <frames> --sheet` (warn the user: the viewer jumps). Look at the sheet. Judge contrast, highlights, shadows, skin; measure on the subject box, not the whole frame.
5. Stop and show the user the sheet. Scale only after they approve the look.
6. Scale within each camera, read back version name and node count and values on every clip, build the full contact sheet in timeline order, report limits (not calibrated monitor, not played).
7. Save, log version names, release the claim.

## Do not
- Match by pushing exposure down to satisfy a highlight cap: bisect on a bounded offset, and ablate the print LUT on a few shots before copying a chain to many.
- Balance on the whole frame: measure the subject, and mask sky by colour, never by brightness.
- Overwrite the user's balance node: do exposure on a node of your own.
- Treat a RED clip like another camera: its input transform is hand-built once in the GUI, then copied within RED.
- Enable the user's disabled clips to test, or treat an already display-referred clip as camera input.
- Judge the grade from numbers alone: the contact sheet in timeline order decides, numbers support it.

## References (all in this skill)
[picture finishing](references/picture-finishing.md) (start here), [color node workflow](references/color-node-workflow.md) (chains, measuring, the traps measured on a real grade, overlay text), [conform to a reference](references/grade-conform-workflow.md) (adding clips to a graded cut; solver `scripts/grade_conform_solver.py`, example `references/grade-conform-solver-example.py`).
