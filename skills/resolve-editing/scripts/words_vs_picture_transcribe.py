"""Transcribe a source map locally. See references/words-vs-picture.md."""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('map', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--model', default='small.en', help='Cached model name or local directory')
    args = ap.parse_args()
    if args.out.exists():
        ap.error('use a new output filename')
    doc = json.loads(args.map.read_text(encoding='utf-8'))
    rate = float(doc['fps'])
    samples = np.zeros(round(doc['frames'] * 16000 / rate), dtype='f4')
    for item in doc['audio']:
        a, b = [round(item[key] * 16000 / rate) for key in ('start', 'end')]
        if not 0 <= a < b <= len(samples) or samples[a:b].any():
            ap.error('invalid or overlapping dialogue span')
        channel = int(item['channel']) - 1
        if channel < 0:
            ap.error('channel is one-based')
        stream = int(item.get('stream', 0))
        start = item['source'] / item['source_fps']
        command = ['ffmpeg', '-v', 'error', '-ss', str(start), '-i', item['path'],
                   '-t', str((b-a)/16000), '-map', f'0:a:{stream}', '-af', f'pan=mono|c0=c{channel}',
                   '-ar', '16000', '-f', 'f32le', '-']
        x = np.frombuffer(subprocess.check_output(command), 'f4')
        if len(x) < b-a-160 or not x.size or np.max(np.abs(x)) < 1e-6:
            ap.error(f'check source and channel at frame {item["start"]}')
        n = min(b-a, len(x))
        samples[a:a+n] = x[:n] * (0.6 / np.max(np.abs(x)))
    if not samples.any():
        ap.error('no dialogue')
    from faster_whisper import WhisperModel
    model = WhisperModel(args.model, device='cpu', compute_type='int8', local_files_only=True)
    segments, _ = model.transcribe(samples, beam_size=1, word_timestamps=True)
    words = [[w.word.strip(), round(w.start * rate)] for seg in segments for w in seg.words]
    with args.out.open('x') as fp:
        json.dump(words, fp, ensure_ascii=False)
    print(len(words), 'words')


if __name__ == '__main__':
    main()
