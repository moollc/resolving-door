#!/usr/bin/env python3
"""Prove what a change did and did not touch.

  python3 guard.py snapshot "<timeline>" /abs/before.json
  python3 guard.py diff     "<timeline>" /abs/before.json [--ignore-video 5,6] [--ignore-audio 5]

snapshot: every picture and audio item (kind, track, name, start, end, enabled; offsets from timeline start),
          plus marks and playhead when the timeline is the open one. Read-only; works on any timeline by name.
diff:     compares the timeline now to the snapshot. Prints REMOVED / ADDED lines. Exit code 0 = identical
          outside the tracks you said you meant to change, 1 = something else moved (STOP and report it).

Use: snapshot before ANY write; run the change; diff with --ignore-* naming only the tracks the change was
meant to touch. Do not "repair" differences you did not cause while the editor may be working."""
import sys
import os
import json
import collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resolve_util import connect, timeline_by_name  # noqa: E402


def rows(tl):
    s = tl.GetStartFrame()
    out = []
    for kind in ('video', 'audio'):
        for k in range(1, tl.GetTrackCount(kind) + 1):
            for it in tl.GetItemListInTrack(kind, k) or []:
                out.append([kind, k, it.GetName(), it.GetStart() - s, it.GetEnd() - s, bool(it.GetClipEnabled())])
    return out


def get_tl(name):
    r, pm, p = connect()
    tl = timeline_by_name(p, name)
    if tl is None:
        raise SystemExit('no timeline named %r' % name)
    is_open = p.GetCurrentTimeline().GetName() == name
    return tl, is_open


def snapshot(name, path):
    assert os.path.isabs(path), 'path must be absolute'
    tl, is_open = get_tl(name)
    d = {'timeline': name, 'rows': rows(tl), 'open': is_open}
    if is_open:
        d['marks'] = tl.GetMarkInOut()
        d['playhead'] = tl.GetCurrentTimecode()
    json.dump(d, open(path, 'w'), indent=1, default=str)
    print('snapshot: %d items%s -> %s' % (len(d['rows']), ', marks %s, playhead %s' % (d['marks'], d['playhead']) if is_open else '', path))


def diff(name, path, ignore_video, ignore_audio):
    before = json.load(open(path))
    tl, is_open = get_tl(name)
    now = rows(tl)

    def keep(r):
        return not ((r[0] == 'video' and r[1] in ignore_video) or (r[0] == 'audio' and r[1] in ignore_audio))
    a = collections.Counter(tuple(r) for r in before['rows'] if keep(r))
    b = collections.Counter(tuple(r) for r in now if keep(r))
    removed = a - b
    added = b - a
    for r in sorted(removed):
        print('REMOVED', list(r))
    for r in sorted(added):
        print('ADDED  ', list(r))
    if is_open and before.get('open'):
        if tl.GetMarkInOut() != before.get('marks'):
            print('MARKS CHANGED', before.get('marks'), '->', tl.GetMarkInOut())
        if tl.GetCurrentTimecode() != before.get('playhead'):
            print('PLAYHEAD MOVED', before.get('playhead'), '->', tl.GetCurrentTimecode(), '(restore it if the editor has not moved it)')
    if not removed and not added:
        print('OK: nothing changed outside the ignored tracks (%d items compared)' % sum(a.values()))
        return 0
    print('STOP: items changed outside the tracks you meant to touch. Report; do not repair items you did not create.')
    return 1


if __name__ == '__main__':
    argv = sys.argv[1:]
    if len(argv) < 3 or argv[0] not in ('snapshot', 'diff'):
        raise SystemExit(__doc__)

    def opt(flag):
        return [int(x) for x in argv[argv.index(flag) + 1].split(',')] if flag in argv else []
    if argv[0] == 'snapshot':
        snapshot(argv[1], argv[2])
    else:
        sys.exit(diff(argv[1], argv[2], opt('--ignore-video'), opt('--ignore-audio')))
