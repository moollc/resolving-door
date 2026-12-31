# Animated Fusion titles with Inspector controls (macro templates)

Written for Resolve 21.1 (Reference pop title). Tags: [measured] seen on the real project.

## Pick the right object
- A standalone `fu.NewComp()` cannot become a timeline title and Resolve's Fusion cannot render from script (`comp.Render` returns False, `comp.SaveAs` and `comp.Paste` do nothing). Build and test on the real timeline, or build a macro in a scratch comp for installing.
- Edit page Inspector controls come only from a macro's published inputs. A plain Text+ title shows just its own Text+ controls.

## Build in a comp
- **Always wrap comp mutations in `comp.Lock()` / `comp.Unlock()` [measured]:** Building a 15-node comp (`Background`, `RectangleMask`, `TextPlus`, `Shadow`, `Loader`, `Transform`, `Merge`) inside `comp.Lock()` takes ~25 ms (`0.025s`) and suppresses the modal file-browser popup that `comp.AddTool('Loader')` otherwise triggers.
- `comp.AddTool(id, x, y)`; rename with `tool.SetAttrs({'TOOLS_Name': 'Name'})` (assigning `.Name` does not rename). Do it right after creating the tool, before adding modifiers.
- **Disable nodes non-destructively:** `tool.SetAttrs({'TOOLB_PassThrough': True})` sets a Fusion tool or `Merge` to pass-through without deleting it.
- **`Background.Type` exact enum strings [measured]:** Valid values are `'Solid'`, `'Horizontal'`, `'Vertical'`, `'Corner'`, `'Gradient'`. Passing `'FourCorner'` or `'Four Corner'` silently outputs transparent black; always use `'Corner'` for 4-corner gradients.
- **`TextPlus` font & style validation [measured]:** Setting `Font` or `Style` to a family/weight not installed in macOS system fonts (e.g. `'Plus Jakarta Sans'` or `'ExtraBold'` when only `'Bold'` exists) causes `TextPlus` to output `nil` and its downstream `Merge` to render blank. Use verified installed fonts (`'Open Sans'` or `'Helvetica Neue'` with `'Bold'`, `'SemiBold'`, `'Regular'`). Enable editable text drop shadows via Shading Element 3 (`node.SetInput('Enabled3', 1)`).
- **`Loader` for PNG logos & stills [measured]:**
  1. Always set `loader.SetInput('Loop', 1)` after `loader.SetInput('Clip', '/abs/path.png')`; otherwise a still PNG only renders on frame 0 and vanishes on frames `1..N`.
  2. Position and scale a `w x h` PNG badge on the `1920x1080` canvas using its **`Merge` node** (`merge.SetInput('Center', {1: cx, 2: cy})`, `merge.SetInput('Size', scale)`). A `Transform` node immediately after a `600x200` `Loader` operates in `600x200` local space, whereas `Merge` places it in `1920x1080` canvas space.
  3. **Cache Invalidation when updating a PNG on disk:** Fusion caches `Loader` bitmaps by path. When overwriting an existing PNG at the same path, force a reload via `loader.SetInput('Clip', ''); loader.SetInput('Clip', '/abs/path.png'); loader.SetInput('Loop', 1)` (or call `gfx_guard.refresh_loader_cache(comp)`).
  4. **Generating Transparent PNG Sponsor Badges without `Pillow` (`PIL`) or `rsvg-convert`:** Use Headless Chrome to render HTML/SVG lockups directly to transparent PNGs in ~0.4s:
     ```python
     subprocess.run([
         '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
         '--headless=new', '--disable-gpu', '--hide-scrollbars',
         '--window-size=600,200', '--default-background-color=00000000',
         f'--screenshot={out_png_path}', html_path
     ], check=True)
     ```
- **Keyframe-free staggered entrance animations via `Merge` expressions [measured]:**
  - Never keyframe `TextPlus.Center` or `RectangleMask.Center` directly when the user needs to move or resize elements: moving a keyframed element on one frame snaps back on other frames.
  - Keep `TextPlus`, `RectangleMask` and `Place_Logo_*` static and keyframe-free and drive staggered cubic ease-out entrance animations on each layer's **`Merge` node** (`Blend`, `Center`, `Size`):
    ```python
    ease = f"pow(1 - min(max((time - {t0})/{dur}, 0), 1), 3)"
    merge_tool.Blend.SetExpression(f"1 - {ease}")
    merge_tool.Center.SetExpression(f"Point(0.5 - ({dx}) * {ease}, 0.5 - ({dy}) * {ease})")
    merge_tool.Size.SetExpression(f"1.0 - ({ds}) * {ease}")
    ```
  - For logos where `Place_Logo_*` (`Merge`) holds the static user-draggable `(cx, cy)` position, put `Blend` on `Place_Logo_*` and the slide/scale entrance expression on `Logo_<Name>_Transform` (`Center` and `Size`).
- Per-letter animation: `text.AddModifier('StyledText','StyledTextFollower')`, then `Delay` and splines on `CharacterSizeX` and `CharacterSizeY` (pop: 0, 1.28, 0.94, 1.04, 1.0 at frames 0, 4, 6.5, 8.5, 10.5; delay 1.2 frames per letter).
- Splines: `AddModifier(<input>,'BezierSpline')` returns True; find the new tool by diffing the tool list before and after (its name does not follow your rename); `spline.SetKeyFrames({frame: {1: value}})`.
- [measured] AddModifier creates a key at frame 0 holding the default value (opacity 1). Key every curve from frame 0 or the element shows before its start.
- [measured] A Transform's Blend mixes with the unmoved image and ghosts. Fade with a Merge's Blend, slide with the Transform Center XYPath (`AddModifier('Center','XYPath')` gives XYPath, X and Y splines).
- One control driving many tools: `tool.GetInputList()` values have `SetExpression('Other.TopLeftRed')`; the editor changes one colour tool.
- Rounded capsules: RectangleMask with CornerRadius 0.5; thickness for chunky text: Text+ `Thickness1` with `JoinStyle1` 1.

## Make the template
- `Tool.SaveSettings(path)` writes one tool (with its modifiers). Merge the tool blocks of all tools (skip MediaOut) into a `MacroOperator` or `GroupOperator` with `InstanceInput { SourceOp, Source, Name, ControlGroup, Default, Page }` entries (give RGB inputs the same ControlGroup so they show as one colour control; name only the first), an `InstanceOutput` and a `MediaOut`.
- **Zero-Restart Hot-Swap Insertion of Multi-Control `GroupOperator` Templates [measured]:**
  - A plain `'Text+'` insert only exposes the single `Template` node in the Edit Page Inspector (`Title` tab). To expose *multiple* text boxes, sizes, positions, colors, shadows and card/logo controls on the Edit Page Inspector without restarting Resolve:
  - Resolve scans template *filenames* at startup, but re-reads the `.setting` file contents from disk on every `InsertFusionTitleIntoTimeline('<registered_name>')` call.
  - Back up an already-registered `.setting` file (e.g. `Unmasked Curved Name and Title.setting`), write your generated `GroupOperator` `.setting` into that path, call `InsertFusionTitleIntoTimeline('Unmasked Curved Name and Title')` and restore the backup in `finally` (while also saving a permanent `.setting` copy under `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Templates/Edit/Titles/<Folder>/`).
  - Prefer `GroupOperator` over `MacroOperator` so that all published `InstanceInput`s appear in the Edit Page Inspector *and* the node group can still be expanded in the Fusion page.
- Validate with `fu.LoadComp(path, True)`: it loads the file as a comp; check the tool count, the macro's `GetInputList()` and that splines and expressions are there. Close it afterwards.
- Install in `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Templates/Edit/Titles/<Folder>/`. Resolve lists new templates after a restart.
- **Resolve `21.1.0.14` note:** `MoveItems`, `SetPosition` and `ExportFrame` return `None` on `21.1.0.14` and `InsertFusionTitleIntoTimeline` still returns `None` when `V1` is locked. Also `tool.GetAttrs().get('TOOLS_RegID')` is portable across builds when iterating `comp.GetToolList(False)`. On `21.1.0.14` when stacking storyboard/overlay layers onto an existing timeline non-destructively, render exact-frame `1920x1080` slides (`ffmpeg -frames:v N` `.mov`) or transparent lower-third PNGs (Headless Chrome `--default-background-color=00000000`) and place via `AppendToTimeline` (`trackIndex` + `recordFrame`).
- Use the installed title and subtitle templates as the source for the full title and subtitle variants.

## Do not crash Resolve
- [measured] One script that deleted a Fusion title item, inserted a new one and rebuilt its comp crashed Resolve. Edit the existing comp in place; delete and insert in separate steps, saving between.
- Insert a Fusion title with the lock recipe: lock the video tracks below the target and all audio, set temporary marks for the length, `InsertFusionTitleIntoTimeline('Text+')`, then restore marks and locks. `insert_native_title` in `resolve-core/scripts/resolve_util.py` is this recipe; `resolve-core/scripts/place_title.py` wraps it with checks.
- [measured, Promo] The insert lands on the LOWEST UNLOCKED video track. The recipe works when the target is that track. Eleven `Reference Subtitle` inserts on V5 (V1-V4 locked) all worked; inserts on V6 with V1-V5 locked returned None once V5 held items and a failed insert changes nothing but leaves your temporary marks. Route for a higher track: insert on the lowest free one, then `Timeline.MoveItems([item], {'trackIndex': 6})`; the V1-V3 and audio signature stayed identical. Clear marks (`ClearMarkInOut('all')`) after a failed insert.
- **[measured, Resolve 21.2] Zero-Ripple Tail Insertion:** In Resolve 21.2, locking V1 causes `InsertFusionTitleIntoTimeline` to fail immediately, while leaving V1 unlocked ripples all existing clips forward by the title's duration. The proven fix is to set marks past the timeline end (`tail + 10` to `tail + 10 + dur - 1`), call `InsertFusionTitleIntoTimeline`, then use `Timeline.MoveItems([item], {'trackIndex': target_track, 'startFrame': S + in_rel})`. This places the title on the desired track with zero ripple on V1.

## Lower Third Title Coordinates & Formatting [measured]
For templates with curved accent banners (such as `Unmasked Curved Name and Title`):
- Default X coordinates (e.g. 393.0) clip against the left frame edge or curve.
- Offset text inset:
  - `Control3` (Name X): `380.0`, `Control4` (Name Y): `905.0`
  - `Control7` (Title X): `380.0`, `Control8` (Title Y): `975.0`
  - Font scaling: `Control2` (Name size): `0.046`, `Control6` (Title size): `0.026`
  - Colors: Set banner colors to match brand/broadcast kit (e.g., Navy `#0A1931`, Gold accent `#D4AF37`, White border `#FFFFFF`).
- A new template does not show up until Resolve restarts. The three Reference templates listed after the restart; a name that returns None on every track may simply not be loaded.

## Using or updating a template on a timeline
1. **Prefer Direct In-Memory Comp Mutation (`0.08s`):** If the required `InstanceInput` controls are already published on the `GroupOperator`, never re-insert the `.setting` clip. Mutate the live tools directly inside `comp.Lock()` / `comp.Unlock()` (`tool.SetInput(...)`) and export verification stills in the same run.
2. **Single-Pass Insertion When Rebuilding Published `InstanceInput`s:** Bake initial parameter values directly into the `.setting` (or set them via `SetInput` in the same script immediately after insertion); do not split `insert` and `set` into separate runs.
3. Verify legibility and layout with `stills.py` (`Timeline.ExportFrame` + `--sheet`).

## Publishing `TextPlus` Controls in `GroupOperator` for Edit Page Inspector [measured]
When wrapping multiple `TextPlus` nodes in a `GroupOperator` `.setting` file so all text blocks are editable in the Edit Page `Title` Inspector:
1. **Always use the `Clone` inputs on `Page = "Text"` (`INPB_IgnoreVisible = 1`):**
   - **Line Spacing:** use `Source = "LineSpacingClone"` (NEVER `Source = "LineSpacing"`, which is on `Page = "Transform"` and has `INPB_IC_Visible = False` when `SelectTransform != 2`, hiding it in the Edit Page Inspector).
   - **Character Spacing / Tracking:** use `Source = "CharacterSpacingClone"` (NEVER `Source = "CharacterSpacing"`).
   - **Text Color:** use `Source = "Red1Clone"`, `"Green1Clone"`, `"Blue1Clone"`, `"Alpha1Clone"` (NEVER `"Red1"`, which hides when `SelectElement != 0`).
2. **Enable Drop Shadow visibility (`SelectElement = 2`):**
   - Set `SelectElement = Input { Value = 2, }, Select = Input { Value = 2, }` on each `TextPlus` tool so `Alpha3` (Shadow Opacity), `SoftnessX3` (Shadow Softness) and `Offset3` (Shadow Offset) have `INPB_IC_Visible = True`.
3. **Strip `CtrlWShown = false,` when re-saving inner tools from an existing `GroupOperator`:**
   - Calling `tool.SaveSettings()` on a tool inside a `GroupOperator` writes `CtrlWShown = false,`. Always strip `CtrlWShown = false,` before wrapping in a new `.setting` file so Resolve does not hide the tool's controls in the Edit Page Inspector.
4. **Use Collapsible `LabelControl` Section Headers & Only Put `Page = "Controls"` on Section Starts:**
   - Add a `UserControls` `LabelControl` (`LBLC_DropDownButton = true, LBLC_NumInputs = 24, INP_Default = 1`) on each `TextPlus` tool and place `Page = "Controls"` only on the section header `InstanceInput`, exposing all standard `Text+` controls (`StyledText`, `Font`, `Style`, `Red1Clone..Alpha1Clone`, `Size`, `LineSpacingClone`, `CharacterSpacingClone`, `V Anchor`, `H Anchor`, `Strikeout`/`Underline`, `Center`, `Alpha3`, `SoftnessX3`, `Offset3`).
5. **Import Reusable Builder & In-Place Replacement Helpers from `gfx_guard.py`:**
   - Import directly from `resolve-core/scripts/gfx_guard.py`:
     - `extract_tool_block(tool, section_label=..., num_inputs=24)`
     - `make_input_line(idx, src_op, src_id, label=..., page=..., cgroup=...)`
     - `add_text_controls(inputs, idx, cg, op_name, prefix)`
     - `add_color_controls(inputs, idx, cg, op_name, label, prefix="TopLeft")`
     - `refresh_loader_cache(comp)`
     - `replace_gfx_item_in_place(tl, old_item, setting_txt, active_track, backup_track=5, fades=(12, 12))`
     - `verify_and_export(tl, frames, outdir, tag, track_idx=None, sheet=True)`
6. **Same-Track In-Place Replacement (Never Proliferate Tracks V5 → V6 → V7):**
   - Prefer direct in-memory `comp.Lock()` / `SetInput` mutation whenever the needed `InstanceInput`s are already published on the `GroupOperator` (0 clips replaced). When new `InstanceInput`s must be published, use `replace_gfx_item_in_place(...)` to park the disabled prior item at the tail of `backup_track`, insert the updated `.setting` at the tail, move it onto `active_track` at the exact original frame range and restore the user's marks and playhead.
7. **Compare Resolve Objects by Name/Value, Not Wrapper Identity:**
   - In `DaVinciResolveScript`, two Python wrapper objects for the same timeline (`p.GetCurrentTimeline()` vs `timeline_by_name(p, name)`) are not `==` by object identity; compare `.GetName()`. Similarly, when diffing Fusion Point dicts (`{1: x, 2: y, 3: z}`) against JSON snapshots (`{"1": x, "2": y, "3": z}`), normalize dict keys and compare floats with `math.isclose(..., abs_tol=1e-5)` (`gfx_guard.values_equal`).
8. **Wrap Approved Live Comps Verbatim & Read Full Property Dicts:**
   - When an existing timeline item already has approved visuals/animations and only needs Edit Page Inspector controls exposed, export its live comp (`comp.Save('/abs/path.comp')`) and wrap its untouched `Tools` table in `GroupOperator` (stripping only `MediaOut` and `CtrlWShown = false,`) instead of substituting a differently tuned `.setting` file. Run `gfx_guard.py diff-setting` on any `.setting` edit to confirm zero removed tools, published inputs, or animation splines.
   - Read Edit Page Transform via `item.GetProperty()` (with no arguments, returning the full dict) rather than `item.GetProperty('Pan')` (which can return `None` on Fusion titles).
   - For animated titles, always capture start (`+0`), mid-animation (`+2` to `+4`) and settled frames in `stills.py` before and after replacing.

## Motion and layout lint for reused title templates [measured, promo graphics, Resolve 21.1]
A title that "reads back right" can still be wrong on screen. Text, size and position read back correctly on 14 promo graphics that were rejected on sight. Do these checks before showing or rendering anything and again after any text change.

1. **Compare against the reference item rendered the same way.** Pick the reference the user named (two finished titles are enough). Render the reference item and the new item through the same path (same codec, same `FormatWidth`/`FormatHeight`, mark in/out of the item), then build one contact sheet per item: `ffmpeg -f lavfi -i color=c=0x55606a:s=4096x2160:r=24 -i item.mov -filter_complex "[0][1]overlay=format=auto,select='not(mod(n\,4))*lt(n\,32)',scale=800:-1,tile=4x4"`. Look at the two sheets side by side. Frame 0 must be empty, letters must pop in one by one, strokes must appear after the letters, the pill must rise as it fades. Never judge motion from stills of the settled frame.
2. **A pill that only fades is a bug.** The installed `Reference Subtitle.setting` (the GroupOperator) publishes Slide In, Slide Distance and Slide Direction, but `SubtitleSlide.Center` stays fixed at `(0.5, 0.485)`: the pill never moves. The older MacroOperator on the reference item has `XYPath1Y` keys `0.485 -> 0.5` over frames 0 to 7 plus `LockupMergeBlend` `0 -> 1` over the same frames. After inserting, read `SubtitleSlide.Center`: it must be animated (expression or XYPath), not a plain point. Fix without touching the template: `SubtitleSlide.Center.SetExpression("Point(0.5, 0.485 + 0.015 * (1 - pow(1 - min(max(time / 7, 0), 1), 3)))")`.
3. **Per-letter pop must be proven by a render and a long Resolve session can render it wrong.** Titles that read back identical to the originals (`LetterPop` connected to `MainTitle.StyledText`, `CharacterSizeX` 0.0 at frame 0) rendered with the whole text at full size from frame 0 in a Resolve session that had been up for hours and had crashed once; after a Resolve restart, touching the follower (`SetInput('Delay', ...)` inside `comp.Lock()`) and re-rendering gave the correct letter-by-letter pop with overshoot. So: render, look at frames 0 to 32 and if the pop is missing and the comp matches the reference, restart Resolve before changing the comp.
4. **Scale and stroke spacing are not automatic.** A longer title (20 characters against 9 or 12) at a size copied from the short one fills 90 percent of the frame and the six burst strokes (`Stick*` expressions on `Background1`, fixed spread) land on top of the letters. Size the title so it spans about 40 to 55 percent of the width, then move the strokes outside the text ends (adjust the stroke spread or publish it) and check the contact sheet for strokes touching letters. Pills: set `Pill Width` from the text (about 0.0155 per character plus 0.06 for mixed case, more for capitals) and check the pill does not look crowded or empty.
5. **`place_title.py set` splits on the first `=`**, so an input named `Splash Size (0 = off)` fails to parse. Set such inputs in memory by their INPS_ID (`g.SetInput(ids[name], value)` inside `comp.Lock()`) and read each value back; the helper's `FAIL` can also appear when the value did take (readback matches, `SetInput` returned falsy), so judge by the readback and the render.
6. **Do not iterate every input of a comp in one run.** `GetInputList()` on a Fusion title is about 400 inputs per Text+; a loop over all tools times out the 10 s `run_script` runner. Read a short list of named inputs.
7. **`Timeline.MoveItems` is not callable on this build** (`TypeError: 'NoneType' object is not callable`). `insert_native_title` and `place_title.py insert` insert the title at the tail but then fail at the move, so the item lands at tail plus 10 frames, not at the requested frame and the script reports `CHECK FAILED`. The item exists: run `guard.py diff` before anything else. Insert titles one after another at the tail (10 frame gaps) and read their starts back. `Timeline.ExportFrame` is also `None` here: use item renders and `ffmpeg` frames for stills.
8. **Never call `TimelineItem.ExportFusionComp` through a script on a live project.** It hung and left Resolve not answering scripts. Use `comp.GetToolList` reads instead.
9. **RGB codecs rewrite levels.** `GoProRGB16` (CineForm RGB with alpha) decoded in ffmpeg with white at 235, black text at 26 and alpha at 3760 of 4095 (video levels), where the ProRes 4444 render of the same graphic decodes at 255 and 12. Setting `videoDataLevels` to `Full` on the project and timeline did not change it. Until a Premiere import proves the levels, deliver ProRes 4444 alongside any CineForm RGBA file and say so.
10. **Never read every input of a Fusion comp.** `GetInput` over every id of every tool (about 400 per Text+) evaluates the image inputs and deadlocks Resolve's main thread (`sample` shows `Fusion::Input::GetSourceTagList` waiting on `MsgPort::Wait`); every later script call times out and Resolve must be killed and relaunched. Also avoid `GetConnectedOutput` in loops and `GetInput(name, time)`. Read named non-image inputs only, one tool at a time. The same hang followed `ExportFusionComp`. After a restart: `launch_resolve`, wait until status says running, then `LoadProject`.
11. **ffmpeg contact sheets: the tile count must equal the frames selected.** `tile=4x3` with 8 selected frames waits forever on the endless `lavfi color` source. Use `overlay=format=auto:shortest=1` and a tile grid that matches the count.
12. **Place a reused opening where the reference sits.** The Reference pop macro centres the lockup; the Promo reference sits in the lower third (title about 80 percent down, pill about 88 percent, nothing below 90 percent). For a 20 character title: Size 0.07, Pill Width about 0.43, Position (0.5, 0.13), Subtitle Offset (0.5, 0.545). Check the pill clears the 90 percent line.

## Procedural motion backgrounds in Fusion (particles) [measured, end card, Resolve 21.1.0.14]
Built a sparkle background (solid base, soft glow, 4 point stars, bokeh orbs) as a GroupOperator with 39 published controls. What worked and what did not:
1. **Stars and orbs: `pEmitter` + `pRender`, not Fast Noise.** Thresholding Fast Noise gives dense speckle, not sparse points. `pEmitter` needs `Region = 'CubeRgn'` (`CubeRgn.Width` 2, `Height` 1, `Depth` 0 covers a 2048x1080 frame), `Style` `ParticleStylePoint` (stars) or `ParticleStyleBlob` (orbs), `ParticleStyle.FadeIn/FadeOut` for the twinkle, `pRender.PreGenerateFrames` = lifespan so frame 0 is already populated. Set `UseFrameFormatSettings 1` on `pRender`.
2. **4 point star: two `Blur` tools, not `DirectionalBlur`.** `DirectionalBlur` (Linear or Centered) draws one sided L shapes. Use `Blur` with `LockXY 0`, `XBlurSize` n / `YBlurSize` 0 and the reverse, merge them, then `BrightnessContrast.Gain` about 30 (a 9 px arm is very dim otherwise). Link the vertical length with `YBlurSize.SetExpression('<horizontal tool>.XBlurSize')` so one control sets both.
3. **`EllipseMask` softness:** `SoftEdge` near 1.0 flattens the mask to a weak even tint; 0.25 to 0.5 gives a visible glow. Width/Height are fractions of frame width.
4. **Template insert vs import.** The hot swap (write the group `.setting` over a registered template name, then `InsertFusionTitleIntoTimeline`) failed the second time and returned the ORIGINAL template. Cause: `shutil.copy2` kept the old file time, so Resolve used its cached copy. Use `shutil.copyfile` (fresh time) both when writing the file and when restoring the backup; then it works every time [measured]. A syntax error in the file gives an EMPTY comp (entries in `Tools = ordered() {}` need commas between them: `SaveSettings` blocks have none, add `,`). `item.ImportFusionComp('/abs/Template.setting')` also works (it keeps the clip's place and opacity; the clip name stays the old template name), but then `MediaOut1` has no input: `MediaOut1.ConnectInput('Input', group)` fixes it. Whether the Edit Inspector shows the published controls of an imported comp is NOT verified (see 9).
5. **`fu.LoadComp(path, True)` returns None for a `.setting` that will not parse**: run it before inserting (close the comp after).
6. **Insert lands on the wrong track.** With V1 to V4 locked, `InsertFusionTitleIntoTimeline` put the title on V11 (not the lowest free track); with every track locked except V5 it returned None. `AppendToTimeline` with `trackIndex` above the track count puts the clip on V1 (it made a V1 gap): call `Timeline.AddTrack('video')` first and check the track the item reports.
7. **Check a published control drives the picture:** `group.SetInput('Input19', 0)` inside `comp.Lock()` on a `Star Opacity` control removed all stars in the exported still. Restore the value after.
8. Parameters read at 8 bit stills show banding in big soft gradients; a low `Grain` merge (Fast Noise, Overlay, Blend 0.03) is in the template for that.
Build a particle graph, package it as a GroupOperator in a registered title template and verify the title after restarting Resolve.

### Second round (what went wrong and what fixed it)
9. **Inspector controls were not seen, only read back.** `gfx_guard.py lint/inspect` list the group and its published inputs, but that is not proof the Edit page shows them. The first version used three tabs (`Page = "Background"`, `"Stars"`, `"Orbs"`) and the user saw no controls. Existing working templates use `Page = "Title"` or `"Controls"`. The v2 template puts everything on `Page = "Controls"` with `LabelControl` section headers (`SectionHeader` input plus `UserControls`, as `gfx_guard.extract_tool_block` does). Until the user confirms, say "read back, not seen in the Inspector". Never write "the sliders should be there" as if checked. Do not `screencapture` to look: the user may be screen sharing; ask the user to click the clip and say what shows.
10. **Read the intent before building.** A request for brighter stars can mean the same small stars with a glow, laid over the original card, not bigger stars on a new background. Ask or restate the look in one line first and check how the user is using the result (for example laid over the original at part opacity). Give the title a `Background Opacity` control (a `Merge` of the base over a transparent `Background`, `Blend` = the control, default 0) so it can be sparkles only.
11. **Glow around a star: a matching particle layer, not a Glow node.** The `Glow` tool with a high gain turns every point into a big white blob. A `Blur` of the star layer did nothing visible (alpha too small). What worked: a second `pEmitter` + `pRender` with style `ParticleStyleBlob`, larger size (about 6), `ParticleStyle.Blur` 0.6 and `RandomSeed`, `Number`, `Lifespan`, `LifespanVariance`, `Velocity` linked by expression to the star emitter (`getattr(em, k).SetExpression('Stars_Emit.' + k)`): the same seed gives the same positions, so each halo sits on its star and twinkles with it. `pRender.Glow` and `Blur` also work but blow out with the downstream gain.
12. **Check the file before inserting:** `luajit -e "print(loadstring('return '..io.open(f):read('*a')))"` catches syntax errors (a double comma from injecting `UserControls`), then `fu.LoadComp(f, True)` must return a comp with the expected tool count.
13. **Where a title lands:** the template insert went to V11, then V14 (not the lowest free track). Find the item by name and start frame across all tracks, never assume the track. The user may move your item; re-read the timeline before every script.
14. **Order that saves rounds:** restate the look, build the particle layers with matching glow, assemble, syntax check, insert, then ask the user to click the clip.
15. **Text inside a one-clip graphic must be real `Text+` nodes** (editable font, text, size, colour), never the PNG or movie versions of the words. Until they are rebuilt as `Text+`, keep the text clips separate.

## Text values with commas in place_title set
`place_title.py set` used to read any value containing a comma as an x,y point, so "Director, Example Films" failed. Fixed: only a numeric pair such as "0.5,0.1" is a point.
Lower thirds: on a template with two text styles, set both `Line N Text` and `Line N Capital Text`, 6 s each, one dedicated top track per chapter, `gfx_guard.py lint` per chapter (159 controls per title).

## Repair a black output after importing a Fusion comp

[measured] An imported comp can have the expected tools and a drawn connection but render black. After `TimelineItem.ImportFusionComp`, activate the imported comp and identify `MediaOut1` and its intended upstream image output. Reconnect the same output inside `comp.StartUndo("Reconnect output")` and `comp.EndUndo(True)`. For a tool with one image output, use `media_out.ConnectInput("Input", final_tool)`. Close the undo block on failure and stop if the connection cannot be read back.

Save and inspect rendered stills during the intro, settled hold and outro. Check the composite over picture where transparency matters. A visible graph or a successful import return is not render proof.

## Looks right in a readback, wrong on screen [measured]
- In a text follower `Order` 0 runs left to right, 1 runs right to left and 7 shows every letter at once.
- A long Resolve session can draw letter animation wrongly while the comp reads the same as the reference. Reopen the project before you change the comp.
- A still in a `Loader` needs `Loop` set to 1, or it shows for one frame.
- Controls that vanish from the Inspector: publish `LineSpacingClone`, `CharacterSpacingClone` and `Red1Clone` to `Alpha1Clone` and remove `CtrlWShown = false` from tools saved out of a group. `gfx_guard.py lint` checks these.
