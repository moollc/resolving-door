import sys, os, json, subprocess, time, math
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
PATCHES = {str(f): {'patches': boxes} for f, boxes in job['patches'].items()}
if not any(x['patches'] for x in PATCHES.values()):
    sys.exit('STOP: select representative skin patches')
r, pm, p = connect()
tl = timeline_by_name(p, TL)
if not p.GetCurrentTimeline() or p.GetCurrentTimeline().GetName() != TL or r.GetCurrentPage() != 'color':
    sys.exit('STOP: open the named timeline on the Color page')
fps = int(round(float(tl.GetSetting('timelineFrameRate') or 24)))
start_hour = int(round(tl.GetStartFrame() / (fps * 3600.0)))
tc0 = tl.GetCurrentTimecode()
def find(name, tr, st):
    for it in tl.GetItemListInTrack('video', tr):
        m = it.GetMediaPoolItem()
        if m and m.GetName() == name and it.GetStart() - tl.GetStartFrame() == st:
            return it
PILOTS = [find(*spec) for spec in job['pilots']]
if not PILOTS or not all(i and i.GetCurrentVersion()['versionName'] == job['version'] for i in PILOTS):
    sys.exit('STOP: verify the pilot items and their grade versions')
NODE = int(os.environ.get('CDL_NODE', '4'))
def apply(x):
    sg, sr, sb, pw, off, sat, c = x
    pv = 0.3333
    cdl1 = {'NodeIndex': '1', 'Slope': '%.4f %.4f %.4f' % (c, c, c), 'Offset': '%.4f %.4f %.4f' % (pv*(1-c)+0.2556*math.log10(sr), pv*(1-c), pv*(1-c)+0.2556*math.log10(sb)), 'Power': '1.0000 1.0000 1.0000', 'Saturation': '1.0000'}
    cdl = {'NodeIndex': str(NODE), 'Slope': '%.4f %.4f %.4f' % (sg, sg, sg), 'Offset': '%.4f %.4f %.4f' % (off, off, off), 'Power': '%.4f %.4f %.4f' % (pw, pw, pw), 'Saturation': '%.4f' % sat}
    for it in PILOTS:
        if not it.SetCDL(cdl) or not it.SetCDL(cdl1):
            raise SystemExit('SetCDL failed')
    time.sleep(0.6)
def export(tag):
    d = OPT + '/' + tag; os.makedirs(d, exist_ok=True)
    req = {'frames': {}}
    for fr, v in PATCHES.items():
        tl.SetCurrentTimecode(tc_from_rel(int(fr), fps=fps, start_hour=start_hour))
        path = '%s/f%s.png' % (d, fr)
        if not p.ExportCurrentFrameAsStill(path): raise SystemExit('export failed')
        req['frames'][fr] = {'path': path, 'patches': v['patches']}
    json.dump(req, open(d + '/req.json', 'w', encoding='utf-8'))
    subprocess.run([VPY, str(HERE / 'measure.py'), d + '/req.json', d + '/m.json'], check=True)
    return json.load(open(d + '/m.json', encoding='utf-8'))
# reference: old look stills from pass1
Path(OPT).mkdir(parents=True, exist_ok=True)
ref_req = {'frames': {fr: {'path': REF_DIR + '/pass1_%05d.png' % int(fr), 'patches': v['patches']} for fr, v in PATCHES.items()}}
json.dump(ref_req, open(OPT + '/ref_req.json', 'w', encoding='utf-8'))
subprocess.run([VPY, str(HERE / 'measure.py'), OPT + '/ref_req.json', OPT + '/ref_m.json'], check=True)
REF = json.load(open(OPT + '/ref_m.json', encoding='utf-8'))
def cost(m, detail=False):
    c = 0; parts = {}
    for fr in m:
        for k, v in m[fr]['patches'].items():
            ref = REF[fr]['patches'][k]; ref_sat = ref['sat']
            if k.startswith('n_'):
                vx = v['sat'] * math.cos(math.radians(v['hue'])) - ref_sat * math.cos(math.radians(ref['hue']))
                vy = v['sat'] * math.sin(math.radians(v['hue'])) - ref_sat * math.sin(math.radians(ref['hue']))
                c += (math.hypot(vx, vy) / 0.018) ** 2
                parts[k] = (round(v['hue'], 0), round(v['sat'] * 100, 1), 'ref', round(ref['hue'], 0), round(ref_sat * 100, 1)); continue
            ch = ((v['hue'] - ref['hue']) / 4.0) ** 2; cs = ((v['sat'] / ref_sat - 1) / 0.12) ** 2
            cy = ((v['y'] / ref['y'] - 1) / 0.08) ** 2
            c += ch + cs + cy; parts[k] = (round(v['hue'], 1), round(v['sat'] / ref_sat, 2), round(v['y'] / ref['y'], 2))
        a, b = m[fr], REF[fr]
        c += ((a['p5']-b['p5'])/0.02)**2 + ((a['p50']-b['p50'])/0.04)**2 + ((a['p95']-b['p95'])/0.05)**2
        c += (max(0, a['clip'] - 0.01) / 0.005) ** 2
        parts['L' + fr] = (round(a['p5'], 3), round(a['p50'], 3), round(a['p95'], 3), round(a['clip'], 4))
    return (c, parts) if detail else c
def f(x):
    x = [float(v) for v in x]
    apply(x); m = export('it'); c, parts = cost(m, True)
    print('%.2f %s' % (c, ' '.join('%.3f' % v for v in x)), parts, flush=True)
    return c
if __name__ == '__main__':
    mode = sys.argv[1]
    try:
        if mode == 'probe':
            apply([1, 1, 1, 1, 0, 1, 1]); m = export('probe')
            print(json.dumps({'cost': cost(m), 'now': m, 'ref': REF}, indent=1))
        elif mode == 'eval':
            x = [float(v) for v in sys.argv[2].split(',')]
            apply(x); m = export('eval'); c, parts = cost(m, True); print(round(c, 2), parts); json.dump(m, open(OPT + '/eval_m.json', 'w', encoding='utf-8'))
        elif mode == 'opt':
            x0 = [float(v) for v in sys.argv[2].split(',')]
            steps = [0.05, 0.04, 0.04, 0.05, 0.02, 0.05, 0.06]
            # Nelder-Mead
            pts = [x0] + [[x0[j] + (steps[j] if j == i else 0) for j in range(7)] for i in range(7)]
            vals = [f(q) for q in pts]; N = 7
            for it_ in range(int(sys.argv[3])):
                order = sorted(range(N+1), key=lambda i: vals[i]); pts = [pts[i] for i in order]; vals = [vals[i] for i in order]
                if vals[0] < 18: break
                cen = [sum(pts[i][j] for i in range(N)) / N for j in range(N)]
                xr = [cen[j] + (cen[j] - pts[N][j]) for j in range(N)]; fr_ = f(xr)
                if fr_ < vals[0]:
                    xe = [cen[j] + 2 * (cen[j] - pts[N][j]) for j in range(N)]; fe = f(xe)
                    pts[N], vals[N] = (xe, fe) if fe < fr_ else (xr, fr_)
                elif fr_ < vals[N-1]:
                    pts[N], vals[N] = xr, fr_
                else:
                    xc = [cen[j] + 0.5 * (pts[N][j] - cen[j]) for j in range(N)]; fc = f(xc)
                    if fc < vals[N]: pts[N], vals[N] = xc, fc
                    else:
                        for i in range(1, N+1):
                            pts[i] = [pts[0][j] + 0.5 * (pts[i][j] - pts[0][j]) for j in range(N)]; vals[i] = f(pts[i])
            b = min(range(N+1), key=lambda i: vals[i])
            print('BEST', vals[b], pts[b], flush=True)
            apply(pts[b]); m = export('best'); print(json.dumps({'cost': cost(m), 'now': m}), flush=True)
            json.dump({'best': pts[b], 'cost': vals[b]}, open(OPT + '/best.json', 'w', encoding='utf-8'))
    finally:
        tl.SetCurrentTimecode(tc0)
