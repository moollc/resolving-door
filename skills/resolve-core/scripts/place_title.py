#!/usr/bin/env python3
"""Place an installed Fusion title template, then set its text, as two separate steps.

  python3 place_title.py insert "<open timeline>" "<template>" <work_track> <in_rel> <out_rel_exclusive> [--final-track N] [--dry-run]
  python3 place_title.py set    "<open timeline>" <track> <start_rel> "Input Name=value" ["Input Name=value" ...]

insert: puts the title on <work_track>, which must be the LOWEST free video track over that range (the insert lands on
        the lowest unlocked track; this script locks the tracks below it). With --final-track it then MoveItems it up.
        Frames are offsets from the timeline start; out is EXCLUSIVE (a 90-frame title: in 292, out 382).
        Checks first (always; --dry-run stops after them): timeline is open, template is installed, tracks exist,
        the work and final tracks are empty over the range. After: item found at the right start and track, nothing else
        changed (signature of the other tracks), marks cleared, project saved. Insert and edit are separate runs on purpose
        (a delete + insert + rebuild in one script crashed Resolve).
set:    sets published template inputs by Inspector name and reads each back. Values: text; a number; or "x,y" for
        Position / Subtitle Offset (normalised, Y up). Example: "Subtitle Text=Your words here" "Position=0.5,0.095".
Exit 1 and no change on any failed check. A template added after Resolve started needs a Resolve restart before it is listed."""
import re
import sys
import os
import glob
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resolve_util import current_timeline_named, insert_native_title, set_macro_input, signature  # noqa: E402

if sys.platform == 'win32':
    FUSION = os.path.join(os.environ['APPDATA'], 'Blackmagic Design', 'DaVinci Resolve', 'Support', 'Fusion')
elif sys.platform.startswith('linux'):
    FUSION = os.path.expanduser('~/.local/share/DaVinciResolve/Fusion')
else:
    FUSION = os.path.expanduser('~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion')
TEMPLATE_DIR = os.path.join(FUSION, 'Templates', 'Edit', 'Titles')


def template_installed(name):
    if name in ('Text+',):
        return True
    return bool(glob.glob(os.path.join(TEMPLATE_DIR, '**', name + '.setting'), recursive=True))


def free(tl, track, a, b):
    S = tl.GetStartFrame()
    for it in tl.GetItemListInTrack('video', track) or []:
        if it.GetStart() - S < b and it.GetEnd() - S > a:
            return False
    return True


def do_insert(a):
    name, tmpl, work, inn, out = a[0], a[1], int(a[2]), int(a[3]), int(a[4])
    final = int(a[a.index('--final-track') + 1]) if '--final-track' in a else work
    dry = '--dry-run' in a
    r, pm, p, tl = current_timeline_named(name)
    S = tl.GetStartFrame()
    errs = []
    if not template_installed(tmpl):
        errs.append('template %r not found under %s (restart Resolve after installing)' % (tmpl, TEMPLATE_DIR))
    for t in {work, final}:
        if t > tl.GetTrackCount('video'):
            errs.append('video track %d does not exist (AddTrack first)' % t)
        elif not free(tl, t, inn, out):
            errs.append('track V%d already has an item between %d and %d' % (t, inn, out))
    if out <= inn:
        errs.append('out must be greater than in (out is exclusive)')
    if errs:
        print('\n'.join('CHECK FAILED: ' + e for e in errs))
        sys.exit(1)
    print('checks ok: timeline open, template installed, V%d%s free over %d-%d' % (work, '' if final == work else ' and V%d' % final, inn, out))
    if dry:
        return
    others = [k for k in range(1, tl.GetTrackCount('video') + 1) if k not in (work, final)]
    base = signature(tl, video_tracks=others)
    item = insert_native_title(tl, tmpl, work, inn, out - 1, final if final != work else None)
    on = [k for k in range(1, tl.GetTrackCount('video') + 1) if item.GetUniqueId() in [i.GetUniqueId() for i in tl.GetItemListInTrack('video', k) or []]]
    ok = on == [final] and item.GetStart() - S == inn and signature(tl, video_tracks=others) == base
    print(json.dumps({'start': item.GetStart() - S, 'end': item.GetEnd() - S, 'duration': item.GetDuration(), 'on_track': on, 'others_unchanged': signature(tl, video_tracks=others) == base}))
    if not ok:
        print('FAIL: read back does not match the request. Stop and report; do not insert again.')
        sys.exit(1)
    # Optional single-pass parameter assignment ("Input Name=value" or "Clip.Property=value" passed directly to insert)
    kv_args = [x for x in a[5:] if '=' in x and not x.startswith('--')]
    for kv in kv_args:
        k, v = kv.split('=', 1)
        sok, rb = apply_kv(item, k, v)
        print('%s %s = %r' % ('ok  ' if sok else 'FAIL', k, rb))
    pm.SaveProject()


def parse(v):
    if v.lower() in ('true', 'false'):
        return v.lower() == 'true'
    m = re.fullmatch(r'\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*', v)
    if m:  # only a numeric pair is a point; text such as "Director, Example Films" stays text
        return {1: float(m.group(1)), 2: float(m.group(2)), 3: 0.0}
    try:
        return float(v)
    except ValueError:
        return v.replace('\\n', '\n')


def apply_kv(item, k, v):
    """Set either a Clip.<Property> (Edit Page Transform) or a published macro input."""
    val = parse(v)
    if k.startswith('Clip.'):
        prop = k[5:]
        ok = bool(item.SetProperty(prop, val))
        return ok, item.GetProperty(prop)
    return set_macro_input(item, k, val)


def do_set(a):
    name, track, start = a[0], int(a[1]), int(a[2])
    r, pm, p, tl = current_timeline_named(name)
    S = tl.GetStartFrame()
    items = [i for i in tl.GetItemListInTrack('video', track) or [] if i.GetStart() - S == start]
    if len(items) != 1:
        print('CHECK FAILED: expected one item starting at %d on V%d, found %d' % (start, track, len(items)))
        sys.exit(1)
    bad = 0
    for kv in a[3:]:
        k, v = kv.split('=', 1)
        ok, rb = apply_kv(items[0], k, v)
        bad += 0 if ok else 1
        print('%s %s = %r' % ('ok  ' if ok else 'FAIL', k, rb))
    pm.SaveProject()
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 5 and not (a and a[0] == 'set' and len(a) >= 5):
        raise SystemExit(__doc__)
    if a[0] == 'insert':
        do_insert(a[1:])
    elif a[0] == 'set':
        do_set(a[1:])
    else:
        raise SystemExit(__doc__)
