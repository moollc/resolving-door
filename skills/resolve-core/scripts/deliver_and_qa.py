#!/usr/bin/env python3
"""
deliver_and_qa.py - One-command guarded DaVinci Resolve export, sequential Drive upload,
old-file rotation, ffprobe audit and Homebrew-safe visual QA contact sheet.

Fixes recurring failure modes:
- Always uses hyphenated filenames (rejects underscores unless --allow-underscores).
- Always uploads lightweight H.264 .mp4 sequentially as each clip finishes BEFORE any ProRes.
- Moves superseded outputs beside the originals using unique backup names.
- Never relies on audio tracks to detect short spans (uses explicit --spans JSON or --picture-track + --endcard-track).
- Parses `ffprobe` first video stream line cleanly (`.splitlines()[0]`).
- Builds Homebrew-safe visual QA contact sheets (no `drawtext`) explicitly sampling live-action,
  dissolve/transition and settled end-card frames (`dur - 1.0s`) from the actual rendered `.mp4`s.
- Opens finished delivery folder (and QuickTime Player for single-file audio/video, never iTunes).
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.append("/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import DaVinciResolveScript as dvr
from show_file import show_file  # noqa: E402


def ffprobe_info(path):
    dur = float(
        subprocess.check_output(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                path,
            ]
        ).decode().strip().splitlines()[0]
    )
    res = (
        subprocess.check_output(
            [
                "ffprobe", "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=width,height",
                "-of", "csv=s=x:p=0",
                path,
            ]
        ).decode().strip().splitlines()[0]
    )
    astreams = (
        subprocess.check_output(
            [
                "ffprobe", "-v", "error",
                "-select_streams", "a",
                "-show_entries", "stream=codec_type",
                "-of", "csv=p=0",
                path,
            ]
        ).decode().strip().splitlines()
    )
    return {
        "duration_s": dur,
        "resolution": res,
        "audio_streams": len([a for a in astreams if a.strip()]),
        "size_mb": os.path.getsize(path) / (1024 * 1024),
    }


def rotate_old_file(dst_path):
    if not os.path.exists(dst_path):
        return
    import uuid
    os.rename(dst_path, f"{dst_path}.old-{uuid.uuid4().hex}")


def auto_detect_short_spans(tl, picture_track, endcard_track, names=None):
    """Build zero-black-tail MarkIn..MarkOut (inclusive) from picture + endcard video tracks."""
    pic_items = sorted(tl.GetItemListInTrack("video", picture_track) or [], key=lambda x: x.GetStart())
    end_items = sorted(tl.GetItemListInTrack("video", endcard_track) or [], key=lambda x: x.GetStart())
    if not end_items:
        raise RuntimeError(f"No items found on endcard track V{endcard_track}")
    if names and len(names) != len(end_items):
        raise RuntimeError(f"Expected {len(names)} endcards on V{endcard_track}, found {len(end_items)}")

    spans = []
    prev_end = tl.GetStartFrame()
    for idx, ec in enumerate(end_items):
        ec_start, ec_end = ec.GetStart(), ec.GetEnd()
        # Find earliest picture item belonging to this short (>= prev_end and < ec_start)
        seg_pics = [p for p in pic_items if p.GetStart() >= prev_end and p.GetStart() < ec_start]
        if not seg_pics:
            raise RuntimeError(f"No picture clip found before endcard {idx} [{ec_start}-{ec_end}] on V{picture_track}")
        mark_in = seg_pics[0].GetStart()
        mark_out = ec_end - 1  # Resolve MarkOut is inclusive
        label = names[idx] if names else f"Short-{idx+1:02d}"
        spans.append({"name": label, "mark_in": mark_in, "mark_out": mark_out})
        prev_end = ec_end
    return spans


def build_qa_strip(mp4_path, dur, out_strip, tmp_dir, tag):
    ts_list = [min(1.5, dur * 0.25), max(0.1, dur - 2.6), max(0.1, dur - 1.0)]
    pngs = []
    for i, ts in enumerate(ts_list):
        p = os.path.join(tmp_dir, f"{tag}_{i}.png")
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", mp4_path, "-frames:v", "1", p],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )
        pngs.append(p)
    subprocess.run(
        ["ffmpeg", "-y", "-i", pngs[0], "-i", pngs[1], "-i", pngs[2],
         "-filter_complex", "hstack=inputs=3,scale=900:-1", out_strip],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )
    return out_strip


def main():
    ap = argparse.ArgumentParser(description="Guarded Resolve export + sequential Drive upload + visual QA")
    ap.add_argument("--timeline", required=True, help="Exact open timeline name")
    ap.add_argument("--delivery-dir", required=True, help="Target delivery folder (e.g. Google Drive folder)")
    stage = os.path.join("/tmp" if os.name == "posix" else tempfile.gettempdir(), "resolve-deliver-stage")
    ap.add_argument("--stage-dir", default=stage, help="Local render staging folder")
    ap.add_argument("--width", type=int, required=True, help="Target export width (e.g. 1920 or 1080)")
    ap.add_argument("--height", type=int, required=True, help="Target export height (e.g. 1080, 1440, 1920)")
    ap.add_argument("--fps", default="23.976", help="Export frame rate (default 23.976)")
    ap.add_argument("--full-name", help="Single full-timeline export basename (hyphenated, no extension)")
    ap.add_argument("--spans-json", help="JSON file with list of {name, mark_in, mark_out} for multi-short export")
    ap.add_argument("--picture-track", type=int, help="Auto-detect short starts from this video track (e.g. 1)")
    ap.add_argument("--endcard-track", type=int, help="Auto-detect short ends from this video track (e.g. 3)")
    ap.add_argument("--names", help="Comma-separated short names when using --picture-track/--endcard-track")
    ap.add_argument("--name-prefix", default="Short-", help="Prefix for multi-short basenames")
    ap.add_argument("--name-suffix", default="", help="Suffix for multi-short basenames (e.g. -1080x1920)")
    ap.add_argument("--qa-sheet", default=os.path.join(stage, "qa_verified.jpg"), help="Output visual QA sheet path")
    ap.add_argument("--allow-underscores", action="store_true", help="Allow underscores in output filenames")
    ap.add_argument("--no-open", action="store_true", help="Do not open Finder/QuickTime on completion")
    ap.add_argument("--dry-run", action="store_true", help="Print resolved export plan and exit without rendering")
    args = ap.parse_args()

    resolve = dvr.scriptapp("Resolve")
    if not resolve:
        sys.exit("STOP: Could not connect to DaVinci Resolve")
    pm = resolve.GetProjectManager()
    proj = pm.GetCurrentProject()
    tl = proj.GetCurrentTimeline()
    if not tl or tl.GetName() != args.timeline:
        sys.exit(f"STOP: Open timeline is '{tl.GetName() if tl else None}', expected '{args.timeline}'")

    jobs = []
    if args.full_name:
        jobs.append({"base": args.full_name, "all_frames": True, "mark_in": None, "mark_out": None})
    elif args.spans_json:
        with open(args.spans_json, encoding="utf-8") as f:
            for row in json.load(f):
                base = f"{args.name_prefix}{row['name']}{args.name_suffix}"
                jobs.append({"base": base, "all_frames": False, "mark_in": int(row["mark_in"]), "mark_out": int(row["mark_out"])})
    elif args.picture_track and args.endcard_track:
        names = [x.strip() for x in args.names.split(",")] if args.names else None
        for row in auto_detect_short_spans(tl, args.picture_track, args.endcard_track, names):
            base = f"{args.name_prefix}{row['name']}{args.name_suffix}"
            jobs.append({"base": base, "all_frames": False, "mark_in": row["mark_in"], "mark_out": row["mark_out"]})
    else:
        sys.exit("STOP: Provide --full-name, --spans-json, or both --picture-track and --endcard-track")

    if not jobs or len({j["base"].casefold() for j in jobs}) != len(jobs):
        sys.exit("STOP: specify distinct output names")
    if os.path.realpath(args.delivery_dir) == os.path.realpath(args.stage_dir):
        sys.exit("STOP: use separate staging and delivery folders")
    for j in jobs:
        if not j["base"] or os.path.basename(j["base"]) != j["base"] or j["base"] in (".", ".."):
            sys.exit("STOP: expected a filename without a directory")
        if not args.allow_underscores and "_" in j["base"]:
            sys.exit(f"STOP: Filename '{j['base']}' contains underscore (use hyphens or pass --allow-underscores)")

    print(f"Timeline: {tl.GetName()} -> {args.width}x{args.height} @ {args.fps} fps")
    print(f"Delivery: {args.delivery_dir}")
    for j in jobs:
        rng = "ALL" if j["all_frames"] else f"{j['mark_in']}-{j['mark_out']}"
        print(f"  - {j['base']}.mp4 [{rng}]")
    if args.dry_run:
        print("DRY RUN complete. No renders started.")
        return

    os.makedirs(args.stage_dir, exist_ok=True)
    os.makedirs(args.delivery_dir, exist_ok=True)
    qa_tmp = tempfile.mkdtemp(prefix="qa-", dir=args.stage_dir)

    original_page = resolve.GetCurrentPage()
    submitted = []
    if proj.IsRenderingInProgress():
        sys.exit("STOP: a render is already in progress")
    if not proj.SetCurrentRenderFormatAndCodec("mp4", "H264"):
        sys.exit("STOP: H.264 is unavailable")
    pm.SaveProject()

    expected_res = f"{args.width}x{args.height}"
    strips = []
    report = []

    for idx, j in enumerate(jobs):
        base = j["base"]
        local_mp4 = os.path.join(args.stage_dir, f"{base}.mp4")
        rotate_old_file(local_mp4)
        if not proj.GetCurrentTimeline() or proj.GetCurrentTimeline().GetName() != args.timeline:
            sys.exit("STOP: the open timeline changed")
        settings = {
            "SelectAllFrames": j["all_frames"],
            "TargetDir": args.stage_dir,
            "CustomName": base,
            "FormatWidth": args.width,
            "FormatHeight": args.height,
            "FrameRate": str(args.fps),
            "VideoQuality": 0,
            "AudioCodec": "aac",
            "AudioBitDepth": 24,
            "AudioSampleRate": 48000,
            "ExportVideo": True,
            "ExportAudio": True,
        }
        if not j["all_frames"]:
            settings["MarkIn"] = j["mark_in"]
            settings["MarkOut"] = j["mark_out"]

        if not proj.SetRenderSettings(settings):
            sys.exit("STOP: render settings rejected")
        job_id = proj.AddRenderJob()
        if not job_id:
            sys.exit(f"STOP: AddRenderJob failed for {base}")
        print(f"[EXPORT] {idx+1}/{len(jobs)} {base}.mp4 ...", flush=True)
        submitted.append(job_id)
        if not proj.StartRendering([job_id]):
            sys.exit("STOP: render did not start")
        while proj.IsRenderingInProgress():
            time.sleep(0.5)
        st = proj.GetRenderJobStatus(job_id)
        if st.get("JobStatus") != "Complete" or not os.path.exists(local_mp4):
            sys.exit(f"STOP: Render failed for {base}: {st}")

        info = ffprobe_info(local_mp4)
        print(f"[VERIFY] {base}.mp4 -> {info['resolution']}, {info['duration_s']:.2f}s, {info['size_mb']:.1f} MB, audio={info['audio_streams']}", flush=True)
        if info["resolution"] != expected_res:
            sys.exit(f"STOP: Resolution mismatch for {base}: got {info['resolution']}, expected {expected_res}")
        if info["audio_streams"] < 1:
            sys.exit(f"STOP: Missing audio stream in {base}.mp4")

        drive_mp4 = os.path.join(args.delivery_dir, f"{base}.mp4")
        rotate_old_file(drive_mp4)
        shutil.copy2(local_mp4, drive_mp4)
        print(f"[UPLOAD] {drive_mp4}", flush=True)

        strip_path = os.path.join(qa_tmp, f"{idx:02d}_{base}_strip.jpg")
        build_qa_strip(drive_mp4, info["duration_s"], strip_path, qa_tmp, f"{idx:02d}")
        strips.append(strip_path)
        report.append({"file": drive_mp4, **info})

    os.makedirs(os.path.dirname(os.path.abspath(args.qa_sheet)), exist_ok=True)
    rotate_old_file(args.qa_sheet)
    if len(strips) == 1:
        shutil.copy2(strips[0], args.qa_sheet)
    else:
        cmd = ["ffmpeg", "-y"]
        for s in strips:
            cmd += ["-i", s]
        cmd += ["-filter_complex", f"vstack=inputs={len(strips)}", args.qa_sheet]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    for job_id in submitted:
        proj.DeleteRenderJob(job_id)
    if original_page and resolve.GetCurrentPage() != original_page:
        resolve.OpenPage(original_page)
    pm.SaveProject()

    print(f"[QA] Visual contact sheet: {args.qa_sheet}")
    if not args.no_open:
        show_file(args.delivery_dir)
        if len(report) == 1:
            show_file(report[0]["file"], mac_app="QuickTime Player")

    print(f"[DONE] Delivered {len(report)} MP4(s). Review the contact sheet and play the exports before approval.")


if __name__ == "__main__":
    result = "failed"
    try:
        main()
        result = "passed"
    finally:
        if os.environ.get("SPEAK") == "1" and sys.platform == "darwin":
            try:
                subprocess.Popen(["say", f"Delivery finished, {result}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                pass
