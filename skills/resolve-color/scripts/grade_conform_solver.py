#!/usr/bin/env python3
"""Snapshot-and-rank grade solver for one clip, one node (offset, warmth, saturation).
Every try is logged (settings, measures, a uniquely named still). The best few are put on one contact sheet next to the
reference crop; the editor or the visual agent picks one; `apply N` writes that try. Nothing is overwritten.
Needs numpy, Pillow, scipy and the Resolve scripting module (use a venv python that has them).

  grade_conform_solver.py search config.json     # tries, logs, builds sheet, restores the original settings
  grade_conform_solver.py apply config.json 7    # writes try 7 from the log and saves the project

config.json keys:
  track, start          video track and timeline-relative start frame of the clip
  node                  node index as a string (read GetNodeLabel first; probe with an identity CDL)
  frame                 timeline-relative frame to export (one frame per try keeps the viewer quiet)
  face, tarp            fixed boxes (x0,x1,y0,y1 as fractions of the bar-cropped frame); tarp may be null
  target                [Y, a*, b*]    tolerance [dY, da, db] optional
  tarp_cap, p99_cap     optional caps (default 16 and 0.95)
  start_params          [offset, warmth, saturation]; restore_params the values to put back after a search
  reference_image, reference_box   optional still and box shown on the sheet
  outdir                where stills, log.json and sheet.jpg go
  max_tries             default 12
"""
import sys, os, json
sys.path.append('/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules')
import numpy as np
import DaVinciResolveScript as D
from PIL import Image, ImageDraw


def lab(rgb):
    a = np.where(rgb > 0.04045, ((rgb + 0.055) / 1.055) ** 2.4, rgb / 12.92)
    M = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]])
    xyz = a @ M.T / np.array([.9505, 1, 1.089]); f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def load(p):
    a = np.asarray(Image.open(p).convert('RGB')).astype(np.float32) / 255; m = a.max(-1)
    rr = np.where(m.max(1) > 0.02)[0]; cc = np.where(m.max(0) > 0.02)[0]
    return a[rr[0]:rr[-1] + 1, cc[0]:cc[-1] + 1]


def crop(a, b):
    h, w = a.shape[:2]; x0, x1, y0, y1 = b; return a[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]


def measure(a, cfg):
    c = crop(a, cfg['face']).reshape(-1, 3); L = lab(c); Y = 0.2126 * c[:, 0] + 0.7152 * c[:, 1] + 0.0722 * c[:, 2]
    full = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]; tarp = 0.0
    if cfg.get('tarp'):
        T = lab(crop(a, cfg['tarp']).reshape(-1, 3)); tarp = float(np.median(np.hypot(T[:, 1], T[:, 2])))
    return dict(Y=float(np.median(Y)), a=float(np.median(L[:, 1])), b=float(np.median(L[:, 2])), tarp=tarp, p99=float(np.percentile(full, 99)))


def score(m, cfg):
    t = cfg['target']; tol = cfg.get('tolerance', [0.012, 1.0, 1.0])
    return ((m['Y'] - t[0]) / tol[0]) ** 2 + ((m['a'] - t[1]) / tol[1]) ** 2 + ((m['b'] - t[2]) / tol[2]) ** 2 \
        + (max(0, m['tarp'] - cfg.get('tarp_cap', 16)) / 2) ** 2 + (max(0, m['p99'] - cfg.get('p99_cap', 0.95)) / 0.02) ** 2


def connect(cfg):
    r = D.scriptapp('Resolve'); pm = r.GetProjectManager(); proj = pm.GetCurrentProject(); tl = proj.GetCurrentTimeline(); S = tl.GetStartFrame()
    it = [i for i in tl.GetItemListInTrack('video', cfg['track']) if i.GetStart() - S == cfg['start']][0]
    return pm, proj, tl, S, it


def setp(it, node, x):
    off, w, sat = x
    ok = it.SetCDL({'NodeIndex': node, 'Slope': '%.5f 1 %.5f' % (1 + w, 1 - w), 'Offset': '%.5f %.5f %.5f' % (off, off, off),
                    'Power': '1 1 1', 'Saturation': '%.4f' % min(max(sat, 0.4), 1.8)})
    assert ok, 'SetCDL failed'


def tc(S, f):
    n = S + f; return '%02d:%02d:%02d:%02d' % (n // 86400, n // 1440 % 60, n // 24 % 60, n % 24)


def sheet(cfg, log, top=4):
    od = cfg['outdir']; best = sorted(log, key=lambda t: t['score'])[:top]; tiles = []
    if cfg.get('reference_image'):
        ref = crop(load(cfg['reference_image']), cfg.get('reference_box', cfg['face'])); tiles.append(('REFERENCE', ref, ''))
    for t in best:
        tiles.append(('try %d' % t['n'], crop(load(t['still']), cfg['face']), 'Y %.3f a* %.1f b* %.1f tarp %.1f  score %.1f\noff %.3f warm %.3f sat %.2f' % (t['Y'], t['a'], t['b'], t['tarp'], t['score'], *t['params'])))
    W = 330; ims = []
    for lab_, a, txt in tiles:
        im = Image.fromarray((a * 255).astype('uint8')); im = im.resize((W, int(W * im.height / max(im.width, 1)))); ims.append((lab_, im, txt))
    H = max(i.height for _, i, _ in ims) + 50; sh = Image.new('RGB', (W * len(ims), H), '#202020'); d = ImageDraw.Draw(sh)
    for k, (l, im, txt) in enumerate(ims): sh.paste(im, (k * W, 0)); d.text((k * W + 4, im.height + 4), l + '\n' + txt, fill=(255, 255, 0))
    p = os.path.join(od, 'sheet.jpg'); sh.save(p, quality=88); return p


def search(cfg):
    from scipy.optimize import minimize
    od = cfg['outdir']; os.makedirs(od, exist_ok=True)
    pm, proj, tl, S, it = connect(cfg); orig_tc = tl.GetCurrentTimecode(); log = []
    class Done(Exception): pass

    def cost(v):
        x = [v[0], min(max(v[1], -0.05), 0.2), min(max(v[2], 0.4), 1.8)]; setp(it, cfg['node'], x)
        tl.SetCurrentTimecode(tc(S, cfg['frame'])); n = len(log) + 1; p = os.path.join(od, 'try-%02d.jpg' % n)
        assert proj.ExportCurrentFrameAsStill(p), 'export failed'
        m = measure(load(p), cfg); s = score(m, cfg); log.append(dict(n=n, params=x, still=p, score=s, **m))
        print('try %2d score %6.2f off %.4f warm %.4f sat %.3f -> Y %.3f a* %.1f b* %.1f tarp %.1f p99 %.2f' % (n, s, *x, m['Y'], m['a'], m['b'], m['tarp'], m['p99']), flush=True)
        json.dump(log, open(os.path.join(od, 'log.json'), 'w', encoding='utf-8'), indent=1)
        if s < 3.0: raise Done      # visible tolerance reached: stop
        return s
    sp = cfg['start_params']
    try:
        try: minimize(cost, sp, method='Nelder-Mead', options=dict(maxfev=cfg.get('max_tries', 12), initial_simplex=[sp, [sp[0] + 0.03, sp[1], sp[2]], [sp[0], sp[1] + 0.05, sp[2]], [sp[0], sp[1], sp[2] + 0.3]]))
        except Done: pass
    finally:
        setp(it, cfg['node'], cfg.get('restore_params', sp)); tl.SetCurrentTimecode(orig_tc)
    print('sheet:', sheet(cfg, log)); print('log:', os.path.join(od, 'log.json')); print('original settings restored; run apply with a try number')


def apply(cfg, n):
    log = json.load(open(os.path.join(cfg['outdir'], 'log.json'), encoding='utf-8')); t = [x for x in log if x['n'] == n][0]
    pm, proj, tl, S, it = connect(cfg); setp(it, cfg['node'], t['params']); print('applied try', n, t['params'], 'saved', pm.SaveProject())


if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[1] not in ('search', 'apply') or (sys.argv[1] == 'apply' and len(sys.argv) < 4):
        sys.exit(__doc__)
    mode, cfgp = sys.argv[1], sys.argv[2]; cfg = json.load(open(cfgp, encoding='utf-8'))
    search(cfg) if mode == 'search' else apply(cfg, int(sys.argv[3]))
