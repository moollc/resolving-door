"""Colour averages and clipping of still images, printed as JSON. Run: chstats.py still1.png still2.png ..."""
import sys, json
import numpy as np
from PIL import Image
if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'):
    sys.exit(__doc__)
out = []
for p in sys.argv[1:]:
    a = np.asarray(Image.open(p).convert('RGB')).astype(float) / 255
    y = 0.2126*a[...,0]+0.7152*a[...,1]+0.0722*a[...,2]; m = (y > 0.12) & (y < 0.85)
    cb = ((a[...,2]-y)/1.8556)[m].mean(); cr = ((a[...,0]-y)/1.5748)[m].mean(); ch = np.hypot((a[...,2]-y)/1.8556, (a[...,0]-y)/1.5748)[m].mean()
    out.append({'cb': float(cb), 'cr': float(cr), 'ch': float(ch), 'p': [np.percentile(a[..., c], [2, 25, 50, 75, 98]).tolist() for c in range(3)], 'clip': float((a.max(axis=2) >= 254/255).mean())})
print(json.dumps(out))
