#!/usr/bin/env python3
"""Skin check on exported stills: luma %, vectorscope hue angle and saturation of a patch.

  skin_check.py LABEL IMAGE X1 Y1 X2 Y2 [LABEL IMAGE X1 Y1 X2 Y2 ...]

Boxes are full-resolution pixels on skin (forehead, cheek, hand), no hair, eyes, teeth or shadow edge.
Needs numpy and PIL (for example the bundle Python). Uses BT.709 coefficients on 8-bit full range stills
exported from Resolve, so it approximates the vectorscope; it is not Resolve's scope.
Hue: atan2(Cr, Cb) in degrees with Cr up, Cb right. Skin line is about 123 degrees (between red 103 and yellow 167).
Flag: more than 10 degrees from 123 means the skin has drifted (higher = toward yellow/green, lower = toward red/magenta).
Always view the crop too: a box that lands on shadow, glasses or a lit wall gives a meaningless number."""
import sys, math
import numpy as np
from PIL import Image

def meas(path, box):
    a = np.asarray(Image.open(path).convert('RGB').crop(box)).astype(float) / 255
    r, g, b = np.median(a.reshape(-1, 3), axis=0)
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    cb, cr = (b - y) / 1.8556, (r - y) / 1.5748
    return y * 100, math.degrees(math.atan2(cr, cb)) % 360, math.hypot(cb, cr) * 100, (r * 255, g * 255, b * 255)

args = sys.argv[1:]
if not args or len(args) % 6:
    raise SystemExit(__doc__)
for i in range(0, len(args), 6):
    label, path = args[i], args[i + 1]
    box = tuple(int(v) for v in args[i + 2:i + 6])
    y, h, s, rgb = meas(path, box)
    flag = 'OK' if abs(h - 123) <= 10 else ('DRIFT toward yellow/green' if h > 123 else 'DRIFT toward red/magenta')
    print('%-24s Y %5.1f%%  hue %6.1f  sat %5.1f%%  RGB %s  %s' % (label, y, h, s, [int(v) for v in rgb], flag))
