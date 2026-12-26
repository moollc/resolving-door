#!/usr/bin/env python3
"""Disable (never delete) timeline items, so a replaced temp clip stays underneath as an alternative.

  python3 disable_item.py "<open timeline>" video|audio <track> [--match NAME_SUBSTRING] [--at REL_FRAME] [--enable] [--dry-run]

Matches enabled items on that track by case-insensitive name substring and/or by covering a frame offset from the
timeline start. --enable switches matching DISABLED items back on (undo). Reads each state back; exit 1 if any readback
is wrong. The timeline must be the OPEN one. Does nothing else: no deletion, no moves."""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resolve_util import current_timeline_named  # noqa: E402


def main():
    a = sys.argv[1:]
    if len(a) < 3 or a[1] not in ('video', 'audio'):
        raise SystemExit(__doc__)
    name, kind, track = a[0], a[1], int(a[2])
    match = a[a.index('--match') + 1].lower() if '--match' in a else None
    at = int(a[a.index('--at') + 1]) if '--at' in a else None
    want = '--enable' in a
    dry = '--dry-run' in a
    if match is None and at is None:
        raise SystemExit('give --match and/or --at so you do not disable a whole track by accident')
    r, pm, p, tl = current_timeline_named(name)
    S = tl.GetStartFrame()
    hits = []
    for it in tl.GetItemListInTrack(kind, track) or []:
        if bool(it.GetClipEnabled()) == want:
            continue
        if match and match not in it.GetName().lower():
            continue
        if at is not None and not (it.GetStart() - S <= at < it.GetEnd() - S):
            continue
        hits.append(it)
    if not hits:
        raise SystemExit('no %s item on %s%d matches' % ('disabled' if want else 'enabled', kind[0].upper(), track))
    bad = 0
    for it in hits:
        label = '%s%d %s [%d-%d]' % (kind[0].upper(), track, it.GetName()[:40], it.GetStart() - S, it.GetEnd() - S)
        if dry:
            print('would %s %s' % ('enable' if want else 'disable', label))
            continue
        ok = it.SetClipEnabled(want)
        good = ok and bool(it.GetClipEnabled()) == want
        bad += 0 if good else 1
        print('%s %s -> enabled=%s' % ('ok  ' if good else 'FAIL', label, it.GetClipEnabled()))
    if not dry:
        pm.SaveProject()
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
