# Study a reference timeline, then port its practices

Use when the user says "do it the way that timeline was done" ("apply the practices of the finished promo to the new cut"). The user is naming a finished piece as the standard for cut, music, sound effects, grade and graphics. Read it; do not copy from memory of the handoffs.

## 1. Pick the right timeline
- Timelines are often versioned and renamed (for example `Promo - v1` and `Promo-v1` can differ by a hyphen and by 23 s). List every timeline with its length, track count and item counts and say which you used; ask only if the choice changes the work.
- The newest handoffs describe what the editor did later; the timeline is the truth.

## 2. Dump it read-only
`python3 skills/resolve-core/scripts/dump_timeline.py "<name>" /abs/out.json` writes every item with track, record range, enabled flag, grade version and node labels, and clip gain. Nothing is written to Resolve; it works on a timeline that is not open.

## 3. Read each layer and record numbers
- **Cut:** shot length per track, not one overall number. [measured] On one reference promo, V1 masters: median 5.4 s, mean 5.3 s; the whole picture (V1 plus the close-up and cutaway inserts on V2 and V3) averages 3.2 s with a median 1.9 s. Comparing one timeline's V1 with another's whole picture is wrong; compare track with track and total with total. Note what is layered (master plus inserts) and what is sequential, where each speaker's dialogue lives, which items are disabled (kept alternatives).
- **Music:** which tracks, how many clips, gain per clip, where the bed changes. Measure the loudness of the source files (`ffmpeg ... -af ebur128`) and compute the resulting level (`LUFS + gain`); the gain number alone means nothing across different tracks.
- **SFX and ambience:** named tracks, what picture each sound follows, gains, how cutaways bring their own sound.
- **Grade:** version names per item and the node labels of the chain. Note which items share a version.
- **GFX:** native template or rendered file, track, cue timing against dialogue, position, duration, text style. Read the template inputs.
- **Markers, transitions, closing sequence.**

## 4. Then dump the target the same way and compare
Put the two summaries side by side, track against track. State which differences are the user's intent (a different film) and which are gaps (no ambience at all, mixed grade versions, rendered overlays). Say plainly which comparisons are not like for like.

## 5. Port in layers, smallest and safest first
Duplicate the target timeline under the new name, then apply one layer at a time and check each with `signature()`: music, titles, then sound effects, then grade, then cut changes. Each layer ends with stills or readback and a note of what was not listened to or played.

## 6. Do not
- Treat a producer's notes as optional because the reference did something else. The notes name the changes; the reference supplies the method.
- Ship a level, a gain or a style because the reference used it; check that the new material needs it.
- Report a comparison you did not make on matching units.
