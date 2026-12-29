"""Re-balance node 4 (offset, warmth, saturation) of two close-ups to a natural skin target.
Measure = unmasked median of a tight fixed face box (no hue filter, so cool pixels count).
Worked example: the clip names, frames, boxes and numbers belong to one test scene, so copy it and edit them first.
Run with the bundle Python (numpy, scipy, Pillow). It writes to the open timeline."""
import sys, json, os
sys.path.append('/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules')
import numpy as np
import DaVinciResolveScript as D
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
BOX = {'clip1': (0.21, 0.40, 0.25, 0.54), 'clip2': (0.33, 0.52, 0.14, 0.42)}
CLIPS = {'clip1': (2030, 2062, 2, 2046, (-0.0680, 0.725)), 'clip2': (1951, 1985, 2, 1968, (-0.0609, 0.519)), }
TARGET = np.array([0.27, 11.0, 11.0])  # the approved skin on V1 is a* 13-15, b* 14-16; these faces sit darker, so a little less
BG = {'clip1': (0.55, 0.95, 0.05, 0.5), 'clip2': (0.76, 0.97, 0.25, 0.6)}   # Y, a*, b*  (REF 0.27/4.3/2.3, A-roll 0.25/7.3/3.8)


def load(p):
    """Read a still as 0 to 1 RGB with the black bars cropped."""
    a = np.asarray(Image.open(p).convert('RGB')).astype(np.float32) / 255; m = a.max(-1)
    rr = np.where(m.max(1) > 0.02)[0]; cc = np.where(m.max(0) > 0.02)[0]
    return a[rr[0]:rr[-1] + 1, cc[0]:cc[-1] + 1]


def lab(rgb):
    a = np.where(rgb > 0.04045, ((rgb + 0.055) / 1.055) ** 2.4, rgb / 12.92)
    M = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]])
    xyz = a @ M.T / np.array([.9505, 1, 1.089]); f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


r = D.scriptapp('Resolve'); proj = r.GetProjectManager().GetCurrentProject(); tl = proj.GetCurrentTimeline()
START = tl.GetStartFrame(); fps = 24
orig_tc = tl.GetCurrentTimecode()


def tc(f):
    n = START + f; return '%02d:%02d:%02d:%02d' % (n // (3600 * fps), n // (60 * fps) % 60, n // fps % 60, n % fps)


def find(track, start):
    for it in tl.GetItemListInTrack('video', track):
        if it.GetStart() - START == start: return it
    raise SystemExit('item not found %s %s' % (track, start))


def measure(it, frame, key, tag):
    tl.SetCurrentTimecode(tc(frame)); p = '%s/rb3-%s-%s.jpg' % (HERE, key, tag)
    ok = proj.ExportCurrentFrameAsStill(p)
    assert ok, 'export failed'
    a = load(p); H, W = a.shape[:2]; x0, x1, y0, y1 = BOX[key]; c = a[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)].reshape(-1, 3)
    L = lab(c); Y = 0.2126 * c[:, 0] + 0.7152 * c[:, 1] + 0.0722 * c[:, 2]
    return np.array([np.median(Y), np.median(L[:, 1]), np.median(L[:, 2])]), float(np.percentile(Y, 99)), p


def setp(it, x):
    off, w, sat = x
    cdl = {'NodeIndex': '4', 'Slope': '%.5f 1.00000 %.5f' % (1 + w, 1 - w), 'Offset': '%.5f %.5f %.5f' % (off, off, off), 'Power': '1.00000 1.00000 1.00000', 'Saturation': '%.4f' % sat}
    assert it.SetCDL(cdl), cdl


def bgc(p, key):
    a = load(p); H, W = a.shape[:2]; x0, x1, y0, y1 = BG[key]; c = a[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)].reshape(-1, 3); L = lab(c); return float(np.median(np.hypot(L[:, 1], L[:, 2])))


out = {}
try:
  for key, (s, e, trk, mid, (off0, sat0)) in CLIPS.items():
      it = find(trk, s); n = [0]; best = [None]
      def cost(v, it=it, mid=mid, key=key, n=n, best=best):  # defaults bind this clip's values; minimize() only passes v
          off, w, sat = v; sat = min(max(sat, 0.3), 1.4); w = min(max(w, -0.1), 0.2); setp(it, (off, w, sat)); m, p99, p = measure(it, mid, key, 'nm'); n[0] += 1; bg = bgc(p, key)
          c = ((m[0] - TARGET[0]) / 0.008) ** 2 + ((m[1] - TARGET[1]) / 0.6) ** 2 + ((m[2] - TARGET[2]) / 0.6) ** 2 + (max(0, bg - 15.5) / 1.5) ** 2 + (max(0, p99 - 0.6) / 0.03) ** 2
          if best[0] is None or c < best[0][0]: best[0] = (c, [off, w, sat], m.tolist(), bg, p99)
          print('  %2d cost %6.2f x %s meas %s bgC %.1f' % (n[0], c, np.round([off, w, sat], 4), np.round(m, 3), bg), flush=True); return c
      from scipy.optimize import minimize
      minimize(cost, [off0, 0.03, 0.9], method='Nelder-Mead', options=dict(maxfev=44, initial_simplex=[[off0, 0.03, 0.9], [off0 + 0.02, 0.03, 0.9], [off0, 0.07, 0.9], [off0, 0.03, 1.1]], xatol=0.002, fatol=0.3))
      c, x, m, bg, p99 = best[0]; setp(it, x); print(key, 'BEST', np.round(x, 4), np.round(m, 3), 'bgC', round(bg, 1), flush=True)
      out[key] = dict(x=x, meas=m, bgC=bg, p99=p99)
finally:
  tl.SetCurrentTimecode(orig_tc)
json.dump(out, open(HERE + '/rebalance3-solve.json', 'w', encoding='utf-8'), indent=1)
tl.SetCurrentTimecode(orig_tc)
print('done')
