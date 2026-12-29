#!/usr/bin/env python3
"""Render a keyframed audio speed ramp using ffmpeg + rubberband R2 timemap.

  python3 ramp_audio.py <input_media> <start_sec> <fps> <keyframes> <duration_frames> <out.wav> \
        [--channel N] [--easing cosine|linear] [--sr 48000] [--dry-run]

- <keyframes>: comma-separated 'frame_offset:speed' pairs relative to clip start,
  e.g. '0:0.88,45:0.88,71:0.55,124:0.55'. Speed is a multiplier (1.0 = 100%).
- --channel N: 1-based physical audio stream/channel index (matches Resolve's
  GetSourceAudioChannelMapping() channel_idx; converted to 0-based 0:a:(N-1) for ffmpeg).
  Default: 1.
- Verifies non-silent audio (max_volume > -85 dB via ffmpeg volumedetect) on BOTH
  the extracted source segment and the final rendered WAV and verifies exact output
  duration. Exits 1 on silent audio or tool failure."""
import json
import math
import os
import re
import subprocess
import sys
import tempfile


def parse_keyframes(spec):
    pts = []
    for part in spec.split(','):
        part = part.strip()
        if not part:
            continue
        f_str, s_str = part.split(':')
        pts.append((float(f_str), float(s_str)))
    if len(pts) < 2:
        raise ValueError('keyframes needs at least 2 frame:speed points')
    pts.sort(key=lambda x: x[0])
    for _, sp in pts:
        if sp <= 0.0:
            raise ValueError('speed must be > 0')
    return pts


def speed_at_time(t, kf_sec, easing):
    if t <= kf_sec[0][0]:
        return kf_sec[0][1]
    if t >= kf_sec[-1][0]:
        return kf_sec[-1][1]
    for i in range(len(kf_sec) - 1):
        t0, s0 = kf_sec[i]
        t1, s1 = kf_sec[i + 1]
        if t0 <= t <= t1:
            if t1 == t0:
                return s1
            u = (t - t0) / (t1 - t0)
            if easing == 'cosine':
                u = 0.5 * (1.0 - math.cos(math.pi * u))
            return s0 + (s1 - s0) * u
    return kf_sec[-1][1]


def volumedetect(path, stream_idx=None):
    cmd = ['ffmpeg', '-v', 'info', '-vn', '-i', path]
    if stream_idx is not None:
        cmd += ['-map', f'0:a:{stream_idx}']
    cmd += ['-af', 'volumedetect', '-f', 'null', '-']
    res = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')
    if res.returncode != 0:
        raise RuntimeError(f'ffmpeg volumedetect failed: {res.stderr.strip()}')
    mean_m = re.search(r'mean_volume:\s*([-\d.inf]+)\s*dB', res.stderr)
    max_m = re.search(r'max_volume:\s*([-\d.inf]+)\s*dB', res.stderr)
    mean_db = float(mean_m.group(1)) if mean_m else -999.0
    max_db = float(max_m.group(1)) if max_m else -999.0
    return mean_db, max_db


def probe_wav(path):
    res = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'stream=sample_rate,channels,duration',
         '-of', 'json', path],
        capture_output=True, text=True, encoding='utf-8', check=True,
    )
    st = json.loads(res.stdout)['streams'][0]
    return int(st['sample_rate']), int(st['channels']), float(st['duration'])


def main():
    a = sys.argv[1:]
    if len(a) < 6 or '--help' in a or '-h' in a:
        raise SystemExit(__doc__)

    inp, start_sec, fps, kf_spec, dur_frames, out_wav = (
        a[0], float(a[1]), float(a[2]), a[3], int(a[4]), a[5]
    )

    def opt(flag, default=None):
        return a[a.index(flag) + 1] if flag in a else default

    ch_1based = int(opt('--channel', 1))
    easing = opt('--easing', 'cosine')
    sr = int(opt('--sr', 48000))
    dry = '--dry-run' in a

    if ch_1based < 1:
        raise SystemExit('CHECK FAILED: --channel is 1-based and must be >= 1')
    if easing not in ('cosine', 'linear'):
        raise SystemExit('CHECK FAILED: --easing must be cosine or linear')
    if not os.path.exists(inp):
        raise SystemExit(f'CHECK FAILED: input media not found: {inp}')
    if not os.path.isabs(out_wav):
        raise SystemExit('CHECK FAILED: out.wav must be an absolute path')

    kf_frames = parse_keyframes(kf_spec)
    kf_sec = [(f / fps, s) for f, s in kf_frames]
    target_dur = dur_frames / fps

    steps = 2000
    dt = target_dur / steps
    src_t = 0.0
    points = [(0.0, 0.0)]
    for i in range(1, steps + 1):
        t_mid = (i - 0.5) * dt
        src_t += speed_at_time(t_mid, kf_sec, easing) * dt
        t_cur = i * dt
        if i % 20 == 0 or i == steps:
            points.append((src_t, t_cur))

    plan = {
        'input': inp,
        'start_sec': start_sec,
        'source_needed_sec': round(src_t, 6),
        'target_duration_sec': round(target_dur, 6),
        'channel_1based': ch_1based,
        'ffmpeg_stream_0based': ch_1based - 1,
        'easing': easing,
        'keyframes': kf_frames,
        'out_wav': out_wav,
    }
    if dry:
        print(json.dumps(plan, indent=2))
        return

    os.makedirs(os.path.dirname(out_wav), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpdir:
        raw_src = os.path.join(tmpdir, 'src.wav')
        tmap = os.path.join(tmpdir, 'timemap.txt')

        subprocess.run([
            'ffmpeg', '-y', '-v', 'error', '-vn',
            '-ss', f'{start_sec:.6f}', '-t', f'{src_t:.6f}',
            '-i', inp, '-map', f'0:a:{ch_1based - 1}',
            '-acodec', 'pcm_s24le', '-ar', str(sr), raw_src,
        ], check=True)

        src_mean, src_max = volumedetect(raw_src)
        if src_max <= -85.0:
            raise SystemExit(
                f'CHECK FAILED: extracted source channel {ch_1based} (0:a:{ch_1based - 1}) '
                f'is silent (max_volume={src_max} dB)'
            )

        with open(tmap, 'w', encoding='utf-8') as f:
            for st, tt in points:
                f.write(f'{int(round(st * sr))} {int(round(tt * sr))}\n')

        # Use rubberband -2 (R2) because R3 (-3) can emit NaN ratios with -M timemap.
        subprocess.run([
            'rubberband', '-q', '-2', '-M', tmap, '-D', f'{target_dur:.6f}', raw_src, out_wav,
        ], check=True)

    out_mean, out_max = volumedetect(out_wav)
    if out_max <= -85.0:
        raise SystemExit(f'CHECK FAILED: rendered WAV is silent (max_volume={out_max} dB)')

    out_sr, out_ch, out_dur = probe_wav(out_wav)
    if abs(out_dur - target_dur) > 0.02:
        raise SystemExit(f'CHECK FAILED: duration mismatch {out_dur:.4f}s vs target {target_dur:.4f}s')

    plan.update({
        'source_mean_db': src_mean,
        'source_max_db': src_max,
        'out_mean_db': out_mean,
        'out_max_db': out_max,
        'out_sample_rate': out_sr,
        'out_channels': out_ch,
        'out_duration_sec': out_dur,
    })
    print(json.dumps(plan, indent=2))


if __name__ == '__main__':
    main()
