#!/usr/bin/env python3
"""Read-only dump of a timeline by name: every picture and audio item with track, record range, enabled state,
grade version and node labels, and clip gain (AudioVolume). Use it to study a reference timeline before porting
its practices (see references/reference-timeline-study.md).

  python3 dump_timeline.py "My Timeline v1" /abs/path/out.json

Works on a timeline that is not open. Known quirks on a non-open timeline: GetIsTrackEnabled reads False for
every track (ignore it), and review state is not reliable. Nothing is written to Resolve.
Prints a short summary: track names, picture shot-length stats, music/SFX/ambience tracks, disabled counts."""
import sys
import json
import statistics
import collections
from resolve_util import connect, timeline_by_name


def dump(name):
    r, pm, p = connect()
    t = timeline_by_name(p, name)
    if t is None:
        raise SystemExit('no timeline named %r' % name)
    fps = float(t.GetSetting('timelineFrameRate'))
    st = t.GetStartFrame()
    out = {'name': name, 'fps': fps, 'start': st, 'end': t.GetEndFrame(), 'markers': t.GetMarkers(),
           'video_tracks': [t.GetTrackName('video', k) for k in range(1, t.GetTrackCount('video') + 1)],
           'audio_tracks': [t.GetTrackName('audio', k) for k in range(1, t.GetTrackCount('audio') + 1)],
           'video': [], 'audio': []}
    for k in range(1, t.GetTrackCount('video') + 1):
        for it in t.GetItemListInTrack('video', k) or []:
            g = it.GetNodeGraph()
            row = dict(track=k, name=it.GetName(), s=it.GetStart() - st, e=it.GetEnd() - st,
                       enabled=it.GetClipEnabled(), version=(it.GetCurrentVersion() or {}).get('versionName'))
            if g and g.GetNumNodes() > 1:
                row['nodes'] = [g.GetNodeLabel(n) for n in range(1, g.GetNumNodes() + 1)]
            out['video'].append(row)
    for k in range(1, t.GetTrackCount('audio') + 1):
        for it in t.GetItemListInTrack('audio', k) or []:
            out['audio'].append(dict(track=k, name=it.GetName(), s=it.GetStart() - st, e=it.GetEnd() - st,
                                     enabled=it.GetClipEnabled(), gain_db=it.GetProperty('AudioVolume')))
    return out


def summary(d):
    fps = d['fps']
    print('%s  %.1f s @ %g fps' % (d['name'], (d['end'] - d['start']) / fps, fps))
    print('video tracks:', d['video_tracks'])
    print('audio tracks:', d['audio_tracks'])
    pics = [v for v in d['video'] if v['enabled']]
    base = [v for v in pics if v['track'] == 1]
    if base:
        L = [(v['e'] - v['s']) / fps for v in base]
        print('track 1 shots: n=%d mean %.2fs median %.2fs max %.2fs' % (len(L), statistics.mean(L), statistics.median(L), max(L)))
    per = collections.Counter(v['track'] for v in pics)
    print('enabled picture items per track:', dict(sorted(per.items())), ' disabled:', sum(not v['enabled'] for v in d['video']))
    bt = collections.defaultdict(list)
    for a in d['audio']:
        bt[a['track']].append(a)
    for k, items in sorted(bt.items()):
        en = [a for a in items if a['enabled']]
        gains = sorted(set(round(a['gain_db'], 1) for a in en if isinstance(a['gain_db'], (int, float))))
        print('  A%d %-44s enabled %d/%d gains(dB) %s' % (k, d['audio_tracks'][k - 1][:44], len(en), len(items), gains))


if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    d = dump(sys.argv[1])
    json.dump(d, open(sys.argv[2], 'w'), indent=1, default=str)
    summary(d)
    print('written', sys.argv[2])
