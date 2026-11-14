---
name: resolve-finishing
description: Legacy name only. Finishing work is now split. Use resolve-color for grading and matching, resolve-fairlight for audio and music, resolve-editing for titles and graphics placement. Read resolve-core first.
---

# Resolve finishing (router)

This skill was split. Read [resolve-core](../resolve-core/SKILL.md) first, then pick:
- Grading, matching, ACES and node chains, LUTs: `resolve-color`.
- Dialogue lanes, levels, music beds, ambience, SFX, voiceover: `resolve-fairlight`.
- Titles and Fusion title templates: `resolve-editing` (`references/fusion-title-macros.md`; place them with `place_title.py` in resolve-core).
- Review renders: verify the rendered file itself (duration, picture and sound at sample points, correct tracks); see `resolve-color/references/picture-finishing.md`.
