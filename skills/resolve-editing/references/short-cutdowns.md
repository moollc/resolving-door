# Short silent cutdowns: choosing the shot, the frames and the timing

For social and billboard cutdowns: one held shot per scene, silent, then a 2 s animated end title. Read it before picking any short, one-beat cutdown. The numbers were calibrated on one set of footage (23.976 fps, 2048x1080, R3D); re-measure on other footage before trusting them. Gate and visual rules that apply first: the "Gate before applying" and "complete beat" ground rules in [SKILL.md](../SKILL.md) and `resolve-core/scripts/inout_gate.py`.

## 1. Frame budget (estimate this before searching)
- 5 s of shot is 120 frames (5.005 s). The end title is 48 frames (2.002 s). A cutdown is therefore 168 frames (7.007 s) unless the beat is shorter.
- The working range for a shot is 60 to 120 frames and a cutdown with title is 108 to 168 frames. Never pad to 120: a beat that resolves at 98 ends at 98 and a clean 60 frame beat beats a 120 frame one that runs on into the next move.
- Floor for any shot, insert included: about 50 frames (2 s). A 32 frame reaction insert left a viewer disoriented and had to be lengthened. Cut a shot shorter than that only if it is the title's partner and say so.
- If the beat is under about 50 frames, pair it with a second shot of the same moment or accept a shorter total. If it is over 120, tighten to the beat. Do not slow the footage to fill time.
- Plan the budget per scene as: shot frames (96 to 120) plus 48 title and plan a compilation as the sum of shots plus 48 frames between every pair when the user wants gaps.
- Resolve reports a source start frame about one frame lower than the one requested (requested 540, read back 539). Quote the read-back number and expect the in point to be one frame early.

## 2. Timing: the three frames that define a beat
Find, in source frames, **A** where the action starts, **P** where the expression or gesture peaks, **S** where it settles.
- **In = A, plus 0 to 6 frames, once the subject is established.** Start as the motion begins. No idle lead, no subject waiting. If an object is involved, start where it is already in the hand and being used, not on picking it up.
- **Out = S, plus 6 to 12 frames of hold** and always **before the next, different motion starts**. Typical outs:
  - A hand rests on something and the person is about to move on: cut before that move, because a new action needs a much longer hold.
  - Someone is about to turn their head or look away: end before the look, so the shot does not leave the viewer waiting for what they see.
  - Someone laughs, then settles: end on the settle, not while they keep talking.
  - Someone reaches for a door: end before the reach, because it commits the cut to the whole sequence.
  - Two people lean in for a hug: end on the settled smile just before the lean, or hold until the hug lands. Never cut between the two.
  - An eyeline that leaves frame must be answered by the next shot or cut before.
  - A second person is about to enter: end before they do.
- A held expression (a smile, a look) can be the last 12 frames. A gesture (a point, a wave, a step) cannot, unless the next beat is clearly the title.
- Window length = (S + hold) minus (A minus lead). Check it is 96 to 120 frames, then check the first 12 frames and the next 24 still build (the gate does this).
- Observed beat lengths, as a starting estimate only: reach and place an object about 100 to 160 frames; turn to a smile 60 to 80 frames; clapping about 60; a laugh with a lean-in about 40 to 60 frames; a hug landing 30 to 60 frames. One 120-frame window holds one beat plus its settle, not two beats.

## 3. How many frames to look at (search cost)
1. Coarse: one row per clip, 5 tiles each (`resolve-core/scripts/review_grids.py clips`). Pick clips by framing and emotion first, not by the action.
2. Dense: 24 to 30 tiles over the candidate stretch at 8 to 24 frame steps (`review_grids.py grid`). Mark A, P and S from it.
3. Gate: run `inout_gate.py` on three or four start offsets 8 to 12 frames apart with the planned length, read the sheets, pick the start where all four checks pass and the picture reads.
4. Look at 12 frames before the in and 12 after the out.
A scene of about 20 clips took 2 coarse sheets, 2 dense grids, 4 gate runs and 2 gate sheets. Tiles at 288 px name the beat and show whether a face reads; they do not show focus, so say what was not judged.

## 4. Visual arrangement and interpretation: what makes a shot selectable
Pick the shot where, in order:
1. **The beat is complete inside the frame**: place, turn, smile; lean in, laugh, settle. Nothing hands off out of frame at the end.
2. **Faces read.** A close or medium shot with the face turned toward camera or in clear profile beats a wide shot of the same action.
3. **The emotion is shared and visible on the end frames.** Two people laughing together beats one animated face and one blank one. If the subject is expressionless for the whole window, the shot is wrong, not the trim.
4. **One clear subject, one clear gesture**, with the secondary person entering only after the out.
5. **Motion has somewhere to go inside the frame** and ends on a settled hold, not at the top of a swing.
6. **No back to back repeats of one set-up.** Check the neighbouring scenes: two scenes from the same coverage with the same framing look like one.
Reject: static from start to finish; idle first second; an end on a hand-off off screen; an out that lands on the peak of a gesture; a face that never reads.

## 5. When the footage will not give a good version: overlay, do not delete
If the user's cut stays, but a better moment exists in other coverage, find it and overlay it on the track above, keep the original underneath, copy the grade from a shot of the same set-up and say what was overlaid and where. In a compilation the overlay is on V2; in a per-cut timeline with a title stack it sits on the top video track, away from the title tracks. Do not edit the user's per-cut timeline: build a new one, name it for the change and leave it open (see the "leave the requested timeline open" rule in resolve-core).

## 6. Reading the user's marks and their edits
- When the user gives times ("end 3:23", "start 1:11 later") they are measured from the current in point of the shot as it sits in the timeline they are reviewing (the whole select clip as placed), last frame inclusive, 24 frames a second. So 3:23 is 3 x 24 + 23 = 95 frames after the in and the shot is 96 frames long. A start moved "1:11 later" is 35 frames. State the convention and the resulting source frames in the reply.
- Read the timeline as it is now before rebuilding from an earlier build record. Differences between the record and the timeline are the user's own edits. Keep them. Disabled clips mean left out.
- On a user-trimmed clip, Resolve's `GetSourceStartFrame` reads one lower than `GetLeftOffset`. Use the left offset as the in point, say so and accept the one frame, which is inside the tolerance of a hand mark.
- No usable shot means no shot. Drop the scene from the selects instead of keeping it weak.

## 7. Focus and camera moves (stills at 288 px cannot judge these)
- Never take the last 24 frames of a take: operators swing or reframe as the take ends. A contact sheet does not show it.
- Check focus on the subject's face in a full size crop at the in, the middle and the out, not on the 288 px tile. If the subject is soft in the window, reject it even when the motion is good.
- Dense frames at 3 frame steps around the out (and the in) show a swing starting; look at them before accepting an out that sits near the end of a take.

## 8. Compilations: what a hand-made recut tends to pick
Observations from one recut (reviewed from stills, not played), not yet rules, so keep checking them on the next job.
- **Whole arc from one take beats an insert pair.** A take that holds the arrival, the action and the reaction beats a shot plus a reaction insert.
- **Length follows the arc, not 5 s.** Single beat: 50 to 77 frames. Two or three beats that escalate: 136 to 186 frames (5.7 to 7.8 s). The 96 to 120 range above is for the 7 s silent cutdown; it is not a rule for a compilation.
- **One subject, wide then close.** A 50 frame wide followed by a 60 frame close-up of the same person, so the face finally reads. Pair a wide with its close rather than hold the wide.
- **Escalation, then a shared held expression.** People gather, turn, smile together, then settle. The final steps drop to about 5 to 11 on the motion scale below.
- **Motion numbers** (`resolve-core/scripts/timeline_review.py`, mean grey change per 12 frames): 19 to 48. Nothing near the static band (under 5). Opening step 18 to 38: action already underway in every pick. Closing step 11 to 33 on most; higher where a white dip sits on the tail, so read that one on the sheet.
- **What to check on every pick:** (1) a start covered by a person or out of focus; (2) an end that is still moving; (3) a tail that fades or washes to white: confirm it is an intended transition; (4) people cropped by a vertical window (see [vertical reframe](vertical-reframe.md)).
