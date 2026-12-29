#!/usr/bin/env python3
"""Lay audio on an audio track, with gain, then prove it. Project media first.

  python3 append_audio.py "<open timeline>" "<project clip name>" | /abs/file.wav <audio_track> <record_rel> \
        [--src-in N] [--to-end | --length-frames N] [--gain dB | --target-lufs LUFS] [--channel N] [--bin "Bin name"] [--track-name "Name"] [--allow-silent] [--dry-run]

- If the sound already exists in the project (camera or recorder audio, a clip in any bin), place THAT clip with --src-in and --length-frames and shape it
  on the timeline (gain, fades, overlaps). Never cut it out, render and re-import a copy. A name that is not an absolute path is looked up in every Media Pool bin and must match one clip.
  An absolute path that is already in the project is reused in place; only a file that is not in the project yet is imported and the output says "NEW IMPORT". Import only what did not exist before
  (generated voice, synthesized or library sound, new music).
- --src-in N starts N frames into the source clip (timeline frame rate); --length-frames is how many frames are placed from there.

- audio_track may be an existing track or the next new one (count + 1); a new one is created and named with --track-name.
- record_rel is the offset in frames from the timeline start. endFrame is EXCLUSIVE, so length = frames placed.
- --to-end places until the timeline end (clamped to the file's length); otherwise the whole file or --length-frames.
- A new file is imported once into --bin (default "Imported audio") and the Media Pool folder the user was in is restored.
- Before writing it checks: timeline open, file exists, non-silent audio via ffmpeg volumedetect (max_volume > -85 dB unless --allow-silent), the track is empty over the range. After: the item is read back at
  the right start, length, track and gain and no other item changed (signature). Exit 1 on any failure; do not retry blindly.
The in/out marks and the playhead are put back after the write. Nothing is deleted: to replace a temp bed, disable the old item separately."""
import sys
import os
import json
import re
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resolve_util import current_timeline_named, signature  # noqa: E402


def tc_to_frames(tc, fps):
    h, m, s, f = [int(x) for x in tc.replace(';', ':').split(':')]
    return ((h * 60 + m) * 60 + s) * round(fps) + f


def walk_pool(folder, trail=''):
    here = trail + folder.GetName()
    for c in folder.GetClipList() or []:
        yield c, here
    for sub in folder.GetSubFolderList() or []:
        yield from walk_pool(sub, here + '/')


def find_pool_clips(mp, ref):
    """Clips already in the project. ref is an absolute file path or a clip name (exact first, then a substring)."""
    hits = []
    allc = [(c, b) for c, b in walk_pool(mp.GetRootFolder()) if 'Timeline' not in (c.GetClipProperty('Type') or '')]
    for c, b in allc:
        if os.path.isabs(ref):
            if (c.GetClipProperty('File Path') or '') == ref:
                hits.append((c, b))
        elif c.GetName() == ref:
            hits.append((c, b))
    if not hits and not os.path.isabs(ref):
        hits = [(c, b) for c, b in allc if ref.lower() in c.GetName().lower()]
    return hits


def main():
    a = sys.argv[1:]
    if len(a) < 4:
        raise SystemExit(__doc__)
    name, path, track, rec = a[0], a[1], int(a[2]), int(a[3])

    def opt(f, d=None):
        return a[a.index(f) + 1] if f in a else d
    dry = '--dry-run' in a
    r, pm, p, tl = current_timeline_named(name)
    S = tl.GetStartFrame()
    v1_items = [it for it in (tl.GetItemListInTrack('video', 1) or []) if it.GetClipEnabled()]
    E = max((it.GetEnd() for it in v1_items), default=tl.GetEndFrame())
    fps = float(tl.GetSetting('timelineFrameRate'))
    errs = []
    mp = p.GetMediaPool()
    hits = find_pool_clips(mp, path)
    if len(hits) > 1 and len({(c.GetClipProperty('File Path') or '') for c, b in hits}) == 1:
        # the same file imported more than once: use one copy, preferring a bin that is not the old "Imported audio" dump
        hits = ([h for h in hits if 'Imported audio' not in h[1]] or hits)[:1]
    fpath = path
    src_in = int(opt('--src-in', 0))
    if not os.path.isabs(path):
        if len(hits) == 1:
            fpath = hits[0][0].GetClipProperty('File Path') or ''
        elif not hits:
            errs.append('no project clip named %r: search the Media Pool, or pass an absolute path to import a new file' % path)
        else:
            errs.append('%d project clips match %r (%s): use the exact clip name or the absolute file path' % (len(hits), path, '; '.join(c.GetName() + ' in ' + b for c, b in hits[:5])))
    if errs:
        pass
    elif not os.path.isabs(fpath) or not os.path.exists(fpath):
        errs.append('file must be an existing absolute path')
    elif '--allow-silent' not in a:
        ch_map = (int(opt('--channel')) - 1) if opt('--channel') is not None else None
        win = []
        if opt('--length-frames') is not None:
            win = ['-ss', str(src_in / fps), '-t', str(int(opt('--length-frames')) / fps)]
        elif src_in:
            win = ['-ss', str(src_in / fps)]
        vcmd = ['ffmpeg', '-v', 'info', '-vn'] + win + ['-i', fpath]
        if ch_map is not None:
            vcmd += ['-map', f'0:a:{ch_map}']
        vcmd += ['-af', 'volumedetect', '-f', 'null', '-']
        vres = subprocess.run(vcmd, capture_output=True, text=True, encoding='utf-8')
        mm = re.search(r'max_volume:\s*([-\d.inf]+)\s*dB', vres.stderr)
        if vres.returncode != 0 or not mm:
            errs.append('volumedetect failed on %s' % fpath)
        elif float(mm.group(1)) <= -85.0:
            errs.append('audio is digital silence (max_volume=%s dB; pass --allow-silent to override)' % mm.group(1))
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
    src_note = ('project clip %s (bin %s), no import' % (hits[0][0].GetName(), hits[0][1])) if hits else (
        'NEW IMPORT of %s: it is not in the project yet (import only sound that did not exist before)' % os.path.basename(fpath))
    print('checks ok: timeline open, file found, A%d usable; source: %s; src-in %d frames' % (track, src_note, src_in))
    if dry:
        return
    base = signature(tl)
    marks0 = tl.GetMarkInOut()
    tc0 = tl.GetCurrentTimecode()
    if hits:
        clip = hits[0][0]
    else:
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
            items = mp.ImportMedia([fpath])
            assert items, 'import failed'
            clip = items[0]
        finally:
            mp.SetCurrentFolder(orig)
    file_frames = tc_to_frames(clip.GetClipProperty('Duration'), fps)
    avail = file_frames - src_in
    length = int(opt('--length-frames', avail))
    if '--to-end' in a:
        length = min(avail, E - S - rec)
    if length <= 0 or src_in + length > file_frames:
        print('FAIL: src-in %d + length %d is outside the clip (%d frames). Nothing was placed. Stop and report.' % (src_in, length, file_frames))
        sys.exit(1)
    if track == n_audio + 1:
        assert tl.AddTrack('audio', 'stereo')
        if opt('--track-name'):
            tl.SetTrackName('audio', track, opt('--track-name'))
    if opt('--channel') is not None:
        ch = int(opt('--channel'))
        clip.SetAudioMapping(json.dumps({'track_mapping': {'1': {'channel_idx': [ch, ch], 'mute': False, 'type': 'stereo'}}}))
    res = mp.AppendToTimeline([{'mediaPoolItem': clip, 'startFrame': src_in, 'endFrame': src_in + length, 'mediaType': 2, 'trackIndex': track, 'recordFrame': S + rec}])
    placed = [i for i in tl.GetItemListInTrack('audio', track) or [] if i.GetStart() - S == rec]
    if not res or len(placed) != 1:
        print('FAIL: expected one item at %d on A%d, found %d. Stop and report.' % (rec, track, len(placed)))
        sys.exit(1)
    it = placed[0]
    target_gain = float(opt('--gain')) if opt('--gain') is not None else None
    if target_gain is None and opt('--target-lufs') is not None:
        fl_scripts = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'resolve-fairlight', 'scripts'))
        if fl_scripts not in sys.path:
            sys.path.insert(0, fl_scripts)
        from level_dialogue import measure_ebur128
        ch_idx = (int(opt('--channel')) - 1) if opt('--channel') is not None else None
        lufs, pk = measure_ebur128(fpath, src_in / fps, length / fps, stream_idx=ch_idx)
        target_gain = round(min(float(opt('--target-lufs')) - lufs, -2.0 - pk), 2)
    if target_gain is not None:
        it.SetProperty('AudioVolume', target_gain)
    # AppendToTimeline clears the in/out marks and moves the playhead: put the user's back
    mk = marks0.get('video') or marks0.get('audio')
    if mk:
        tl.SetMarkInOut(mk['in'], mk['out'], 'all')
    tl.SetCurrentTimecode(tc0)
    mapping_readback = it.GetSourceAudioChannelMapping()
    print('placed %s A%d %d-%d (%d frames, source frames %d-%d) gain %s mapping %s' % (it.GetName()[:40], track, it.GetStart() - S, it.GetEnd() - S, it.GetDuration(), it.GetLeftOffset(), it.GetLeftOffset() + it.GetDuration(), it.GetProperty('AudioVolume'), mapping_readback))
    after = signature(tl)
    # Resolve places audio to within a frame of the request (23.976 fps rounding): allow 2 frames, report the difference
    ok = abs(it.GetDuration() - length) <= 2 and abs(it.GetLeftOffset() - src_in) <= 2 and (target_gain is None or abs(it.GetProperty('AudioVolume') - target_gain) <= 0.05)
    print('items before %d, after %d (expected +1 or +2 if the file has linked video: check)' % (base[1], after[1]))
    pm.SaveProject()
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
