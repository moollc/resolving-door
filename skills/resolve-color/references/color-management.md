# Colour management in Resolve (decide this before any input node)

Source: four lessons studied (colourist: "where you may be going wrong" timeline colour space, 10 min; "Watch these 25 mins to FULLY understand Color Management", 25 min; the Unreal Engine lesson: Unreal Engine to Resolve, ACES and sRGB; plus the earlier node and look lessons in `Grading_Lesson_Stills`). Nothing here has been run on our footage yet. Items marked (inference) are not from a lesson.

## 1. The three stages (the whole model)
INPUT colour space -> TIMELINE colour space -> OUTPUT colour space. You always monitor the output.
- Input to timeline never clips (unless the file was already clipped). Timeline to output can clip when the output gamut is smaller.
- The timeline space is the space the Color page tools work in. Larger working space = more headroom when you push exposure or saturation. Setting it is done once at the START of a project, never mid-grade.
- Good default for mixed footage: DaVinci Wide Gamut Intermediate. Matching the footage (S-Log3 -> Sony, LogC -> ARRI) also works.
- Output: Rec.709 Gamma 2.4 for broadcast or a calibrated 2.4 monitor; Gamma 2.2 for web (lesson wording). Pick from the deliverable, not from habit.

## 2. Pick the route (one per project)
| Route | Use when | How raw (R3D) and non-raw clips are handled |
|---|---|---|
| DaVinci YRGB non-managed + CST nodes (our project today) | you want full control, mixed cameras, a look LUT last | nothing is automatic: every camera family gets its own CST input node (RED: REDWideGamutRGB + Log3G10, confirmed by RED docs and Nikon's guide, see [RED](red-ipp2.md)) |
| DaVinci YRGB Color Managed, Automatic | quick, beginners, SDR or HDR switch | raw clips (R3D, ARRI raw, BRAW) are recognised and look right; non-raw clips need Input Color Space per clip or a project default |
| DaVinci YRGB Color Managed, Custom (untick Automatic) | same, with explicit input, timeline, output and tone mapping | same as above; set timeline DWG Intermediate, output Rec.709 Gamma 2.4 |
| ACEScct (ACES 1.3) | the client or platform requires ACES, VFX interchange, several facilities | raw recognised; non-raw needs an ACES Input Transform (IDT) per clip or per media-pool selection; "No Input Transform" = linear AP0, looks wrong and is for VFX hand-off |
| ACES built by hand inside non-managed YRGB | you want ACES maths with CST-style control | ACES Transform node in (camera IDT -> ACEScct), grade nodes between, ACES Transform node out (ACEScct -> Rec.709); FX such as Film Look Creator get colour space overrides AP1 / ACEScct |

ACEScc vs ACEScct: ACEScc is the original ACES log with a slightly lower shadow point; ACEScct has a slightly lifted toe, which is easier to grade and is what most people use. ACES starts more contrasty than Resolve colour management; Resolve CM starts slightly more lifted. Neither is "right"; choose the start you prefer unless ACES is mandated. ACES changes the output transform at any time (Rec.709, P3, HDR) without redoing the grade.

## 3. Display-referred vs scene-referred
- Display-referred: grade by eye from log on the monitor. Legal and fine, but the start is not technically correct.
- Scene-referred: use the maker's transform (camera LUT or CST) to reach a correct start. A LUT fixes one output; a CST or colour management lets you change deliverable.
- Copy one CST node across all shots of the SAME camera; each camera family gets its own.

## 4. Colour-space-aware tools
- Aware (when "Use color space aware grading tools" is on, colour managed): HDR palette, Color Warper, Keyer, Curves.
- Not aware: the primary wheels (lift, gamma, gain, offset) behave like Rec.709 tools regardless of timeline space.
- In a non-managed project only the HDR tool and Color Warper are aware; Curves are not.
- Settings keys (read with `project.GetSetting` / `timeline.GetSetting`): colorScienceMode, colorSpaceInput(+Gamma), colorSpaceTimeline(+Gamma), colorSpaceOutput(+Gamma), useColorSpaceAwareGradingTools, colorAcesIDT, colorAcesODT, separateColorSpaceAndGamma.
- Our project, read: colorScienceMode davinciYRGB, timeline and output "Rec.709 (Scene)", aware tools off, ACES IDT/ODT none, input default "Rec.709 Gamma 2.4"; R3D clips (RED KOMODO 6K) have Input Color Space "Project". So RED needs the hand-built input node described in `color-node-workflow.md`. Do not change project colour settings: they affect every timeline. Ask first, then change on a duplicate project.

## 5. CST placement and node rules
Chain order, top to bottom: input CST (camera log to the working space) -> grade nodes (contrast, colour, windows, qualifiers) -> look or print LUT -> output conversion to Rec.709 Gamma 2.4 (one lesson puts the 709 conversion just before the last few nodes) -> halation, glow, grain, Dehancer. Grade underneath the input CST, never above it.
- CST in at the start of the chain; grade underneath; the output conversion (to Rec.709 Gamma 2.4) goes near the end and the look or print LUT sits after the grade so every node works on the wide image. The reason is the same as the "LUT on the last node" lesson (Secrets 5): a LUT first clips colours before you grade.
- Extra nodes for halation, grain, glow work better after the Rec.709 conversion (masterclass); Dehancer works in Rec.709 or DWG.
- Check scopes first, play the whole clip (never grade from frame one) and compare each node on/off.

## 5b. Applying this to our RED (KOMODO) clips in the current non-managed project (inference, not yet tried on our footage; fuller detail and sources in [red-ipp2.md](red-ipp2.md))
1. Read the project and timeline colour settings (section 4) and do not change them.
2. Work on a duplicate timeline. Build the input node by hand once on one R3D clip: CST input RED Log3G10 and its RED gamut, output DaVinci Wide Gamut Intermediate (or straight to Rec.709 Gamma 2.4 for a simple chain); add the output conversion to Rec.709 Gamma 2.4 (2.2 for web, ask which the deliverable is) near the end. Copy the node only to other RED clips.
3. Check scopes, play the whole clip, toggle each node on and off, look at stills, show 2 or 3 clips before scaling.
4. ACES: only if the client or platform requires it. It starts more contrasty than Resolve colour management and nothing we have read says commercial needs it.
5. A CST (or colour management) beats a single camera LUT because the LUT fixes one output, while the CST lets you choose the working space and tone mapping and switch the deliverable (2.4 to 2.2, P3, HDR) without redoing the grade.

## 6. Unknown source (stock, drone, no camera info)
1. Ask the production or DP. 2. Read the file name pattern (Sony and Canon name differently). 3. Try input profiles (an ARRI profile on Canon often works). 4. Fallback: Input Color Space = Rec.709 (Scene), not a display gamma, then send to DWG Intermediate or ACES. Already-graded stock also gets Rec.709 Scene.

## 7. CG renders and EXR (Unreal Engine, linear sRGB)
- Render EXR, never JPEG or PNG for grading. Colour output: tone curve OFF renders linear sRGB (recommended: full flexibility); tone curve ON matches the viewport 1:1 but bakes a curve.
- In Resolve, add an ACES Transform node: tone-curve-ON render = input "sRGB Linear", output "sRGB Texture"; tone-curve-OFF render = input "Linear sRGB", output "sRGB"; render made in ACEScg = input ACEScg, output sRGB. Tone-curve-OFF and ACEScg renders come out identical; both about one stop darker than Unreal's viewport, because Unreal's curve is ACES-flavoured, not true ACES.
- A perfect match needs an OCIO viewport transform in Unreal (linear sRGB, display view "ACES 1.0 SDR-video"); matching is optional, since the point of grading is to improve the picture.
- For a log pipeline convert to a log profile (for example Canon Log 3) instead of sRGB, then use log LUTs and curves.
- EXR imports look dark until interpreted; 8-bit JPEG and PNG already carry the baked tone curve.

## 8. Short checks before reporting a colour job done
State: route used, input transform per camera, timeline space, output space and gamma, where the LUT sits, what was looked at (stills) and what was not (calibrated monitor, motion).
