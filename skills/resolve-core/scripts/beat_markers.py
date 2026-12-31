#!/usr/bin/env python3
"""beat_markers.py - assistant seam check. Marks musical beats for the agent, not as a script the editor reads.
If a person needs words on screen, use subtitles or a text overlay.

Mark every musical beat of the music on the OPEN timeline as timeline markers.

Usage (absolute paths only):
  python3 beat_markers.py plan   "<timeline>" /abs/plan.json [--tracks 2,3,4] [--python /abs/venv/bin/python]
  python3 beat_markers.py apply  "<timeline>" /abs/plan.json [--dry-run]
  python3 beat_markers.py remove "<timeline>" [--tag beatgrid]

plan   Read-only. Finds the music items (audio tracks whose name contains "music", or --tracks), maps each item's
       source range to timeline frames, analyses each source file once, writes plan.json and prints, per piece:
       method, tempo, meter, how much to trust it and every EDIT SEAM (does the beat continue across a cut?).
       Needs numpy+librosa+scipy: pass --python of a venv that has them (python3 -m venv V; V/bin/pip install numpy librosa scipy soundfile).
apply  Adds the markers. Must be the OPEN timeline. Every marker carries customData "beatgrid" so `remove` takes out
       exactly these and nothing else. Skips frames that already hold a tagged marker. Reads back the count.
remove Deletes only markers whose customData equals the tag.

Colours: one per piece; RED = estimated bar start (downbeat). Names: "C1 3" = piece C1, beat 3; "C1 bar 2".
Beats are whole frames (24 fps = 41.7 ms); the exact source time is in each marker note.
Method per piece: tracked beats snapped to the nearest onset; if the tracker finds no grid (soft strings,
pads) the beat period is fitted to the strongest musical events instead and the piece is flagged LOW CONFIDENCE.
Limits: items with a speed change are skipped; meter and bar starts are estimates, beats are the dependable part.
"""
import sys, os, json, subprocess, warnings
RES = "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules"
TAG = 'beatgrid'
PALETTE = ['Blue', 'Green', 'Yellow', 'Cyan', 'Pink', 'Purple', 'Sand', 'Mint']


def resolve():
    sys.path.append(RES)
    import DaVinciResolveScript as d
    r = d.scriptapp('Resolve')
    if not r:
        sys.exit('STOP: Resolve not reachable')
    return r, r.GetProjectManager().GetCurrentProject()


def open_tl(p, name):
    tl = p.GetCurrentTimeline()
    if not tl or tl.GetName() != name:
        sys.exit('STOP: open timeline is %r, not %r. Do not switch the user\'s timeline.' % (tl.GetName() if tl else None, name))
    return tl


def dump_items(tl, tracks):
    s0 = tl.GetStartFrame(); fps = float(tl.GetSetting('timelineFrameRate')); out = []
    for t in range(1, tl.GetTrackCount('audio') + 1):
        tn = tl.GetTrackName('audio', t)
        if (tracks and t not in tracks) or (not tracks and 'music' not in tn.lower()):
            continue
        for it in tl.GetItemListInTrack('audio', t) or []:
            mp = it.GetMediaPoolItem()
            if not mp:
                continue                       # transitions
            sp = it.GetProperty('Speed')
            if sp not in (None, False, '', 100, 100.0, 1, 1.0):
                print('skip (speed %s): %s' % (sp, it.GetName())); continue
            out.append(dict(track=t, tname=tn, name=it.GetName(), start=it.GetStart() - s0, end=it.GetEnd() - s0,
                            left=it.GetLeftOffset(), path=mp.GetClipProperty('File Path'), fps=fps))
    return out


# ---------------------------------------------------------------- analysis (needs librosa)
def analyze(items_path, out_path):
    warnings.filterwarnings('ignore')
    import numpy as np, librosa
    from scipy.signal import find_peaks
    items = json.load(open(items_path, encoding="utf-8")); FPS = items[0]['fps']; sr = 22050; hop = 256; ofps = sr / hop
    import re
    codes = {}; seen = {}
    for i in items:
        if i['path'] in codes:
            continue
        toks = [t for t in re.split(r'[^A-Za-z0-9]+', os.path.splitext(i['name'])[0]) if t]
        c = (toks[0] if len(toks[0]) <= 3 else ''.join(t[0] for t in toks[:3])).upper() if toks else 'M'
        n = seen.get(c, 0); seen[c] = n + 1; codes[i['path']] = c if n == 0 else '%s%d' % (c, n + 1)
    grids = {}
    for path in codes:
        y, _ = librosa.load(path, sr=sr, mono=True)
        env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop, aggregate=np.median)
        tempo, bf = librosa.beat.beat_track(onset_envelope=env, sr=sr, hop_length=hop, trim=False)
        tempo = float(np.atleast_1d(tempo)[0]); method = None; conf = 'ok'
        if True:                                 # never gate on the first tempo guess: it is often a double or half
            best = None
            for T in (tempo, tempo / 2, tempo * 2):
                if not 45 <= T <= 170:
                    continue
                _, b = librosa.beat.beat_track(onset_envelope=env, sr=sr, hop_length=hop, start_bpm=T, tightness=200, trim=False)
                if len(b) < 4:
                    continue
                sup = float(np.mean(env[b]) / (np.mean(env) + 1e-9))
                if best is None or sup > best[0]:
                    best = (sup, b)
            if best is not None:
                bt = librosa.frames_to_time(best[1], sr=sr, hop_length=hop)
                P = float(np.median(np.diff(bt)))
                def snap(t, w=0.06):
                    a, b = max(0, int((t - w) * ofps)), min(len(env) - 1, int((t + w) * ofps) + 1)
                    return (a + int(np.argmax(env[a:b]))) / ofps if b > a else t
                bt = np.array([snap(x) for x in bt]); method = 'tracked beats snapped to onsets'
                st = env[(bt * ofps).astype(int).clip(0, len(env) - 1)]
        if method is None:                       # soft material: fit a steady grid to the strongest events
            C = np.abs(librosa.cqt(y, sr=sr, hop_length=hop, n_bins=84, bins_per_octave=12)); Cl = librosa.amplitude_to_db(C, ref=np.max)
            cq = np.r_[0, np.maximum(0, np.diff(Cl, axis=1)).sum(0)]
            rms = librosa.feature.rms(y=y, hop_length=hop)[0]; rm = np.r_[0, np.maximum(0, np.diff(rms))]
            ev = []
            for e in (cq, rm):
                pk, _ = find_peaks(e, distance=int(.4 * ofps)); pk = pk[np.argsort(e[pk])[::-1][:12]]; ev += list(pk / ofps)
            ev = np.array(sorted(ev)); best = (9, 0, 0)
            for P in np.arange(0.40, 1.0001, 0.001):
                for ph in np.arange(0, P, 0.01):
                    d = np.abs(((ev - ph + P / 2) % P) - P / 2).mean() / (P / 4)   # normalised by chance error
                    if d < best[0]:
                        best = (d, P, ph)
            d, P, ph = best; bt = np.arange(ph, len(y) / sr, P); method = 'fitted steady grid (soft material)'
            conf = ('convincing' if d <= 0.35 else 'moderate' if d <= 0.6 else 'LOW CONFIDENCE') + ': grid error %.2f of chance (1.0 = random)' % d
            cqv = np.array([cq[min(len(cq) - 1, int(t * ofps))] for t in bt]); st = cqv
        meter = max((3, 4), key=lambda k: max(np.mean(st[o::k]) for o in range(k)) / (np.mean(st) + 1e-9))
        down = int(np.argmax([np.mean(st[o::meter]) for o in range(meter)]))
        grids[path] = dict(code=codes[path], bt=[float(x) for x in bt], P=float(P), meter=int(meter), down=down, method=method, conf=conf)
        print('%s %s: %s; beat %.3fs = %.1f bpm; %d/4 (estimate); %s' % (codes[path], os.path.basename(path), method, P, 60 / P, meter, conf))
    markers = []
    for k, it in enumerate(items):
        g = grids[it['path']]; a = it['left'] / FPS; b = a + (it['end'] - it['start']) / FPS; col = PALETTE[list(codes).index(it['path']) % len(PALETTE)]
        for i, t in enumerate(g['bt']):
            if a - 1e-6 <= t < b:
                fr = it['start'] + (t - a) * FPS; kk = i - g['down']; bar, bi = kk // g['meter'], kk % g['meter']
                markers.append(dict(frame=int(round(fr)), color='Red' if bi == 0 else col, piece=g['code'], track=it['track'],
                                    name=('%s bar %d' % (g['code'], bar + 1)) if bi == 0 else '%s %d' % (g['code'], bi + 1),
                                    note='%s source %.3fs; %s; beat %d of %d' % (os.path.basename(it['path']), t, g['method'], bi + 1, g['meter'])))
    print('SEAMS (last beat before a cut and first beat after it, versus one beat):')
    for path, g in grids.items():
        its = sorted([i for i in items if i['path'] == path], key=lambda i: i['start'])
        for a, b in zip(its, its[1:]):
            if a['end'] != b['start']:
                continue
            ms = sorted(m['frame'] for m in markers if m['piece'] == g['code'])
            bef = [f for f in ms if f <= a['end']]; aft = [f for f in ms if f >= b['start']]
            if bef and aft:
                gap = aft[0] - bef[-1]; one = g['P'] * FPS
                print('  %s cut at frame %d: beats at %d and %d, %d frames apart (one beat = %.1f): beat %s by %.1f frames' %
                      (g['code'], a['end'], bef[-1], aft[0], gap, one, 'late' if gap > one else 'early', abs(gap - one)))
    json.dump(dict(markers=markers, pieces={g['code']: dict(path=p, P=g['P'], meter=g['meter'], method=g['method'], conf=g['conf']) for p, g in grids.items()}), open(out_path, 'w', encoding="utf-8"))
    print('plan: %d markers -> %s' % (len(markers), out_path))


# ---------------------------------------------------------------- Resolve side
def main(argv):
    if len(argv) >= 3 and argv[0] == '_analyze':
        return analyze(argv[1], argv[2])
    if len(argv) < 2 or argv[0] not in ('plan', 'apply', 'remove'):
        print(__doc__); sys.exit(1)
    cmd, name = argv[0], argv[1]
    opt = lambda f, d=None: argv[argv.index(f) + 1] if f in argv else d
    r, p = resolve(); tl = open_tl(p, name)
    if cmd == 'plan':
        out = argv[2]; py = opt('--python', sys.executable)
        tracks = [int(x) for x in opt('--tracks', '').split(',') if x]
        items = dump_items(tl, tracks)
        if not items:
            sys.exit('STOP: no music items found (name a track "Music…" or pass --tracks)')
        ip = out + '.items.json'; json.dump(items, open(ip, 'w', encoding="utf-8"))
        sys.exit(subprocess.run([py, os.path.abspath(__file__), '_analyze', ip, out]).returncode)
    if cmd == 'apply':
        plan = json.load(open(argv[2], encoding="utf-8")); dry = '--dry-run' in argv
        # Resolve holds ONE marker per frame: beats of overlapping pieces that round to the same frame are merged
        by = {}
        for m in plan['markers']:
            by.setdefault(m['frame'], []).append(m)
        merged = []
        for fr, g in sorted(by.items()):
            if len(g) == 1:
                merged.append(g[0]); continue
            red = [x for x in g if x['color'] == 'Red']
            merged.append(dict(frame=fr, color='Red' if red else g[0]['color'], name=' + '.join(x['name'] for x in g),
                               note=' | '.join(x['note'] for x in g)))
        have = tl.GetMarkers() or {}
        mk = [m for m in merged if m['frame'] not in have]
        print('%d beats -> %d markers (%d frames shared by overlapping pieces), %d free%s' %
              (len(plan['markers']), len(merged), len(plan['markers']) - len(merged), len(mk), ' (dry run, nothing written)' if dry else ''))
        if dry:
            return
        bad = [m for m in mk if not tl.AddMarker(m['frame'], m['color'], m['name'][:60], m['note'], 1, TAG)]   # never stop halfway
        now = tl.GetMarkers() or {}
        tagged = sum(1 for v in now.values() if v.get('customData') == TAG)
        print('readback: %d tagged markers on the timeline; %d refused %s' % (tagged, len(bad), [m['frame'] for m in bad][:10]))
        sys.exit(0 if not bad else 1)
    if cmd == 'remove':
        tag = opt('--tag', TAG); n = 0
        for fr, v in list((tl.GetMarkers() or {}).items()):
            if v.get('customData') == tag and tl.DeleteMarkerAtFrame(fr):
                n += 1
        print('removed %d markers tagged %r' % (n, tag))


if __name__ == '__main__':
    main(sys.argv[1:])
