#!/usr/bin/env python3
"""Measure and level enabled dialogue clips on one or more audio tracks to a target LUFS.

  python3 level_dialogue.py "<open timeline>" --tracks 1 2 [--target-lufs -22.0] [--max-peak -2.0] [--max-gain 18.0] [--dry-run]

Uses ffmpeg ebur128=peak=true on each clip's active source span (via File Path for WAV/MOV,
or Proxy Media Path + mapped channel from MediaPoolItem.GetAudioMapping() for R3D).
Sets AudioVolume on each enabled item, reads back the value and saves the project.
"""
import argparse
import json
import os
import re
import subprocess
import sys

CORE_SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "resolve-core", "scripts"))
sys.path.insert(0, CORE_SCRIPTS)
from resolve_util import current_timeline_named  # noqa: E402


def mapped_audio_stream_idx(mpi):
    """Return 0-based ffmpeg audio stream index for Track 1 from GetAudioMapping(), or None."""
    try:
        am = json.loads(mpi.GetAudioMapping() or "{}")
        ch = (am.get("track_mapping", {}).get("1", {}).get("channel_idx") or [1])[0]
        return max(0, int(ch) - 1)
    except Exception:
        return None


def measure_ebur128(path, start_sec, dur_sec, stream_idx=None):
    """Return (integrated_lufs, true_peak_dbfs) via ffmpeg ebur128."""
    cmd = ["ffmpeg", "-nostdin", "-ss", f"{start_sec:.4f}", "-t", f"{dur_sec:.4f}", "-i", path]
    if stream_idx is not None:
        cmd += ["-map", f"0:a:{stream_idx}"]
    cmd += ["-af", "ebur128=peak=true", "-f", "null", "-"]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    lufs_matches = re.findall(r"I:\s+([-\d.]+)\s+LUFS", proc.stderr)
    peak_matches = re.findall(r"Peak:\s+([-\d.]+)\s+dBFS", proc.stderr)
    lufs = float(lufs_matches[-1]) if lufs_matches else -70.0
    peak = float(peak_matches[-1]) if peak_matches else -70.0
    return lufs, peak


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("timeline", help="Open timeline name")
    ap.add_argument("--tracks", type=int, nargs="+", required=True, help="Audio track indices (1-based)")
    ap.add_argument("--target-lufs", type=float, default=-22.0)
    ap.add_argument("--max-peak", type=float, default=-2.0)
    ap.add_argument("--max-gain", type=float, default=18.0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    r, pm, proj, tl = current_timeline_named(args.timeline)
    tl_start = tl.GetStartFrame()
    fps = float(tl.GetSetting("timelineFrameRate") or 24.0)

    bad = 0
    for t in args.tracks:
        for it in tl.GetItemListInTrack("audio", t) or []:
            if not it.GetClipEnabled():
                continue
            mpi = it.GetMediaPoolItem()
            if not mpi:
                continue
            lo = it.GetLeftOffset()
            if lo is None:
                continue
            s = it.GetStart() - tl_start
            e = it.GetEnd() - tl_start
            fp = mpi.GetClipProperty("File Path") or ""
            stream_idx = None
            measure_path = fp
            if not fp.lower().endswith(".wav") and not fp.lower().endswith(".mp3"):
                px = mpi.GetClipProperty("Proxy Media Path") or ""
                if px and os.path.exists(px):
                    measure_path = px
                    stream_idx = mapped_audio_stream_idx(mpi)
            if not measure_path or not os.path.exists(measure_path):
                print(f"SKIP A{t} [{s:4d}-{e:4d}] missing file for {it.GetName()}")
                continue
            lufs, peak = measure_ebur128(measure_path, lo / fps, (e - s) / fps, stream_idx=stream_idx)
            gain = min(args.max_gain, args.target_lufs - lufs)
            if peak + gain > args.max_peak:
                gain = args.max_peak - peak
            gain = round(gain, 2)
            if args.dry_run:
                print(f"DRY  A{t} [{s:4d}-{e:4d}] I={lufs:6.1f} pk={peak:6.1f} -> {gain:+6.2f} dB | {it.GetName()}")
                continue
            ok = it.SetProperty("AudioVolume", gain)
            after = it.GetProperty("AudioVolume")
            good = ok and isinstance(after, (int, float)) and abs(after - gain) <= 0.05
            if not good:
                bad += 1
            status = "ok  " if good else "FAIL"
            print(f"{status} A{t} [{s:4d}-{e:4d}] I={lufs:6.1f} pk={peak:6.1f} -> {gain:+6.2f} dB (readback={after}) | {it.GetName()}")

    if not args.dry_run:
        pm.SaveProject()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
