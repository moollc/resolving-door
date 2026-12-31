# Grading lessons: node tree and workflow, plus Relight

Source: two lessons studied, re read with the node tree screenshots. See the [timed lesson notes](lesson-stills/lessons.md). Nothing here has been run on our footage yet. Items marked (inference) are a reading, not something the colourist said or showed.

Lessons:
- **Masterclass**: "How I Grade this Ad", a 13.6 minute Christmas commercial (ARRI LogC). Only an Arabic caption file exists, so wording comes from that plus the screen.
- **Secrets**: "5 Color Grading Secrets That Make Pro Filmmakers Stand Out", 7 minutes, S-Log3.

## 1. The masterclass node tree, node by node

He says 17 nodes, a fixed tree reused across 13 versions of the ad, "17 nodes does not mean I use all of them, it gives me room". He shows it as 3 in series, 4 in parallel, 3 in series, 4 in parallel, 2 at the end. From the screenshot the two parallel mixers are extra layer-mixer nodes, so the screen shows 16 grading nodes plus 2 mixers.

| Node | What it does | Evidence |
|---|---|---|
| 01 | CST in: camera log and gamut to DaVinci Wide Gamut Intermediate | lesson section 09 |
| 02 | Base exposure and balance. HDR wheels, Global exposure up a little, saturation trimmed, skin checked on the vectorscope skin line | lesson section 10 |
| 03 | Tame the practical lamp. Soft window around it, Highlights and Gain down, then warmed with colour temperature | lesson section 12 |
| 04, 06, 07, 08 (parallel, into mixer) | 04 soft window on the subject, lifted with Gain and warmed. 06 the same window inverted so the outside gets its own lift. 07 the red scarf: 3D qualifier, matte cleaned, tracked window protecting the skin, Sat vs Lum curve pulls luminance down where saturation is highest, then a touch less saturation. 08 not explained on screen, it carries an effect icon (inference: a spare) | lesson section 13, 14 |
| 09, 10 | Serial trims after the mixer. Not explained on screen (inference: spare nodes kept for per shot fixes) | |
| 11 (labelled 709) | CST out: DaVinci Wide Gamut to Rec.709 Gamma 2.4 | lesson section 09 `M_0403` |
| 12, 14, 15, 16 (parallel, into mixer) | Look effects done after the 709 conversion: halation, bloom, glow, grain. Kept very subtle, effect strength pulled from maximum to minimum | lesson section 15 |
| 18 (labelled 2383) | Compound node: Kodak 2383 film print LUT. Inside: gamma 2.4 out, Cine Film Log in, then the print LUT | lesson section 11 |
| 17 | Final trim after the print LUT | |

Why he builds it this way:
1. Grade in a wide intermediate space, check in Rec.709. The output CST sits before the last nodes, not at the very end, because halation and grain look better after the 709 conversion. He only puts a CST last when making an HDR version.
2. Turn each new node on and off after finishing it, to prove it improved the picture. Play the clip first: never grade from the first frame (his subject's face brightens as he moves).
3. Read the scopes before touching anything. The flare in the waveform was just the lamp, so he left it for its own node.
4. Parallel nodes let him lift the subject and, separately, the inverted outside without one move undoing the other.
5. The film print LUT goes near the end so every node above works on the wide image.

## 2. The five Secrets, as workflow rules

Stills `01` to `05`.
1. **Add saturation without hurting luminance or hue.** Colour Space HSV, Channels: turn off 1 (hue) and 3 (value), then push Gain. Only saturation moves, skin stays clean.
2. **Editable Splines** in Curves (three dot menu) for a smooth S curve. Lift the shadows and pull the highlights down for the soft, milky look, with contrast kept.
3. **Color Slice** keys a colour with no mask or qualifier (jacket yellow to red). Good for a quick hue shift, saturation and brightness on the same slice.
4. **Layer Mixer nodes** (Opt+L) protect a keyed area: grade and key the skin in the upper layer, later nodes then only touch the background. Without it, a later move wrecks the skin grade.
5. **LUT on the last node**, grade the log underneath. A LUT on the first node chokes the colour before the later nodes work (the Color Warper shows it at the edge), LUT last leaves room and the push happens only at the end.

## 3. Our tree, built from both lessons ([inferred], try it on one clip first)

1. CST in (camera log and gamut to DaVinci Wide Gamut Intermediate). For R3D see `red-ipp2.md`. For the Sony FX6 clips see section 5.
2. Base exposure and balance, skin on the skin line.
3. Practical or hot spot fix (window, Highlights, Gain).
4. Parallel group: subject lift, inverted outside, targeted fixes (qualifier plus tracked skin protection, Sat vs Lum curve). Relight sits here or just before (section 4).
5. Serial trims.
6. CST out to Rec.709 Gamma 2.4.
7. Parallel group: halation, glow, grain, subtle.
8. Look or print LUT, last.
9. Final trim.
Every node: on and off check, scopes, play the clip, check skin.

## 4. Relight (Resolve Studio, Color page)

The two lessons do not use Relight, so everything here is outside the videos. What I verified: the Resolve changelog lists a Relight tool and "up to 2x faster Relight" in 21 (3 Jun 2026); Resolve 21.1 is running here. The scripting API search failed with a Python library error, so I do not know yet whether a script can add or set Relight. Do not rely on a script for it: assume it is added by hand in the Color page (Effects, OpenFX, ResolveFX Light).

How to use it ([inferred], try it on one clip first):
- Serial node after the base exposure, inside the wide intermediate grade, before the parallel group.
- Use it for one subtle key or rim light on the subject. Keep it low strength, as the masterclass keeps every effect subtle.
- Isolate it with a Magic Mask or Depth Map (both exist in 20 and 21) so only the subject is relit and the background keeps its own node.
- Check the skin on the vectorscope after and play the clip, because relight on a moving subject can shimmer.
- On and off check before moving on.

## 5. The test clip

Sony FX6 XAVC 3840x2160, 24 fps, 2 nodes, one version. The project is DaVinci YRGB with timeline and output both Rec.709 (Scene), so no colour management is set up yet. Before copying the masterclass tree here, decide with the editor whether to add the CST in and out nodes (the lessons say yes) or grade straight in Rec.709.

## 6. First test on the FX6 clip, measured
Version `Lessons_tree_v1` on `FX6-clip.MXF` (Version 1, the editor's own grade, was not touched). Built by screen: node 1 CST (input Use timeline = Rec.709 Scene, output DaVinci Wide Gamut / DaVinci Intermediate), an empty node for Relight, node 4 CST (input DaVinci Wide Gamut / DaVinci Intermediate, output Use timeline), one empty trailing node. Tone mapping and gamut mapping set to None on both CSTs.
Measured on an exported still of the same frame, CST pair on versus off: luma mean 82.4 vs 103.2, 99th percentile 153.6 vs 219.4, mean saturation 0.138 vs 0.341. So the pair is NOT neutral yet: the picture gets flatter and much less saturated. Cause not found. Next test: set both ends explicitly (Rec.709 and Rec.709 (Scene)) instead of Use timeline and disable each node alone to see which one moves the image. Do not grade or add Relight until the pair round-trips to within a few percent.

## 7. Viewer and scopes check of the CST round trip
The viewer and parade were compared in four states on the same frame.
1. Version 1 (the editor's grade) and the test tree with node 1 off look the same: vivid greens, parade peaks near 768 to 896.
2. Test tree all on: flat and desaturated, parade squeezed to about 512 to 640. Matches the exported stills (luma 82 vs 103, saturation 0.14 vs 0.34).
3. Node 4 (CST out, now set explicitly DaVinci Wide Gamut / DaVinci Intermediate to Rec.709 / Rec.709) off: identical to all on. So node 4 still does nothing, with the right settings as well as with "Use timeline".
4. Node 3 (empty, last) off: identical too. Not the cause.
5. Odd clue: node thumbnails show 04 vivid but 03 after it dull, although 03 is empty. Thumbnails may be stale, so this is not proof.
6. Rule kept: after each GUI step take the viewer and parade, not only the settings panel. A settings panel can look right while the picture does not move.
7. Next tests, one at a time: put the CST out on the last node instead of the third; change node 4 to an extreme setting to see whether the viewer reacts at all; try the Rec.709-A gamma entry. Do not build the lesson tree until the pair returns luma and saturation to within a few percent of the raw frame.
8. Slip this round: clicks on node positions missed because the panel layout had changed (node 04 stayed selected). Nothing was changed, proven by `guard.py diff`. Take a screenshot before each node click when the Effects panel was opened or closed.

## 8. Saved node tree
The [working recipe](node-trees/fx6-cst-relight-WIP.md) records the incomplete test graph. Build a fresh local version before testing.

## 9. What the scripting API can and cannot do for grading trees (checked against the installed README.md and DaVinciResolveScript.pyi, Resolve 21.2.x)
The local docs answer this, so read them first.
Can do:
1. `Resolve.GetEffectsList("video")` lists 130 effects with ids, for example `Resolve FX/Resolve FX Refine/Relight`, `Resolve FX/Resolve FX Color/Color Space Transform`, `Resolve FX/Resolve FX Refine/Depth Map`, `Resolve FX/Resolve FX OpenColorIO/OCIO Color Space`.
2. `TimelineItem.AddEffect("ofx", id)`, `GetEffects`, `DeleteEffects` and `Effect.GetIsEnabled/SetIsEnabled/SetIndex`. Read back after each call. These are clip effects: `GetEffects("ofx")` returned 0 on a clip that has a Relight NODE, so they are not the same thing as a Color page node tool.
3. Graph (node tree): `GetNumNodes`, `GetToolsInNode`, `Get/SetNodeEnabled`, `Get/SetNodeLabel`, `Get/SetNodeColor`, `Get/SetLUT`, `SetNodeCacheMode`, `ResetAllGrades` and `ApplyGradeFromDRX(path, gradeMode)`. Item level: `SetCDL`, `GetCDL`, `CopyGrades`, `Timeline.GrabStill`, gallery `ExportStills` as drx.
4. `TimelineItem.CreateMagicMask("F"|"B"|"BI")` and `RegenerateMagicMask()`. Look at the mask after each call. The stub gives no way to say which subject to mask, so expect the face to be marked once in the UI.
Cannot do (no function in the stubs): add, delete or wire nodes; read or set any OFX parameter (CST colour spaces, Relight light position and strength, Depth Map settings).
Practical route: build a tree by hand once, save it as a DRX (`node-trees/`) and apply it by script with `Graph.ApplyGradeFromDRX`. A DRX carries the nodes and the OFX parameters (checked: both CST nodes and their settings are inside the saved WIP file). Editing a DRX by hand (zstd compressed protobuf) to change a parameter is possible in principle: do it on a copy of the file only.

## 10. Tree applied by script (corrected in sections 11 and 12: the node was unwired, it was the GUI step)
`resolve-core/scripts/apply_drx.py` adds a NEW version on the clip under the playhead, applies a DRX with `Graph.ApplyGradeFromDRX`, reads the nodes back, optionally exports stills with each OFX node off and loads the previous version again (dry run first; refuses an existing version name or a different clip name). Run on the saved WIP tree:
1. Nodes read back correctly: 4 nodes, CST on node 1 and node 4.
2. All on: luma 77.4, p99 122.3, saturation 0.118. Node 4 off: identical. Node 1 off: raw (luma 103.2, saturation 0.341). So the CST out node has no effect even when applied from a saved file by script.
3. Other routes: second CST instance sharing state with the first, node cache mode, placing the out CST on the last node, replacing both CSTs with generated 3D LUTs (inverse of DaVinci Intermediate and the DWG to Rec.709 matrix, written in code and set with `Graph.SetLUT`). The LUT route is fully scriptable.

## 11. FX6 face lift and neutral round trip from code

The same frame passed all three still tests.

1. Face lift. A DCTL on the first node of a copied grade creates a soft oval window using pixel position. Relight preview is off on the copy. Face mean luma rises 7.57 percent, both measured tree regions have zero change. The maximum channel change is 7 of 255. The window is fixed in place, so check movement and track the face before use on the whole shot.
2. CST fault. The saved tree had the output CST sitting beside the serial path with no connection. The picture changed when the input CST was on, but the output node did nothing. Reading the saved graph showed node ID 5 was absent from the links. Linking node 6 to node 5 and sending the output from node 5 gave a neutral round trip. Mean luma, p99 and mean saturation were within 0.22 percent of raw. Cache off alone had no effect.
3. DRX edits work. The grade body starts with one header byte and a zstd frame. When writing back, include the decompressed size in the zstd header and omit the checksum to match this export. A stream without the size returned success from the API yet restored only one empty node. Always read nodes and look at the picture. Changing the Relight position moved the preview peak from 1102,309 to 781,361 in a 1920 by 1080 still. Changing the first CST gamma to Rec.709 also changed the picture. The general position helper is `resolve-core/scripts/drx_relight_position.py`.
4. Magic Mask returned false on an empty node. Attempts to turn off the Relight preview by changing guessed grade flags or OFX parameters left the preview visible. A DCTL window worked on the pilot instead. No claim of a tracked mask or motion test.
5. Version 1 was restored after each test. Final version, three nodes, enabled states, tools, marks, flags and playhead read back as before. The guard compared 116 items with no changes.

## 12. Correction: the dead CST out node was unwired, Resolve did not ignore it
Inspection of the saved graph exposed the cause. The output CST (node ID 5, API index 4) had no link at all. Links ran 3 to 4 and 4 to 6 with the output taken from 6, so the node held an effect but sat outside the chain. Stray keystrokes in the GUI step made it. Section 7 item 3 and section 10 item 2 and the claim "it is Resolve, not the GUI drag" were wrong.
Verified correction: wire the node into the chain in the saved graph. Result against raw on the test frame: luma 103.1 vs 103.2, p99 219.2 vs 219.4, saturation 0.340 vs 0.341 (within 0.3 percent). Disabling the wired CST out reproduces the dull picture.
Rule: after dragging an effect onto a node or adding nodes with shortcuts, read the graph links as well as `GetToolsInNode`. A node can hold an effect and still sit outside the chain.
Also measured: a spatial DCTL set with `Graph.SetLUT` gives a soft face window (face +7.6 percent mean luma, tree areas unchanged to the pixel on the pilot frame, window fixed in place); DRX parameters can be edited in code (zstd frame needs the content size and no checksum).
