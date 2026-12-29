import sys, os, json, subprocess, math, time
from pathlib import Path
if len(sys.argv) < 2 or sys.argv[1] in ('-h','--help'):
    sys.exit('Supply a reviewed job JSON as the first argument. See the optimiser README.')
job = json.loads(Path(sys.argv.pop(1)).read_text(encoding='utf-8'))
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'resolve-core' / 'scripts'))
from resolve_util import connect, timeline_by_name, tc_from_rel
VPY = sys.executable
TL = job['timeline']
ROOT = Path(job['work_dir']).resolve()
OPT = str(ROOT / 'opt')
REF_DIR = str(ROOT / 'pass1')
r, pm, p = connect(); tl = timeline_by_name(p, TL)
if not p.GetCurrentTimeline() or p.GetCurrentTimeline().GetName() != TL or r.GetCurrentPage() != 'color':
    sys.exit('STOP: open the named timeline on the Color page')
fps = int(round(float(tl.GetSetting('timelineFrameRate') or 24)))
sh = int(round(tl.GetStartFrame() / (fps * 3600.0))); tc0 = tl.GetCurrentTimecode()
CUTS = job['cuts']
SKIP = {(name, start) for name, track, start in job['pilots']}
# visible R3D clips = topmost enabled item at each cut frame
clips = {}
for f in CUTS:
    top = None
    for k in range(tl.GetTrackCount('video'), 0, -1):
        for it in tl.GetItemListInTrack('video', k):
            s = it.GetStart() - tl.GetStartFrame()
            if it.GetClipEnabled() and s <= f < s + it.GetDuration(): top = (k, it, s); break
        if top: break
    if not top:
        sys.exit(f'STOP: no enabled item at frame {f}')
    k, it, s = top; m = it.GetMediaPoolItem()
    if not m or not m.GetName().endswith('.R3D'): continue
    key = (m.GetName(), s)
    if key in SKIP: continue
    if it.GetCurrentVersion()['versionName'] != job['version']:
        sys.exit('STOP: grade version mismatch: ' + key[0])
    if os.environ.get('CLIP') and os.environ['CLIP'] not in key[0]: continue
    if (key[0], k, key[1]) not in [tuple(row) for row in job['items']]:
        sys.exit('STOP: clip outside the approved list: ' + key[0])
    clips.setdefault((k,) + key, {'it': it, 'frames': []})['frames'].append(f)
print('clips', [(k, len(v['frames'])) for k, v in clips.items()], flush=True)
def pct(path):
    return None
def apply(it, x):
    sg, sr, sb, pw, off, sat, c = x; pv = 0.3333
    a = {'NodeIndex': '4', 'Slope': '%.4f %.4f %.4f' % (sg, sg, sg), 'Offset': '%.4f %.4f %.4f' % ((off,)*3), 'Power': '%.4f %.4f %.4f' % ((pw,)*3), 'Saturation': '%.4f' % sat}
    b = {'NodeIndex': '1', 'Slope': '%.4f %.4f %.4f' % ((c,)*3), 'Offset': '%.4f %.4f %.4f' % (pv*(1-c)+0.2556*math.log10(sr), pv*(1-c), pv*(1-c)+0.2556*math.log10(sb)), 'Power': '1.0000 1.0000 1.0000', 'Saturation': '1.0000'}
    if not (it.SetCDL(a) and it.SetCDL(b)): raise SystemExit('SetCDL failed')
    time.sleep(0.5)
def export(frames, d):
    os.makedirs(d, exist_ok=True); paths = []
    for f in frames:
        tl.SetCurrentTimecode(tc_from_rel(f, fps=fps, start_hour=sh)); pth = '%s/f%d.png' % (d, f)
        if not p.ExportCurrentFrameAsStill(pth): raise SystemExit('export failed')
        paths.append(pth)
    return paths
def stats(paths):
    out = subprocess.run([VPY, str(HERE / 'chstats.py')] + paths, capture_output=True, text=True, encoding='utf-8', check=True).stdout
    return json.loads(out)
def cost(new, ref):
    c = 0
    for a, b in zip(new, ref):
        for ch in range(3):
            for i, w in enumerate((0.02, 0.03, 0.04, 0.04, 0.05)):   # p2 p25 p50 p75 p98
                c += ((a['p'][ch][i] - b['p'][ch][i]) / w) ** 2
        c += (max(0, a['clip'] - 0.01) / 0.005) ** 2
        c += ((a['cb'] - b['cb']) / 0.006) ** 2 + ((a['cr'] - b['cr']) / 0.006) ** 2 + ((a['ch'] - b['ch']) / 0.012) ** 2
    return c / len(new)
def optimise(key, v, x0, iters):
    it = v['it']; frames = v['frames']
    ref = stats([REF_DIR + '/pass1_%05d.png' % f for f in frames])
    d = OPT + '/clip_%s_%d' % (key[1][:8], key[2])
    def f(x):
        apply(it, x); return cost(stats(export(frames, d)), ref)
    steps = [0.05, 0.04, 0.04, 0.05, 0.02, 0.05, 0.05]; N = 7
    pts = [list(x0)] + [[x0[j] + (steps[j] if j == i else 0) for j in range(N)] for i in range(N)]
    vals = [f(q) for q in pts]; v0 = f(x0)
    for _ in range(iters):
        o = sorted(range(N+1), key=lambda i: vals[i]); pts = [pts[i] for i in o]; vals = [vals[i] for i in o]
        if vals[0] < 12: break
        cen = [sum(pts[i][j] for i in range(N)) / N for j in range(N)]
        xr = [cen[j] + (cen[j] - pts[N][j]) for j in range(N)]; fr = f(xr)
        if fr < vals[0]:
            xe = [cen[j] + 2 * (cen[j] - pts[N][j]) for j in range(N)]; fe = f(xe)
            pts[N], vals[N] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[N-1]: pts[N], vals[N] = xr, fr
        else:
            xc = [cen[j] + 0.5 * (pts[N][j] - cen[j]) for j in range(N)]; fc = f(xc)
            if fc < vals[N]: pts[N], vals[N] = xc, fc
            else:
                for i in range(1, N+1): pts[i] = [pts[0][j] + 0.5 * (pts[i][j] - pts[0][j]) for j in range(N)]; vals[i] = f(pts[i])
    b = min(range(N+1), key=lambda i: vals[i]); apply(it, pts[b]); chk = cost(stats(export(frames, d + '_final')), ref)
    return pts[b], v0, chk
G = json.load(open(OPT + '/best.json', encoding='utf-8'))['best']
res = {}
try:
    for key, v in clips.items():
        t = time.time(); x, c0, c1 = optimise(key, v, G, int(sys.argv[1]))
        res['%s@%d' % (key[1], key[2])] = {'track': key[0], 'x': x, 'cost_global': c0, 'cost_final': c1, 'frames': v['frames']}
        print('%s v%d f%s global %.1f -> %.1f (%.0fs) %s' % (key[1][:14], key[0], v['frames'], c0, c1, time.time() - t, ['%.3f' % q for q in x]), flush=True)
        json.dump(res, open(OPT + '/clip_results_%s.json' % os.environ.get('CLIP', 'all'), 'w', encoding='utf-8'))
finally:
    tl.SetCurrentTimecode(tc0)
