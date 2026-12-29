#!/usr/bin/env python3
"""
resize_preflight.py - Pre-export visual & structural gate for resized/adapted DaVinci Resolve timelines.

Catches the exact failures BEFORE any render or handoff:
1. Black edge bands / letterboxing on live-action shots (border-luma check via ffmpeg cropdetect).
2. Broken `.mov`/`.mp4`-hosted Fusion `TextPlus` hacks (flags any enabled .mov/.mp4 clip carrying a TextPlus node).
3. Unintended clip-timing drift vs a reference timeline (`--compare-to <ref_timeline>`).
4. Builds a Homebrew-safe visual QA contact sheet (full-width + phone-preview scale) explicitly sampling
   live-action shots AND settled end-card frames so the agent inspects real output with read_file.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile

sys.path.append("/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules")
import DaVinciResolveScript as dvr


def frame_to_tc(frame, start_frame, fps_int=24):
    rel = max(0, int(frame) - int(start_frame))
    s, f = divmod(rel, fps_int)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{1 + h:02d}:{m:02d}:{s:02d}:{f:02d}"


def check_black_borders(png_path, expected_w, expected_h, tol=8):
    """Run ffmpeg cropdetect on a single still; return (has_black_bars, detected_crop_str)."""
    out = subprocess.check_output(
        ["ffmpeg", "-i", png_path, "-vf", "cropdetect=limit=18:round=2:reset=0", "-f", "null", "-"],
        stderr=subprocess.STDOUT,
    ).decode("utf-8", errors="ignore")
    crops = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", out)
    if not crops:
        return False, "none"
    cw, ch, cx, cy = [int(x) for x in crops[-1]]
    if (expected_w - cw) > tol or (expected_h - ch) > tol:
        return True, f"{cw}x{ch}+{cx}+{cy} (expected {expected_w}x{expected_h})"
    return False, f"{cw}x{ch}"


def main():
    ap = argparse.ArgumentParser(description="Pre-export visual and structural preflight for resized Resolve timelines")
    ap.add_argument("--timeline", required=True, help="Exact open timeline name")
    ap.add_argument("--compare-to", help="Optional reference timeline name to check 1-to-1 edit timing parity")
    ap.add_argument("--picture-track", type=int, default=1, help="Primary live-action picture track (default 1)")
    ap.add_argument("--out-sheet", default=os.path.join("/tmp" if os.name == "posix" else tempfile.gettempdir(), "resolve-preflight", "preflight_sheet.jpg"), help="Output contact sheet JPG")
    ap.add_argument("--max-samples", type=int, default=10, help="Max still frames to sample (default 10)")
    args = ap.parse_args()

    resolve = dvr.scriptapp("Resolve")
    if not resolve:
        sys.exit("STOP: Could not connect to DaVinci Resolve")
    pm = resolve.GetProjectManager()
    proj = pm.GetCurrentProject()
    tl = proj.GetCurrentTimeline()
    if not tl or tl.GetName() != args.timeline:
        sys.exit(f"STOP: Open timeline is '{tl.GetName() if tl else None}', expected '{args.timeline}'")

    w = int(tl.GetSetting("timelineResolutionWidth"))
    h = int(tl.GetSetting("timelineResolutionHeight"))
    start_f = tl.GetStartFrame()
    end_f = tl.GetEndFrame()
    fps_int = int(round(float(tl.GetSetting("timelineFrameRate") or 24)))
    print(f"[PREFLIGHT] Timeline: {tl.GetName()} ({w}x{h}, {fps_int}fps, [{start_f}-{end_f}])")

    failures = []
    warnings = []

    # 1. Scan all video tracks for illegal .mov/.mp4-hosted Fusion TextPlus hacks
    v_count = tl.GetTrackCount("video")
    for tr in range(1, v_count + 1):
        for it in (tl.GetItemListInTrack("video", tr) or []):
            if not it.GetClipEnabled():
                continue
            name = it.GetName() or ""
            if name.lower().endswith((".mov", ".mp4")) and it.GetFusionCompCount() > 0:
                comp = it.GetFusionCompByIndex(1)
                if comp:
                    for _, tool in (comp.GetToolList() or {}).items():
                        if getattr(tool, "ID", "") == "TextPlus":
                            failures.append(
                                f"V{tr} '{name}' [{it.GetStart()}-{it.GetEnd()}] is a video file hosting a TextPlus Fusion node (use native Text+ title instead)"
                            )

    # 2. Optional 1-to-1 timing parity check vs reference timeline
    if args.compare_to:
        ref_tl = None
        for i in range(1, proj.GetTimelineCount() + 1):
            cand = proj.GetTimelineByIndex(i)
            if cand.GetName() == args.compare_to:
                ref_tl = cand
                break
        if not ref_tl:
            warnings.append(f"Reference timeline '{args.compare_to}' not found")
        else:
            ref_dur = ref_tl.GetEndFrame() - ref_tl.GetStartFrame()
            cur_dur = end_f - start_f
            if abs(ref_dur - cur_dur) > 2:
                failures.append(f"Duration drift vs '{args.compare_to}': {cur_dur}f vs {ref_dur}f")
            ref_v = ref_tl.GetItemListInTrack("video", args.picture_track) or []
            cur_v = tl.GetItemListInTrack("video", args.picture_track) or []
            if len(ref_v) != len(cur_v):
                warnings.append(f"V{args.picture_track} clip count differs vs '{args.compare_to}': {len(cur_v)} vs {len(ref_v)}")
            else:
                for idx, (r_it, c_it) in enumerate(zip(ref_v, cur_v)):
                    r_rel = r_it.GetStart() - ref_tl.GetStartFrame()
                    c_rel = c_it.GetStart() - start_f
                    if abs(r_rel - c_rel) > 1 or abs((r_it.GetEnd() - r_it.GetStart()) - (c_it.GetEnd() - c_it.GetStart())) > 1:
                        failures.append(
                            f"V{args.picture_track}[{idx}] timing drift vs '{args.compare_to}': "
                            f"cur rel={c_rel} dur={c_it.GetEnd()-c_it.GetStart()} vs ref rel={r_rel} dur={r_it.GetEnd()-r_it.GetStart()}"
                        )

    # 3. Sample stills across picture track + settled end frame and check for black borders
    out_dir = os.path.dirname(os.path.abspath(args.out_sheet))
    os.makedirs(out_dir, exist_ok=True)
    pic_items = [it for it in (tl.GetItemListInTrack("video", args.picture_track) or []) if it.GetClipEnabled()]

    sample_frames = []
    for it in pic_items[: max(1, args.max_samples - 1)]:
        mid = it.GetStart() + (it.GetEnd() - it.GetStart()) // 2
        sample_frames.append(("pic", mid))
    # Always explicitly include settled end frame (end - 18f)
    sample_frames.append(("end", max(start_f, end_f - 18)))

    orig_tc = tl.GetCurrentTimecode()
    pngs = []
    for idx, (kind, fr) in enumerate(sample_frames):
        tc = frame_to_tc(fr, start_f, fps_int)
        tl.SetCurrentTimecode(tc)
        p = os.path.join(out_dir, f"_pf_{idx:02d}_{kind}_{fr}.png")
        proj.ExportCurrentFrameAsStill(p)
        if os.path.exists(p):
            pngs.append(p)
            if kind == "pic":
                bad, detail = check_black_borders(p, w, h)
                if bad:
                    failures.append(f"Black border/letterbox detected at frame {fr} ({tc}): {detail}")
    tl.SetCurrentTimecode(orig_tc)

    if pngs:
        cmd = ["ffmpeg", "-y"]
        for p in pngs:
            cmd += ["-i", p]
        cmd += ["-filter_complex", f"hstack=inputs={len(pngs)},scale=1800:-1", args.out_sheet]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        print(f"[QA] Preflight contact sheet: {args.out_sheet} ({len(pngs)} frames)")

    for warn in warnings:
        print(f"[WARN] {warn}")
    if failures:
        print("[CHECK FAILED] Preflight found blocking issues:")
        for fail in failures:
            print(f"  - {fail}")
        sys.exit(1)

    print("[PASS] Preflight checks passed. Visually inspect the contact sheet before exporting.")


if __name__ == "__main__":
    main()
