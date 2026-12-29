# Premiere Bridge

Lets a coding assistant or script read and edit Premiere Pro timelines through Adobe's own plugin API. Optional part of Resolving Door. macOS and Premiere Pro 25.6 or newer.

**This edits live Premiere projects.** Save and duplicate your sequence first.

## Install
You need Node.js 22 or newer.
1. `bash install-premiere-bridge.sh --check` shows what it would use and changes nothing.
2. `bash install-premiere-bridge.sh --at-login` installs it, starts it and starts it again at each login. Leave out `--at-login` to start it yourself.
3. In Premiere, open Settings > Plugins, turn on **Enable developer mode** and restart Premiere. Premiere doesn't see the panel until you do.
4. Double-click `~/.resolving-door/premiere-bridge/connect.command`. It prints a line that starts Adobe's developer service. Run that line in another Terminal window and leave it running.
5. With Premiere open, double-click `connect.command` again. Repeat steps 4 and 5 when Premiere restarts.

On Apple silicon the installer also downloads Adobe's own Apple silicon build of its connection helper, because the npm package only holds the Intel build. It comes from Adobe's repository at a fixed version and is checked before use. If you change to a Node.js for the other processor type, run the installer again.

## Your connection key
The installer makes a random key in `plugin/connection.json`, for this Mac only. The bridge accepts connections from this Mac only and refuses any without the key. Do not share, commit or package that file.

## Use

    node bridge.mjs <command> ['{"json":"params"}' | @params.json]

`node bridge.mjs status` shows whether Premiere is connected.

## Rules
- Every write needs `project` (path or name) and `sequence` (name or guid).
- Clips are `{"track":"V2","at":"HH:MM:SS:FF"}`, optionally with `name` as a guard. All `clip.at` values mean the timeline before the edit.
- Times: `"HH:MM:SS:FF"`, `"120f"` (frames), or a number (seconds).
- `"dryRun": true` works on edit, split and relocate.
- Results list the clips before and after. A `fault` means undo the edit; `undoSteps` says how many undos revert it.

## Commands
Read: status, sequences, items `{match}`, timeline `{tracks,from,to}`, selection, markers, effects `{clip}`, catalog `{match}`, frame `{at,folder,file,width}`
Edit: edit `{ops,label}`, split `{at,tracks}`, relocate `{clip,to,toTrack}`, placeMogrt `{path,at,video}`
Project: playhead `{to}`, import `{files,bin}`, duplicateSequence `{name}`, createSequence `{name,items}`, openSequence, save, createProject, openProject, closeProject (saves first), exportSequence `{file,preset,queue}`

Ops for `edit`:

    {"op":"insert"|"overwrite","item":"clip.mov","at":...,"video":"V2","audio":"A2","in":...,"out":...}   video/audio:false = leave out (overwrite only)
    {"op":"remove","clips":[...],"ripple":true}
    {"op":"trim","clip":...,"start":...,"end":...}          two trims in one edit = roll
    {"op":"move","clip":...,"to":...}                     within the gap around the clip; otherwise use relocate
    {"op":"copy","clip":...,"to":...,"toTrack":"V3"}
    {"op":"enable","clip":...,"enabled":false}   {"op":"rename","clip":...,"name":...}
    {"op":"transition","clip":...,"edge":"start"|"end","duration":"20f","name":"AE.ADBE Cross Dissolve New"}
    {"op":"effect","clip":...,"name":"AE.ADBE Gaussian Blur 2"}
    {"op":"set","clip":...,"effect":"Motion","param":"Scale","value":50}    Position is 0-1: [0.5,0.5]
    {"op":"marker","at":...,"name":...,"comments":...,"duration":...}   {"op":"removeMarker","at":...}

## Premiere behaviour [measured, 26.3]
- `createMoveAction` does not reorder the track. A clip moved past another looks fine until the project is reopened, then renders black. Never use it to pass a clip.
- Track index -1 does not mean "none"; it overwrites track 1.
- An insert/overwrite uses the source range that was committed before its action was created.
- Transitions come back as null: countable, not locatable. Splitting a clip drops the transition at its end (reported as `warning`).
- There is no undo, razor, or speed call.
- Timecodes follow the sequence display: drop-frame sequences use `HH:MM:SS;FF`.
- Template (MOGRT) text and colors cannot be read or set through the API; edit them in the Properties panel. Number sliders work.
- Frame export returns before the PNG is fully written; the CLI waits for it.
- `split` and `relocate` copy each track separately, so the new pieces of picture and sound are not linked to each other. [from the code]
- An audio effect you add can be read back, though its new settings show `{keyframes: 0}` instead of a number. `Volume` reads and sets normally.
- `exportSequence` with `"queue": false` renders straight from Premiere with the preset file you name.

## Not tested yet
- The bridge on an Intel Mac.
- The first connection in a Premiere where developer mode was never on. It was already on when the final test ran on Apple silicon.
- `placeMogrt` and transitions in this packaged version.
- `exportSequence` with `"queue": true`, which hands the export to Adobe Media Encoder.
