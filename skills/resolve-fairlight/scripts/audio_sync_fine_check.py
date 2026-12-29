#!/usr/bin/env python3
"""Frame-accurate sync check for linked recorder audio. Read-only on the project; reads the renders made by audio_sync_render_check.py.

  python3 audio_sync_fine_check.py "<open timeline>" --dir /abs/dir_with_renders [--track 2] [--start 72 349 ...]

For each render a<track>_<start>.mov (one lane of one item): finds where Resolve plays it inside the recorder file, then where the
CAMERA audio really sits against every recorder track (normalized correlation, 16 kHz; camera lav against recorder lav is the strongest
pair) and prints Resolve minus true in milliseconds.
  OK    within 1 frame (42 ms)       WARN  1 to 3 frames (42 to 125 ms), report the number       FAIL  over 3 frames or no strong match
audio_sync_render_check.py alone only proves +-0.3 s (the link), never lip sync. Needs numpy: run it with @PYTHON@.
Measured on a real cut: 13 boom items, 7 at 0 to 1 ms, 6 at 22 to 66 ms.
"""
import argparse, json, os, subprocess, sys
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "resolve-core", "scripts")))
from resolve_util import connect, timeline_by_name  # noqa: E402

SR = 16000


def raw(path, ss, dur, ch=None, pan=None):
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-ss", "%.4f" % max(ss, 0), "-t", "%.3f" % dur, "-i", path]
    if pan is None:
        cmd += ["-map", "0:a:%d" % ch]
    af = ("pan=mono|c0=c%d," % pan if pan is not None else "") + "highpass=f=120,lowpass=f=5000"
    cmd += ["-af", af, "-ar", str(SR), "-f", "f32le", "-"]
    x = np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, dtype=np.float32).astype(np.float64)
    s = x.std()
    return x / s if s > 1e-9 else x * 0  # level-free, so +30 dB gain and quiet booms compare fairly


def ncc(a, b):
    a = a - a.mean(); b = b - b.mean(); n = 1 << ((len(a) + len(b)).bit_length())
    c = np.fft.irfft(np.fft.rfft(a, n) * np.conj(np.fft.rfft(b, n)), n)[:len(a) - len(b) + 1]
    cs = np.concatenate([[0], np.cumsum(a ** 2)]); w = cs[len(b):] - cs[:len(a) - len(b) + 1]
    return c / np.sqrt(w * np.sum(b ** 2) + 1e-9)


def probe(p, args):
    return subprocess.run(["ffprobe", "-v", "error"] + args + ["-of", "csv=p=0", p], capture_output=True, text=True, encoding="utf-8").stdout.strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("timeline"); ap.add_argument("--dir", required=True)
    ap.add_argument("--track", type=int, default=2); ap.add_argument("--start", type=int, nargs="*", default=[])
    a = ap.parse_args()
    r, pm, p = connect(); tl = timeline_by_name(p, a.timeline); S = tl.GetStartFrame()
    fail = warn = n = 0
    for it in tl.GetItemListInTrack("audio", a.track):
        st = it.GetStart() - S; f = os.path.join(a.dir, "a%d_%d.mov" % (a.track, st))
        if not os.path.exists(f) or (a.start and st not in a.start):
            continue
        mpi = it.GetMediaPoolItem(); am = json.loads(mpi.GetAudioMapping()); emb = am["embedded_audio_channels"]
        ch = json.loads(it.GetSourceAudioChannelMapping())["track_mapping"]["1"]["channel_idx"][0]
        if ch <= emb or "1" not in am.get("linked_audio", {}):
            print("start %-5d camera channel, in sync by definition" % st); continue
        lk = am["linked_audio"]["1"]; wch = ch - emb - 1
        fps = float(mpi.GetClipProperty("FPS")); t0 = it.GetSourceStartFrame() / fps; cam = mpi.GetClipProperty("File Path")
        dur = min((it.GetEnd() - it.GetStart()) / float(tl.GetSetting("timelineFrameRate")), 10.0)
        rend = raw(f, 0, dur, ch=0, pan=0)
        tot = float(probe(lk["path"], ["-show_entries", "format=duration"]))
        nrec = int(probe(lk["path"], ["-select_streams", "a:0", "-show_entries", "stream=channels"]))
        best = (-1, 0)
        for lo in np.arange(0, tot, 40.0):
            seg = raw(lk["path"], lo, 48, pan=wch)
            if len(seg) < len(rend): continue
            rr = ncc(seg, rend); i = int(np.argmax(rr))
            if rr[i] > best[0]: best = (float(rr[i]), lo + i / SR)
        played = best[1]; camseg = {c: raw(cam, t0, dur, ch=c) for c in range(4)}; res = []
        for rc in range(nrec):
            win = raw(lk["path"], played - 4, dur + 8, pan=rc)
            for c, cs in camseg.items():
                if len(win) < len(cs) or not cs.any() or not win.any(): continue
                rr = ncc(win, cs); i = int(np.argmax(rr)); res.append((float(rr[i]), rc, c, played - 4 + i / SR))
        res.sort(reverse=True); n += 1
        if not res or res[0][0] < 0.2 or (len(res) > 1 and res[0][0] < 1.3 * res[1][0]):
            print("start %-5d FAIL no strong camera match (best r=%.2f); cannot prove sync" % (st, res[0][0] if res else 0)); fail += 1; continue
        q, rc, c, pos = res[0]; ms = (played - pos) * 1000
        v = "OK" if abs(ms) <= 42 else ("WARN" if abs(ms) <= 125 else "FAIL")
        warn += v == "WARN"; fail += v == "FAIL"
        print("start %-5d %-4s Resolve is %+5.0f ms vs camera (cam ch%d x rec trk%d, r=%.2f; plays rec@%.3fs; render self r=%.2f)" % (st, v, ms, c, rc, q, played, best[0]))
    print("%d items checked: %d WARN, %d FAIL" % (n, warn, fail))
    sys.exit(1 if fail or n == 0 else 0)


if __name__ == "__main__":
    main()
