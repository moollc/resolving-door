#!/usr/bin/env python3
"""Put a flat reframe rig on a 360 (equirectangular) clip of the OPEN timeline.

The rig lives in the clip's Fusion composition: MediaIn -> Shape3D (sphere, image as
its material, mirrored) -> Merge3D (+ Camera3D) -> Renderer3D -> MediaOut.
Controls to keyframe (Fusion page, Camera3D1): Rotate Y = spin, Rotate X = tilt,
Rotate Z = roll, Angle of View = zoom.

usage:
  apply_360_reframe.py "<open timeline>" "<clip name contains>" [--fov 70] [--pan -90] [--tilt 0] [--roll 0] [--width W --height H] [--dry-run]

Rules it follows:
- the named timeline must be the open one; it changes only the matching clips' Fusion comp
- it refuses a clip whose comp already holds a Shape3D (nothing is rebuilt twice)
- it never calls comp.Render (that pops a modal dialog that blocks the whole scripting API)
- render size defaults to the timeline resolution
- a PanoMap effect on the clip turns the output into a letterboxed sphere: the script reports it
Run with no arguments for this text. Exit 1 on any failure.
"""
import sys, os, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import resolve_util as ru

def main():
    if len(sys.argv) < 3:
        print(__doc__); return 1
    ap = argparse.ArgumentParser()
    ap.add_argument('timeline'); ap.add_argument('clip')
    ap.add_argument('--fov', type=float, default=70.0)
    ap.add_argument('--pan', type=float, default=-90.0)
    ap.add_argument('--tilt', type=float, default=0.0)
    ap.add_argument('--roll', type=float, default=0.0)
    ap.add_argument('--width', type=int); ap.add_argument('--height', type=int)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    r = ru.connect()[0]
    proj = r.GetProjectManager().GetCurrentProject()
    tl = proj.GetCurrentTimeline()
    if tl is None or tl.GetName() != a.timeline:
        print('STOP: open timeline is %r, not %r' % (tl and tl.GetName(), a.timeline)); return 1
    w = a.width or int(tl.GetSetting('timelineResolutionWidth'))
    h = a.height or int(tl.GetSetting('timelineResolutionHeight'))
    items = []
    for t in range(1, tl.GetTrackCount('video') + 1):
        for it in tl.GetItemListInTrack('video', t) or []:
            if a.clip.lower() in it.GetName().lower():
                items.append((t, it))
    if not items:
        print('STOP: no clip name contains %r' % a.clip); return 1
    bad = 0
    for t, it in items:
        pano = [e.GetInfo()['name'] for e in it.GetEffects('ofx') if e.GetInfo()['name'] == 'PanoMap']
        names = it.GetFusionCompNameList()
        comp = it.GetFusionCompByIndex(1) if names else None
        have = [x.Name for x in (comp.GetToolList(False).values() if comp else [])]
        if any(n.startswith('Shape3D') for n in have):
            print('SKIP V%d %s: rig already there' % (t, it.GetName())); continue
        print('%sV%d %s: size %dx%d fov %g pan %g tilt %g roll %g%s' % (
            'DRY ' if a.dry_run else '', t, it.GetName(), w, h, a.fov, a.pan, a.tilt, a.roll,
            ' | WARNING PanoMap effect is on this clip (it letterboxes the output)' if pano else ''))
        if a.dry_run: continue
        comp = comp or it.AddFusionComp()
        tools = {x.Name: x for x in comp.GetToolList(False).values()}
        mi, mo = tools.get('MediaIn1'), tools.get('MediaOut1')
        if not mi or not mo:
            print('FAIL: comp has no MediaIn1/MediaOut1'); bad += 1; continue
        comp.Lock()
        try:
            sph = comp.AddTool('Shape3D', -32768, -32768)
            sph.SetInput('Shape', 'SurfaceSphereInputs'); sph.MaterialInput = mi.Output
            sph.SetInput('Transform3DOp.ScaleLock', 0); sph.SetInput('Transform3DOp.Scale.X', -1)
            cam = comp.AddTool('Camera3D', -32768, -32768)
            cam.SetInput('AoV', a.fov)
            cam.SetInput('Transform3DOp.Rotate.Y', a.pan)
            cam.SetInput('Transform3DOp.Rotate.X', a.tilt)
            cam.SetInput('Transform3DOp.Rotate.Z', a.roll)
            mg = comp.AddTool('Merge3D', -32768, -32768)
            mg.SceneInput1 = sph.Output; mg.SceneInput2 = cam.Output
            rn = comp.AddTool('Renderer3D', -32768, -32768)
            rn.SceneInput = mg.Output
            rn.SetInput('CameraSelector', cam.Name)
            rn.SetInput('UseFrameFormatSettings', 0)
            rn.SetInput('Width', w); rn.SetInput('Height', h)
            mo.Input = rn.Output
        finally:
            comp.Unlock()
        got = {x.Name for x in comp.GetToolList(False).values()}
        ok = {'Shape3D1', 'Camera3D1', 'Merge3D1', 'Renderer3D1'} <= got
        cam = [x for x in comp.GetToolList(False).values() if x.Name == 'Camera3D1'][0]
        print('  readback: tools %s | AoV %g pan %g tilt %g roll %g | %s' % (
            sorted(got), cam.GetInput('AoV'), cam.GetInput('Transform3DOp.Rotate.Y'),
            cam.GetInput('Transform3DOp.Rotate.X'), cam.GetInput('Transform3DOp.Rotate.Z'), 'OK' if ok else 'FAIL'))
        if not ok: bad += 1
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main())
