#!/usr/bin/env python3
"""Prove what Resolve really PLAYS for one linked-recorder item: render only that lane for the item, then find the rendered audio inside the recorder file.

  python3 audio_sync_render_check.py "<open timeline>" <audio track> <item start frame rel to timeline> [--out /abs/dir]

Temporarily mutes the other audio tracks at track level and restores them in a finally block; sets a ProRes 422 Proxy render
(audio-only renders do not start in this build) and restores the format afterwards. The rendered audio is matched to the
recorder file by envelope correlation; the camera-based true offset (same method as audio_lane_lint.py --sync) is the reference.
LINK OK (coarse, +-0.3 s, not lip sync; follow with audio_sync_fine_check.py) when the rendered audio correlates (r > 0.5) with the recorder at the camera-based true alignment; a global best elsewhere with no match at the true spot means out of sync. Needs numpy: run it with @PYTHON@.
Run it on a duplicate timeline: on 21.1.0.14 a muted track did not always come back on. Measured on a real cut:
Resolve played WAV 44.39 s against a true 44.36 s although its link field said +4.43 s.
"""
import argparse
import json
import os
import subprocess
import sys
import time

import numpy as np
from numpy.fft import irfft, rfft

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audio_lane_lint import env100, true_offset  # noqa: E402
from resolve_util import connect, timeline_by_name  # noqa: E402


def raw8k(path, ch=None, pan=None):
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", path]
    af = ("pan=mono|c0=c%d," % (pan if pan is not None else ch)) + "highpass=f=150,lowpass=f=3500"
    if pan is None:
        cmd += ["-map", "0:a:0"]
    cmd += ["-af", af, "-ar", "8000", "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, dtype=np.float32)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("timeline")
    ap.add_argument("track", type=int)
    ap.add_argument("start", type=int)
    ap.add_argument("--out", default=os.path.abspath("sync_check"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    r, pm, p = connect()
    tl = timeline_by_name(p, a.timeline)
    S = tl.GetStartFrame()
    assert p.GetCurrentTimeline().GetName() == tl.GetName()
    it = [i for i in tl.GetItemListInTrack("audio", a.track) if i.GetStart() - S == a.start][0]
    mpi = it.GetMediaPoolItem()
    am = json.loads(mpi.GetAudioMapping())
    emb = am["embedded_audio_channels"]
    ch = json.loads(it.GetSourceAudioChannelMapping())["track_mapping"]["1"]["channel_idx"][0]
    assert ch > emb, "item is not a linked recorder channel"
    lk = am["linked_audio"]["1"]
    wch = ch - emb - 1
    fps = float(mpi.GetClipProperty("FPS"))
    t0 = it.GetSourceStartFrame() / fps
    off, rr = true_offset(mpi.GetClipProperty("File Path"), 2 if emb >= 3 else 0, t0, lk["path"], wch)
    prev = p.GetCurrentRenderFormatAndCodec()
    en = {t: tl.GetIsTrackEnabled("audio", t) for t in range(1, tl.GetTrackCount("audio") + 1)}
    name = "a%d_%d" % (a.track, a.start)
    try:
        for t in en:
            if t != a.track:
                tl.SetTrackEnable("audio", t, False)
        p.SetCurrentRenderFormatAndCodec("mov", "ProRes422P")
        p.SetRenderSettings({"SelectAllFrames": False, "MarkIn": it.GetStart(), "MarkOut": it.GetEnd() - 1,
                             "TargetDir": a.out, "CustomName": name, "ExportVideo": True, "ExportAudio": True,
                             "AudioCodec": "lpcm", "AudioBitDepth": 16, "AudioSampleRate": 48000})
        j = p.AddRenderJob()
        assert p.StartRendering([j]), "render did not start"
        while p.IsRenderingInProgress():
            time.sleep(1)
    finally:
        for attempt in range(8):  # the track states read back stale for a while after a render: set, wait, read, until they match
            for t, v in en.items():
                tl.SetTrackEnable("audio", t, v)
            time.sleep(2)
            if {t: tl.GetIsTrackEnabled("audio", t) for t in en} == en:
                break
        else:
            print("WARNING: track enable states did not read back as before (%s). Check the tracks in Resolve before doing anything else." % en)
        p.SetCurrentRenderFormatAndCodec(prev["format"], prev["codec"])
        p.SetRenderSettings({"SelectAllFrames": True})
    big = env100(raw8k(lk["path"], pan=wch))
    small = env100(raw8k(os.path.join(a.out, name + ".mov"), ch=0))
    n = len(big) + len(small)
    N = 1 << (n - 1).bit_length()
    num = irfft(rfft(big, N) * np.conj(rfft(small, N)), N)[:len(big) - len(small) + 1]
    cs = np.concatenate([[0], np.cumsum(big ** 2)])
    win = cs[len(small):] - cs[:len(big) - len(small) + 1]
    rv = num / np.sqrt(win * np.sum(small ** 2) + 1e-9)
    i = int(np.argmax(rv))
    played, want = i / 100.0, t0 + off
    i0 = int(want * 100)
    seg = rv[max(i0 - 30, 0):i0 + 31]
    r_true = float(seg.max()) if len(seg) else -1.0
    print("rendered audio: best match at recorder %.2fs (r=%.2f); r at the true alignment %.2fs (+-0.3 s) = %.2f; Resolve link field %+.2fs"
          % (played, rv[i], want, r_true, lk["offset"] / 48000))
    if rr < 0.5:
        print("INCONCLUSIVE: the camera-to-recorder match is too weak (r=%.2f) to define a true alignment. The render matches the recorder at %.2fs (r=%.2f); compare that with Resolve's link offset %+.2fs from clip start." % (rr, played, rv[i], lk["offset"] / 48000))
        sys.exit(0)
    ok = r_true > 0.5
    print("LINK OK within 0.3 s only (not lip sync: now run audio_sync_fine_check.py)" if ok else "FAIL: nothing in the render matches the recorder at the true alignment, so Resolve plays this item out of sync (or the recorder is silent there)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
