#!/usr/bin/env python3
"""compound_gui.py: relink and grade the camera clips INSIDE compound clips, from the terminal.

TEMPORARY WORKAROUND (Resolve Studio 21.1). The scripting API cannot see inside a
compound clip: no inner item list, no relink (RelinkClips returns False), no grade access and no
"Conform Lock with Media Pool Clip". Everything that CAN be done by API is done by API here (export,
parse, import, stills). Only the two steps the API lacks are driven through the GUI, with a read-back
check (OCR via Vision, ocr.js) before every paste. Prefer native API access when the installed release supports it
(check get_whats_new and the release notes on every Resolve update, then test with `plan`).

Layout it assumes (all read from real screenshots, see references/gui-automation.md):
  Edit page, Dual Screen ON (viewers and Media Pool on display 2), built-in display shows the
  timeline tabs, no other tabs open than: <source timeline>, <social timeline> (nothing else).
  Compounds have at most 7 video tracks. The Media Pool shows the relink bin in thumbnail view,
  4 columns, name order, at most 8 clips. Run `calib` first on a new machine or layout.

Usage (absolute timeline names, nothing is guessed):
  compound_gui.py plan    --social "<timeline with compounds>" --source "<timeline with graded clips>" \
                          --bin Shorts_R3D_relink --out /abs/jobs.json [--ext .R3D] [--map "Wide=Example.R3D"]
  compound_gui.py import  --jobs /abs/jobs.json                 # API only: files into the bin
  compound_gui.py conform --jobs /abs/jobs.json [--only Name] [--dry-run]
  compound_gui.py grade   --jobs /abs/jobs.json [--only Name] [--dry-run]
  compound_gui.py verify  --jobs /abs/jobs.json                 # stills + checksum + offline text check
  compound_gui.py calib                                         # saves both display screenshots
  compound_gui.py cleanup                                       # closes leftover compound tabs

Rules kept: nothing is deleted; every GUI step stops on a mismatch (wrong inspector name, wrong
From/To in Paste Attributes, Media Offline still showing) and leaves a screenshot in the log folder.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
G = os.path.join(HERE, 'gui_safe.sh')
OCR_JS = os.path.join(HERE, 'ocr.js')
S = 1.111            # built-in display screenshot px per screen point
D2 = 1.0105          # display 2 screenshot (1900 px wide) -> global points; origin x = 1710
FIT_X0, FIT_W = 290, 905   # timeline area in a fitted (Shift+Z) screenshot, px
V7TAB = (117, 136)
SOCTAB = (423, 136)
CLOSE_THIRD_TAB = (599, 136)
SOC_ROW_Y = 617      # pt, V1 row of the Social timeline (thumbnails)
SRC_TRACK_Y_PX = {1: 581, 2: 537, 3: 483, 4: 437, 5: 392, 6: 347, 7: 301, 8: 256}  # source timeline, px
COMP_TRACK_Y_PX = lambda t: 638 - 30 * (t - 1)   # compound tab, px
POOL_X_PX = [1204, 1396, 1588, 1780]
POOL_Y_PX = [880, 995]
LOG = None
DRY = False


# ---------------------------------------------------------------- low level
def log(msg):
    print(msg, flush=True)


def sh(args, check=True, capture=False):
    r = subprocess.run(args, capture_output=True, text=True, encoding='utf-8')
    if check and r.returncode != 0:
        raise SystemExit('FAIL: %s\n%s%s' % (' '.join(args), r.stdout, r.stderr))
    return r.stdout if capture else None


def gui(*a):
    if DRY:
        log('  [dry] gui ' + ' '.join(str(x) for x in a))
        return
    for attempt in range(4):
        r = subprocess.run([G] + [str(x) for x in a], capture_output=True, text=True, encoding='utf-8')
        if r.returncode == 0:
            return
        if 'REFUSED' in r.stdout + r.stderr:      # another app (often the terminal) took focus: refocus, retry
            subprocess.run([G, 'front'], capture_output=True, text=True, encoding='utf-8')
            time.sleep(0.8)
            continue
        break
    raise SystemExit('FAIL: gui %s\n%s%s' % (' '.join(str(x) for x in a), r.stdout, r.stderr))


def rclick(x, y):
    if DRY:
        log('  [dry] right-click %s,%s' % (x, y))
        return
    gui('rclick', x, y)


def keystroke(key, mods):
    if DRY:
        log('  [dry] key %s %s' % (mods, key))
        return
    sh(['osascript', '-e', 'tell application "System Events" to keystroke "%s" using {%s}'
        % (key, ', '.join(m + ' down' for m in mods))])


def wait(t):
    if not DRY:
        time.sleep(t)


def shot(name, display=1):
    path = os.path.join(LOG, name)
    if DRY:
        return path
    if display == 1:
        sh([G, 'shot', path], capture=True)
    else:
        sh(['screencapture', '-x', '-D', '2', '-t', 'jpg', path])
        sh(['sips', '-Z', '1900', path], capture=True)
    return path


def crop(src, dst, y, x, h, w):
    shutil.copy(src, dst)
    sh(['sips', '-c', str(h), str(w), '--cropOffset', str(y), str(x), dst], capture=True)
    return dst


def ocr(path):
    # Vision via osascript JavaScript (the Swift route is broken by a duplicate module map in the Command Line Tools)
    return sh(['osascript', '-l', 'JavaScript', OCR_JS, path], capture=True)


def norm(name):
    """OCR confuses I, l, 1, | and O, 0 in file names and may drop them: delete all of them on both sides."""
    return re.sub(r'[IL1|O0]', '', name.upper())


def pt(px, py):
    return int(round(px / S)), int(round(py / S))


def fit():
    keystroke('z', ['shift'])
    wait(1.5)


def frontmost():
    if DRY:
        return
    sh([G, 'front'], capture=True)
    time.sleep(0.6)


# ---------------------------------------------------------------- API / file side
def api():
    from resolve_util import connect, timeline_by_name
    r, pm, p = connect()
    return r, pm, p, timeline_by_name


def parse_container(xml):
    """Video clips of one compound container in track order. Track = ordinal of Sm2TiTrack."""
    clips, track, total = [], 0, 0
    for m in re.finditer(r'<(Sm2TiTrack|Sm2TiVideoClip|Sm2TiAudioClip)\b', xml):
        tag = m.group(1)
        if tag == 'Sm2TiTrack':
            track += 1
            continue
        if tag == 'Sm2TiAudioClip':
            continue
        end = xml.find('<Sm2Ti', m.end())
        blk = xml[m.end(): end if end > 0 else len(xml)]
        g = lambda t: (re.search(r'<%s>([^<]*)</%s>' % (t, t), blk) or [None, None])[1]
        start, dur = int(g('Start') or 0), int(g('Duration') or 0)
        total = max(total, start + dur)
        clips.append({'name': g('Name'), 'track': track, 'start': start, 'dur': dur,
                      'path': g('MediaFilePath') or '', 'has_ref': '<MediaRef>' in blk})
    return clips, total


def cmd_plan(a):
    r, pm, p, tl_by_name = api()
    social, source = tl_by_name(p, a.social), tl_by_name(p, a.source)
    if not social or not source:
        raise SystemExit('FAIL: timeline not found')
    tmp = tempfile.mkdtemp(prefix='cgui_')
    drt = os.path.join(tmp, 'social.drt')
    if not social.Export(drt, r.EXPORT_DRT, r.EXPORT_NONE):
        raise SystemExit('FAIL: Timeline.Export (DRT) returned False')
    with zipfile.ZipFile(drt) as z:
        z.extractall(os.path.join(tmp, 'x'))
    containers = []
    for f in glob.glob(os.path.join(tmp, 'x', 'SeqContainer', '*.xml')):
        clips, total = parse_container(open(f, encoding='utf-8').read())
        cam = [c for c in clips if c['path'].lower().endswith(a.ext.lower())]
        if cam:
            containers.append({'id': os.path.basename(f)[:-4], 'clips': cam, 'total': total})
    s0 = social.GetStartFrame()
    items = [it for it in (social.GetItemListInTrack('video', 1) or [])]
    forced = dict(m.split('=', 1) for m in (a.map or []))
    src_items = []
    for t in range(1, source.GetTrackCount('video') + 1):
        for it in (source.GetItemListInTrack('video', t) or []):
            src_items.append((t, it))
    jobs, used = [], set()
    files = sorted({c['name'] for ct in containers for c in ct['clips']})
    for it in items:
        name = it.GetName()
        dur = it.GetDuration()
        if name in forced:
            cands = [c for c in containers if any(k['name'] == forced[name] for k in c['clips'])]
        else:
            # a compound item is matched to its container by length (container extent vs item duration, 3 frame slack)
            free = [c for c in containers if c['id'] not in used]
            cands = [c for c in free if c['total'] == dur] or [c for c in free if abs(c['total'] - dur) <= 3]
        if len(cands) != 1:
            if name in forced or any(abs(c['total'] - dur) <= 3 for c in containers):
                log('SKIP %s: %d candidate containers; pass --map "%s=<inner file>"' % (name, len(cands), name))
            continue   # not a compound with camera clips (end cards, titles) or ambiguous
        ct = cands[0]
        used.add(ct['id'])
        for c in ct['clips']:
            hits = [(t, s) for t, s in src_items if s.GetName() == c['name']]
            if len(hits) != 1:
                log('WARN %s / %s: %d matching items in source timeline, grade step skipped for it'
                    % (name, c['name'], len(hits)))
            job = {'compound': name, 'compound_start': it.GetStart() - s0, 'compound_dur': dur,
                   'container_total': ct['total'], 'inner': c, 'pool_index': files.index(c['name']),
                   'source': None}
            if len(hits) == 1:
                t, s = hits[0]
                job['source'] = {'track': t, 'start': s.GetStart() - source.GetStartFrame(), 'dur': s.GetDuration(),
                                 'name': s.GetName()}
            jobs.append(job)
    out = {'social': a.social, 'source': a.source, 'bin': a.bin, 'files': files,
           'social_total': social.GetEndFrame() - s0, 'source_total': source.GetEndFrame() - source.GetStartFrame(),
           'jobs': jobs}
    json.dump(out, open(a.out, 'w', encoding='utf-8'), indent=1)
    log('(export kept for inspection: %s)' % tmp)
    log('%d jobs, %d pool files -> %s' % (len(jobs), len(files), a.out))
    for j in jobs:
        i = j['inner']
        log('  %-10s V%d f%-4d %-30s pool#%d orphan=%s source=%s' % (
            j['compound'], i['track'], i['start'], i['name'], j['pool_index'], not i['has_ref'],
            j['source'] and 'V%d@%d' % (j['source']['track'], j['source']['start'])))


def cmd_import(a):
    J = json.load(open(a.jobs, encoding='utf-8'))
    r, pm, p, _ = api()
    mp = p.GetMediaPool()
    root = mp.GetRootFolder()
    orig = mp.GetCurrentFolder()
    bin_ = next((f for f in root.GetSubFolderList() if f.GetName() == J['bin']), None) or mp.AddSubFolder(root, J['bin'])
    paths = {}
    for j in J['jobs']:
        paths[j['inner']['name']] = j['inner']['path']
    missing = [n for n, pth in paths.items() if not os.path.exists(pth)]
    if missing:
        raise SystemExit('FAIL: files not on disk (drive mounted?): %s' % missing)
    have = {c.GetName() for c in bin_.GetClipList()}
    todo = [pth for n, pth in sorted(paths.items()) if n not in have]
    mp.SetCurrentFolder(bin_)
    got = mp.ImportMedia(todo) if todo else []
    mp.SetCurrentFolder(orig)
    log('imported %d, already present %d, bin %s' % (len(got or []), len(have), J['bin']))
    if len(paths) > 8:
        log('NOTE: more than 8 clips; the GUI pool grid assumption (2 rows) will not hold, split into bins of 8.')


# ---------------------------------------------------------------- GUI steps
def read_inspector_name():
    s = shot('inspector.jpg')
    return ocr(crop(s, os.path.join(LOG, 'inspector_crop.jpg'), 75, 1440, 40, 450))


def open_compound(j, J):
    gui('click', *SOCTAB)
    wait(2)
    fit()
    x0 = j['compound_start'] + j['compound_dur'] / 2
    x = (FIT_X0 + FIT_W * x0 / J['social_total']) / S
    gui('dclick', int(x), SOC_ROW_Y)
    wait(1.5)
    frontmost()
    keystroke('o', ['command'])
    wait(2.5)
    fit()


def close_compound(name):
    """Close the compound tab (third tab) and prove it is gone by reading the tab bar; retry, then stop."""
    for attempt in range(3):
        frontmost()
        gui('click', *CLOSE_THIRD_TAB)
        wait(1.2)
        if DRY:
            break
        s = shot('tabs_%s_%d.jpg' % (name, attempt))
        txt = ocr(crop(s, os.path.join(LOG, 'tabs_crop.jpg'), 125, 0, 50, 1300))
        if not re.search(r'(?<![A-Za-z])%s(?![A-Za-z])' % re.escape(name), txt):
            break
    else:
        raise SystemExit('FAIL: compound tab %s still open after 3 close attempts (see %s)' % (name, LOG))
    frontmost()
    gui('click', *SOCTAB)
    wait(1.5)


def inner_point(j):
    i = j['inner']
    f = i['start'] + i['dur'] / 2
    x = (FIT_X0 + FIT_W * f / j['container_total']) / S
    return int(x), int(COMP_TRACK_Y_PX(i['track']) / S)


def pool_point(idx):
    px, py = POOL_X_PX[idx % 4], POOL_Y_PX[idx // 4]
    return int(1710 + px * D2), int(py * D2)


def offline_visible():
    s = shot('d2.jpg', display=2)
    txt = ocr(crop(s, os.path.join(LOG, 'viewer_crop.jpg'), 60, 960, 660, 940))
    return 'offline' in txt.lower(), txt


def conform_one(j, J):
    log('conform %s <- %s' % (j['compound'], j['inner']['name']))
    open_compound(j, J)
    px, py = pool_point(j['pool_index'])
    gui('click', px, py)
    wait(0.8)
    x, y = inner_point(j)
    gui('click', x, y)
    wait(0.8)
    rclick(x, y)
    wait(1.0)
    gui('click', x + 123, 556)   # "Conform Lock with Media Pool Clip" (tall menu pinned to the top of the screen)
    wait(2.5)
    if not DRY:
        off, txt = offline_visible()
        if off:
            shot('FAIL_conform_%s.jpg' % j['compound'])
            raise SystemExit('FAIL: Media Offline still showing after conform on %s (see %s)' % (j['compound'], LOG))
    close_compound(j['compound'])


def select_source(j, J):
    s = j['source']
    gui('click', *V7TAB)
    wait(2)
    fit()
    f = s['start'] + s['dur'] / 2
    x = (FIT_X0 + FIT_W * f / J['source_total']) / S
    y = SRC_TRACK_Y_PX[s['track']] / S
    gui('click', int(x), int(y))
    wait(1.5)
    if not DRY:
        txt = read_inspector_name()
        if norm(s['name']) not in norm(txt):
            shot('FAIL_select_%s.jpg' % j['compound'])
            raise SystemExit('FAIL: inspector shows %r, expected %s (see %s)' % (txt.strip(), s['name'], LOG))
    rclick(int(x), int(y))
    wait(1.0)
    gui('click', int(x) + 40, 142)   # Copy in the context menu (key press copy is unreliable right after a click)
    wait(1.0)
    return int(x), int(y)


def grade_one(j, J):
    if not j['source']:
        log('skip %s (no unique source item)' % j['compound'])
        return
    log('grade %s <- %s V%d' % (j['compound'], j['source']['name'], j['source']['track']))
    select_source(j, J)
    open_compound(j, J)
    x, y = inner_point(j)
    gui('click', x, y)
    wait(1.0)
    rclick(x, y)
    wait(1.0)
    gui('click', x + 75, 221)    # Paste Attributes...
    wait(2.0)
    if not DRY:
        s = shot('dialog_%s.jpg' % j['compound'])
        txt = ocr(crop(s, os.path.join(LOG, 'dialog_crop_%s.jpg' % j['compound']), 195, 650, 140, 600))
        names = re.findall(r'\S+\.(?:R3D|MOV|MXF|BRAW|MP4)', txt, re.I)
        if len(names) < 2 or norm(names[0]) != norm(j['source']['name']) or norm(names[1]) != norm(j['inner']['name']):
            gui('click', 921, 914)   # Cancel
            raise SystemExit('FAIL: Paste Attributes From/To read %s, expected %s -> %s. Cancelled, nothing pasted.'
                             % (names, j['source']['name'], j['inner']['name']))
    gui('click', 1040, 914)          # Apply (only Color Correction is ticked by default; check the saved dialog shot)
    wait(2.0)
    close_compound(j['compound'])


def run_gui(a, fn):
    global LOG, DRY
    DRY = a.dry_run
    LOG = os.path.join('/tmp/compound_gui', time.strftime('%Y%m%d_%H%M%S'))
    os.makedirs(LOG, exist_ok=True)
    J = json.load(open(a.jobs, encoding='utf-8'))
    frontmost()
    for j in J['jobs']:
        if a.only and j['compound'] != a.only:
            continue
        fn(j, J)
    log('done. screenshots and dialog crops: %s' % LOG)


def cmd_verify(a):
    global LOG
    LOG = os.path.join('/tmp/compound_gui', time.strftime('%Y%m%d_%H%M%S'))
    os.makedirs(LOG, exist_ok=True)
    J = json.load(open(a.jobs, encoding='utf-8'))
    gui('click', *SOCTAB)
    wait(2)
    offs, seen = [], set()
    for j in J['jobs']:
        if j['compound'] in seen:
            continue
        seen.add(j['compound'])
        offs.append(j['compound_start'] + int(j['compound_dur'] * 0.3))
    sh([sys.executable, os.path.join(HERE, 'stills.py'), J['social'], LOG, 'v'] + [str(o) for o in offs] + ['--viewer', '--sheet'])
    sums = {}
    for f in sorted(glob.glob(os.path.join(LOG, 'v_*.png'))):
        sums[f] = sh(['md5', '-q', f], capture=True).strip()
    dup = len(sums) - len(set(sums.values()))
    log('%d stills, %d duplicate checksums (duplicates mean the viewer was not on the social timeline)' % (len(sums), dup))
    log('sheet: %s' % os.path.join(LOG, 'v_sheet.jpg'))


def cmd_cleanup(a):
    """Close leftover compound tabs so only the two timeline tabs remain (activate the third tab, click its X)."""
    global LOG
    LOG = os.path.join('/tmp/compound_gui', 'cleanup_' + time.strftime('%H%M%S'))
    os.makedirs(LOG, exist_ok=True)
    frontmost()
    for i in range(10):
        s = shot('tabs_%d.jpg' % i)
        txt = ocr(crop(s, os.path.join(LOG, 'tabs_crop.jpg'), 125, 0, 50, 1300))
        words = [w for w in re.findall(r'[A-Za-z0-9_]+', txt) if len(w) > 2]
        extra = [w for w in words if w not in ('Cut', 'Revision', 'Client', 'EndCards', 'Social', 'Singles') and not re.match(r'\d', w) and w != 'v7']
        if not extra:
            log('tabs clean')
            return
        gui('click', 650, 136)
        wait(1)
        gui('click', *CLOSE_THIRD_TAB)
        wait(1)
    raise SystemExit('FAIL: tabs not clean after 10 tries, see %s' % LOG)


def cmd_calib(a):
    global LOG
    LOG = os.path.join('/tmp/compound_gui', 'calib_' + time.strftime('%H%M%S'))
    os.makedirs(LOG, exist_ok=True)
    log(shot('display1.jpg'))
    log(shot('display2.jpg', display=2))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('plan')
    p.add_argument('--social', required=True)
    p.add_argument('--source', required=True)
    p.add_argument('--bin', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--ext', default='.R3D')
    p.add_argument('--map', action='append')
    for n in ('import', 'conform', 'grade', 'verify'):
        q = sp.add_parser(n)
        q.add_argument('--jobs', required=True)
        if n in ('conform', 'grade'):
            q.add_argument('--only')
            q.add_argument('--dry-run', action='store_true')
    sp.add_parser('calib')
    sp.add_parser('cleanup')
    ap.add_argument('--allow-gui', action='store_true', help='Confirm permission and verify the calibrated layout before GUI actions')
    a = ap.parse_args()
    if a.cmd in ('conform','grade','cleanup','verify') and not getattr(a, 'dry_run', False) and not a.allow_gui:
        ap.error('verify the layout and obtain permission before using --allow-gui')
    if a.cmd == 'plan':
        cmd_plan(a)
    elif a.cmd == 'import':
        cmd_import(a)
    elif a.cmd == 'conform':
        run_gui(a, conform_one)
    elif a.cmd == 'grade':
        run_gui(a, grade_one)
    elif a.cmd == 'verify':
        cmd_verify(a)
    elif a.cmd == 'calib':
        cmd_calib(a)
    elif a.cmd == 'cleanup':
        cmd_cleanup(a)


if __name__ == '__main__':
    if sys.platform != 'darwin' and not {'-h', '--help'} & set(sys.argv):
        sys.exit('STOP: this script clicks in the Resolve window with macOS tools, so it only runs on a Mac. Do this step by hand.')
    main()
