# Find and place a coverage insert for an action

Use when the editor marks an in and out and asks for another angle of an action ("a medium or close of the person walking around the bench to the spot"). Tested 7 Nov 2026 on Resolve 21.1 on a real project. Tags: [measured] seen on the real project, [inferred] not proven.

## Rules from the editor
- Never cut to the same shot size as the shot underneath unless the editor asks for it (montage). If the marked shot is a wide, the insert must be a medium or a close. A different camera at the same size does not count. [measured: I offered an FX6 medium-wide against a RED wide and the editor rejected it; say plainly "only a wide exists" when that is the case, never call it a medium]
- Keep screen direction. The mover must travel the same way in both angles (here left to right).
- Marked range is the editor's. Cover it fully unless a visible continuity break forces a later start; then say so.
- Picture only: do not add audio; the dialogue underneath stays continuous.

## Find the angle (read-only, no playhead move)
1. Read the marks (`timeline.GetMarkInOut()`), the items under them, and an exported composite frame (look at it first: shot size, direction, props).
2. List candidate clips by bin (all cameras). Names repeat across bins (for example "Audio References"); filter on the bin path so each clip appears once. Different cameras run different timecode clocks (RED 12:46 to 16:43, FX6 01:23 to 05:10), so timecode does not tell you which clips cover the same take.
3. Sample every candidate with `MediaPoolItem.ExportFrame(frame, {'outputType':'encodedString','encodedImageFormat':'jpg','maxDimension':240})` (base64 jpg; does not move the playhead): eight frames per clip into one contact sheet per six clips, then look. Zoom in (every 12 to 72 frames, 384 px or more) only on the clips that show the action at the wanted size.
4. Judge shot size on the sheet. Reject candidates that match the underlying size. Prefer a handheld or following shot that ends on the destination (the spot, the tape) since it shows the whole move.
5. Choose the source range of the same length as the marks (or the part that needs covering). Different takes move at different speeds; pick the range where the move lands near the same beats, and report where it does not.

- [measured] Pick the source range by the BEAT, not only the end point. I chose A010 source 1768-1896 because it ended on her arriving at the tape, but that began after the movement the cut needed (her coming around the table); the editor rolled it back to source 1704-1757 and kept the arrival as a separate close (A026) on V2. Start the insert where the move starts, include the beat that carries the story, and offer the arrival as a second shot instead of stretching one insert to cover both.
- Expect the editor to re-cut after you place an insert: they trim it, move it and add their own clips. Re-read the item list before any later write and never assume your clip is still where you left it.

## Place it
- `MediaPool.AppendToTimeline([{'mediaPoolItem':item,'startFrame':a,'endFrame':b,'mediaType':1,'trackIndex':N,'recordFrame':startFrame_of_timeline+frame}])`. `endFrame` is EXCLUSIVE (duration = endFrame - startFrame; see `resolve-core/references/api-recipes.md`): a 130 frame request written with an inclusive end came out 129, so ask for `startFrame + length`. Check the V track is free first. Audio items must be unchanged (count before and after).
- [measured] Append clears the in and out marks and moves the playhead. Read both first (`GetMarkInOut`, `GetCurrentTimecode`) and restore with `SetMarkInOut(in,out,'all')` and `SetCurrentTimecode`. Save with `ProjectManager.SaveProject()`.
- Use the track convention of the timeline you are in (read where the editor's own inserts sit). On one tested cut it was RED takes on V1 and V2, the second camera on V3; do not carry that to another project.
- To remove your own earlier insert: `Timeline.DeleteClips([item], False)` (a timeline edit, not a file deletion). Tell the editor.

## Grade the insert to its neighbours
- AddVersion on the new item, then CopyGrades from a same-structure item (see resolve-color `references/grade-conform-workflow.md`). [measured] A copied grade is not enough across takes: RED A010 came out about twice as bright as A012 with the identical chain (median 0.68 against 0.28) because the takes were exposed differently. Measure whole-frame median, p90, saturation and p99 against the neighbour, then trim.
- The chain's node numbers shift when a clip has an extra node (A012 has an extra Log Grade node 3, so ACES out is node 5, not 4). Read the labels with `GetNodeLabel(n)` and probe the chosen node with an identity CDL before writing to it.

- Grading solves move the playhead on every try; follow resolve-color `references/grade-conform-workflow.md` section 5b (one frame per try, visible tolerance, about 12 tries, warn the editor).

## Verify
- Export composite frames through the whole range (every 15 frames) and look at one sheet beside the underlying shot: size, direction, colour and the move landing. Stills are not playback; ask the editor to play it.
- Record in the project's handoff file: item, source range, grade version, what differs from the underlying take (props, pace). Release your editor claim if the project uses claims.
