#!/usr/bin/env python3
"""Set clip gain (dB) on audio items and prove it.

  python3 set_gain.py "<open timeline>" <audio_track> <dB> [--match NAME_SUBSTRING] [--at REL_FRAME] [--dry-run]

Sets `AudioVolume` (the property named `Volume` does not work) on every enabled item on that audio track whose name
contains --match (and, with --at, that covers that frame offset from the timeline start). Reads back each value.
The timeline must be the OPEN one (writes are refused otherwise). The API has no gain keyframes: this sets a flat
level for the whole clip. Exit 1 if any readback differs by more than 0.05 dB."""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resolve_util import current_timeline_named  # noqa: E402


def main():
    a = sys.argv[1:]
    if len(a) < 3:
        raise SystemExit(__doc__)
    name, track, db = a[0], int(a[1]), float(a[2])
    match = a[a.index('--match') + 1] if '--match' in a else None
    at = int(a[a.index('--at') + 1]) if '--at' in a else None
    dry = '--dry-run' in a
    r, pm, p, tl = current_timeline_named(name)
    S = tl.GetStartFrame()
    targets = []
    for it in tl.GetItemListInTrack('audio', track) or []:
        if not it.GetClipEnabled():
            continue
        if match and match.lower() not in it.GetName().lower():
            continue
        if at is not None and not (it.GetStart() - S <= at < it.GetEnd() - S):
            continue
        targets.append(it)
    if not targets:
        raise SystemExit('no enabled item on A%d matches' % track)
    bad = 0
    for it in targets:
        before = it.GetProperty('AudioVolume')
        if dry:
            print('would set A%d %s [%d-%d] %s -> %s dB' % (track, it.GetName()[:40], it.GetStart() - S, it.GetEnd() - S, before, db))
            continue
        ok = it.SetProperty('AudioVolume', db)
        after = it.GetProperty('AudioVolume')
        good = ok and isinstance(after, (int, float)) and abs(after - db) <= 0.05
        bad += 0 if good else 1
        print('%s A%d %s [%d-%d] %s -> %s dB' % ('ok  ' if good else 'FAIL', track, it.GetName()[:40], it.GetStart() - S, it.GetEnd() - S, before, after))
    if not dry:
        pm.SaveProject()
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
