# FX6 test tree (WIP)
Rebuild the test graph from the recipe below. This is a diagnostic record of the disconnected output transform.
Use a new grade version on a pilot clip. Inspect the graph connections before applying any saved grade.

Known fault: the output CST (node 4) does nothing, so the pair is not neutral (luma 82 vs 103 raw, saturation 0.14 vs 0.34). Do not use as a finished look. See [the round-trip diagnosis](../grading-lessons-node-workflow.md).

```json
{
  "clip": "FX6-clip.MXF (Sony FX6, S-Cinetone 8-bit, project timeline Rec.709 Scene, no colour management)",
  "version": "Lessons_tree_v1",
  "nodes": [
    {"n": 1, "role": "CST in", "tool": "Color Space Transform (OFX)", "input": "Use timeline", "output": "DaVinci Wide Gamut / DaVinci Intermediate", "tone_mapping": "None", "gamut_mapping": "None"},
    {"n": 2, "role": "empty, slot for Relight (add by hand: Effects, OpenFX, ResolveFX Light, Relight)"},
    {"n": 4, "role": "CST out (position 3 in the chain)", "tool": "Color Space Transform (OFX)", "input": "DaVinci Wide Gamut / DaVinci Intermediate", "output": "Rec.709 / Rec.709", "tone_mapping": "None", "gamut_mapping": "None", "status": "inert, no visible effect"},
    {"n": 3, "role": "empty, last in the chain"}
  ],
  "lesson_tree_target": "see section 3 of ../grading-lessons-node-workflow.md"
}
```

Checked inside the saved file (grade body decompressed): two `com.blackmagicdesign.resolvefx.colorspacetransformv2` nodes. First: output DWG_COLORSPACE, DAV_INTER_OETF_GAMMA, tone mapping TM_NONE (input left on Use timeline). Second: input DWG_COLORSPACE and DAV_INTER_OETF_GAMMA, output REC709_COLORSPACE and REC709_GAMMA, TM_NONE. So the settings are saved correctly; the second node was not connected to the chain (section 12 of the diagnosis). The empty node 2 and last empty node are carried too. Relight is not in this file: add it by hand into node 2.
