#!/usr/bin/env python3
"""Gate for AI re-renders of an approved clip. It catches doubled audio, sound the model
invented past the original end and picture that no longer fits the sound.

Usage: rerender_gate.py ORIGINAL.mp4 NEW.mp4 OUT.mp4

Runs these in order and prints PASS/FAIL for each:
 1. Duration: trims NEW to ORIGINAL's duration (never ask the model for a longer clip than needed
    and never keep the tail it invented).
 2. Audio: drops NEW's generated soundtrack and lays ORIGINAL's soundtrack (the approved performance).
 3. Sync: motion-energy cross-correlation between ORIGINAL and NEW video. Best lag must be 0 +-1 frame
    and correlation >= 0.6, otherwise the original audio will not fit the new picture (do not ship).
 4. Prints stills-only reminder: review audio by listening, this script does not judge sound quality.
Run with:  uvx --with numpy python rerender_gate.py ...
"""
import subprocess, sys, json
import numpy as np

def probe(path):
    j = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_type,codec_name,r_frame_rate',
                                   '-of', 'json', path], capture_output=True, text=True, encoding='utf-8').stdout)
    streams = j['streams']
    dur = float(j['format']['duration'])
    has_audio = any(s['codec_type'] == 'audio' for s in streams)
    return dur, has_audio

def energy(path, n):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-i', path, '-vf', 'fps=24,scale=64:36,format=gray', '-frames:v', str(n),
                          '-f', 'rawvideo', '-'], capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, 36 * 64).astype(np.float32)
    return np.abs(np.diff(fr, axis=0)).mean(axis=1)

def main(orig, new, out):
    od, oa = probe(orig); nd, _ = probe(new)
    print('original %.3fs audio=%s | new %.3fs' % (od, oa, nd))
    if nd + 0.05 < od:
        print('FAIL duration: new clip is SHORTER than the original; regenerate with a longer duration'); sys.exit(1)
    if not oa:
        print('FAIL audio: original has no soundtrack to restore'); sys.exit(1)
    cmd = ['ffmpeg', '-v', 'error', '-nostdin', '-y', '-i', new, '-i', orig, '-map', '0:v:0', '-map', '1:a:0', '-t', '%.3f' % od,
           '-c:v', 'libx264', '-crf', '12', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '256k', out]
    subprocess.run(cmd, check=True)
    od2, _ = probe(out)
    print('PASS duration/audio: %s is %.3fs with the original soundtrack (trimmed %.2fs of invented tail)' % (out, od2, nd - od))
    n = int(od * 24) - 2
    a, b = energy(orig, n + 1), energy(new, n + 1)
    m = min(len(a), len(b)); a, b = a[:m], b[:m]
    a = (a - a.mean()) / (a.std() + 1e-6); b = (b - b.mean()) / (b.std() + 1e-6)
    best = max(range(-12, 13), key=lambda L: float(np.mean(a[max(0, L):m + min(0, L)] * b[max(0, -L):m - max(0, L)])))
    L = best
    c = float(np.mean(a[max(0, L):m + min(0, L)] * b[max(0, -L):m - max(0, L)]))
    ok = abs(L) <= 1 and c >= 0.6
    print('%s sync: best lag %+d frames, correlation %.2f (need lag within 1 frame and >= 0.60)' % ('PASS' if ok else 'FAIL', L, c))
    print('NOTE: this does not judge sound. Listen to the last 2 seconds before calling it done.')
    sys.exit(0 if ok else 2)

if __name__ == '__main__':
    if len(sys.argv) != 4:
        print(__doc__); sys.exit(1)
    main(*sys.argv[1:])
