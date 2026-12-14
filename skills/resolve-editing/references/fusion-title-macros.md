# Animated Fusion titles with Inspector controls (macro templates)

Tested 8 Nov 2026 on Resolve 21.1 (a pop title). Tags: [measured] seen on the real project.

## Pick the right object
- A standalone `fu.NewComp()` cannot become a timeline title, and Resolve's Fusion cannot render from script (`comp.Render` returns False, `comp.SaveAs` and `comp.Paste` do nothing). Build and test on the real timeline, or build a macro in a scratch comp for installing.
- Edit page Inspector controls come only from a macro's published inputs. A plain Text+ title shows just its own Text+ controls.

## Build in a comp
- `comp.AddTool(id)`; rename with `tool.SetAttrs({'TOOLS_Name': 'Name'})` (assigning `.Name` does not rename). Do it right after creating the tool, before adding modifiers.
- Per-letter animation: `text.AddModifier('StyledText','StyledTextFollower')`, then `Delay`, and splines on `CharacterSizeX` and `CharacterSizeY` (pop: 0, 1.28, 0.94, 1.04, 1.0 at frames 0, 4, 6.5, 8.5, 10.5; delay 1.2 frames per letter).
- Splines: `AddModifier(<input>,'BezierSpline')` returns True; find the new tool by diffing the tool list before and after (its name does not follow your rename); `spline.SetKeyFrames({frame: {1: value}})`.
- [measured] AddModifier creates a key at frame 0 holding the default value (opacity 1). Key every curve from frame 0 or the element shows before its start.
- [measured] A Transform's Blend mixes with the unmoved image and ghosts. Fade with a Merge's Blend, slide with the Transform Center XYPath (`AddModifier('Center','XYPath')` gives XYPath, X and Y splines).
- One control driving many tools: `tool.GetInputList()` values have `SetExpression('Other.TopLeftRed')`; the editor changes one colour tool.
- Rounded capsules: RectangleMask with CornerRadius 0.5; thickness for chunky text: Text+ `Thickness1` with `JoinStyle1` 1.

## Repair a black output after importing a Fusion comp

[measured] An imported comp can have the expected tools and a drawn connection but render black. After `TimelineItem.ImportFusionComp`, activate the imported comp and identify `MediaOut1` and its intended upstream image output. Reconnect the same output inside `comp.StartUndo("Reconnect output")` and `comp.EndUndo(True)`. For a tool with one image output, use `media_out.ConnectInput("Input", final_tool)`. Close the undo block on failure and stop if the connection cannot be read back.

Save and inspect rendered stills during the intro, settled hold and outro. Check the composite over picture where transparency matters. A visible graph or a successful import return is not render proof.

## Make the template
- `Tool.SaveSettings(path)` writes one tool (with its modifiers). Merge the tool blocks of all tools (skip MediaOut) into a `MacroOperator` with `InstanceInput { SourceOp, Source, Name, ControlGroup, Default, Page }` entries (give RGB inputs the same ControlGroup so they show as one colour control; name only the first), an `InstanceOutput` and a `MediaOut`.
- Validate with `fu.LoadComp(path, True)`: it loads the file as a comp; check the tool count, the macro's `GetInputList()` and that splines and expressions are there. Close it afterwards.
- Install in `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Templates/Edit/Titles/<Folder>/`. Resolve lists new templates after a restart.

## Do not crash Resolve
- [measured] One script that deleted a Fusion title item, inserted a new one and rebuilt its comp crashed Resolve. Edit the existing comp in place; delete and insert in separate steps, saving between.
- Insert a Fusion title with the lock recipe: lock the video tracks below the target and all audio, set temporary marks for the length, `InsertFusionTitleIntoTimeline('Text+')`, then restore marks and locks (from the Wroc closing title script). `insert_native_title` in `resolve-core/scripts/resolve_util.py` is this recipe; `resolve-core/scripts/place_title.py` wraps it with checks.
- [measured 9 Nov] The insert lands on the LOWEST UNLOCKED video track. The recipe works when the target is that track. Eleven subtitle inserts on V5 (V1-V4 locked) all worked; inserts on V6 with V1-V5 locked returned None once V5 held items, and a failed insert changes nothing but leaves your temporary marks. Route for a higher track: insert on the lowest free one, then `Timeline.MoveItems([item], {'trackIndex': 6})`; the V1-V3 and audio signature stayed identical. Clear marks (`ClearMarkInOut('all')`) after a failed insert.
- A new template does not show up until Resolve restarts. The three custom templates listed after the restart; a name that returns None on every track may simply not be loaded.

## Using an installed template on a new piece
1. Insert (above), one title per insert, checking the other tracks' signature after each.
2. In a separate run set the text through the published inputs: `macro.GetInputList()` values have `INPS_Name` and `INPS_ID`; `macro.SetInput(INPS_ID, value)`; read back. Colour channels repeat names ('Green 1'): use the index. Position is a table `{1: x, 2: y, 3: 0.0}`, normalised, Y up.
3. Match the reference's settings, not your own: lower thirds at Position (0.5, 0.095), one cue about 46 to 100 frames long; the pop title's closing lines at Size 0.052 with Splash Size 1, empty subtitle and pill width and height 0. Opening: Main Text plus Subtitle Text; check the long line fits the pill and the title fits the safe area on stills.
4. Stills at start, hold and near the end of each type (the animation is in the first 26 frames and the last 8). Say what was not seen in motion. Judge legibility on the actual picture behind the text (a white title over a pale wall was marginal).
5. A template title is native and editable; a rendered overlay file is not. Say which is on the timeline.
- Verify with stills at several frames, not one: letters (3 to 13), bursts (10 to 17), pill (14 to 26). Check nothing shows before its start.
