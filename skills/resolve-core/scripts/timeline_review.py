#!/usr/bin/env python3
"""Review the cuts on the OPEN timeline in one pass: sample stills across every item, measure motion, build contact sheets.

  python3 timeline_review.py "<open timeline>" /abs/outdir [--track N] [--step 12] [--tiles 6] [--per-sheet 4]

Read-only for the edit: it only moves the playhead (restored at the end) and writes stills and sheets to outdir. No page switch,
no timeline switch (stops if the named timeline is not the open one). Resolve 21.1 route: playhead + Project.ExportCurrentFrameAsStill
on the current page, about 0.3 s a frame; the composite viewer image is exported, so graphics and transitions on higher tracks show.
Per item prints: record start, length, left offset, then motion. Motion = mean absolute difference of 54x72 grey frames between samples
`step` frames apart, normalised to a 12 frame step (the last sample is the item's final frame, so a short last gap is not under-counted).
  first = opening step (is the action already underway), last = closing step (has it settled; under about 12 reads as a hold),
  mean  = how much happens (calibrated on the commercial R3D footage: picks run 18 to 45; a static shot sits under about 5).
Sheets: <outdir>/review_sheet<N>.jpg, `--per-sheet` items a sheet, `--tiles` frames across each item, start to end. Stills only, not played.
This is the machine half of the in/out review; the visual verdict (face reads, beat complete, nothing leaving frame, focus) is yours."""
import os
import sys
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resolve_util import connect, tc_from_rel  # noqa: E402

FFMPEG = 'ffmpeg'


def opt(a, name, default):
    return int(a[a.index(name) + 1]) if name in a else default


def grey(path):
    d = subprocess.run([FFMPEG, '-v', 'error', '-i', path, '-vf', 'scale=54:72,format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
    return d


def md(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / max(1, len(a))


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        raise SystemExit(__doc__)
    name, outdir = a[0], a[1]
    if not os.path.isabs(outdir):
        raise SystemExit('STOP: outdir must be absolute.')
    track, step, tiles, per = opt(a, '--track', 1), opt(a, '--step', 12), opt(a, '--tiles', 6), opt(a, '--per-sheet', 4)
    resolve, pm, p = connect()
    tl = p.GetCurrentTimeline()
    if not tl or tl.GetName() != name:
        raise SystemExit('STOP: the open timeline is %r, not %r. Do not switch timelines yourself; ask.' % (tl and tl.GetName(), name))
    os.makedirs(outdir, exist_ok=True)
    fps = int(round(float(tl.GetSetting('timelineFrameRate') or 24)))
    b = tl.GetStartFrame()
    sh = int(round(b / (fps * 3600.0)))
    tc0 = tl.GetCurrentTimecode()
    items = sorted([i for i in tl.GetItemListInTrack('video', track) if i.GetClipEnabled()], key=lambda i: i.GetStart())
    if not items:
        raise SystemExit('STOP: no enabled items on video track %d.' % track)
    shots = []
    try:
        for n, it in enumerate(items):
            rel, d = it.GetStart() - b, it.GetDuration()
            fr = sorted(set(list(range(1, d - 1, step)) + [d - 1]))
            if len(fr) > 2 and fr[-1] - fr[-2] < step // 2:
                del fr[-2]      # a short last gap would be amplified by the 12 frame normalisation
            paths = []
            for f in fr:
                tl.SetCurrentTimecode(tc_from_rel(rel + f, fps=fps, start_hour=sh))
                path = os.path.join(outdir, 's%02d_%05d.png' % (n, f))
                if not p.ExportCurrentFrameAsStill(path):
                    raise SystemExit('STOP: still export failed at item %d frame %d' % (n, f))
                paths.append(path)
            g = [grey(x) for x in paths]
            steps = [md(g[i], g[i + 1]) * 12.0 / (fr[i + 1] - fr[i]) for i in range(len(g) - 1)]
            shots.append((n, it.GetName()[:24], rel, d, it.GetLeftOffset(), fr, paths, steps))
    finally:
        tl.SetCurrentTimecode(tc0)
    for n, nm, rel, d, left, fr, paths, st in shots:
        m = sum(st) / len(st) if st else 0
        print('#%d %-24s rec %5d  %3d f (%.1fs)  in %5d  motion first %.1f  last %.1f  mean %.1f%s' % (
            n, nm, rel, d, d / (fps * 1001 / 1000.0), left, st[0] if st else 0, st[-1] if st else 0, m, '   STATIC?' if m < 5 else ''))
    for si in range(0, len(shots), per):
        grp = shots[si:si + per]
        cmd, fc, rows, k = [FFMPEG, '-y', '-v', 'error'], [], [], 0
        for n, nm, rel, d, left, fr, paths, st in grp:
            pick = [paths[round(j * (len(paths) - 1) / max(1, tiles - 1))] for j in range(tiles)]
            for pth in pick:
                cmd += ['-i', pth]
            for j in range(tiles):
                fc.append('[%d:v]scale=270:-2[t%d]' % (k + j, k + j))
            fc.append(''.join('[t%d]' % (k + j) for j in range(tiles)) + 'hstack=inputs=%d[r%d]' % (tiles, n))
            rows.append('[r%d]' % n)
            k += tiles
        fc.append(''.join(rows) + 'vstack=inputs=%d[o]' % len(grp))
        out = os.path.join(outdir, 'review_sheet%d.jpg' % (si // per + 1))
        subprocess.run(cmd + ['-filter_complex', ';'.join(fc), '-map', '[o]', '-frames:v', '1', out], check=True)
        print('sheet', out, '(items', ', '.join('#%d' % s[0] for s in grp) + ')')
    print('playhead restored to', tl.GetCurrentTimecode(), '| page', resolve.GetCurrentPage())


if __name__ == '__main__':
    main()
