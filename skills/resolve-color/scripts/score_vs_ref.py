#!/usr/bin/env python3
"""Score every cut of a regrade against the approved look, from exported stills.

  score_vs_ref.py REF_DIR REF_TAG NEW_DIR NEW_TAG

Stills are named <TAG>_<frame>.png (from color_audit.py). Prints mean and max score and the 8 worst frames
with the deltas [p5, p50, p95 luma in IRE, mean chroma, mean Cb, mean Cr]. Lower is closer. This is a
statistical proxy against the approved look, not a quality score: always view the worst frames side by side.
Needs numpy and PIL (the bundle Python).
"""
import glob, re, sys
import numpy as np
from PIL import Image

def stats(p):
    a = np.asarray(Image.open(p).convert('RGB').resize((480, 253))).astype(float) / 255
    y = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    cb = (a[..., 2] - y) / 1.8556
    cr = (a[..., 0] - y) / 1.5748
    return np.concatenate([np.percentile(y, [5, 50, 95]) * 100, [np.hypot(cb, cr).mean() * 100, cb.mean() * 100, cr.mean() * 100]])

def main(ref_dir, ref_tag, new_dir, new_tag):
    rows = []
    for p in sorted(glob.glob('%s/%s_*.png' % (new_dir, new_tag))):
        n = int(re.search(r'(\d+)\.png', p).group(1))
        try:
            o = stats('%s/%s_%05d.png' % (ref_dir, ref_tag, n))
        except Exception:
            continue
        d = stats(p) - o
        c = float(np.sqrt((d[0] / 2) ** 2 + (d[1] / 2) ** 2 + (d[2] / 2) ** 2 + (d[3] / 0.8) ** 2 + (d[4] / 0.6) ** 2 + (d[5] / 0.6) ** 2))
        rows.append((n, round(c, 1), [round(float(x), 1) for x in d]))
    cs = [r[1] for r in rows]
    print('frames %d  mean %.1f  max %.1f' % (len(rows), np.mean(cs), np.max(cs)))
    for r in sorted(rows, key=lambda r: -r[1])[:8]:
        print(r)

if __name__ == '__main__':
    if len(sys.argv) != 5:
        print(__doc__); sys.exit(1)
    main(*sys.argv[1:])
