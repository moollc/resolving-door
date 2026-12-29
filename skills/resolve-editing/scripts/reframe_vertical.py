#!/usr/bin/env python3
"""Reframe a timeline to another aspect ratio (for example 1080x1440 vertical) and centre each shot on its subject.

  python3 reframe_vertical.py "<source timeline>" "<new timeline>" WIDTH HEIGHT --x KEY=FRAC [KEY=FRAC ...] [--samples 1|3]
                              [--outdir /abs/dir] [--no-dup] [--dry-run] [--verify]

KEY    = start of the V1 item name (for example A001_C001). FRAC = where the subject sits across the SOURCE frame, 0 = left edge,
         1 = right edge (read it off a full-frame still; use the subject's face, or the middle of the action).
Default: the source timeline must be the OPEN one; it is duplicated (source untouched, proved with guard.py), the copy is set to
         WIDTH x HEIGHT custom settings with 'scaleToCrop' (fill the frame, crop the rest) and Pan is set per item.
--no-dup: the NEW timeline already exists and is open; only (re)apply the pans and re-export the check stills (idempotent).
--dry-run: print the plan and pans, write nothing.
--verify: run on the OPEN reframed timeline with NO writes and no switch: checks size and mapping settings, compares each pan with the plan (flags the ones the editor edited since, leaves them), exports check stills and the sheet. Items with no --x are skipped.
Pan rule (measured, 21.1, 6144x3240 into 1080x1440): Pan is in FIT-scale pixels, not output pixels. With the
mapping set to fill, the picture is enlarged by fill/fit but Pan is applied before that, so
    Pan = (0.5 - FRAC) * fit_width,  fit_width = source_width * min(W/source_w, H/source_h)
(positive Pan moves the picture right, so a subject left of centre needs a positive Pan). Pan limit = (fill_w - W)/2 * fit/fill.
Vertical position (Tilt) is not handled: its sign and units are unmeasured.
Writes: V1 Pan only (plus the new timeline and its settings). Exports check stills of each item (middle, or start/mid/end with
--samples 3) on the current page without a page switch, builds <outdir>/reframe_sheet.jpg, restores the playhead, saves, leaves the
new timeline open on Edit in the folder it was in. Absolute outdir only. Stills are an instant, not motion."""
import os
import sys
import json
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.join(HERE, '..', '..', 'resolve-core', 'scripts')
sys.path.insert(0, os.path.abspath(CORE))
import guard  # noqa: E402
from resolve_util import connect, timeline_by_name, tc_from_rel, make_contact_sheet  # noqa: E402

TMP = '/tmp' if os.name == 'posix' else tempfile.gettempdir()


def parse(argv):
    if len(argv) < 5 or '--x' not in argv:
        raise SystemExit(__doc__)
    src, new, w, h = argv[0], argv[1], int(argv[2]), int(argv[3])
    i = argv.index('--x') + 1
    xmap = {}
    while i < len(argv) and not argv[i].startswith('--'):
        k, v = argv[i].split('=')
        xmap[k] = float(v)
        i += 1
    samples = int(argv[argv.index('--samples') + 1]) if '--samples' in argv else 1
    outdir = argv[argv.index('--outdir') + 1] if '--outdir' in argv else os.path.join(TMP, 'reframe_' + new.replace(' ', '_'))
    if not os.path.isabs(outdir):
        raise SystemExit('STOP: outdir must be absolute.')
    return src, new, w, h, xmap, samples, outdir, '--no-dup' in argv or '--verify' in argv, '--dry-run' in argv, '--verify' in argv


def src_dims(item):
    res = item.GetMediaPoolItem().GetClipProperty('Resolution') or ''
    sw, sh = res.lower().split('x')
    return int(sw), int(sh)


def pan_for(frac, sw, sh, w, h):
    fit = min(w / sw, h / sh)
    fill = max(w / sw, h / sh)
    fit_w = sw * fit
    limit = (sw * fill - w) / 2.0 * (fit / fill)
    raw = (0.5 - frac) * fit_w
    return round(max(-limit, min(limit, raw)), 1), round(raw, 1), round(limit, 1)


def main():
    src, new, W, H, xmap, samples, outdir, nodup, dry, verify = parse(sys.argv[1:])
    resolve, pm, p = connect()
    if p.IsRenderingInProgress():
        raise SystemExit('STOP: a render is running.')
    cur = p.GetCurrentTimeline()
    want_open = new if nodup else src
    if not dry and (not cur or cur.GetName() != want_open):
        raise SystemExit('STOP: the open timeline is %r, expected %r. Do not switch timelines yourself.' % (cur and cur.GetName(), want_open))
    if not nodup and not dry and timeline_by_name(p, new):
        raise SystemExit('STOP: %r already exists (use --no-dup to re-apply).' % new)
    ref = timeline_by_name(p, want_open)      # read-only plan works on any timeline, open or not
    if ref is None:
        raise SystemExit('STOP: timeline %r not found.' % want_open)
    items = sorted(ref.GetItemListInTrack('video', 1), key=lambda i: i.GetStart())
    plan, missing = [], []
    for it in items:
        key = next((k for k in xmap if it.GetName().startswith(k)), None)
        if key is None:
            missing.append(it.GetName())
            continue
        sw, sh = src_dims(it)
        pan, raw, lim = pan_for(xmap[key], sw, sh, W, H)
        plan.append((key, it.GetName(), xmap[key], pan, raw, lim))
    if missing and verify:
        print('verify: no --x for (skipped): %s' % ', '.join(missing))
    elif missing:
        raise SystemExit('STOP: no --x value for V1 items: %s' % ', '.join(missing))
    by_now = {i.GetName(): i.GetProperty('Pan') for i in items}
    for row in plan:
        print('%-10s x=%.2f pan=%8.1f%s (limit %.1f)%s' % (row[0], row[2], row[3], '  CLAMPED from %.1f' % row[4] if row[3] != row[4] else '', row[5], '  [now %s]' % round(by_now.get(row[1]), 1) if nodup and cur and cur.GetName() == want_open else ''))
    if dry:
        return
    snap = os.path.join(TMP, 'reframe_before_%s.json' % src.replace(' ', '_'))
    if not nodup:
        guard.snapshot(src, snap)
        tl = cur.DuplicateTimeline(new)
        if not tl or p.GetCurrentTimeline().GetName() != new:
            raise SystemExit('STOP: duplicate failed.')
        ok = [tl.SetSetting('useCustomSettings', '1'), tl.SetSetting('timelineResolutionWidth', str(W)), tl.SetSetting('timelineResolutionHeight', str(H)),
              tl.SetSetting('timelineInputResMismatchBehavior', 'scaleToCrop')]
        got = [tl.GetSetting(k) for k in ('timelineResolutionWidth', 'timelineResolutionHeight', 'timelineInputResMismatchBehavior')]
        if not all(ok) or got != [str(W), str(H), 'scaleToCrop']:
            raise SystemExit('STOP: settings did not stick: %s %s' % (ok, got))
    else:
        tl = cur
    by_name = {i.GetName(): i for i in tl.GetItemListInTrack('video', 1)}
    if verify:
        got = [tl.GetSetting(k) for k in ('timelineResolutionWidth', 'timelineResolutionHeight', 'timelineInputResMismatchBehavior')]
        print('verify settings:', got, 'expected', [str(W), str(H), 'scaleToCrop'], 'OK' if got == [str(W), str(H), 'scaleToCrop'] else 'DIFFERENT')
        for key, name, frac, pan, raw, lim in plan:
            now = by_name[name].GetProperty('Pan')
            print('verify pan %-10s plan %8.1f now %8.1f %s' % (key, pan, now, 'same' if abs(now - pan) < 0.1 else 'edited since (left alone)'))
    for key, name, frac, pan, raw, lim in ([] if verify else plan):
        it = by_name[name]
        if not it.SetProperty('Pan', pan) or abs(it.GetProperty('Pan') - pan) > 0.05:
            raise SystemExit('STOP: Pan did not stick on %s' % name)
    # check stills on the current page, no page switch
    os.makedirs(outdir, exist_ok=True)
    fps = int(round(float(tl.GetSetting('timelineFrameRate') or 24)))
    start_hour = int(round(tl.GetStartFrame() / (fps * 3600.0)))
    tc0 = tl.GetCurrentTimecode()
    paths = []
    try:
        for it in sorted(tl.GetItemListInTrack('video', 1), key=lambda i: i.GetStart()):
            rel0 = it.GetStart() - tl.GetStartFrame()
            d = it.GetDuration()
            for f in ([rel0 + d // 2] if samples == 1 else [rel0 + 2, rel0 + d // 2, rel0 + d - 3]):
                tl.SetCurrentTimecode(tc_from_rel(f, fps=fps, start_hour=start_hour))
                path = os.path.join(outdir, 'f_%05d.png' % f)
                if not p.ExportCurrentFrameAsStill(path):
                    raise SystemExit('STOP: still export failed at %d' % f)
                paths.append(path)
    finally:
        tl.SetCurrentTimecode(tc0)
    sheet = os.path.join(outdir, 'reframe_sheet.jpg')
    make_contact_sheet(paths, sheet, width=360, cols=6 if samples == 1 else 3)
    if resolve.GetCurrentPage() != 'edit':
        resolve.OpenPage('edit')
    print('sheet', sheet)
    if not nodup:
        print('source guard rc', guard.diff(src, snap, (), ()))
    print('save', 'skipped (verify)' if verify else pm.SaveProject(), '| open:', p.GetCurrentTimeline().GetName(), '|', resolve.GetCurrentPage())
    json.dump([list(r) for r in plan], open(os.path.join(outdir, 'plan.json'), 'w', encoding='utf-8'))


if __name__ == '__main__':
    main()
