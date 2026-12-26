#!/usr/bin/env python3
"""Audit every enabled picture clip across all video tracks and emit full-cut frames for stills.py.

  python3 color_audit.py "<open timeline>" [--max-track 4] [--stills-dir /abs/dir --tag pass1]

Read-only unless --stills-dir is passed (which runs stills.py --viewer --sheet and restores playhead).
Flags instance-level outliers (Version 1, nodeCount <= 1, or mismatched version/nodeCount for the same clip)
and computes top-most visible cut midpoints in timeline order across V1..Vmax.
"""
import argparse
import os
import subprocess
import sys

CORE_SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "resolve-core", "scripts"))
sys.path.insert(0, CORE_SCRIPTS)
from resolve_util import current_timeline_named  # noqa: E402


SKIP_SUFFIXES = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".psd")


def is_picture_clip(it):
    name = it.GetName() or ""
    low = name.lower()
    if low.endswith(SKIP_SUFFIXES) or "dissolve" in low or "title" in low or "subtitle" in low:
        return False
    return it.GetMediaPoolItem() is not None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("timeline", help="Open timeline name")
    ap.add_argument("--max-track", type=int, default=4, help="Highest picture track to audit (default 4)")
    ap.add_argument("--stills-dir", help="Optional output dir to run stills.py --viewer --sheet")
    ap.add_argument("--tag", default="audit", help="Tag prefix for stills.py (default audit)")
    args = ap.parse_args()

    r, pm, proj, tl = current_timeline_named(args.timeline)
    tl_start = tl.GetStartFrame()
    orig_tc = tl.GetCurrentTimecode()
    max_t = min(args.max_track, tl.GetTrackCount("video"))

    items = []
    for vt in range(1, max_t + 1):
        for it in tl.GetItemListInTrack("video", vt) or []:
            if not it.GetClipEnabled() or not is_picture_clip(it):
                continue
            s = it.GetStart() - tl_start
            e = it.GetEnd() - tl_start
            ver = (it.GetCurrentVersion() or {}).get("versionName", "")
            ng = it.GetNodeGraph()
            nc = ng.GetNumNodes() if ng else 0
            items.append((s, e, vt, it.GetName(), ver, nc, it))

    items.sort(key=lambda x: (x[0], x[2]))

    # Track per-source clip modes to catch instance-level outliers
    by_name = {}
    for s, e, vt, name, ver, nc, _ in items:
        by_name.setdefault(name, set()).add((ver, nc))

    outliers = []
    print(f"Audited {len(items)} enabled picture items across V1..V{max_t}:")
    for s, e, vt, name, ver, nc, _ in items:
        reasons = []
        if ver == "Version 1" or nc <= 1:
            reasons.append("UNGRADED_OR_1NODE")
        if len(by_name[name]) > 1:
            reasons.append("VERSION_MISMATCH")
        flag = "  <--- " + ",".join(reasons) if reasons else ""
        if reasons:
            outliers.append((s, e, vt, name, ver, nc, reasons))
        print(f"  V{vt} [{s:4d}-{e:4d}] mid={(s+e)//2:4d} ver={ver!r:24s} nodes={nc} {name}{flag}")

    # Compute top-most visible cut midpoints in timeline order
    if items:
        tl_end = max(e for _, e, *_ in items)
        bounds = sorted(set([0, tl_end] + [s for s, *_ in items] + [e for _, e, *_ in items]))
        mids = []
        for a, b in zip(bounds, bounds[1:]):
            if b - a < 2:
                continue
            mid = (a + b) // 2
            top = None
            for vt in range(max_t, 0, -1):
                for s, e, t2, *_ in items:
                    if t2 == vt and s <= mid < e:
                        top = vt
                        break
                if top is not None:
                    break
            if top is not None:
                mids.append(mid)
    else:
        mids = []

    print(f"\nOutliers: {len(outliers)}")
    print(f"Visible cuts ({len(mids)}): {' '.join(str(m) for m in mids)}")

    if args.stills_dir and mids:
        stills_py = os.path.join(CORE_SCRIPTS, "stills.py")
        cmd = [sys.executable, stills_py, args.timeline, args.stills_dir, args.tag] + [str(m) for m in mids] + ["--viewer", "--sheet"]
        subprocess.run(cmd, check=True)
        tl.SetCurrentTimecode(orig_tc)


if __name__ == "__main__":
    main()
