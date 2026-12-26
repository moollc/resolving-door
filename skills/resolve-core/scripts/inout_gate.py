#!/usr/bin/env python3
"""In/out gate for a shot, run BEFORE the shot is applied to any timeline.
Usage: inout_gate.py <video file> <start frame in that file> <frames> [--sheet out.png]
Measures from decoded frames (any proxy or reel of the shot; stills only, nothing is played):
  START     the action must already be underway in the first 12 frames (not an idle moment before it begins)
  FOLLOW-UP the next second must keep building (not a one-gesture shot that stalls)
  END       the last 12 frames must not be the peak of a gesture (the beat has to settle in frame)
  OVERALL   the shot must contain real change (a static shot with nothing happening fails)
The numbers only cover motion. The editor-side visual pass is still required and must be written in the reply:
subject in frame, face readable, beat named in one sentence, nothing leaving frame at the end and the frames just
before the in and just after the out looked at. Prints PASS or FAIL per check and exits 1 if any check fails.
Thresholds are heuristics from the commercial cutdowns; read them with the sheet, not instead of it."""
import subprocess, sys

W, H = 96, 54

def frames(video, start, n):
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-ss', f'{start * 1001 / 24000:.4f}', '-i', video, '-frames:v', str(n),
           '-vf', f'crop=in_w*0.85:in_h*0.85:in_w*0.075:in_h*0.075,scale={W}:{H},format=gray', '-f', 'rawvideo', '-']
    d = subprocess.run(cmd, capture_output=True).stdout
    sz = W * H
    return [d[i * sz:(i + 1) * sz] for i in range(len(d) // sz)]

def md(a, b): return sum(abs(x - y) for x, y in zip(a, b)) / len(a)

def gate(video, start, n):
    fs = frames(video, start, n)
    if len(fs) < n: return None, [('READ', False, f'only {len(fs)} of {n} frames decoded')]
    act = [md(fs[i], fs[i - 3]) for i in range(3, len(fs))]
    overall = sum(act) / len(act)
    head = sum(act[:12]) / 12; tail = sum(act[-12:]) / 12; follow = sum(act[12:36]) / len(act[12:36])
    peak = max(act)
    res = [('OVERALL', overall >= 2.2, f'average change {overall:.1f} (needs 2.2 or more, static shots measure below)'),
           ('START', head >= 0.6 * overall, f'first 12 frames {head:.1f} vs shot average {overall:.1f} (idle if under 60 percent)'),
           ('FOLLOW-UP', follow >= 0.6 * overall, f'frames 12 to 36 {follow:.1f} vs average {overall:.1f}'),
           ('END', tail <= 1.6 * overall and tail <= 0.85 * peak, f'last 12 frames {tail:.1f} vs average {overall:.1f}, shot peak {peak:.1f} (mid-gesture if the end is at peak)')]
    return fs, res

if __name__ == '__main__':
    if len(sys.argv) < 4: print(__doc__); sys.exit(2)
    video, start, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    fs, res = gate(video, start, n)
    ok = True
    for name, passed, msg in res:
        print(f"{'PASS' if passed else 'FAIL'}  {name:10s} {msg}"); ok &= passed
    if '--sheet' in sys.argv and fs:
        out = sys.argv[sys.argv.index('--sheet') + 1]
        pick = [0, 12, 36, n // 2, n - 13, n - 1]
        ims = []
        for i, k in enumerate(pick):
            o = f'{out}.{i}.png'
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{(start + k) * 1001 / 24000:.4f}', '-i', video,
                            '-vf', 'scale=320:-1', '-frames:v', '1', o], check=True); ims.append(o)
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y'] + sum([['-i', i] for i in ims], []) +
                       ['-filter_complex', f'hstack=inputs={len(ims)}', out], check=True)
        print('sheet (start, +12, +36, middle, end-12, end):', out)
    sys.exit(0 if ok else 1)
