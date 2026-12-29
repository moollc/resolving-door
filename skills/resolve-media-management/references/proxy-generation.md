# Generating proxies and dailies from camera RAW (decode route, speed, testing)

Read with [proxy verification](proxies.md). Everything here was measured on one Apple Silicon Mac with RED R3D in a DaVinci YRGB (not colour-managed) project; re-measure on the current machine, version and project colour setting. Names, paths and numbers are examples, not requirements.

## Never interrupt the user
- A proxy tool must not switch the user's current timeline or page, borrow Resolve's single render queue, or change project/Deliver settings by default. Those routes can exist, but only as a clearly worded opt-in. A default that a hand-over marks "needs the user's decision" stays as written until they decide. Check the live default of every route you ship.
- Read-only Resolve calls (clip info, ExportFrame) are quiet but still depend on Resolve answering; if the user is working in Resolve they can time out. Report that run as inconclusive instead of re-running against the live session.

## Decode route options (pick by measurement)
| Route | Touches the user's Resolve | Speed measured (quarter size) | Notes |
|---|---|---|---|
| Frame by frame (`MediaPoolItem.ExportFrame`) | no (read-only) | about 7-13 fps | capped at timeline size (1920 wide); one call per frame |
| Resolve render queue (temp timeline + job) | yes (switches current timeline, preset save/restore, one job at a time) | about 17-29 fps | no size cap |
| Vendor command-line decoder (RED: REDline, shipped inside REDCINE-X PRO) | no | about 36 fps decode alone | best fit for "never interrupt"; needs a user-installed copy |
Whole-pipeline speed is limited by the slowest stage (burn-in and the final all-intra encode were the limit at about 17 fps), so report decode-alone and whole-pipeline numbers separately and do not claim "faster than Resolve" from the decode figure.

## Vendor decoder facts (RED REDline 65.2.1, tested)
- Licence: business-use, no redistribution. Call a copy the user installed; never bundle it. Read the terms before accepting and accept only when the user explicitly delegates it.
- Intel-only binary, runs under Rosetta on Apple Silicon (check with `lipo -archs`). There is no `--version`; the banner shows the build. `--help` lists options and the numbering of formats and codecs, which changes between versions.
- The picture only matched Resolve's decode (45 dB, 0.8/255) with the clip's own metadata: `--useMeta` **and** `--metaIgnoreFrameGuide` (`--useMeta` alone returns the frame-guide crop at full size). Default settings were warm (19 dB); IPP2 and FLUT variants were far off (13-17 dB) under a non-managed Rec.709 project. Re-measure the target if the project is ACES or colour-managed.
- Speed: keep the GPU default (CPU-only was 4x slower); lower priority with `nice -n 10` (36 fps); macOS `taskpolicy -b` dropped it to 6.5 fps, do not use it.
- Quarter/half/full map to `--res 4/3/1`. At some sizes the natural height is odd (3240/8): pass an explicit resize so every route yields the same even size.
- Pause with SIGSTOP/SIGCONT of the process group, cancel with SIGTERM then SIGKILL and add a stall limit. It writes its own audio; ignore it and mux the camera channels read from the source files.
- Browsers may save downloads somewhere other than `~/Downloads`; look for the file by name. To inspect or test an installer without admin rights, `pkgutil --check-signature` and `pkgutil --expand-full` the package into a scratch folder instead of installing; never type an admin password for the user.

## Testing process that worked
1. Prove the component first (one clip, one size, speed, then picture against Resolve's own frame at start, middle and the last frame, in the last file segment too), then prove the integration separately: a passing component test does not mean the app works.
2. Unit-test the wrapper with a fake tool (success, non-zero exit, no output, missing tool, cancel kills the process, stall, pause then resume, stale files, exact flags) so these paths run without the real decoder.
3. Real runs: a whole multi-segment clip, several sizes, a broken tool forcing the fallback, the off switch, cancel mid-decode (no process, work folder or output left) and the real worker on several clips with burn-in and final encode. Compare against the previous route on the same clips; if the comparison is disturbed, say so.
4. Read back the user's Resolve state (timeline, page, temp timelines/presets) before and after; leave a window the user has open running; never kill it.
5. Tests must not wipe shared module state (a `_state.clear()` removed the Resolve clip index); reset only the flag under test.
6. Log the build, the measurements with the exact commands, what was not tested and the sources (research doc with VERIFIED/PEER/ESTIMATE tags and a bibliography).
7. Shell traps met: BSD `sed -i` needs an empty suffix argument, zsh does not word-split unquoted variables, newer ffmpeg uses `-fps_mode` not `-vsync`.

## Hearing and seeing channels while mapping (playback lessons)
Users map camera channels to external (linked) recordings by listening and looking. Both must work for **every** output channel, before any render.
- A web view's `<video>` plays only ONE audio track (WebKit re-enables a single track when playback starts, even if script enabled all). A tool that exposes per-channel "Hear" ticks on a multi-track proxy therefore plays channel 1 only; the ticks look fine and the rest is silent. Measure it (`audioTracks[i].enabled` after Play) instead of trusting the setter.
- Fix pattern that held: mute the video; the backend serves short blocks (4 s, 16 kHz, 16-bit, one per output channel after routing); the page mixes them with Web Audio (one gain per channel = its tick, scaled 1/sqrt(n) when several are on). Rendered view: slave the sound to the video clock and resync on seek/drift. Source view (frames from the decoder): let the picture follow the sound clock and skip frames when behind.
- Waveform of a channel = peak per video frame of the **routed** channel, drawn in the channel card with a playhead and click-to-jump. A linked recording needs the same sync offset the encoder applies (linked time = clip time - offset/rate); prove it by comparing the onset in the waveform with the onset in the rendered proxy's audio (they matched to the frame).
- "No meter data for linked channels" is a bug to fix, not a limitation to document: the user maps to external recordings precisely to compare them.
- Test without ears: a hidden test host with a synthetic clip (distinct tones per channel) plus a linked WAV with a known offset; read the output level at an analyser on the page's audio graph with all ticks on, only the linked channel, only channel 1 and none. This proves signal reaches the output of the page's audio graph, not that speakers play: say so and say that a person must still listen.
- Sound follows the current routing; a proxy rendered before a remap no longer matches it. Tell the user to re-render.

## Linked (external) recordings: the sync offset direction (found wrong in practice)
- Resolve's `MediaPoolItem.GetAudioMapping()` returns `linked_audio` entries with `offset` in samples at the recording's rate. On real synced recorder files the recording is read at **clip time + offset** (positive offset = the recorder started before the clip). A planner/encoder that used clip time - offset shipped proxies with that audio in the wrong place (silence, then the recording from its beginning) and a viewer that copied it was wrong the same way.
- A code comment saying "matches Resolve" is not evidence. Prove the direction on real files before trusting any sync code: cross-correlate the camera's own sound (envelope, 100 Hz) against the recorder file over its whole length, check several clips, then check the finished proxy sample-by-sample against the recorder at the offset (correlation 1.0000 at lag 0 at start, middle and end means no drift; the wrong sign scored 0.009). Synthetic fixtures written with the same assumption pass with either sign and prove nothing.
- Resolve's offset and the sound correlation differed by about 75 ms on all four clips tested; follow Resolve's number when the goal is to play as it does in Resolve and say so.
- Add a per-run QA that correlates every output channel against its routed source at the planned offset, so a wrong sync cannot ship silently.
- Proxymity has its own assistant guide. This reference holds the portable lessons.
