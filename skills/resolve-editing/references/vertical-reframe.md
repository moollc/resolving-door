# Reframe a timeline to another aspect ratio (vertical, square)

Measured on Resolve 21.1: a 2048x1080 cut to 1080x1440, 6144x3240 RED sources. Tool: `scripts/reframe_vertical.py` (run with no arguments for usage). Do not rebuild this by hand.

**Status: `--verify` ran live on the open reframed timeline (read-only: settings read back OK, pans compared with the plan and the editor's later edits left alone, 5 check stills and the sheet exported in 4 s, nothing written, no timeline switch). The duplicate-and-set-size step ran by hand the same day with the same calls, but the script's own duplicate path has not run; it switches the open timeline, so get the editor's go before using it on an open cut. Use `--verify` first on any reframed timeline.**

## Steps (one command does 2 to 6)
1. Full-frame look first: a still per shot (start, middle, end) from the source timeline (`resolve-core/scripts/stills.py`). Read off where the subject sits across the frame, 0 = left, 1 = right, one number per shot. Where two people are further apart than the new window (about 40% of the width for 1080x1440 from 16:9), pick one and say so in the report.
2. `DuplicateTimeline` the open source timeline (source stays untouched; prove it with `guard.py diff`).
3. On the copy: `SetSetting('useCustomSettings','1')`, `timelineResolutionWidth`, `timelineResolutionHeight` (strings), `timelineInputResMismatchBehavior = 'scaleToCrop'` (fill the frame, crop the rest). Read all four back.
4. Per V1 item: `SetProperty('Pan', value)`; read back.
5. Pan rule: Pan is in FIT-scale pixels, applied before the fill enlargement. `Pan = (0.5 - x) * fit_width`, `fit_width = source_w * min(W/source_w, H/source_h)`; positive moves the picture right. Using output pixels instead gave a 2.5x overshoot and black edges (6144 into 1080x1440). Limit = `(fill_w - W)/2 * fit/fill`.
6. Check stills of each item on the finished timeline; look at them (contact sheet). A black edge means the pan is past the limit.

## Limits and traps
- Pan is static per clip: the API has no keyframes for it. Subject movement inside a shot is not followed; say so.
- Tilt (up and down) is not handled: sign and units unmeasured.
- Pan read from a timeline that is NOT open comes back scaled to the project resolution (2048/1080 = 1.896 times the value on the open timeline). Compare pans only on the open timeline.
- Matching by clip-name prefix survives the editor splitting a clip (both halves get the same pan); a new clip with no prefix stops the run, by design.
- Re-running `--no-dup` overwrites any pan the editor has since adjusted: read the open timeline first (`--dry-run` shows current values) and ask before re-applying.
- Resolve 21.1 has no `Timeline.ExportFrame`; stills come from moving the playhead and `Project.ExportCurrentFrameAsStill` on the current page (no page switch, about 0.3 s a frame, run in your own python, the sandboxed `run_script` has a 10 s limit).
- Wide shots with several people usually cut someone off; list them in the report with the alternative framing.
