#!/usr/bin/env python3
"""Contact sheets from Proxymity scene reels for finding and judging a shot's beat (stills only, nothing is played).

  review_grids.py clips <reel.csv> <out prefix> [--cols 5] [--rows 11] [--filter TEXT]
      one row per clip, <cols> frames spread evenly through each clip. Use first to find which takes have the right
      framing and emotion. Row order = CSV order, so the row tells you the clip (no burn-in labels needed).
  review_grids.py grid <reel.csv> <clip> <first frame> <last frame> <step> <out.png> [--cols 8]
      one tile per <step> frames inside one clip (frame numbers are the clip's own, same as the FR burn-in).
      Use second, at 8 to 24 frame steps, to locate where the action starts (A), peaks (P) and settles (S).

The reel is the .mov next to the CSV. A clip's offset in the reel is the sum of the frames of the clips above it.
Needs ffmpeg (no drawtext needed). Tiles are 288 px wide: enough to name the beat and see whether a face reads, not
enough to judge focus or fine expression, so say so in the report."""
import argparse, csv, os, subprocess, sys, tempfile

def load(csvp):
    pos, clips = 0, []
    for row in csv.DictReader(open(csvp, encoding='utf-8')):
        n = int(row['frames']); clips.append((row['clip'], pos, n)); pos += n
    return csvp[:-4] + '.mov', clips

def still(reel, frame, out, w=288):
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', f'{frame * 1001 / 24000:.4f}', '-i', reel,
                    '-vf', f'scale={w}:-1', '-frames:v', '1', out], check=True)

def hstack(ims, out):
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y'] + sum([['-i', i] for i in ims], []) +
                   ['-filter_complex', f'hstack=inputs={len(ims)}', out], check=True)

def vstack(ims, out):
    if len(ims) == 1: subprocess.run(['cp', ims[0], out], check=True); return
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y'] + sum([['-i', i] for i in ims], []) +
                   ['-filter_complex', f'vstack=inputs={len(ims)}', out], check=True)

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('clips'); a.add_argument('csv'); a.add_argument('prefix'); a.add_argument('--cols', type=int, default=5)
    a.add_argument('--rows', type=int, default=11); a.add_argument('--filter', default='')
    b = sub.add_parser('grid'); b.add_argument('csv'); b.add_argument('clip'); b.add_argument('first', type=int)
    b.add_argument('last', type=int); b.add_argument('step', type=int); b.add_argument('out'); b.add_argument('--cols', type=int, default=8)
    args = ap.parse_args(); reel, clips = load(args.csv); tmp = os.path.join('/tmp' if os.name == 'posix' else tempfile.gettempdir(), 'review_grids_tmp')
    os.makedirs(tmp, exist_ok=True)
    if args.cmd == 'clips':
        rows = []
        for c, base, n in clips:
            if args.filter not in c: continue
            ims = []
            for k in range(args.cols):
                o = f'{tmp}/{c[:13]}_{k}.png'; still(reel, base + int(n * (k + 0.5) / args.cols), o); ims.append(o)
            r = f'{tmp}/{c[:13]}_row.png'; hstack(ims, r); rows.append((c, r))
        for j in range(0, len(rows), args.rows):
            ch = rows[j:j + args.rows]; out = f'{args.prefix}_{j // args.rows}.png'; vstack([r for _, r in ch], out)
            print(out, [c[:13] for c, _ in ch])
    else:
        hit = [(base, n) for c, base, n in clips if c.startswith(args.clip)]
        if not hit: sys.exit('clip not in csv: ' + args.clip)
        base, n = hit[0]; frames = list(range(args.first, min(args.last, n), args.step)); ims = []
        for f in frames:
            o = f'{tmp}/g_{f}.png'; still(reel, base + f, o); ims.append(o)
        rows = []
        for i in range(0, len(ims), args.cols):
            ch = ims[i:i + args.cols]
            while len(ch) < args.cols: ch.append(ch[-1])
            r = f'{tmp}/g_row{i}.png'; hstack(ch, r); rows.append(r)
        vstack(rows, args.out); print(args.out, len(frames), 'tiles, frames', frames[0], 'to', frames[-1], 'step', args.step, '(left to right, top to bottom)')

if __name__ == '__main__':
    main()
