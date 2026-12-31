#!/usr/bin/env python3
"""Assistant bookkeeping only. A person editing does not read markers.
Put words they need on screen as subtitles or a text overlay.

Guarded timeline markers: apply from JSON, list, or remove by customData tag.

  python3 markers.py apply "<timeline>" /abs/markers.json [--tag producer_notes] [--dry-run]
  python3 markers.py list "<timeline>" [--tag TAG]
  python3 markers.py remove "<timeline>" --tag TAG

JSON format: list of {"frame": int (0-based offset), "color": str, "name": str, "note": str}.
Resolve allows ONE marker per frame. Checks for collisions before writing, tags every marker with
customData, reads back GetMarkers() and saves the project. Requires the target timeline to be open."""
import sys
import json
from resolve_util import current_timeline_named


def apply_markers(tl_name, json_path, tag, dry_run=False):
    r, pm, p, tl = current_timeline_named(tl_name)
    items = json.load(open(json_path, encoding='utf-8'))
    if not isinstance(items, list):
        raise SystemExit('FAIL: JSON must be a list of marker dicts')
    existing = tl.GetMarkers() or {}
    seen = set()
    collisions = []
    for m in items:
        f = int(m['frame'])
        if f in existing:
            collisions.append((f, 'already on timeline'))
        if f in seen:
            collisions.append((f, 'duplicate in JSON'))
        seen.add(f)
    if collisions:
        raise SystemExit('STOP: marker frame collisions: %s' % collisions)
    if dry_run:
        print('DRY-RUN OK: %d markers ready for %r (tag=%r)' % (len(items), tl_name, tag))
        return
    for m in items:
        f = int(m['frame'])
        ok = tl.AddMarker(f, m.get('color', 'Blue'), str(m['name'])[:60], m.get('note', ''), 1, tag)
        if not ok:
            raise SystemExit('FAIL: AddMarker returned False at frame %d' % f)
    if not pm.SaveProject():
        raise SystemExit('FAIL: SaveProject returned False')
    after = tl.GetMarkers() or {}
    missing = [int(m['frame']) for m in items if int(m['frame']) not in after]
    if missing:
        raise SystemExit('CHECK FAILED: markers missing on readback: %s' % missing)
    print('OK: added %d markers to %r (tag=%r), saved, readback verified' % (len(items), tl_name, tag))


def list_markers(tl_name, tag=None):
    r, pm, p, tl = current_timeline_named(tl_name)
    mk = tl.GetMarkers() or {}
    for f, v in sorted(mk.items()):
        if tag and v.get('customData') != tag:
            continue
        print('  %5d [%-6s] (%s) %s' % (f, v.get('color'), v.get('customData', ''), v.get('name')))
    print('total:', len(mk))


def remove_markers(tl_name, tag):
    r, pm, p, tl = current_timeline_named(tl_name)
    mk = tl.GetMarkers() or {}
    targets = [f for f, v in mk.items() if v.get('customData') == tag]
    for f in targets:
        tl.DeleteMarkerAtFrame(f)
    if not pm.SaveProject():
        raise SystemExit('FAIL: SaveProject returned False')
    print('OK: removed %d markers with tag=%r' % (len(targets), tag))


if __name__ == '__main__':
    args = sys.argv[1:]
    if len(args) < 2:
        raise SystemExit(__doc__)
    cmd, tl_name = args[0], args[1]
    if cmd == 'apply' and len(args) >= 3:
        tag = 'agent_markers'
        dry = '--dry-run' in args
        if '--tag' in args:
            tag = args[args.index('--tag') + 1]
        apply_markers(tl_name, args[2], tag, dry)
    elif cmd == 'list':
        tag = args[args.index('--tag') + 1] if '--tag' in args else None
        list_markers(tl_name, tag)
    elif cmd == 'remove' and '--tag' in args:
        remove_markers(tl_name, args[args.index('--tag') + 1])
    else:
        raise SystemExit(__doc__)
