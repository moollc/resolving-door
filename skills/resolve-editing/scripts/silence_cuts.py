#!/usr/bin/env python3
"""Read-only per-frame level around candidate cut times in an audio file, to place cuts in measured silence.

Uses ffmpeg to decode and prints RMS dBFS per frame around each time, flags quiet frames, and names the nearest
quiet run before and after the time. Judge the floor from the file itself: some recorders gate to about -80 dB
(digital silence) between phrases, others sit near -58 dB room tone. Transcript word times can lead or lag the audio
by a few frames and the offset differs per file, so read the levels around the first and last word of every piece.
It cannot prove a word is whole; it only shows where the energy stops and starts.
"""
import argparse
import array
import math
import subprocess
import sys


def parse_time(text, fps):
    parts = text.split(':')
    if len(parts) == 1:
        return float(parts[0])
    nums = [int(p) for p in parts]
    if len(nums) == 3:
        nums = [0] + nums
    h, m, s, f = nums
    return h * 3600 + m * 60 + s + f / fps


def fmt(seconds, fps):
    total = int(round(seconds * fps))
    nominal = int(round(fps))
    f = total % nominal
    s = (total // nominal) % 60
    m = (total // (nominal * 60)) % 60
    h = total // (nominal * 3600)
    return '%02d:%02d:%02d:%02d' % (h, m, s, f)


def levels(path, start, length, fps, channel, rate, ffmpeg):
    cmd = [ffmpeg, '-v', 'error', '-ss', '%.4f' % max(start, 0), '-t', '%.4f' % length, '-i', path]
    if channel is not None:
        cmd += ['-af', 'pan=mono|c0=c%d' % channel]
    else:
        cmd += ['-ac', '1']
    cmd += ['-ar', str(rate), '-f', 's16le', '-']
    raw = subprocess.run(cmd, capture_output=True).stdout
    samples = array.array('h')
    samples.frombytes(raw[:len(raw) - len(raw) % 2])
    n = int(rate / fps)
    out = []
    for i in range(0, len(samples) - n + 1, n):
        rms = math.sqrt(sum(v * v for v in samples[i:i + n]) / n) / 32768.0
        out.append(20 * math.log10(rms) if rms > 0 else -120.0)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('audio', help='audio or video file (for example the recorder WAV)')
    ap.add_argument('--time', action='append', required=True, help='candidate cut time in file time (S, MM:SS:FF, HH:MM:SS:FF); repeatable')
    ap.add_argument('--fps', type=float, default=24.0, help='frame rate for the FF field and for the per-frame table (default 24)')
    ap.add_argument('--span', type=float, default=1.0, help='seconds shown each side of each time (default 1.0)')
    ap.add_argument('--quiet-db', type=float, default=-52.0, help='frames at or below this level count as quiet (default -52)')
    ap.add_argument('--channel', type=int, help='0-based channel to analyse (default: downmix to mono)')
    ap.add_argument('--rate', type=int, default=48000)
    ap.add_argument('--ffmpeg', default='ffmpeg')
    args = ap.parse_args()

    for text in args.time:
        t = parse_time(text, args.fps)
        start = max(t - args.span, 0)
        vals = levels(args.audio, start, t - start + args.span, args.fps, args.channel, args.rate, args.ffmpeg)
        if not vals:
            print('%s: no audio decoded' % text)
            continue
        first = int(round(start * args.fps))
        centre = int(round(t * args.fps)) - first
        print('== %s (frame marked <-- is the requested time)' % text)
        for i, v in enumerate(vals):
            mark = '  <-- time' if i == centre else ''
            quiet = '  quiet' if v <= args.quiet_db else ''
            print('%s %6.1f dB%s%s' % (fmt((first + i) / args.fps, args.fps), v, quiet, mark))
        before = [i for i in range(0, min(centre, len(vals))) if vals[i] <= args.quiet_db]
        after = [i for i in range(centre, len(vals)) if vals[i] <= args.quiet_db]
        print('nearest quiet before: %s; nearest quiet at or after: %s; min %.1f dB, max %.1f dB in window' % (
            fmt((first + before[-1]) / args.fps, args.fps) if before else 'none',
            fmt((first + after[0]) / args.fps, args.fps) if after else 'none', min(vals), max(vals)))


if __name__ == '__main__':
    main()
