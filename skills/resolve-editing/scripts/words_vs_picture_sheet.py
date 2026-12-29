"""Build offline review pages from a source map and word timings."""
import argparse
import io
import json
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


FONTS = ['/System/Library/Fonts/Helvetica.ttc', 'arial.ttf', 'LiberationSans-Regular.ttf', 'DejaVuSans.ttf', 'NotoSans-Regular.ttf']


def label_font(size):
    """The first of these that this computer has. Pillow brings a plain one for a computer that has none."""
    for name in FONTS:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def thumbnail(item, frame, fps):
    path = Path(item['path'])
    if path.suffix.lower() in ('.png', '.jpg', '.jpeg'):
        img = Image.open(path)
    else:
        seconds = item['source'] / item['source_fps'] + (frame-item['start']) / fps
        data = subprocess.check_output(['ffmpeg', '-v', 'error', '-ss', str(seconds), '-i', str(path),
                                        '-frames:v', '1', '-vf', 'scale=236:133:force_original_aspect_ratio=decrease',
                                        '-f', 'image2pipe', '-vcodec', 'png', '-'])
        img = Image.open(io.BytesIO(data))
    img.thumbnail((236, 133))
    return img


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('map', type=Path)
    ap.add_argument('words', type=Path)
    ap.add_argument('out', type=Path)
    args = ap.parse_args()
    doc = json.loads(args.map.read_text(encoding='utf-8'))
    words = json.loads(args.words.read_text(encoding='utf-8'))
    fps = float(doc['fps'])
    video = doc['video']
    cuts = sorted({0, doc['frames']} | {v[k] for v in video for k in ('start','end')})
    if cuts[0] != 0 or cuts[-1] != doc['frames'] or fps <= 0:
        ap.error('check the timeline extent and rate')
    spans = []
    for a, b in zip(cuts, cuts[1:]):
        item = max((v for v in video if v['start'] <= a < v['end']), key=lambda v: v['track'], default=None)
        if spans and spans[-1][2] is item:
            spans[-1] = (spans[-1][0], b, item)
        else:
            spans.append((a, b, item))
    args.out.mkdir(parents=True, exist_ok=False)
    font = label_font(14)
    for offset in range(0, len(spans), 56):
        page = spans[offset:offset+56]
        captions = [textwrap.wrap(' '.join(w for w, frame in words if a <= frame < b), 31) for a, b, _ in page]
        height = 174 + max(map(len, captions))*18
        sheet = Image.new('RGB', (1920, height*((len(page)+7)//8)), 'white')
        draw = ImageDraw.Draw(sheet)
        for n, (a, b, item) in enumerate(page):
            x, y = n%8*240, n//8*height
            if item:
                sheet.paste(thumbnail(item, (a+b)//2, fps), (x+2,y+2))
            label = Path(item['path']).name[:16] if item else 'GAP'
            draw.text((x+4,y+136), f'{a} to {b} {label}', fill='firebrick',font=font)
            draw.multiline_text((x+4,y+153), '\n'.join(captions[n]), fill='black',font=font)
        sheet.save(args.out / f'page-{offset//56+1:02d}.jpg')
    print(len(spans), 'picture spans')


if __name__ == '__main__':
    main()
