# Color, graphics and review output

Before grading identify source color/decode and project color management, output target and any existing transforms; don't assume a camera's decode from appearance. Avoid double transformation. Preserve existing grades with non-destructive versions or nodes according to local policy, and work from technical transform through balance, creative look and shot matching as appropriate to the project. Compare actual Resolve composites and neighboring shots; pixel values or scopes help diagnosis but depend on content and calibration. Distinguish a technical starting grade from final matched grade and calibrated playback review. For node-based color management, creating plugin nodes through the API, measured matching and overlay text over a regraded picture, see [color node workflow](color-node-workflow.md).

Follow the actual brief, approved visual references and brand assets. Titles and overlays should fit the frame, be legible at delivery size, allow reading time and align to the story beat. Preserve source/editability of generated assets and say when an overlay is rendered rather than a native editable title. Do not represent unapproved placeholder logos, voice, music or contacts as approved.

Before any render or export, apply local/user authorization and non-overwrite rules. Verify the resulting file itself: intended duration, picture and sound at representative offsets, correct tracks and expected output. Marks and page changes may be side effects; capture and safely restore review state without overwriting user changes. A render job success or ASR/level metric doesn't establish full playback, intelligibility, mix, lip sync, rights or user acceptance.

## Map HLG highlights into Rec.709 SDR

[measured] For Rec.2100 HLG footage with BT.2020 primaries, work in a new local grade version or a derived timeline. Use a display-light 3D LUT or Color Space Transform that maps both gamut and luminance into Rec.709 for a Gamma 2.4 reference display. A gamma-only conversion can leave BT.2020 colors unmapped and clip specular highlights. Use a continuous highlight shoulder to retain texture without lowering the entire image.

Compare the same bright frames before and after the transform, including skin plus bright reflections when present. Check the decoded 10-bit output for zero hard-ceiling samples and look for a plateau at nominal white. For limited-range luma, nominal white is code 940 and the 10-bit ceiling is 1023. Isolated excursions above nominal white are not a clipping plateau. Inspect the affected frames before applying the transform across the same camera profile.

## Pilot a 4K H.265 conform for Premiere Pro

[measured] Start with a direct Resolve Individual Clips pilot. Include representative graded footage, recorded S&Q and a take with external sync audio. Use UHD at the recorded playback rate, HEVC Main 10 in QuickTime MOV, `hvc1`, Rec.709 tags, a short GOP of at most 24 frames and stereo 24-bit PCM. Use the verified codec options available on the installed encoder. Keep the source filename stem and record any container extension change.

Run `ffprobe` against the source and each output. Confirm dimensions, exact rational playback rate, Main 10 profile, 10-bit pixel format, sample entry plus PCM depth and channel count. Require `bt709` for primaries, transfer and matrix. Compare source timecode and decoded frame count. Measure the keyframe spacing using frames in presentation order. For S&Q, preserve the file's recorded rate and duration instead of conforming from the sensor capture rate.

Check the interchange XML against the rendered media paths, source timecodes and frame ranges. Verify the external WAV extent and its edit alignment. Individual Clips can carry camera scratch even when the timeline uses the recorder track, so use the aligned recorder WAV explicitly in the receiving sequence when required. Test a clean import when available and distinguish a structural check from an import or playback test. Stop before batching if the direct preset or the conform pilot fails.
