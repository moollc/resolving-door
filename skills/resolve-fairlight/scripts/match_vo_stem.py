#!/usr/bin/env python3
"""
match_vo_stem.py - 4-step Real-Stem Isolation + Speaker Match VO pipeline.

Reuses a real recording of a recurring line instead of a synthetic voice:
1. Extracts >= 5.0s window from a prior real broadcast clip (satisfies ElevenLabs 4.6s minimum).
2. Runs ElevenLabs Creative Flows voice-isolator + vocal-body restoration (or --local-only FFmpeg fallback).
3. Produces both a clean isolated stem (_Iso_48k24.wav) and a speaker-matched baritone/warmth variant
   (_Matched_48k24.wav) normalized to broadcast loudness (-18.5 LUFS / -2 dBTP, 48 kHz 24-bit mono PCM).
4. Saves into a dedicated project VO folder, optionally imports into a Resolve Media Pool bin and
   stacks audition lanes on the open timeline and previews them (on a Mac in QuickTime Player, never iTunes/Music).
"""

import argparse
import os
import subprocess
import sys
import tempfile


def run_cmd(cmd, check=True):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=check)


def main():
    ap = argparse.ArgumentParser(description="Isolate and speaker-match a real human VO stem for DaVinci Resolve")
    ap.add_argument("--source", required=True, help="Source broadcast video/audio file containing the line")
    ap.add_argument("--start", type=float, required=True, help="Start time in seconds for extraction window")
    ap.add_argument("--duration", type=float, default=5.05, help="Extraction duration in seconds (min 5.0s for ElevenLabs)")
    ap.add_argument("--trim-start", type=float, default=0.0, help="Additional trim offset (s) after isolation before speech starts")
    ap.add_argument("--out-dir", required=True, help="Dedicated output folder on project drive (e.g. .../BrandLine_VO)")
    ap.add_argument("--name", required=True, help="Output base name (e.g. Brand_VO)")
    ap.add_argument("--pitch-ratio", type=float, default=0.955, help="Pitch ratio for speaker match (default 0.955 = ~-0.8 semitones)")
    ap.add_argument("--lufs", type=float, default=-18.5, help="Target integrated LUFS (default -18.5)")
    ap.add_argument("--local-only", action="store_true", help="Use zero-credit local FFmpeg isolation instead of ElevenLabs")
    ap.add_argument("--resolve-bin", help="Optional Resolve Media Pool bin name under Master to import both WAVs into")
    ap.add_argument("--audition-frame", type=int, help="Optional timeline frame to stack audition tracks on open Resolve timeline")
    ap.add_argument("--preview", action="store_true", help="Open outputs in QuickTime Player (never iTunes)")
    ap.add_argument("--allow-upload", action="store_true", help="Confirm permission for external processing")
    args = ap.parse_args()
    if not args.local_only and not args.allow_upload:
        ap.error("use --local-only or confirm external processing with --allow-upload")

    if os.path.basename(args.name) != args.name or not args.name:
        ap.error('give a filename without a path')
    if any(os.path.exists(os.path.join(args.out_dir, args.name + suffix)) for suffix in ('_Iso_48k24.wav', '_Matched_48k24.wav')):
        sys.exit('STOP: use a new output name')
    if not os.path.exists(args.source):
        sys.exit(f"STOP: Source file not found: {args.source}")

    dur = max(5.05, args.duration) if not args.local_only else args.duration
    os.makedirs(args.out_dir, exist_ok=True)
    iso_script = os.environ.get('RESOLVING_DOOR_ISOLATOR')
    if not args.local_only and not (iso_script and os.path.isfile(iso_script)):
        sys.exit('STOP: set RESOLVING_DOOR_ISOLATOR to the approved voice isolation script or use --local-only')

    with tempfile.TemporaryDirectory(prefix="match_vo_stem_") as tmp:
        in_dir = os.path.join(tmp, "in")
        iso_dir = os.path.join(tmp, "iso")
        os.makedirs(in_dir, exist_ok=True)
        os.makedirs(iso_dir, exist_ok=True)

        clip_mov = os.path.join(in_dir, "stem_window.mov")
        # Extract video+audio (or black video if audio-only source) as .mov for voice_iso_warmth.py
        res = run_cmd([
            "ffmpeg", "-y", "-ss", f"{args.start:.3f}", "-t", f"{dur:.3f}", "-i", args.source,
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "pcm_s24le", "-ar", "48000", clip_mov,
        ], check=False)
        if res.returncode != 0 or not os.path.exists(clip_mov):
            # Audio-only source fallback: wrap with dummy color video
            run_cmd([
                "ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=black:s=320x180:d={dur:.3f}",
                "-ss", f"{args.start:.3f}", "-t", f"{dur:.3f}", "-i", args.source,
                "-shortest", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "pcm_s24le", "-ar", "48000", clip_mov,
            ])

        mode = "local" if args.local_only else "elevenlabs"
        print(f"[ISO] {mode} processing ({dur:.2f}s window)...", flush=True)
        if args.local_only:
            run_cmd(["ffmpeg", "-v", "error", "-i", clip_mov, "-vn", "-af", "highpass=f=80,lowpass=f=10000,afftdn", "-c:a", "pcm_s24le", os.path.join(iso_dir, "local.mov")])
        else:
            subprocess.run([sys.executable, iso_script, "--input-dir", in_dir, "--output-dir", iso_dir, "--mode", mode], check=True)

        iso_files = [os.path.join(iso_dir, f) for f in os.listdir(iso_dir) if f.endswith((".mp4", ".mov"))]
        if not iso_files:
            sys.exit("STOP: No isolated output produced by voice_iso_warmth.py")
        iso_media = iso_files[0]

        iso_wav = os.path.join(args.out_dir, f"{args.name}_Iso_48k24.wav")
        matched_wav = os.path.join(args.out_dir, f"{args.name}_Matched_48k24.wav")

        trim_args = ["-ss", f"{args.trim_start:.3f}"] if args.trim_start > 0 else []
        sil_af = (
            "silenceremove=start_periods=1:start_threshold=-45dB:detection=peak,"
            "areverse,silenceremove=start_periods=1:start_threshold=-45dB:detection=peak,areverse,"
            f"loudnorm=I={args.lufs}:TP=-2:LRA=7"
        )
        run_cmd(["ffmpeg", "-y"] + trim_args + ["-i", iso_media, "-vn", "-af", sil_af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s24le", iso_wav])

        tempo = 1.0 / args.pitch_ratio
        match_af = (
            f"asetrate=48000*{args.pitch_ratio:.5f},aresample=48000,atempo={tempo:.5f},"
            "equalizer=f=135:t=q:w=1.2:g=3.0,"
            "equalizer=f=280:t=q:w=1.2:g=1.5,"
            "equalizer=f=3200:t=q:w=1.5:g=-1.5,"
            f"loudnorm=I={args.lufs}:TP=-2:LRA=7"
        )
        run_cmd(["ffmpeg", "-y", "-i", iso_wav, "-af", match_af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s24le", matched_wav])

    print(f"[OUT] Clean isolated:  {iso_wav}")
    print(f"[OUT] Speaker matched: {matched_wav}")

    if args.resolve_bin:
        sys.path.append("/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules")
        import DaVinciResolveScript as dvr

        resolve = dvr.scriptapp("Resolve")
        if resolve:
            pm = resolve.GetProjectManager()
            proj = pm.GetCurrentProject()
            mp = proj.GetMediaPool()
            root = mp.GetRootFolder()
            target_bin = None
            for sub in (root.GetSubFolderList() or []):
                if sub.GetName() == args.resolve_bin:
                    target_bin = sub
                    break
            if not target_bin:
                target_bin = mp.AddSubFolder(root, args.resolve_bin)
            mp.SetCurrentFolder(target_bin)
            mp.ImportMedia([iso_wav, matched_wav])
            print(f"[RESOLVE] Imported both WAVs into bin 'Master / {args.resolve_bin}'")

            if args.audition_frame is not None:
                tl = proj.GetCurrentTimeline()
                clips = {c.GetName(): c for c in (target_bin.GetClipList() or [])}
                for fn, enabled in [(os.path.basename(matched_wav), True), (os.path.basename(iso_wav), False)]:
                    if fn in clips:
                        tl.AddTrack("audio", "mono")
                        tr = tl.GetTrackCount("audio")
                        tl.SetTrackName("audio", tr, f"VO · {os.path.splitext(fn)[0]}")
                        dur_f = int(clips[fn].GetClipProperty("Frames") or 39)
                        res = mp.AppendToTimeline([{
                            "mediaPoolItem": clips[fn],
                            "startFrame": 0,
                            "endFrame": dur_f - 1,
                            "mediaType": 2,
                            "trackIndex": tr,
                            "recordFrame": args.audition_frame,
                        }])
                        if res:
                            res[0].SetClipEnabled(enabled)
                            print(f"[RESOLVE] Placed {fn} on A{tr} @{args.audition_frame} enabled={enabled}")
            pm.SaveProject()

    if args.preview:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "resolve-core", "scripts"))
        from show_file import show_file
        for wav in (matched_wav, iso_wav):
            show_file(wav, mac_app="QuickTime Player")


if __name__ == "__main__":
    main()
