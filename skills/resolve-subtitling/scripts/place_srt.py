#!/usr/bin/env python3
"""Import and place an .srt subtitle file onto an enabled Resolve subtitle track.

  python3 place_srt.py "<open timeline>" /abs/file.srt [--track N] [--track-name "Name"] [--disable-track M] [--bin "Subtitles"] [--dry-run]

- Parses the .srt to validate cues (no overlaps) and compute the first cue's frame offset.
- Creates subtitle tracks up to --track N (default: next track or 2), enables the target
  subtitle track BEFORE AppendToTimeline (required in Resolve 21), appends the .srt and
  moves all placed cues with MoveItems(..., moveLinkedItems=False) to S + first_cue_frame.
- Optionally disables --disable-track M (e.g. raw auto-caption track 1) non-destructively.
- Reads back cue count and first/last frame offsets, saves project and exits 1 on mismatch."""
import os
import re
import sys

CORE_SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'resolve-core', 'scripts'))
if CORE_SCRIPTS not in sys.path:
    sys.path.insert(0, CORE_SCRIPTS)
from resolve_util import current_timeline_named  # noqa: E402


TS_RE = re.compile(r'(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})')


def parse_srt(path, fps):
    text = open(path, encoding='utf-8-sig').read()
    cues = []
    blocks = re.split(r'\r?\n\r?\n+', text.strip())
    for b in blocks:
        lines = [l for l in b.splitlines() if l.strip()]
        if not lines:
            continue
        m = None
        body_start = 0
        for idx, l in enumerate(lines):
            m = TS_RE.search(l)
            if m:
                body_start = idx + 1
                break
        if not m:
            raise ValueError("Missing or invalid SRT timestamp")
        h1, m1, s1, ms1, h2, m2, s2, ms2 = [int(x) for x in m.groups()]
        t1 = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000.0
        t2 = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000.0
        f1 = int(round(t1 * fps))
        f2 = int(round(t2 * fps))
        body = '\n'.join(lines[body_start:])
        if f2 <= f1 or not body:
            raise ValueError(f"Empty or zero-length cue at frame {f1}")
        if cues and f1 < cues[-1][1]:
            raise ValueError(f'Overlapping SRT cue at frame {f1} < prev end {cues[-1][1]}')
        cues.append((f1, f2, body))
    if not cues:
        raise ValueError(f'No valid SRT cues found in {path}')
    return cues


def main():
    a = sys.argv[1:]
    if len(a) < 2 or '--help' in a or '-h' in a:
        raise SystemExit(__doc__)
    tl_name, srt_path = a[0], a[1]

    def opt(flag, default=None):
        return a[a.index(flag) + 1] if flag in a else default

    dry = '--dry-run' in a
    if not os.path.isabs(srt_path) or not os.path.exists(srt_path):
        raise SystemExit(f'CHECK FAILED: SRT must be an existing absolute path: {srt_path}')

    r, pm, proj, tl = current_timeline_named(tl_name)
    fps = float(tl.GetSetting('timelineFrameRate'))
    S = tl.GetStartFrame()
    cues = parse_srt(srt_path, fps)
    first_f, last_e = cues[0][0], cues[-1][1]

    n_sub = tl.GetTrackCount('subtitle')
    target_track = int(opt('--track', n_sub + 1 if n_sub > 0 else 1))
    disable_track = int(opt('--disable-track')) if opt('--disable-track') is not None else None

    if target_track < 1 or (disable_track is not None and (not 1 <= disable_track <= n_sub or disable_track == target_track)):
        raise SystemExit("CHECK FAILED: invalid target or source track")
    if target_track <= n_sub and (tl.GetItemListInTrack('subtitle', target_track) or []):
        raise SystemExit(f'CHECK FAILED: subtitle track {target_track} is not empty')

    # Resolve keeps the first import of a path and nothing is deleted here, so a changed file needs a new name.
    def in_pool(folder):
        return (any(c.GetClipProperty('File Path') == srt_path for c in (folder.GetClipList() or []))
                or any(in_pool(sf) for sf in (folder.GetSubFolderList() or [])))
    if in_pool(proj.GetMediaPool().GetRootFolder()):
        raise SystemExit(f'CHECK FAILED: {srt_path} is already in the Media Pool; save the subtitles under a new file name')
    if not callable(getattr(tl, 'MoveItems', None)):
        raise SystemExit('STOP: this Resolve build has no Timeline.MoveItems, so the cues cannot be moved into place. Nothing was changed.')

    print(f'checks ok: {len(cues)} cues ({first_f}..{last_e} @ {fps}fps) -> ST{target_track}')
    if dry:
        return

    while tl.GetTrackCount('subtitle') < target_track:
        assert tl.AddTrack('subtitle'), 'AddTrack(subtitle) failed'

    # Resolve's AppendToTimeline puts SRTs on the first enabled subtitle track;
    # temporarily disable all other subtitle tracks so it lands on target_track.
    prev_states = {}
    success = False
    try:
        for t in range(1, tl.GetTrackCount('subtitle') + 1):
            prev_states[t] = tl.GetIsTrackEnabled('subtitle', t)
            tl.SetTrackEnable('subtitle', t, t == target_track)
            if bool(tl.GetIsTrackEnabled('subtitle', t)) != (t == target_track):
                raise SystemExit(f'FAIL: could not isolate ST{target_track}')
        mp = proj.GetMediaPool()
        orig = mp.GetCurrentFolder()
        root = mp.GetRootFolder()
        bn = opt('--bin', 'Subtitles')
        folder = next((f for f in root.GetSubFolderList() if f.GetName() == bn), None) or mp.AddSubFolder(root, bn)
        try:
            mp.SetCurrentFolder(folder)
            existing = [c for c in (folder.GetClipList() or []) if c.GetClipProperty('File Path') == srt_path]
            if existing:
                raise SystemExit('STOP: use a new path for revised SRTs to preserve existing captions')
            items = mp.ImportMedia([srt_path])
            if not items or not items[-1]:
                raise SystemExit('FAIL: SRT import failed')
            srt_mpi = items[-1]
        finally:
            mp.SetCurrentFolder(orig)

        res = mp.AppendToTimeline([{'mediaPoolItem': srt_mpi, 'trackIndex': target_track, 'recordFrame': S}])
        placed = tl.GetItemListInTrack('subtitle', target_track) or []
        if not res or len(placed) != len(cues):
            raise SystemExit(f'FAIL: expected {len(cues)} cues on ST{target_track}, found {len(placed)}')

        if placed[0].GetStart() != S + first_f:
            ok_mv = tl.MoveItems(placed, {'trackIndex': target_track, 'startFrame': S + first_f}, False)
            assert ok_mv, 'MoveItems failed on subtitle cues'

        placed = tl.GetItemListInTrack('subtitle', target_track) or []
        if len(placed) != len(cues) or any(abs(it.GetStart()-S-a)>1 or abs(it.GetEnd()-S-b)>1 for it,(a,b,_) in zip(placed,cues)):
            raise SystemExit('FAIL: cue timing mismatch, original track kept')
        if opt('--track-name'):
            tl.SetTrackName('subtitle', target_track, opt('--track-name'))
        success = True
    finally:
        for t, was_on in prev_states.items():
            if success and t == target_track:
                continue
            tl.SetTrackEnable('subtitle', t, False if success and disable_track == t else was_on)

    if disable_track is not None and tl.GetIsTrackEnabled('subtitle', disable_track):
        raise SystemExit('FAIL: original track is still enabled')

    readback = tl.GetItemListInTrack('subtitle', target_track) or []
    r_first, r_last = readback[0].GetStart() - S, readback[-1].GetEnd() - S
    print(f'placed {len(readback)} cues on ST{target_track}: [{r_first}..{r_last}]')
    if not pm.SaveProject():
        raise SystemExit("FAIL: project was not saved")
    ok = (len(readback) == len(cues) and abs(r_first - first_f) <= 1 and abs(r_last - last_e) <= 1)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
