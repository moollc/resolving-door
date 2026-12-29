#!/usr/bin/env python3
"""Make timeline Transcript panel show dialogue on the chosen lane (no manual solo + transcribe).

Resolve's Transcript UI follows the audible mix on the timeline. With boom, lav and backup ISO
tracks unmuted, transcribing or viewing the end of a cut can miss speech even when
MediaPoolItem.GetTranscription() already has words on a file. This script:

  audit: report unlinked V/A pairs, dialogue clips with no words, slices with empty mapped text
  apply: link V1 to dialogue audio per cut, temporarily disable other *audio* tracks, transcribe
            missing pool clips (poll GetTranscribeAudioStatus), restore tracks, save, verify

Usage:
  python3 ensure_dialogue_transcripts.py audit  "<timeline>" [--dialogue-track 1] [--video-track 1]
  python3 ensure_dialogue_transcripts.py apply  "<timeline>" [--dialogue-track 1] [--video-track 1]
      [--snapshot /abs/before.json]

apply takes a guard snapshot if --snapshot is omitted. Diff after apply ignores only dialogue/video
link changes you expect; still run guard.py diff yourself before calling the job done.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resolve_util import connect, timeline_by_name  # noqa: E402


def tc_frames(tc, fps: float) -> int:
    parts = [int(x) for x in str(tc).replace(';', ':').split(':')]
    if len(parts) != 4:
        return 0
    h, m, s, f = parts
    return int(((h * 3600 + m * 60 + s) * round(fps)) + f)


def word_count(mpi) -> int:
    tr = mpi.GetTranscription() if mpi else None
    if not isinstance(tr, dict):
        return 0
    return sum(len(s.get('words') or []) for s in tr.get('segments') or [])


def matched_words(it, fps: float) -> str:
    mpi = it.GetMediaPoolItem()
    if not mpi or not it.GetClipEnabled():
        return ''
    tr = mpi.GetTranscription()
    words = []
    if isinstance(tr, dict):
        for seg in tr.get('segments') or []:
            for w in seg.get('words') or []:
                words.append((tc_frames(w.get('start', '0:0:0:0'), fps),
                              tc_frames(w.get('end', '0:0:0:0'), fps),
                              w.get('text', '')))
    lo = it.GetLeftOffset()
    stc = mpi.GetClipProperty('Start TC') or '00:00:00:00'
    src_s = tc_frames(stc, fps) + (lo or 0)
    src_e = src_s + it.GetDuration()
    matched = [t[2] for t in words if t[1] >= src_s - 4 and t[0] <= src_e + 4]
    return ''.join(matched).strip()


def audio_item_at(tl, dialogue_track: int, rec_start: int, rec_end: int, fps: float, st: int, slack: int = 2):
    best = None
    for it in tl.GetItemListInTrack('audio', dialogue_track) or []:
        if not it.GetClipEnabled():
            continue
        rs, re = it.GetStart() - st, it.GetEnd() - st
        if rs == rec_start and abs(re - rec_end) <= slack:
            return it
        if best is None and rs == rec_start:
            best = it
    return best


def poll_transcription(project, timeout_s: int = 600) -> None:
    status_fn = getattr(project, 'GetTranscribeAudioStatus', None)
    if not callable(status_fn):
        return
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        st = status_fn()
        if not isinstance(st, dict):
            break
        js = st.get('JobStatus') or st.get('status')
        if js in ('Complete', 'Completed', 'Idle', None, ''):
            break
        time.sleep(2)


def collect_dialogue_items(tl, dialogue_track: int, fps: float, st: int):
    rows = []
    for it in tl.GetItemListInTrack('audio', dialogue_track) or []:
        if not it.GetClipEnabled():
            continue
        mpi = it.GetMediaPoolItem()
        rows.append({
            'item': it,
            'mpi': mpi,
            'media_id': mpi.GetMediaId() if mpi else None,
            'name': it.GetName(),
            'rec_start': it.GetStart() - st,
            'rec_end': it.GetEnd() - st,
            'pool_words': word_count(mpi),
            'mapped_text': matched_words(it, fps),
        })
    return rows


def audit_timeline(tl, dialogue_track: int, video_track: int) -> dict:
    fps = float(tl.GetSetting('timelineFrameRate'))
    st = tl.GetStartFrame()
    issues = []
    dialogue_rows = collect_dialogue_items(tl, dialogue_track, fps, st)
    for row in dialogue_rows:
        if row['pool_words'] == 0 or not row['mapped_text']:
            issues.append({
                'kind': 'dialogue_missing_transcript',
                'track': dialogue_track,
                'rec': [row['rec_start'], row['rec_end']],
                'name': row['name'],
                'pool_words': row['pool_words'],
            })
    for vit in tl.GetItemListInTrack('video', video_track) or []:
        if not vit.GetClipEnabled():
            continue
        rs, re = vit.GetStart() - st, vit.GetEnd() - st
        ait = audio_item_at(tl, dialogue_track, rs, re, fps, st)
        links = vit.GetLinkedItems() or []
        if ait is None:
            issues.append({'kind': 'no_dialogue_audio', 'video': vit.GetName(), 'rec': [rs, re]})
            continue
        if len(links) != 1 or links[0].GetStart() != ait.GetStart():
            issues.append({
                'kind': 'video_audio_unlinked',
                'video': vit.GetName(),
                'audio': ait.GetName(),
                'rec': [rs, re],
            })
    missing_mids = {r['media_id'] for r in dialogue_rows if r['media_id'] and r['pool_words'] == 0}
    return {
        'timeline': tl.GetName(),
        'dialogue_track': dialogue_track,
        'dialogue_clips': len(dialogue_rows),
        'issues': issues,
        'unique_pool_clips_to_transcribe': sorted(missing_mids - {None}),
    }


def apply_fix(tl, project, pm, dialogue_track: int, video_track: int) -> dict:
    fps = float(tl.GetSetting('timelineFrameRate'))
    st = tl.GetStartFrame()
    audio_tracks = tl.GetTrackCount('audio')
    track_enable_before = []
    for k in range(1, audio_tracks + 1):
        en = tl.GetIsTrackEnabled('audio', k)
        track_enable_before.append((k, en))

    linked = 0
    link_fail = 0
    for vit in sorted(tl.GetItemListInTrack('video', video_track) or [], key=lambda x: x.GetStart()):
        if not vit.GetClipEnabled():
            continue
        rs, re = vit.GetStart() - st, vit.GetEnd() - st
        ait = audio_item_at(tl, dialogue_track, rs, re, fps, st, slack=2)
        if not ait:
            link_fail += 1
            continue
        links = vit.GetLinkedItems() or []
        if len(links) == 1 and links[0].GetStart() == ait.GetStart():
            continue
        ok = tl.SetClipsLinked([vit, ait], True)
        rb = vit.GetLinkedItems() or []
        if ok and rb:
            linked += 1
        else:
            link_fail += 1

    for k in range(1, audio_tracks + 1):
        want = k == dialogue_track
        tl.SetTrackEnable('audio', k, want)

    transcribed = []
    seen_mpi = set()
    for row in collect_dialogue_items(tl, dialogue_track, fps, st):
        mpi = row['mpi']
        if not mpi:
            continue
        mid = mpi.GetMediaId()
        if mid in seen_mpi:
            continue
        seen_mpi.add(mid)
        if word_count(mpi) > 0 and row['mapped_text']:
            continue
        if word_count(mpi) == 0:
            ok = mpi.TranscribeAudio()
            poll_transcription(project)
            after = word_count(mpi)
            transcribed.append({'name': mpi.GetName(), 'ok': bool(ok), 'words_after': after})
        elif word_count(mpi) > 0 and not row['mapped_text']:
            transcribed.append({
                'name': mpi.GetName(),
                'ok': False,
                'words_after': word_count(mpi),
                'note': 'pool has words but slice mapping empty; check Start TC / left offset',
            })

    for k, en in track_enable_before:
        tl.SetTrackEnable('audio', k, en)

    pm.SaveProject()
    report = {
        'linked_pairs': linked,
        'link_failures': link_fail,
        'transcribed': transcribed,
        'audit_after': audit_timeline(tl, dialogue_track, video_track),
    }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('mode', choices=('audit', 'apply'))
    parser.add_argument('timeline')
    parser.add_argument('--dialogue-track', type=int, default=1)
    parser.add_argument('--video-track', type=int, default=1)
    parser.add_argument('--snapshot', help='guard snapshot path for apply (optional)')
    args = parser.parse_args()

    r, pm, p = connect()
    page = r.GetCurrentPage()
    if not page:
        raise SystemExit('STOP: Resolve page is None; dismiss dialogs and stay on Edit or Media.')
    if page not in ('edit', 'media', 'cut'):
        raise SystemExit(f'STOP: page is {page!r}; use Edit or Media for transcription.')

    tl = timeline_by_name(p, args.timeline)
    if not tl:
        raise SystemExit(f'no timeline named {args.timeline!r}')

    if args.mode == 'audit':
        rep = audit_timeline(tl, args.dialogue_track, args.video_track)
        print(json.dumps(rep, indent=2))
        sys.exit(1 if rep['issues'] else 0)

    current = p.GetCurrentTimeline()
    if not current or current.GetName() != args.timeline:
        raise SystemExit(
            f'STOP: open timeline is {current and current.GetName()!r}, not {args.timeline!r}. '
            'Open the target timeline before apply.')

    before = args.snapshot
    if not before:
        before = os.path.join('/tmp' if os.name == 'posix' else tempfile.gettempdir(), f'ensure_dialogue_transcripts_{int(time.time())}_before.json')
        import subprocess

        subprocess.check_call([
            sys.executable,
            os.path.join(os.path.dirname(__file__), 'guard.py'),
            'snapshot',
            args.timeline,
            before,
        ])
        print('snapshot', before)

    rep = apply_fix(tl, p, pm, args.dialogue_track, args.video_track)
    print(json.dumps(rep, indent=2))
    issues = rep['audit_after']['issues']
    if issues:
        print('FAIL: transcript lane still has issues:', len(issues), file=sys.stderr)
        sys.exit(1)
    print('OK: dialogue lane passes audit (Transcript panel should match without manual solo).')
    sys.exit(0)


if __name__ == '__main__':
    main()