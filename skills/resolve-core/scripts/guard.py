#!/usr/bin/env python3
"""Prove what a change did and did not touch.

  python3 guard.py snapshot "<timeline>" /abs/before.json
  python3 guard.py diff     "<timeline>" /abs/before.json [--ignore-video 5,6] [--ignore-audio 1 2 4] [--ignore-subtitle 1] [--ignore-range V5:1915-1965] [--allow-duration-change]
  python3 guard.py gaps     "<timeline>"

snapshot: every picture, audio and subtitle item (kind, track, name, start, end, enabled; offsets from timeline start),
          fades, audio clip gains, timeline end_rel/res/fps, plus marks and playhead when the timeline is the open one. Read-only; works on any timeline by name.
diff:     compares the timeline now to the snapshot. Prints REMOVED / ADDED lines, fade, gain and duration changes and any new V1 gaps.
          Exit code 0 = identical outside the tracks/ranges you said you meant to change, 1 = something else moved (STOP and report it).
gaps:     read-only check printing V1 gaps, timeline duration, resolution and fps.

Use: snapshot before ANY write; run the change; diff with --ignore-* naming only the tracks the change was
meant to touch. Do not "repair" differences you did not cause while the editor may be working."""
import sys
import os
import json
import collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resolve_util import connect, timeline_by_name  # noqa: E402


def rows(tl, include_subtitles=True):
    s = tl.GetStartFrame()
    out = []
    kinds = ('video', 'audio', 'subtitle') if include_subtitles else ('video', 'audio')
    for kind in kinds:
        for k in range(1, tl.GetTrackCount(kind) + 1):
            for it in tl.GetItemListInTrack(kind, k) or []:
                out.append([kind, k, it.GetName(), it.GetStart() - s, it.GetEnd() - s, bool(it.GetClipEnabled())])
    return out


def fades(tl):
    """Return [kind, track, name, start_rel, end_rel, fade_in, fade_out] for items with non-zero fades."""
    s = tl.GetStartFrame()
    out = []
    for kind in ('video', 'audio'):
        for k in range(1, tl.GetTrackCount(kind) + 1):
            for it in tl.GetItemListInTrack(kind, k) or []:
                f = it.GetFades() or {}
                fi = float(f.get('FadeIn') or 0)
                fo = float(f.get('FadeOut') or 0)
                if fi or fo:
                    out.append([kind, k, it.GetName(), it.GetStart() - s, it.GetEnd() - s, fi, fo])
    return out


def gains(tl):
    """Return [kind, track, name, start_rel, end_rel, gain_db] for audio items with a gain other than 0."""
    s = tl.GetStartFrame()
    out = []
    for k in range(1, tl.GetTrackCount('audio') + 1):
        for it in tl.GetItemListInTrack('audio', k) or []:
            g = round(float(it.GetProperty('AudioVolume') or 0), 2)
            if g:
                out.append(['audio', k, it.GetName(), it.GetStart() - s, it.GetEnd() - s, g])
    return out


def v1_gaps(tl):
    """Return list of (start_rel, end_rel) gaps on video track 1."""
    s = tl.GetStartFrame()
    items = sorted(
        ((it.GetStart() - s, it.GetEnd() - s) for it in (tl.GetItemListInTrack('video', 1) or [])),
        key=lambda x: (x[0], x[1]),
    )
    gaps = []
    cursor = 0
    for a, b in items:
        if a > cursor:
            gaps.append([cursor, a])
        if b > cursor:
            cursor = b
    return gaps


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
    d = {
        'schema': 2,
        'timeline': name,
        'end_rel': tl.GetEndFrame() - tl.GetStartFrame(),
        'res': [tl.GetSetting('timelineResolutionWidth'), tl.GetSetting('timelineResolutionHeight')],
        'fps': str(tl.GetSetting('timelineFrameRate')),
        'v1_gaps': v1_gaps(tl),
        'rows': rows(tl, include_subtitles=True),
        'fades': fades(tl),
        'gains': gains(tl),
        'open': is_open,
    }
    if is_open:
        d['marks'] = tl.GetMarkInOut()
        d['playhead'] = tl.GetCurrentTimecode()
    json.dump(d, open(path, 'w', encoding='utf-8'), indent=1, default=str)
    print('snapshot: %d items, end_rel=%d, v1_gaps=%d%s -> %s' % (
        len(d['rows']), d['end_rel'], len(d['v1_gaps']),
        ', marks %s, playhead %s' % (d['marks'], d['playhead']) if is_open else '',
        path,
    ))


def parse_ignore_ranges(specs):
    """Parse specs like ['V5:1915-1965', 'A1:100-200', 'S1:0-500'] into [('video', 5, 1915, 1965), ...]."""
    out = []
    kind_map = {'V': 'video', 'A': 'audio', 'S': 'subtitle'}
    for spec in specs:
        for part in spec.split(','):
            part = part.strip()
            if not part:
                continue
            trk, rng = part.split(':', 1)
            prefix = trk[0].upper()
            if prefix not in kind_map:
                raise SystemExit('invalid track prefix in --ignore-range: %r (use V/A/S)' % trk)
            kind = kind_map[prefix]
            track = int(trk[1:])
            if '-' in rng:
                a, b = rng.split('-', 1)
                out.append((kind, track, int(a), int(b)))
            else:
                pt = int(rng)
                out.append((kind, track, pt, pt + 1))
    return out


def diff(name, path, ignore_video, ignore_audio, ignore_subtitle=(), ignore_ranges=(), allow_duration_change=False):
    before = json.load(open(path, encoding='utf-8'))
    has_subtitles = before.get('schema', 1) >= 2 or any(r[0] == 'subtitle' for r in before['rows'])
    tl, is_open = get_tl(name)
    now = rows(tl, include_subtitles=has_subtitles)
    if not has_subtitles:
        print('NOTE: legacy snapshot without subtitle rows; subtitle tracks not compared')

    def keep(r):
        if (
            (r[0] == 'video' and r[1] in ignore_video)
            or (r[0] == 'audio' and r[1] in ignore_audio)
            or (r[0] == 'subtitle' and r[1] in ignore_subtitle)
        ):
            return False
        for kind, trk, a, b in ignore_ranges:
            if r[0] == kind and r[1] == trk and r[3] < b and r[4] > a:
                return False
        return True
    a = collections.Counter(tuple(r) for r in before['rows'] if keep(r))
    b = collections.Counter(tuple(r) for r in now if keep(r))
    removed = a - b
    added = b - a
    for r in sorted(removed):
        print('REMOVED', list(r))
    for r in sorted(added):
        print('ADDED  ', list(r))

    extra_fail = False
    if 'end_rel' in before and not allow_duration_change:
        now_end = tl.GetEndFrame() - tl.GetStartFrame()
        if now_end != before['end_rel']:
            print('DURATION CHANGED: %d -> %d (pass --allow-duration-change if intentional)' % (before['end_rel'], now_end))
            extra_fail = True
    if 'v1_gaps' in before and 1 not in ignore_video:
        now_gaps = v1_gaps(tl)
        new_gaps = [g for g in now_gaps if g not in before['v1_gaps']]
        if new_gaps:
            for g in new_gaps:
                print('NEW V1 GAP: [%d..%d] (%d frames)' % (g[0], g[1], g[1] - g[0]))
            extra_fail = True

    for key, label, read in (('fades', 'FADE', fades), ('gains', 'GAIN', gains)):
        if key not in before:
            continue
        was = collections.Counter(tuple(r) for r in before[key] if keep(r))
        now_set = collections.Counter(tuple(r) for r in read(tl) if keep(r))
        for r in sorted(was - now_set):
            print('%s REMOVED' % label, list(r))
            extra_fail = True
        for r in sorted(now_set - was):
            print('%s ADDED  ' % label, list(r))
            extra_fail = True

    if is_open and before.get('open'):
        if tl.GetMarkInOut() != before.get('marks'):
            print('MARKS CHANGED', before.get('marks'), '->', tl.GetMarkInOut())
        if tl.GetCurrentTimecode() != before.get('playhead'):
            print('PLAYHEAD MOVED', before.get('playhead'), '->', tl.GetCurrentTimecode(), '(restore it if the editor has not moved it)')
    if not removed and not added and not extra_fail:
        print('OK: nothing changed outside the ignored tracks (%d items compared)' % sum(a.values()))
        return 0
    print('STOP: unexpected changes or gaps detected. Report; do not repair items you did not create.')
    return 1


def gaps_cmd(name):
    tl, _ = get_tl(name)
    end_rel = tl.GetEndFrame() - tl.GetStartFrame()
    res = (tl.GetSetting('timelineResolutionWidth'), tl.GetSetting('timelineResolutionHeight'))
    fps = tl.GetSetting('timelineFrameRate')
    gaps = v1_gaps(tl)
    print('%s: %sx%s @ %s fps, end_rel=%d, v1_gaps=%d' % (name, res[0], res[1], fps, end_rel, len(gaps)))
    for a, b in gaps:
        print('  GAP V1 [%d..%d] (%d frames)' % (a, b, b - a))
    return 1 if gaps else 0


if __name__ == '__main__':
    argv = sys.argv[1:]
    if not argv or argv[0] not in ('snapshot', 'diff', 'gaps'):
        raise SystemExit(__doc__)
    if argv[0] == 'gaps':
        if len(argv) < 2:
            raise SystemExit(__doc__)
        sys.exit(gaps_cmd(argv[1]))
    if len(argv) < 3:
        raise SystemExit(__doc__)

    def opt(flag):
        vals = []
        i = 0
        while i < len(argv):
            if argv[i] == flag:
                j = i + 1
                while j < len(argv) and not argv[j].startswith('--'):
                    for part in argv[j].split(','):
                        if part.strip():
                            vals.append(int(part.strip()))
                    j += 1
                i = j
            else:
                i += 1
        return vals
    def opt_str_list(flag):
        vals = []
        i = 0
        while i < len(argv):
            if argv[i] == flag:
                j = i + 1
                while j < len(argv) and not argv[j].startswith('--'):
                    vals.append(argv[j])
                    j += 1
                i = j
            else:
                i += 1
        return vals
    if argv[0] == 'snapshot':
        snapshot(argv[1], argv[2])
    else:
        sys.exit(diff(
            argv[1],
            argv[2],
            opt('--ignore-video'),
            opt('--ignore-audio'),
            opt('--ignore-subtitle'),
            parse_ignore_ranges(opt_str_list('--ignore-range')),
            '--allow-duration-change' in argv,
        ))
