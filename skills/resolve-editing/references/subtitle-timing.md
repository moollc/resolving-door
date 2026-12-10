# Dialogue subtitle timing and handoff

Use this when proofing captions on a locked cut, restoring captions after a mix revision, or delivering an SRT. Keep dialogue captions editable on a subtitle track. For a versioned revision, work in the copy. Take a baseline of picture, audio, and existing caption text and frame spans. Use the core guard for its supported tracks and read the caption track separately.

## Sync the replacement mix

- Check that the replacement is a full mix or a stem before placing it. Compare waveforms against the existing cut over several unchanged windows near the head, middle and tail. Record the lag in samples and verify it after placement. A single measured offset can correct a fixed delay. A changing offset calls for checking sample rates, edits and drift.
- Check that the replacement covers the intended picture span after alignment. Preserve the original on the revision when useful. If the new file is a full mix, mute the old mix in the copy and confirm there is only one active mix.
- Transcribe restored dialogue from the aligned replacement. Include surrounding words so the first and last cue join cleanly to the retained captions. Check both ends of the repaired passage and retire any placeholder caption that occupied it.

## Time cues to speech and cuts

1. Establish the cut list in timeline-relative frames. Use timeline edit points when they describe the picture. A flattened picture clip needs scene detection. For a constant-frame-rate reference covering the sequence from its first frame, this FFmpeg command produces timestamped candidates.

   ```sh
   ffmpeg -hide_banner -nostdin -i "$reference" -an \
     -vf "scale=320:-2,select='gt(scene,0.25)',metadata=print:key=lavfi.scene_score:file=scene-candidates.txt" \
     -f null -
   ```

   Treat the threshold as a starting point. Subtract the first picture frame timestamp from each candidate timestamp, then map the elapsed time to sequence frames using the exact frame rate. If using raw PTS ticks, convert them to time with the filter time base first. The log's `frame:` counter indexes selected results. Check suspect peaks against the frames around them for flashes, motion, and double detections.

2. Keep starts near the spoken phrase. Within continuous speech, hold the outgoing cue until the next starts when a short blank would flash the subtitle off. Roughly half a second is a useful review threshold. Preserve meaningful pauses and speaker changes. Combine adjacent short fragments when a single cue reads naturally.
3. Use a verified picture cut close to a cue's planned out point when the words have finished and the cue has had enough reading time. Let it cross a cut when the phrase, timing, or reading time calls for it. Read the first and last frames around adjusted boundaries and check for repeated blank frames between cues.

## Export and verify

- Track frame ranges as `[in, out)`. For an SRT, subtract the sequence start frame and convert each endpoint using the exact rational rate, rounding once to milliseconds. At 29.97 fps, elapsed seconds are `relative_frames * 1001 / 30000`. Check cue count, text, order, positive duration, and overlap.
- Keep appearance in the editor's caption track style and deliver the plain SRT as a sidecar. For a cross-platform handoff, verify a common font on both target systems. White Arial with a black background at 50% opacity is one option when the brief calls for it. Check on both bright and dark shots and against lower thirds.
- Reimport when the handoff calls for editable captions in the destination editor. Compare the saved caption track's text and absolute frame positions with the frame plan. **[measured, Premiere Pro 26.3 at 29.97 fps]** The final out point landed a frame early in two SRT imports even though the preceding cues matched. Correct a discrepancy in the destination editor and read it back again.
