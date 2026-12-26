# Flat reframes from 360 clips in Resolve (verified, Resolve Studio 21.2.2)

Source: Insta360 Studio "360 Video" export, 7680x3840 equirectangular, H.265, native 29.97 (never conform the file).
Studio's flat export has no 10-bit option for H.265 (8-bit yuvj420p, full range). ProRes 422 is the only 10-bit export.
Bitrate: match the source (about 62 Mbps per lens, 124 combined). Studio warns above that.
In Studio, press Apply on "Apply current perspective to whole video?" before a flat export, or the export ignores the framing.

## The rig (script: scripts/apply_360_reframe.py)
Fusion comp on the clip: MediaIn -> Shape3D (SurfaceSphereInputs, X scale -1, image on MaterialInput) -> Merge3D + Camera3D -> Renderer3D (timeline size) -> MediaOut.
Keyframe on the Fusion page, node Camera3D1: Rotate Y = spin, Rotate X = tilt, Rotate Z = roll, Angle of View = zoom.
Camera Y -90 faced forward on one test clip; the right value depends on how the camera was mounted.
MediaIn gives the full 7680x3840 frame, so nothing is downscaled before the reframe.

## Gotchas found the hard way
- The PanoMap effect (Edit page, Resolve FX) defaults to a letterboxed 2:1 sphere. It is not a reframe. Its Rotate X/Y/Z have keyframes on the Edit page but only re-orient the sphere. Leaving it on a clip puts black bars on the rig's output.
- The API can add an OFX effect (AddEffect) but cannot set its parameters.
- comp.Render(...) pops a modal "Render completed!" dialog. While it is open every write returns None and GetCurrentPage returns None. Do not render from a script; to see the Fusion output use Timeline stills.
- "New Fusion Clip" (Timeline.CreateFusionClip) hands MediaIn only the timeline-sized frame (1920x1080), so it loses the 8K detail. Use the comp on the clip itself.
- A 29.97 clip on a 24 fps timeline is conformed (frames dropped), so timeline frame 400 is source frame about 500. Compare stills at matching source times.
- Resolve 21 has VR360/VR180 immersive workflows (Clip Projection field, viewer 360 Views menu, immersive timelines) but no flat keyframed reframe. The Studio export is tagged GSpherical but the Projection field stayed blank.
