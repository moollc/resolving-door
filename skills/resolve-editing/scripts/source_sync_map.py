#!/usr/bin/env python3
"""Read-only map between a camera clip and its linked external (recorder) audio.

Reports the linked file, the offset in seconds, the clip's start timecode and audio track mapping and converts
recorder-file times (the time base of a native transcript on the recorder file) into camera source frames and
camera timecode. No project writes.

Convention (verify per project with a proxy burn-in frame, see references/source-sync-and-cuts.md):
  offset_seconds = linked_audio offset / sample rate = recorder time that sits at camera source frame 0.
  camera source seconds = recorder seconds - offset_seconds        (a negative offset means the recorder started later)
  camera timecode = clip Start TC + camera source seconds
"""
import argparse
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys


def load_resolve(extra):
    candidates = [extra, os.environ.get('RESOLVE_SCRIPT_MODULES')]
    if sys.platform == 'darwin':
        candidates.append('/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules')
    elif sys.platform.startswith('linux'):
        candidates.append('/opt/resolve/Developer/Scripting/Modules')
    elif sys.platform == 'win32':
        candidates.append(str(Path(os.environ.get('PROGRAMDATA', 'C:/ProgramData')) / 'Blackmagic Design/DaVinci Resolve/Support/Developer/Scripting/Modules'))
    for candidate in candidates:
        if candidate and candidate not in sys.path:
            sys.path.append(candidate)
    return importlib.import_module('DaVinciResolveScript')


def find_clip(folder, name):
    for clip in folder.GetClipList() or []:
        if clip.GetClipProperty('Clip Name') == name and clip.GetClipProperty('Type') != 'Timeline':
            return clip
    for child in folder.GetSubFolderList() or []:
        found = find_clip(child, name)
        if found:
            return found
    return None


def walk(folder):
    for clip in folder.GetClipList() or []:
        yield clip
    for child in folder.GetSubFolderList() or []:
        yield from walk(child)


def covering(root, recorder_name, times, tc_fps):
    """List every camera clip linked to this recorder file and the recorder-time span it covers."""
    for clip in walk(root):
        props = clip.GetClipProperty()
        if props.get('Type') == 'Timeline':
            continue
        try:
            links = (json.loads(clip.GetAudioMapping() or '{}')).get('linked_audio') or {}
        except Exception:
            continue
        for link in links.values():
            if recorder_name in (link.get('path') or ''):
                rate = 48000
                start = link.get('offset', 0) / float(rate)
                fps = float(props.get('FPS') or 24)
                frames = int(props.get('Frames') or 0)
                end = start + frames / fps
                hits = [t for t in times if start <= parse_time(t, tc_fps) <= end]
                print('%-14s covers recorder %.1f s to %.1f s (%s to %s)  %s' % (
                    props.get('Clip Name'), start, end, fmt_tc(start, 24), fmt_tc(end, 24),
                    ('CONTAINS ' + ', '.join(hits)) if hits else ''))


def parse_time(text, tc_fps):
    """Seconds from 'S', 'MM:SS:FF' or 'HH:MM:SS:FF' (frames counted at tc_fps)."""
    parts = text.split(':')
    if len(parts) == 1:
        return float(parts[0])
    nums = [int(p) for p in parts]
    if len(nums) == 3:
        nums = [0] + nums
    h, m, s, f = nums
    return h * 3600 + m * 60 + s + f / tc_fps


def fmt_tc(seconds, nominal_fps):
    total = int(round(seconds * nominal_fps))
    f = total % nominal_fps
    s = (total // nominal_fps) % 60
    m = (total // (nominal_fps * 60)) % 60
    h = total // (nominal_fps * 3600)
    return '%02d:%02d:%02d:%02d' % (h, m, s, f)


def probe_rate(path):
    try:
        out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=sample_rate',
                              '-of', 'default=nw=1:nk=1', path], capture_output=True, text=True, encoding='utf-8', timeout=30).stdout.strip()
        return int(out) if out else None
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('clip', nargs='?', help='exact Clip Name of the camera clip in the Media Pool')
    ap.add_argument('--covering', metavar='RECORDER_FILE', help='instead of one clip: list every camera clip linked to this recorder file (name or part of the path) and the recorder time it covers; --time marks which clip contains each time')
    ap.add_argument('--time', action='append', default=[], help='recorder time to convert (S, MM:SS:FF or HH:MM:SS:FF); repeatable')
    ap.add_argument('--tc-fps', type=float, default=24.0, help='frame rate of the FF field in recorder times (check the transcript; default 24)')
    ap.add_argument('--sample-rate', type=int, help='override when the linked file cannot be probed')
    ap.add_argument('--modules', help='extra path to the Resolve scripting modules')
    args = ap.parse_args()

    resolve = load_resolve(args.modules).scriptapp('Resolve')
    project = resolve.GetProjectManager().GetCurrentProject()
    if args.covering:
        covering(project.GetMediaPool().GetRootFolder(), args.covering, args.time, args.tc_fps)
        return
    if not args.clip:
        sys.exit('give a clip name or --covering RECORDER_FILE')
    clip = find_clip(project.GetMediaPool().GetRootFolder(), args.clip)
    if not clip:
        sys.exit('clip not found: %s' % args.clip)
    props = clip.GetClipProperty()
    fps = float(props.get('FPS') or 24)
    nominal = int(round(fps))
    start_tc = props.get('Start TC') or '00:00:00:00'
    sh, sm, ss, sf = [int(x) for x in start_tc.split(':')]
    start_sec = sh * 3600 + sm * 60 + ss + sf / nominal
    mapping = json.loads(clip.GetAudioMapping() or '{}')
    print('clip %s  fps %s  start TC %s  online %s' % (args.clip, fps, start_tc, props.get('Online Status')))
    print('file %s' % props.get('File Path'))
    print('proxy %s  %s' % (props.get('Proxy'), props.get('Proxy Media Path')))
    tracks = mapping.get('track_mapping') or {}
    print('embedded channels %s; track_mapping has %d tracks (an append makes one audio item per track): %s' % (
        mapping.get('embedded_audio_channels'), len(tracks),
        ', '.join('%s:%s' % (k, v.get('channel_idx')) for k, v in sorted(tracks.items(), key=lambda kv: int(kv[0])))))
    links = mapping.get('linked_audio') or {}
    if not links:
        print('no linked audio')
    for key, link in links.items():
        path = link.get('path')
        rate = (probe_rate(path) if path and os.path.exists(path) else None) or args.sample_rate or 48000
        assumed = '' if (path and os.path.exists(path) and probe_rate(path)) else ' (ASSUMED, file not probed)'
        offset_sec = link.get('offset', 0) / float(rate)
        print('link %s: %s  offset %s samples = %.3f s at %d Hz%s' % (key, path, link.get('offset'), offset_sec, rate, assumed))
        print('  recorder time %.3f s sits at camera source frame 0 (camera TC %s)' % (offset_sec, start_tc))
        for text in args.time:
            t = parse_time(text, args.tc_fps)
            src_sec = t - offset_sec
            frames = int(props.get('Frames') or 0)
            outside = '  ** OUTSIDE this clip (0 to %.1f s): use --covering to find the clip that holds it **' % (frames / fps) if frames and not (0 <= src_sec <= frames / fps) else ''
            print('  recorder %-12s = %.3f s -> camera source %.3f s, source frame %.2f, camera TC %s' % (
                text, t, src_sec, src_sec * fps, fmt_tc(start_sec + src_sec, nominal)) + outside)
    print('Verify one cut with a proxy burn-in frame before trusting the map. Media Pool source frames on 23.976 clips read one frame low on a 24 fps timeline.')


if __name__ == '__main__':
    main()
