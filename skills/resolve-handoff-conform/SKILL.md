---
name: resolve-handoff-conform
description: >-
  Hand graded footage from DaVinci Resolve to Premiere Pro or a remote editor. Use when choosing between H.265 and ProRes, preparing 4K files small enough to upload, fixing HLG highlights before baking a look or testing four clips before a full export. Read resolve-core first.
---

# Handoff to another editor

Read [resolve-core](../resolve-core/SKILL.md) first. Its rules and report format apply here.

## Decide who makes the final picture
| Plan | Send | Rough size for 2 hours |
|---|---|---|
| They cut, you finish | 1080p 10-bit H.265 at 6 to 8 Mb/s, with an XML or `.drp` | 5 to 7 GB |
| They cut and deliver 4K | 4K 10-bit H.265 at 25 to 42 Mb/s, with an FCP 7 XML | 22 to 38 GB |

## File settings
- 10-bit 4:2:0 H.265 in a `.mov` tagged `hvc1` and Rec.709. Many computers cannot play 4:2:2 H.265 in hardware.
- Keyframe every 12 frames. [measured against ProRes 422 HQ on two shoots] 32 Mb/s scored VMAF 98.9 and 25 Mb/s scored 98.4. All-intra at 35 Mb/s was larger and no better on busy shots.
- All-intra H.265 failed to encode in Resolve on an Intel Mac.
- 48 kHz 24-bit PCM sound.
- Keep the camera file names and timecode so the XML relinks.
- Send the original recorder files and point to them with in and out points. Do not cut them up.

## Test four clips first
Work on a duplicate timeline and save a `.drp` backup.
1. Choose one Log clip, one HLG clip, one slow motion clip and one clip with separate sound.
2. Compare stills before and after the look. Convert HLG with a transform that maps both colour and brightness. A gamma change alone clips highlights.
3. Check each file with `ffprobe`: size, frame rate, `yuv420p10le`, `bt709`, timecode, frame count and sound.
4. Check the XML with `xmllint`, then open it in the destination editor.
5. Work out the full upload size from these four and tell the user.

## If something fails
| Problem | Do |
|---|---|
| Media is offline in Premiere | Compare file names and timecode with the XML. |
| Highlights look flat or clipped | Fix the HLG transform and test that clip again. |
| Playback stutters | Confirm the file is 4:2:0, not 4:2:2. |

## After
Report the test results, total size and what was not checked. The scores above are from two shoots; test your own footage.
