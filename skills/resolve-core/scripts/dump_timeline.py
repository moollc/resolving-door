#!/usr/bin/env python3
"""Read-only dump of a timeline by name: every picture and audio item with track, record range, enabled state,
grade version and node labels and clip gain (AudioVolume). Use it to study a reference timeline before porting
its practices (see references/reference-timeline-study.md).

  python3 dump_timeline.py "My Timeline v1" /abs/path/out.json [--transcript]
  python3 dump_timeline.py at-playhead "My Timeline v1"
  python3 dump_timeline.py selected    "My Timeline v1"

Works on a timeline that is not open. Known quirks on a non-open timeline: GetIsTrackEnabled reads False for
every track (ignore it) and review state is not reliable. Nothing is written to Resolve.
Prints a short summary: track names, picture shot-length stats, music/SFX/ambience tracks, disabled counts.
With --transcript, maps enabled items to MediaPoolItem.GetTranscription() words (stored in item['text'] and printed)."""
import sys
import json
import statistics
import collections
from resolve_util import connect, timeline_by_name, items_at_playhead, selected_items, tc_to_frames


def _clip_words(mpi, fps, cache):
    if not mpi:
        return []
    mid = mpi.GetMediaId()
    if mid not in cache:
        tr = mpi.GetTranscription()
        words = []
        if isinstance(tr, dict):
            for seg in tr.get('segments', []):
                for w in seg.get('words', []):
                    words.append((tc_to_frames(w.get('start', '0:0:0:0'), fps),
                                  tc_to_frames(w.get('end', '0:0:0:0'), fps),
                                  w.get('text', '')))
        cache[mid] = words
    return cache[mid]


def _item_text(it, fps, cache):
    mpi = it.GetMediaPoolItem()
    lo = it.GetLeftOffset()
    if not mpi or lo is None or not it.GetClipEnabled():
        return ''
    words = _clip_words(mpi, fps, cache)
    if not words:
        return ''
    stc = mpi.GetClipProperty('Start TC') or '00:00:00:00'
    src_s = tc_to_frames(stc, fps) + lo
    src_e = src_s + it.GetDuration()
    matched = [w[2] for w in words if w[1] >= src_s - 4 and w[0] <= src_e + 4]
    return ''.join(matched).strip()


def dump(name, with_transcript=False):
    r, pm, p = connect()
    t = timeline_by_name(p, name)
    if t is None:
        raise SystemExit('no timeline named %r' % name)
    fps = float(t.GetSetting('timelineFrameRate'))
    st = t.GetStartFrame()
    tr_cache = {}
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
            fades = {fk: fv for fk, fv in (it.GetFades() or {}).items() if fv}
            if fades:
                row['fades'] = fades
            if with_transcript:
                txt = _item_text(it, fps, tr_cache)
                if txt:
                    row['text'] = txt
            out['video'].append(row)
    for k in range(1, t.GetTrackCount('audio') + 1):
        for it in t.GetItemListInTrack('audio', k) or []:
            row = dict(track=k, name=it.GetName(), s=it.GetStart() - st, e=it.GetEnd() - st,
                       enabled=it.GetClipEnabled(), gain_db=it.GetProperty('AudioVolume'))
            fades = {fk: fv for fk, fv in (it.GetFades() or {}).items() if fv}
            if fades:
                row['fades'] = fades
            if with_transcript:
                txt = _item_text(it, fps, tr_cache)
                if txt:
                    row['text'] = txt
            out['audio'].append(row)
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
    args = sys.argv[1:]
    if args and args[0] in ('at-playhead', 'selected'):
        if len(args) < 2:
            raise SystemExit(__doc__)
        r, pm, p = connect()
        t = timeline_by_name(p, args[1])
        if t is None:
            raise SystemExit('no timeline named %r' % args[1])
        info = items_at_playhead(t) if args[0] == 'at-playhead' else selected_items(t)
        print(json.dumps(info, indent=2))
        sys.exit(0)
    with_tr = '--transcript' in args
    pos = [a for a in args if a != '--transcript']
    if len(pos) < 2:
        raise SystemExit(__doc__)
    d = dump(pos[0], with_transcript=with_tr)
    json.dump(d, open(pos[1], 'w', encoding='utf-8'), indent=1, default=str)
    summary(d)
    if with_tr:
        for v in d['video']:
            if v.get('track') in (1, 2) and v.get('text'):
                print('  V%d [%4d-%4d] %s: %s' % (v['track'], v['s'], v['e'], v['name'], v['text']))
    print('written', pos[1])
