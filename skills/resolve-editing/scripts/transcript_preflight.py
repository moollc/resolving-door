#!/usr/bin/env python3
"""Read-only per-clip Resolve transcript inventory. No transcribing or project writes."""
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


def walk(folder):
    for clip in folder.GetClipList() or []:
        yield clip
    for child in folder.GetSubFolderList() or []:
        yield from walk(child)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--all', action='store_true', help='Inspect all Media Pool items recursively')
    group.add_argument('--item-id', action='append', help='Inspect this Media Pool ID; repeat for multiple items')
    parser.add_argument('--module-path', help='Installed Resolve scripting Modules directory')
    args = parser.parse_args()
    resolve = load_resolve(args.module_path).scriptapp('Resolve')
    if not resolve:
        raise RuntimeError('Resolve is unavailable; check scripting access and the active application')
    project = resolve.GetProjectManager().GetCurrentProject()
    if not project:
        raise RuntimeError('No current Resolve project')
    requested = set(args.item_id or [])
    rows = []
    seen = set()
    for clip in walk(project.GetMediaPool().GetRootFolder()):
        item_id = clip.GetUniqueId()
        if not args.all and item_id not in requested:
            continue
        seen.add(item_id)
        row = {'id': item_id, 'name': clip.GetName()}
        try:
            result = clip.GetTranscription()
            if result is None:
                row.update(status='missing', segments=0, words=0)
            elif not isinstance(result, dict) or not isinstance(result.get('segments'), list):
                row.update(status='error', error='Unexpected transcript response')
            else:
                segments = result['segments']
                words = sum(len(s.get('words') or []) for s in segments if isinstance(s, dict))
                meaningful = any(str(s.get('text') or '').strip().strip('.() ') for s in segments if isinstance(s, dict))
                row.update(status='present' if meaningful else 'empty', segments=len(segments), words=words, language=result.get('language'))
        except Exception as exc:
            row.update(status='error', error=str(exc))
        rows.append(row)
    missing_ids = sorted(requested - seen)
    report = {'project': {'name': project.GetName(), 'id': project.GetUniqueId()}, 'items': rows, 'unmatched_ids': missing_ids,
              'note': 'Presence does not establish text accuracy, speaker identity, channel, or usable timing.'}
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 1 if missing_ids or any(x['status'] == 'error' for x in rows) else 0


if __name__ == '__main__':
    code = 1
    try:
        code = main()
    except Exception as exc:
        print(json.dumps({'error': str(exc)}), file=sys.stderr)
    finally:
        if os.environ.get('SPEAK', '1') != '0' and sys.platform == 'darwin':
            cmd = ['say', 'Resolve transcript preflight finished, ' + ('passed' if code == 0 else 'failed')]
            try:
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            except OSError:
                pass
    sys.exit(code)
