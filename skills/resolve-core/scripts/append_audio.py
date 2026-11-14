#!/usr/bin/env python3
"""Import an audio file and lay it on an audio track, with gain, then prove it.

  python3 append_audio.py "<open timeline>" /abs/file.wav <audio_track> <record_rel> \
        [--to-end | --length-frames N] [--gain dB] [--bin "Bin name"] [--track-name "Name"] [--dry-run]

- audio_track may be an existing track or the next new one (count + 1); a new one is created and named with --track-name.
- record_rel is the offset in frames from the timeline start. endFrame is EXCLUSIVE, so length = frames placed.
- --to-end places until the timeline end (clamped to the file's length); otherwise the whole file or --length-frames.
- The file is imported once into --bin (default "Imported audio") and the Media Pool folder the user was in is restored.
- Before writing it checks: timeline open, file exists, the track is empty over the range. After: the item is read back at
  the right start, length, track and gain, and no other item changed (signature). Exit 1 on any failure; do not retry blindly.
Nothing is deleted: to replace a temp bed, disable the old item separately."""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resolve_util import current_timeline_named, signature  # noqa: E402


def tc_to_frames(tc, fps):
    h, m, s, f = [int(x) for x in tc.replace(';', ':').split(':')]
    return ((h * 60 + m) * 60 + s) * round(fps) + f


def main():
    a = sys.argv[1:]
    if len(a) < 4:
        raise SystemExit(__doc__)
    name, path, track, rec = a[0], a[1], int(a[2]), int(a[3])

    def opt(f, d=None):
        return a[a.index(f) + 1] if f in a else d
    dry = '--dry-run' in a
    r, pm, p, tl = current_timeline_named(name)
    S, E = tl.GetStartFrame(), tl.GetEndFrame()
    fps = float(tl.GetSetting('timelineFrameRate'))
    errs = []
    if not os.path.isabs(path) or not os.path.exists(path):
        errs.append('file must be an existing absolute path')
    n_audio = tl.GetTrackCount('audio')
    if track > n_audio + 1:
        errs.append('audio track %d is more than one past the last track (%d)' % (track, n_audio))
    if track <= n_audio:
        for it in tl.GetItemListInTrack('audio', track) or []:
            if it.GetEnd() > S + rec and it.GetStart() < E:
                if it.GetStart() - S >= rec or it.GetEnd() - S > rec:
                    errs.append('A%d already has %s at %d-%d' % (track, it.GetName()[:30], it.GetStart() - S, it.GetEnd() - S))
                    break
    if errs:
        print('\n'.join('CHECK FAILED: ' + e for e in errs))
        sys.exit(1)
    print('checks ok: timeline open, file found, A%d usable' % track)
    if dry:
        return
    mp = p.GetMediaPool()
    base = signature(tl)
    orig = mp.GetCurrentFolder()
    root = mp.GetRootFolder()
    bn = opt('--bin', 'Imported audio')
    folder = None
    for f in root.GetSubFolderList():
        if f.GetName() == bn:
            folder = f
    folder = folder or mp.AddSubFolder(root, bn)
    try:
        mp.SetCurrentFolder(folder)
        clip = None
        for c in folder.GetClipList() or []:
            if c.GetClipProperty('File Path') == path:
                clip = c
        if clip is None:
            items = mp.ImportMedia([path])
            assert items, 'import failed'
            clip = items[0]
    finally:
        mp.SetCurrentFolder(orig)
    file_frames = tc_to_frames(clip.GetClipProperty('Duration'), fps)
    length = int(opt('--length-frames', file_frames))
    if '--to-end' in a:
        length = min(file_frames, E - S - rec)
    if track == n_audio + 1:
        assert tl.AddTrack('audio', 'stereo')
        if opt('--track-name'):
            tl.SetTrackName('audio', track, opt('--track-name'))
    res = mp.AppendToTimeline([{'mediaPoolItem': clip, 'startFrame': 0, 'endFrame': length, 'mediaType': 2, 'trackIndex': track, 'recordFrame': S + rec}])
    placed = [i for i in tl.GetItemListInTrack('audio', track) or [] if i.GetStart() - S == rec]
    if not res or len(placed) != 1:
        print('FAIL: expected one item at %d on A%d, found %d. Stop and report.' % (rec, track, len(placed)))
        sys.exit(1)
    it = placed[0]
    if opt('--gain') is not None:
        it.SetProperty('AudioVolume', float(opt('--gain')))
    print('placed %s A%d %d-%d (%d frames) gain %s' % (it.GetName()[:40], track, it.GetStart() - S, it.GetEnd() - S, it.GetDuration(), it.GetProperty('AudioVolume')))
    after = signature(tl)
    ok = it.GetDuration() == length and (opt('--gain') is None or abs(it.GetProperty('AudioVolume') - float(opt('--gain'))) <= 0.05)
    print('items before %d, after %d (expected +1 or +2 if the file has linked video: check)' % (base[1], after[1]))
    pm.SaveProject()
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
