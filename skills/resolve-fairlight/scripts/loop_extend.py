#!/usr/bin/env python3
"""Extend a short music track to a target length by repeating a bar-aligned section, with a short crossfade.

  python3 loop_extend.py track.mp3 102 out.wav [--seam 0.67] [--fade 0.05]

Needs only ffmpeg and plain Python. Does not touch the source file.
How it works (tested 9 Nov 2026 on a 81.76 s music track, extended to 102.86 s):
 1. decode mono 22.05 kHz; find the loop length L (seconds) where the loudness envelope repeats (a whole number
    of bars; the 6-, 8- and 10-bar candidates all appear, the search takes the best 14-28 s match);
 2. choose the seam T near --seam x duration at a QUIET moment that is also quiet one loop earlier, so any
    mismatch is masked;
 3. render: source[0:T] + source[T-L:end]  (k repeats when one loop is not enough), 50 ms crossfade, 48 kHz 24-bit WAV.
Prints a JSON report. This checks the seam on the waveform only; a person must listen to it."""
import sys
import wave
import array
import math
import json
import subprocess
import tempfile
import os


def decode_mono(path, sr=22050):
    tmp = tempfile.mktemp(suffix='.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', path, '-ac', '1', '-ar', str(sr), tmp], check=True)
    w = wave.open(tmp)
    a = array.array('h')
    a.frombytes(w.readframes(w.getnframes()))
    sr = w.getframerate()
    w.close()  # the scratch decode stays in the system temp folder (never delete; the OS clears it)
    return [v / 32768 for v in a], sr


def rms_db(x, sr, t, win=0.05):
    i = int(t * sr)
    n = int(win * sr)
    seg = x[i:i + n]
    if len(seg) < n:
        return -120.0
    return 20 * math.log10(math.sqrt(sum(v * v for v in seg) / n) + 1e-9)


def find_loop(x, sr, seam, lo=14.0, hi=28.0):
    hop = 128
    e = [math.sqrt(sum(v * v for v in x[i:i + hop]) / hop) for i in range(0, len(x) - hop, hop)]
    fps = sr / hop
    W = int(3 * fps)
    i1 = int(seam * fps)

    def ec(i, j, n):
        a = e[i:i + n]
        b = e[j:j + n]
        ma = sum(a) / n
        mb = sum(b) / n
        num = sum((p - ma) * (q - mb) for p, q in zip(a, b))
        den = math.sqrt(sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b)) + 1e-12
        return num / den

    best = None
    for L in range(int(lo * fps), int(hi * fps)):
        if i1 - L - W < 0:
            continue
        c = ec(i1 - L - W, i1 - W, W) + ec(i1 - L, i1, W)
        if best is None or c > best[0]:
            best = (c, L / fps)
    return best[1], best[0]


def pick_seam(x, sr, L, seam, span=4.0):
    best = None
    t = seam - span
    while t < seam + span:
        if t - L > 0:
            a = rms_db(x, sr, t)
            b = rms_db(x, sr, t - L)
            cost = max(a, b) + 0.5 * abs(a - b)
            if best is None or cost < best[0]:
                best = (cost, t, a, b)
        t += 0.05
    return best


def main():
    args = sys.argv[1:]
    if len(args) < 3:
        raise SystemExit(__doc__)
    src, target, out = args[0], float(args[1]), args[2]
    seam_frac = float(args[args.index('--seam') + 1]) if '--seam' in args else 0.67
    fade = float(args[args.index('--fade') + 1]) if '--fade' in args else 0.05
    x, sr = decode_mono(src)
    dur = len(x) / sr
    if dur >= target:
        raise SystemExit('track already %.1f s, target %.1f s' % (dur, target))
    seam = seam_frac * dur
    L, score = find_loop(x, sr, seam)
    cost, T, lv_a, lv_b = pick_seam(x, sr, L, seam)
    k = int(math.ceil((target - dur) / L))
    h = fade / 2
    parts = [(0.0, T + h)] + [(T - L - h, T + h)] * (k - 1) + [(T - L - h, None)]
    fc = []
    for i, (a, b) in enumerate(parts):
        end = (':end=%.4f' % b) if b is not None else ''
        fc.append('[0:a]atrim=start=%.4f%s,asetpts=PTS-STARTPTS[p%d]' % (a, end, i))
    graph = ';'.join(fc) + ';'
    last = '[p0]'
    for i in range(1, len(parts)):
        graph += '%s[p%d]acrossfade=d=%.3f:c1=tri:c2=tri[x%d];' % (last, i, fade, i)
        last = '[x%d]' % i
    graph += '%saresample=48000[o]' % last
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-filter_complex', graph, '-map', '[o]', '-c:a', 'pcm_s24le', out], check=True)
    d = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', out], capture_output=True, text=True).stdout.strip()
    print(json.dumps({'source_s': round(dur, 3), 'loop_s': round(L, 3), 'envelope_score': round(score, 3),
                      'seam_s': round(T, 3), 'level_at_seam_db': round(lv_a, 1), 'level_one_loop_earlier_db': round(lv_b, 1),
                      'repeats': k, 'output': out, 'output_s': float(d)}, indent=1))


if __name__ == '__main__':
    main()
