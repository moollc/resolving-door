#!/usr/bin/env python3
"""Export stills of a timeline at chosen frames, and a contact sheet.

  python3 stills.py "<timeline>" /abs/outdir tag FRAME [FRAME ...] [--sheet] [--maxdim N] [--viewer]

FRAME values are offsets in frames from the timeline start.
DEFAULT route: Timeline.ExportFrame. No page change, no playhead move, works on a timeline that is not open, about
0.3 s per frame, nothing to warn the editor about. Use it for cuts, titles, layout, continuity.
--viewer route: Project.ExportCurrentFrameAsStill on the Color page (what the editor's viewer shows, including the
grade). It switches page, jumps the viewer and restores both: warn the editor, do one batch. Use it to JUDGE A GRADE
until a pixel comparison proves ExportFrame matches the graded viewer (not yet proven).
--sheet builds <outdir>/<tag>_sheet.jpg with ffmpeg (2 columns, 640 px). Look at it; a still is an instant, not motion.
Exit 1 if any export failed. Absolute paths only."""
import sys
import os
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resolve_util import grab_stills, connect, timeline_by_name  # noqa: E402


def export_frames(name, frames, outdir, tag, maxdim=0):
    r, pm, p = connect()
    tl = timeline_by_name(p, name)
    if tl is None:
        raise SystemExit("STOP: timeline %r not found (exact name)." % name)
    os.makedirs(outdir, exist_ok=True)
    out = []
    for f in frames:
        path = os.path.join(outdir, '%s_%05d.png' % (tag, f))
        res = tl.ExportFrame(f, {'outputType': 'file', 'filePath': path, 'maxDimension': maxdim})
        out.append((f, bool(res and res.get('success')), path))
    return out


def main():
    a = sys.argv[1:]
    if len(a) < 4:
        raise SystemExit(__doc__)
    name, outdir, tag = a[0], a[1], a[2]
    if not os.path.isabs(outdir):
        raise SystemExit('STOP: outdir must be absolute.')
    maxdim = int(a[a.index('--maxdim') + 1]) if '--maxdim' in a else 0
    skip = {a.index('--maxdim') + 1} if '--maxdim' in a else set()
    frames = [int(x) for i, x in enumerate(a[3:], 3) if not x.startswith('--') and i not in skip]
    res = grab_stills(name, frames, outdir, tag) if '--viewer' in a else export_frames(name, frames, outdir, tag, maxdim)
    for f, ok, pth in res:
        print(f, 'ok' if ok else 'FAILED', pth)
    if '--sheet' in a and all(ok for _, ok, _ in res):
        sheet = os.path.join(outdir, tag + '_sheet.jpg')
        ins = []
        for _, _, pth in res:
            ins += ['-i', pth]
        n = len(res)
        fc = ''.join('[%d:v]scale=640:-1[s%d];' % (i, i) for i in range(n)) + ''.join('[s%d]' % i for i in range(n)) + 'xstack=inputs=%d:layout=%s[o]' % (
            n, '|'.join('%d_%d' % ((i % 2) * 640, (i // 2) * 360) for i in range(n)))
        subprocess.run(['/opt/homebrew/bin/ffmpeg', '-v', 'error', '-y'] + ins + ['-filter_complex', fc, '-map', '[o]', '-frames:v', '1', sheet], check=True)
        print('sheet', sheet)
    sys.exit(0 if all(ok for _, ok, _ in res) else 1)


if __name__ == '__main__':
    main()
