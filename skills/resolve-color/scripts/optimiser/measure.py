"""Measures brightness, clipping and colour patches in stills. Run: measure.py request.json result.json"""
import sys, json, math
import numpy as np
from PIL import Image
if len(sys.argv) != 3:
    sys.exit(__doc__)
req = json.load(open(sys.argv[1], encoding='utf-8'))
out = {}
for fr, d in req['frames'].items():
    im = np.asarray(Image.open(d['path']).convert('RGB')).astype(float)/255
    luma = 0.2126*im[...,0]+0.7152*im[...,1]+0.0722*im[...,2]
    p = np.percentile(luma, [5,50,95])
    clip = float((im.max(axis=2) >= 254/255).mean())
    res = {'p5': p[0], 'p50': p[1], 'p95': p[2], 'clip': clip, 'patches': {}}
    for name, box in d['patches'].items():
        a = im[box[1]:box[3], box[0]:box[2]].reshape(-1,3)
        r,g,b = np.median(a, axis=0)
        y = 0.2126*r+0.7152*g+0.0722*b
        cb, cr = (b-y)/1.8556, (r-y)/1.5748
        res['patches'][name] = {'y': y, 'hue': math.degrees(math.atan2(cr, cb)) % 360, 'sat': math.hypot(cb, cr)}
    out[fr] = res
json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'))
