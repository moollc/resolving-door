#!/usr/bin/env python3
"""Export stills of a timeline at chosen frames and a contact sheet.

  python3 stills.py "<timeline>" /abs/outdir tag FRAME [FRAME ...] [--sheet] [--maxdim N] [--viewer] [--compare /abs/before_sheet.jpg]

FRAME values are offsets in frames from the timeline start.
DEFAULT route: Timeline.ExportFrame. No page change, no playhead move, works on a timeline that is not open, about
0.3 s per frame, nothing to warn the editor about. Use it for cuts, titles, layout, continuity.
On Resolve 21.1 Timeline.ExportFrame does not exist: the script then falls back to moving the playhead on the open timeline and
calling Project.ExportCurrentFrameAsStill on the current page (still no page switch; timeline must be open; --maxdim ignored).
--viewer route: Project.ExportCurrentFrameAsStill on the Color page (what the editor's viewer shows, including the
grade). It switches page, jumps the viewer and restores both: warn the editor, do one batch. Use it to JUDGE A GRADE
until a pixel comparison proves ExportFrame matches the graded viewer (not yet proven).
--sheet builds <outdir>/<tag>_sheet.jpg with ffmpeg (2 columns, 640 px). Look at it; a still is an instant, not motion.
Exit 1 if any export failed. Absolute paths only."""
import sys
import os
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resolve_util import grab_stills, connect, timeline_by_name, make_contact_sheet, tc_from_rel, ffmpeg_path  # noqa: E402


def export_frames(name, frames, outdir, tag, maxdim=0):
    r, pm, p = connect()
    tl = timeline_by_name(p, name)
    if tl is None:
        raise SystemExit("STOP: timeline %r not found (exact name)." % name)
    os.makedirs(outdir, exist_ok=True)
    if not callable(getattr(tl, 'ExportFrame', None)):
        return export_frames_playhead(r, p, tl, frames, outdir, tag)
    out = []
    for f in frames:
        path = os.path.join(outdir, '%s_%05d.png' % (tag, f))
        res = tl.ExportFrame(f, {'outputType': 'file', 'filePath': path, 'maxDimension': maxdim})
        out.append((f, bool(res and res.get('success')), path))
    return out


def export_frames_playhead(r, p, tl, frames, outdir, tag):
    """Resolve 21.1 has no Timeline.ExportFrame. Move the playhead and call Project.ExportCurrentFrameAsStill on the
    CURRENT page (Edit is fine, no page switch; measured: 33 frames, each different, about 0.3 s each).
    Needs the timeline to be the open one; restores the playhead. Full timeline resolution, no maxdim."""
    cur = p.GetCurrentTimeline()
    if not cur or cur.GetName() != tl.GetName():
        raise SystemExit("STOP: ExportFrame is missing on this build, so the playhead route needs %r open (it is %r)." % (tl.GetName(), cur and cur.GetName()))
    fps = int(round(float(tl.GetSetting('timelineFrameRate') or 24)))
    start_hour = int(round(tl.GetStartFrame() / (fps * 3600.0)))
    tc0 = tl.GetCurrentTimecode()
    out = []
    try:
        for f in frames:
            tl.SetCurrentTimecode(tc_from_rel(f, fps=fps, start_hour=start_hour))
            path = os.path.join(outdir, '%s_%05d.png' % (tag, f))
            out.append((f, bool(p.ExportCurrentFrameAsStill(path)), path))
    finally:
        tl.SetCurrentTimecode(tc0)
    return out


def main():
    a = sys.argv[1:]
    if len(a) < 4:
        raise SystemExit(__doc__)
    name, outdir, tag = a[0], a[1], a[2]
    if not os.path.isabs(outdir):
        raise SystemExit('STOP: outdir must be absolute.')
    if tag.isdigit():
        raise SystemExit("STOP: 3rd argument must be a non-numeric <tag> prefix (got %r, is the tag missing before the frame numbers?)." % tag)
    maxdim = int(a[a.index('--maxdim') + 1]) if '--maxdim' in a else 0
    compare_path = a[a.index('--compare') + 1] if '--compare' in a else None
    skip = set()
    if '--maxdim' in a:
        skip.add(a.index('--maxdim') + 1)
    if '--compare' in a:
        skip.add(a.index('--compare') + 1)
    frames = [int(x) for i, x in enumerate(a[3:], 3) if not x.startswith('--') and i not in skip]
    res = grab_stills(name, frames, outdir, tag) if '--viewer' in a else export_frames(name, frames, outdir, tag, maxdim)
    for f, ok, pth in res:
        print(f, 'ok' if ok else 'FAILED', pth)
    if ('--sheet' in a or compare_path) and all(ok for _, ok, _ in res):
        sheet = os.path.join(outdir, tag + '_sheet.jpg')
        make_contact_sheet([pth for _, _, pth in res], sheet, width=640)
        print('sheet', sheet)
        if compare_path:
            cmp_out = os.path.join(outdir, tag + '_compare.jpg')
            subprocess.run(
                [ffmpeg_path(), '-v', 'error', '-y', '-i', compare_path, '-i', sheet,
                 '-filter_complex', '[0:v]scale=640:-2[b];[1:v]scale=640:-2[a];[b][a]hstack=inputs=2[o]',
                 '-map', '[o]', '-frames:v', '1', cmp_out],
                check=True,
            )
            print('compare', cmp_out)
    sys.exit(0 if all(ok for _, ok, _ in res) else 1)


if __name__ == '__main__':
    main()
