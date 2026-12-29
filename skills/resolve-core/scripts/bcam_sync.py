#!/usr/bin/env python3
"""bcam_sync.py - Multi-camera AVCHD/MP4 audio-envelope sync against master recordings.

Three-stage sliding Pearson Normalized Cross-Correlation (NCC) pipeline:
  1. Cache 50 Hz (200-3500 Hz bandpass) log-RMS envelopes of master files in --cache-dir.
  2. Probe B-cam clips via ffprobe, group contiguous spanned takes by PTS and search
     active [head, mid] windows at 50 Hz with strict variance-floor guarding so silent
     gaps never produce false r > 1.0 spikes and EOF-spanning clips still lock cleanly.
  3. Refine every matched clip in parallel at 1000 Hz (1 ms resolution) and compute
     overlap_trim_sec between consecutive spanned chunks.

Requires numpy and scipy: run it with @PYTHON@.

Usage:
  python3 bcam_sync.py \\
    --master /path/to/master_1.mp4 \\
    --master /path/to/master_2.mp4 \\
    --bcam-dir /path/to/AVCHD/BDMV/STREAM \\
    --out /abs/path/sync_map.json
"""
import argparse
import concurrent.futures
import glob
import hashlib
import json
import os
import subprocess
import sys

try:
    import numpy as np
    from scipy.signal import correlate
except ImportError as exc:
    raise SystemExit(
        f"bcam_sync.py requires numpy and scipy ({exc}). "
        "Run it with the Python environment the installer made."
    )


def ffprobe_info(path):
    """Return dict with start_time, duration and stream fps for a media file."""
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=start_time,duration:stream=codec_type,r_frame_rate",
            "-of",
            "json",
            path,
        ],
        text=True, encoding="utf-8",
    )
    data = json.loads(out)
    fmt = data.get("format", {})
    start_time = float(fmt.get("start_time") or 0.0)
    duration = float(fmt.get("duration") or 0.0)
    fps = None
    for st in data.get("streams", []):
        if st.get("codec_type") == "video" and st.get("r_frame_rate"):
            num, _, den = st["r_frame_rate"].partition("/")
            if den and float(den) != 0:
                fps = float(num) / float(den)
                break
    return {"start_time": start_time, "duration": duration, "fps": fps}


def extract_envelope(path, sr_env=50, ss=None, dur=None, smap="0:a:0"):
    """Extract 200-3500 Hz bandpass log-RMS envelope at sr_env Hz via ffmpeg."""
    ar = 2000 if sr_env == 50 else 4000
    if ar % sr_env != 0:
        raise ValueError(f"Audio rate {ar} must be divisible by envelope rate {sr_env}")
    step = ar // sr_env
    cmd = ["ffmpeg", "-v", "error"]
    if ss is not None and ss > 0:
        cmd += ["-ss", f"{ss:.3f}"]
    if dur is not None and dur > 0:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += [
        "-i",
        path,
        "-map",
        smap,
        "-vn",
        "-af",
        "highpass=f=200,lowpass=f=3500",
        "-ac",
        "1",
        "-ar",
        str(ar),
        "-f",
        "f32le",
        "pipe:1",
    ]
    raw = subprocess.check_output(cmd)
    x = np.frombuffer(raw, dtype=np.float32)
    n = (len(x) // step) * step
    if n == 0:
        return np.zeros(0, dtype=np.float64)
    rms = np.sqrt(np.mean(x[:n].reshape(-1, step) ** 2, axis=1) + 1e-12)
    return np.log10(rms + 1e-5).astype(np.float64)


def cached_master_env(path, cache_dir, sr_env=50, max_sec=None, smap="0:a:0"):
    """Load or build cached 50 Hz envelope keyed by (realpath, mtime_ns, size, smap, max_sec)."""
    os.makedirs(cache_dir, exist_ok=True)
    rp = os.path.realpath(path)
    st = os.stat(rp)
    key_str = f"{rp}|{st.st_mtime_ns}|{st.st_size}|{sr_env}|{smap}|{max_sec}"
    digest = hashlib.sha256(key_str.encode("utf-8")).hexdigest()[:24]
    npy_path = os.path.join(cache_dir, f"master_{digest}.npy")
    if os.path.exists(npy_path):
        return np.load(npy_path)
    env = extract_envelope(rp, sr_env=sr_env, dur=max_sec, smap=smap)
    tmp_path = npy_path + f".tmp.{os.getpid()}.npy"
    np.save(tmp_path, env)
    os.replace(tmp_path, npy_path)
    return env


def sliding_ncc(sig, tmpl, sr):
    """Variance-guarded sliding Pearson NCC. Returns (offset_sec, peak_r, z_score) or None."""
    m = len(tmpl)
    if m < 10 or len(sig) < m:
        return None
    t0 = tmpl - np.mean(tmpl)
    t_var = float(np.sum(t0 ** 2))
    if t_var < max(1.0, 0.01 * m):
        return None
    t_norm = np.sqrt(t_var)
    num = correlate(sig, t0, mode="valid", method="fft")
    cs1 = np.concatenate(([0.0], np.cumsum(sig)))
    cs2 = np.concatenate(([0.0], np.cumsum(sig ** 2)))
    s1 = cs1[m:] - cs1[:-m]
    s2 = cs2[m:] - cs2[:-m]
    var_sum = s2 - (s1 ** 2) / m
    valid = var_sum > max(1.0, 0.01 * m)
    if not np.any(valid):
        return None
    r = np.zeros_like(num, dtype=np.float64)
    r[valid] = num[valid] / (np.sqrt(var_sum[valid]) * t_norm)
    r = np.clip(r, -1.0, 1.0)
    idx = int(np.argmax(r))
    rv = r[valid]
    z = (r[idx] - np.mean(rv)) / (np.std(rv) + 1e-8)
    return idx / float(sr), float(r[idx]), float(z)


def group_takes(bcam_paths):
    """Probe B-cam clips and assign take_id using AVCHD/MP4 PTS continuity."""
    infos = []
    prev_end = None
    take_id = -1
    for p in sorted(bcam_paths):
        info = ffprobe_info(p)
        pts_s = info["start_time"]
        pts_e = pts_s + info["duration"]
        if take_id < 0 or pts_s < 5.0 or (prev_end is not None and abs(pts_s - prev_end) >= 2.0):
            take_id += 1
        infos.append({
            "path": os.path.abspath(p),
            "file": os.path.basename(p),
            "take_id": take_id,
            "pts_start_sec": round(pts_s, 4),
            "pts_end_sec": round(pts_e, 4),
            "dur_sec": round(info["duration"], 4),
            "fps": info["fps"],
        })
        prev_end = pts_e
    return infos


def choose_probe_windows(env, sr=50):
    """Return candidate [head, mid] probe windows (offset_sec, len_samples) with variance."""
    dur_s = len(env) / float(sr)
    candidates = []
    if dur_s > 90.0:
        candidates.append((10.0, min(60.0, dur_s - 15.0)))
    if dur_s > 200.0:
        candidates.append((60.0, min(180.0, dur_s - 65.0)))
    if dur_s > 360.0:
        candidates.append((dur_s * 0.45, 120.0))
    if not candidates:
        candidates.append((0.0, max(5.0, dur_s)))
    windows = []
    for off_s, win_s in candidates:
        i0 = int(round(off_s * sr))
        i1 = min(len(env), i0 + int(round(win_s * sr)))
        seg = env[i0:i1]
        if len(seg) >= sr * 4 and np.var(seg) * len(seg) > max(1.0, 0.01 * len(seg)):
            windows.append((off_s, seg))
    if not windows and len(env) >= sr * 4:
        windows.append((0.0, env))
    return windows


def coarse_match_clip(clip_info, master_envs, smap="0:a:0"):
    """Find best master and coarse master_start_sec at 50 Hz."""
    env = extract_envelope(clip_info["path"], sr_env=50, smap=smap)
    windows = choose_probe_windows(env, sr=50)
    best = None
    for m_name, m_env in master_envs.items():
        for off_s, tpl in windows:
            if len(m_env) >= len(tpl):
                res = sliding_ncc(m_env, tpl, sr=50)
                if res and (best is None or res[1] > best["r_50"]):
                    best = {
                        "master": m_name,
                        "master_start_sec": res[0] - off_s,
                        "probe_offset_sec": off_s,
                        "probe_dur_sec": len(tpl) / 50.0,
                        "r_50": res[1],
                        "z_50": res[2],
                    }
        # Also test shorter master wrapped inside longer B-cam clip
        if len(env) > len(m_env) and len(m_env) >= 50 * 10:
            res = sliding_ncc(env, m_env, sr=50)
            if res and (best is None or res[1] > best["r_50"]):
                best = {
                    "master": m_name,
                    "master_start_sec": -res[0],
                    "probe_offset_sec": res[0],
                    "probe_dur_sec": len(m_env) / 50.0,
                    "r_50": res[1],
                    "z_50": res[2],
                }
    return best


def refine_1000hz(clip_info, coarse, master_paths, master_durs, smap="0:a:0", search_pad_sec=6.0):
    """Refine coarse match at 1000 Hz (1 ms) using a local active window."""
    if not coarse:
        return {**clip_info, "matched": False}
    m_name = coarse["master"]
    m_path = master_paths[m_name]
    m_dur = master_durs[m_name]
    est_start = coarse["master_start_sec"]

    # Pick a 40s window guaranteed to overlap both clip and master
    if est_start >= 0:
        clip_win_s = min(coarse["probe_offset_sec"], max(0.0, m_dur - est_start - 15.0))
        clip_win_s = max(0.0, min(clip_win_s, max(0.0, clip_info["dur_sec"] - 15.0)))
        win_len = min(45.0, clip_info["dur_sec"] - clip_win_s, m_dur - (est_start + clip_win_s))
    else:
        clip_win_s = max(0.0, -est_start)
        win_len = min(45.0, clip_info["dur_sec"] - clip_win_s, m_dur)

    if win_len < 5.0:
        return {
            **clip_info,
            "matched": True,
            "master": m_name,
            "master_start_sec": round(est_start, 4),
            "r": round(coarse["r_50"], 4),
            "z": round(coarse["z_50"], 2),
            "precision_hz": 50,
        }

    b_env = extract_envelope(clip_info["path"], sr_env=1000, ss=clip_win_s, dur=win_len, smap=smap)
    m_center = est_start + clip_win_s
    m_ss = max(0.0, m_center - search_pad_sec)
    m_dur_win = min(m_dur - m_ss, win_len + 2.0 * search_pad_sec)
    m_env = extract_envelope(m_path, sr_env=1000, ss=m_ss, dur=m_dur_win, smap=smap)

    res = sliding_ncc(m_env, b_env, sr=1000)
    if not res:
        return {
            **clip_info,
            "matched": True,
            "master": m_name,
            "master_start_sec": round(est_start, 4),
            "r": round(coarse["r_50"], 4),
            "z": round(coarse["z_50"], 2),
            "precision_hz": 50,
        }
    refined_start = (m_ss + res[0]) - clip_win_s
    return {
        **clip_info,
        "matched": True,
        "master": m_name,
        "master_start_sec": round(refined_start, 4),
        "r": round(res[1], 4),
        "z": round(res[2], 2),
        "precision_hz": 1000,
    }


def compute_overlap_trims(results):
    """Annotate overlap_trim_sec between consecutive clips of the same take & master."""
    by_key = {}
    for entry in results:
        if entry.get("matched"):
            by_key.setdefault((entry["take_id"], entry["master"]), []).append(entry)
    for entries in by_key.values():
        entries.sort(key=lambda e: e["master_start_sec"])
        for i in range(len(entries) - 1):
            cur, nxt = entries[i], entries[i + 1]
            cur_end = cur["master_start_sec"] + cur["dur_sec"]
            overlap = cur_end - nxt["master_start_sec"]
            cur["overlap_trim_sec"] = round(overlap, 4) if overlap > 0 else 0.0
        entries[-1]["overlap_trim_sec"] = 0.0


def main():
    ap = argparse.ArgumentParser(description="Multi-cam AVCHD/MP4 audio-envelope sync via sliding Pearson NCC.")
    ap.add_argument("--master", action="append", required=True, help="Master audio/video path (repeatable)")
    ap.add_argument("--bcam-dir", help="Directory containing B-cam clips (*.MTS, *.MP4, *.MOV)")
    ap.add_argument("--bcam", action="append", default=[], help="Explicit B-cam clip path (repeatable)")
    ap.add_argument("--out", required=True, help="Output sync_map.json absolute path")
    ap.add_argument("--cache-dir", default=os.path.expanduser("~/.resolving-door/cache/bcam_sync"), help="Directory for cached 50 Hz master .npy files")
    ap.add_argument("--smap", default="0:a:0", help="ffmpeg audio stream selector (default 0:a:0)")
    ap.add_argument("--master-max-sec", type=float, default=None, help="Optional cap on master probe duration (sec)")
    ap.add_argument("--workers", type=int, default=6, help="Parallel threads for 1000 Hz refinement")
    args = ap.parse_args()

    bcam_paths = list(args.bcam)
    if args.bcam_dir:
        for ext in ("*.MTS", "*.mts", "*.MP4", "*.mp4", "*.MOV", "*.mov"):
            bcam_paths.extend(glob.glob(os.path.join(args.bcam_dir, ext)))
    bcam_paths = sorted(set(os.path.abspath(p) for p in bcam_paths))
    if not bcam_paths:
        raise SystemExit("No B-cam clips found.")

    master_paths = {}
    master_durs = {}
    master_envs = {}
    for mp in args.master:
        ap_path = os.path.abspath(mp)
        name = os.path.basename(ap_path)
        master_paths[name] = ap_path
        master_durs[name] = ffprobe_info(ap_path)["duration"]
        master_envs[name] = cached_master_env(ap_path, args.cache_dir, sr_env=50, max_sec=args.master_max_sec, smap=args.smap)
        print(f"Master cached [50 Hz]: {name} ({len(master_envs[name])/50.0:.1f}s)", file=sys.stderr)

    takes = group_takes(bcam_paths)
    coarse_map = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(coarse_match_clip, c, master_envs, args.smap): c["file"] for c in takes}
        for fut in concurrent.futures.as_completed(futs):
            fn = futs[fut]
            coarse_map[fn] = fut.result()

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {
            ex.submit(refine_1000hz, c, coarse_map.get(c["file"]), master_paths, master_durs, args.smap): c
            for c in takes
        }
        for fut in concurrent.futures.as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda e: e["file"])
    compute_overlap_trims(results)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    for e in results:
        if e.get("matched"):
            print(
                f"{e['file']:14s} take={e['take_id']} -> {e['master']} @ {e['master_start_sec']:9.3f}s "
                f"(dur={e['dur_sec']:6.2f}s, r={e['r']:.4f}, z={e['z']:5.2f}, trim={e.get('overlap_trim_sec', 0.0):.3f}s, {e['precision_hz']}Hz)"
            )
        else:
            print(f"{e['file']:14s} take={e['take_id']} -> NO MATCH")


if __name__ == "__main__":
    main()
