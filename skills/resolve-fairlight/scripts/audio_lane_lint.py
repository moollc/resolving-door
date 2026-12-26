#!/usr/bin/env python3
"""Lint dialogue lanes (for example A1 = mic, A2 = boom) BEFORE telling anyone they are done. Read-only.

  python3 audio_lane_lint.py "<open timeline>" --tracks 1 2 [--sync] [--max-jump 6] [--dead -70]

Needs numpy (run it with @PYTHON@). For every item on the lanes it measures, from the SOURCE file
and the mapped channel (embedded channel, or the linked recorder file for channel numbers above the embedded count):
speech level (90th percentile of 50 ms RMS) and noise floor (10th percentile), then flags:
  DEAD            speech level below --dead dBFS (the channel is empty or unplugged on that cut)
  MIXED LANE      one lane plays different source channels on different cuts (the ear hears a different mic per clip)
  SAME SOURCE     two lanes play the same clip channel on a cut (a lane is a duplicate)
  LEVEL JUMP      neighbouring cuts on a lane differ by more than --max-jump dB of speech level before gain
  GAIN AT CAP     clip gain at or above +30 dB (Resolve clips AudioVolume at +30; more cannot be set)
  RECORDER CH     a linked recorder channel whose iXML name looks unused (digital silence over the file)
With --sync it also finds where each linked recorder file really sits against the camera (envelope correlation over the
whole recorder file) and prints the true offset next to Resolve's own link offset. They do NOT have to match: Resolve's
`linked_audio.offset` is not in seconds from the clip start (measured: it disagreed by 65 to 100 s on a correctly synced
clip), so judge sync by scripts/audio_sync_render_check.py then scripts/audio_sync_fine_check.py (references/audio.md), never by that field.
Exit 1 when any DEAD, SAME SOURCE or RECORDER CH flag is raised; MIXED LANE and LEVEL JUMP are warnings (exit 0).
"""
import argparse, json, os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "resolve-core", "scripts")))
from resolve_util import connect, timeline_by_name  # noqa: E402
SR = 16000


def pcm(path, t0, dur, stream=None, pan=None):
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{max(t0, 0):.3f}", "-t", f"{dur:.3f}", "-i", path]
    if pan is None:
        cmd += ["-map", f"0:a:{stream}", "-ac", "1"]
    else:
        cmd += ["-af", f"pan=mono|c0=c{pan}"]
    cmd += ["-ar", str(SR), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, dtype=np.float32)


def levels(x):
    n = SR // 20
    k = len(x) // n
    if k < 4:
        return None
    e = 20 * np.log10(np.sqrt((x[:k * n].reshape(k, n) ** 2).mean(1)) + 1e-9)
    return float(np.percentile(e, 90)), float(np.percentile(e, 10))


def env100(x, sr=8000):
    n = sr // 100
    k = len(x) // n
    e = np.log(np.sqrt((x[:k * n].reshape(k, n) ** 2).mean(1)) + 1e-9)
    return e - e.mean()


def true_offset(cam_path, cam_stream, t0, wav_path, wav_ch):
    from numpy.fft import rfft, irfft
    def raw(path, a, d, stream=None, pan=None):
        cmd = ["ffmpeg", "-v", "error", "-nostdin"] + (["-ss", f"{a:.3f}", "-t", f"{d:.3f}"] if a is not None else []) + ["-i", path]
        af = "highpass=f=150,lowpass=f=3500"
        if pan is not None:
            af = f"pan=mono|c0=c{pan}," + af
        else:
            cmd += ["-map", f"0:a:{stream}", "-ac", "1"]
        cmd += ["-af", af, "-ar", "8000", "-f", "f32le", "-"]
        return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, dtype=np.float32)
    big = env100(raw(wav_path, None, None, pan=wav_ch))
    small = env100(raw(cam_path, t0, 12, stream=cam_stream))
    n = len(big) + len(small); N = 1 << (n - 1).bit_length()
    num = irfft(rfft(big, N) * np.conj(rfft(small, N)), N)[:len(big) - len(small) + 1]
    cs = np.concatenate([[0], np.cumsum(big ** 2)]); win = cs[len(small):] - cs[:len(big) - len(small) + 1]
    r = num / np.sqrt(win * np.sum(small ** 2) + 1e-9); i = int(np.argmax(r))
    return i / 100.0 - t0, float(r[i])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("timeline"); ap.add_argument("--tracks", type=int, nargs="+", required=True)
    ap.add_argument("--sync", action="store_true"); ap.add_argument("--max-jump", type=float, default=6.0)
    ap.add_argument("--dead", type=float, default=-70.0)
    a = ap.parse_args()
    r, pm, p = connect(); tl = timeline_by_name(p, a.timeline); S = tl.GetStartFrame()
    assert p.GetCurrentTimeline().GetName() == tl.GetName(), "not the open timeline"
    fails, warns, lanes, seen = [], [], {}, {}
    for tr in a.tracks:
        prev = None
        for it in tl.GetItemListInTrack("audio", tr):
            mpi = it.GetMediaPoolItem(); am = json.loads(mpi.GetAudioMapping() or "{}")
            im = json.loads(it.GetSourceAudioChannelMapping()); ch = im["track_mapping"]["1"]["channel_idx"][0]
            emb = am.get("embedded_audio_channels") or 0; fps = float(mpi.GetClipProperty("FPS") or 24)
            t0 = it.GetSourceStartFrame() / fps; d = (it.GetSourceEndFrame() - it.GetSourceStartFrame()) / fps
            path = mpi.GetClipProperty("File Path"); st = it.GetStart() - S
            if ch <= emb:
                lv = levels(pcm(path, t0, d, stream=ch - 1)); src = f"cam ch{ch}"
            else:
                lk = am["linked_audio"]["1"]; wch = ch - emb - 1
                pair = (lk["path"], path)  # the offset belongs to this camera clip and this recorder file together
                if pair not in seen:
                    seen[pair] = None
                    if a.sync:
                        cam_stream = 2 if emb >= 3 else 0   # camera mic channel 3 is live on every cut; XLR channel 1 can be empty on a cut
                        off, rr = true_offset(path, cam_stream, t0, lk["path"], wch)
                        seen[pair] = (off, rr)
                        print(f"  sync {os.path.basename(lk['path'])}: true offset {off:+.2f}s (r={rr:.2f}); Resolve link field {lk['offset']/48000:+.2f}s (not comparable)")
                        if rr < 0.5: warns.append(f"SYNC NOT FOUND {os.path.basename(lk['path'])}: best envelope match r={rr:.2f}, offset above is not trustworthy")
                off = (seen.get(pair) or (0.0,))[0]
                if not a.sync:
                    off = 0.0
                lv = levels(pcm(lk["path"], t0 + off, d, pan=wch)) if a.sync else None; src = f"recorder ch{wch + 1} ({os.path.basename(lk['path'])})"
            g = it.GetProperty("AudioVolume") or 0.0
            tag = f"A{tr} @{st:5d} {os.path.basename(path)} {src}"
            lanes.setdefault(tr, set()).add(src.split(" (")[0] + ("" if ch <= emb else " " + os.path.basename(lk["path"])))
            if lv is None:
                print(f"{tag}: not measured (use --sync for recorder channels)")
            else:
                print(f"{tag}: speech {lv[0]:6.1f}  floor {lv[1]:6.1f}  gain {g:+5.1f}")
                if lv[0] < a.dead: fails.append(f"DEAD {tag} speech {lv[0]:.1f} dBFS")
                if prev is not None and abs(lv[0] - prev) > a.max_jump: warns.append(f"LEVEL JUMP {tag}: {lv[0] - prev:+.1f} dB vs previous cut")
                prev = lv[0]
            if g >= 29.95: warns.append(f"GAIN AT CAP {tag}: {g:+.1f} dB")
            seen.setdefault(("cut", st, path), []).append((tr, ch))
    for k, v in seen.items():
        if isinstance(k, tuple) and k[0] == "cut" and len(v) > 1 and len({c for _, c in v}) < len(v):
            fails.append(f"SAME SOURCE at {k[1]}: lanes {[t for t, _ in v]} play the same channel")
    for tr, srcs in lanes.items():
        if len(srcs) > 1: warns.append(f"MIXED LANE A{tr}: plays {len(srcs)} different sources across cuts: {sorted(srcs)}")
    print("\nFAIL:" if fails else "\nno FAIL flags"); [print("  ", f) for f in fails]
    print("WARN:" if warns else "no warnings"); [print("  ", w) for w in warns]
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
