#!/usr/bin/env python3
"""Create a selects/trims timeline in a target Media Pool bin from clip specs, level audio and restore state.

  python3 build_trims.py "<new timeline>" --bin "Folder/Subfolder/Trims" --specs specs.json \\
        [--target-lufs -22.0] [--no-level] [--dry-run]

specs.json is a JSON array of objects:
  [{"clip": "ClipName.R3D", "startFrame": 602, "endFrame": 648, "channel": 4}, ...]
("channel" is optional: when set, calls SetAudioMapping to stereo [ch, ch] before AppendToTimeline.)

Restores the original Media Pool folder and active timeline, runs level_dialogue.py on A1
unless --no-level is passed and saves the project.
"""
import argparse
import json
import os
import subprocess
import sys

CORE_SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "resolve-core", "scripts"))
FAIRLIGHT_SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "resolve-fairlight", "scripts"))
sys.path.insert(0, CORE_SCRIPTS)
from resolve_util import connect  # noqa: E402


def find_bin(root, bin_path):
    cur = root
    for part in [p for p in bin_path.strip("/").split("/") if p and p != "Master"]:
        nxt = next((sf for sf in cur.GetSubFolderList() if sf.GetName() == part), None)
        if nxt is None:
            raise SystemExit(f"Bin not found: {part!r} in {bin_path!r}")
        cur = nxt
    return cur


def index_clips(folder):
    clips = {}
    def walk(f):
        for c in f.GetClipList() or []:
            clips.setdefault(c.GetName(), c)
        for sf in f.GetSubFolderList() or []:
            walk(sf)
    walk(folder)
    return clips


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("timeline", help="New trims/selects timeline name")
    ap.add_argument("--bin", required=True, help="Target Media Pool bin path (e.g. '01 Project/Timelines/Trims')")
    ap.add_argument("--specs", required=True, help="Path to JSON array of clip specs")
    ap.add_argument("--target-lufs", type=float, default=-22.0)
    ap.add_argument("--no-level", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    raw_specs = json.load(open(args.specs, encoding="utf-8"))
    if not raw_specs:
        raise SystemExit("specs JSON is empty")

    r, pm, proj = connect()
    mp = proj.GetMediaPool()
    root = mp.GetRootFolder()
    orig_folder = mp.GetCurrentFolder()
    orig_tl = proj.GetCurrentTimeline()

    if any(proj.GetTimelineByIndex(i + 1).GetName() == args.timeline for i in range(proj.GetTimelineCount())):
        raise SystemExit(f"STOP: a timeline named {args.timeline!r} already exists; choose a new name")
    target_bin = find_bin(root, args.bin)
    clip_map = index_clips(root)

    append_specs = []
    for entry in raw_specs:
        cname = entry["clip"]
        mpi = clip_map.get(cname)
        if mpi is None:
            raise SystemExit(f"Clip not found in Media Pool: {cname!r}")
        if args.dry_run:
            print(f"DRY  {cname} [{entry['startFrame']}-{entry['endFrame']}] ch={entry.get('channel')}")
        else:
            ch = entry.get("channel")
            if ch is not None:
                mpi.SetAudioMapping(json.dumps({"track_mapping": {"1": {"channel_idx": [int(ch), int(ch)], "mute": False, "type": "stereo"}}}))
        append_specs.append({
            "mediaPoolItem": mpi,
            "startFrame": int(entry["startFrame"]),
            "endFrame": int(entry["endFrame"]),
        })

    if args.dry_run:
        return

    try:
        mp.SetCurrentFolder(target_bin)
        new_tl = mp.CreateEmptyTimeline(args.timeline)
        if not new_tl:
            raise SystemExit(f"CreateEmptyTimeline failed for {args.timeline!r}")
        res = mp.AppendToTimeline(append_specs)
        print(f"Created {new_tl.GetName()!r} in {target_bin.GetName()!r}: {len(res) if res else 0} clips")
        if not args.no_level:
            level_script = os.path.join(FAIRLIGHT_SCRIPTS, "level_dialogue.py")
            subprocess.run([sys.executable, level_script, args.timeline, "--tracks", "1", "--target-lufs", str(args.target_lufs)], check=True)
    finally:
        mp.SetCurrentFolder(orig_folder)
        if orig_tl is not None:
            proj.SetCurrentTimeline(orig_tl)
        pm.SaveProject()


if __name__ == "__main__":
    main()
