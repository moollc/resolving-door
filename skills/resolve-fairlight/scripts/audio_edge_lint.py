#!/usr/bin/env python3
"""Find cuts that start or end inside a word or phrase on dialogue lanes. Read-only unless --apply-fades.

  python3 audio_edge_lint.py "<open timeline>" --tracks 1 2 [--ref-stream 2] [--edge-ms 120] [--apply-fades]

Uses the camera's own audio (default stream 3, the camera mic, always live and always in sync with the picture) as the
speech reference for EVERY lane, so it works for recorder lanes too. Per item it reports the level in the first and last
--edge-ms against the item's speech level and noise floor, then:
  OPEN IN SPEECH / CLOSE IN SPEECH   the edge level is above the midpoint between floor and speech (a word is cut)
  and how far (frames) the source runs before it falls to the floor: the handle an edit would need to land in the pause.
With --apply-fades it sets a short fade (2 frames in, 3 frames out) only on the flagged edges, to stop clicks. A fade does
NOT save a clipped word. The real fix is to move the edit into the pause: on builds where SetLeftOffset/SetRightOffset exist
use them; on 21.1.0.14 (no trim API) rebuild the cut on a new timeline with AppendToTimeline ranges widened by the printed
handles and keep the old one (see resolve-editing/references/timeline-assembly.md).
"""
import argparse, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from audio_lane_lint import pcm, SR  # noqa: E402
from resolve_util import connect, timeline_by_name  # noqa: E402


def rms_db(x):
    return 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9) if len(x) else -120.0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("timeline"); ap.add_argument("--tracks", type=int, nargs="+", default=[1])
    ap.add_argument("--ref-stream", type=int, default=2); ap.add_argument("--edge-ms", type=int, default=120)
    ap.add_argument("--max-handle", type=float, default=1.5); ap.add_argument("--apply-fades", action="store_true")
    a = ap.parse_args()
    r, pm, p = connect(); tl = timeline_by_name(p, a.timeline); S = tl.GetStartFrame()
    assert p.GetCurrentTimeline().GetName() == tl.GetName(), "not the open timeline"
    tfps = float(tl.GetSetting("timelineFrameRate")); flagged = 0
    seen = {}
    for tr in a.tracks:
        for it in tl.GetItemListInTrack("audio", tr):
            mpi = it.GetMediaPoolItem(); path = mpi.GetClipProperty("File Path"); fps = float(mpi.GetClipProperty("FPS") or 24)
            s = it.GetSourceStartFrame() / fps; e = it.GetSourceEndFrame() / fps; st = it.GetStart() - S
            key = (st, path)
            if key in seen:  # lanes share the same picture cut: measure once
                res = seen[key]
            else:
                pre, post = a.max_handle, a.max_handle
                x = pcm(path, max(s - pre, 0), (e - s) + pre + post, stream=a.ref_stream)
                if not len(x):
                    raise SystemExit(f"STOP: {os.path.basename(path)} has no audio stream {a.ref_stream}. Pass --ref-stream with the number of a stream that has speech (the first is 0). Nothing was changed.")
                lead = int(round(min(s, pre) * SR)); body = x[lead:lead + int((e - s) * SR)]
                n = SR // 20; k = len(body) // n
                env = 20 * np.log10(np.sqrt((body[:k * n].reshape(k, n) ** 2).mean(1)) + 1e-9)
                speech, floor = float(np.percentile(env, 90)), float(np.percentile(env, 10)); mid = (speech + floor) / 2
                ew = int(SR * a.edge_ms / 1000); o = rms_db(body[:ew]); c = rms_db(body[-ew:])
                def pause_after(arr, start):  # frames until the 50 ms level falls to the floor going forward
                    for j in range(start, len(arr) - n, n // 2):
                        if rms_db(arr[j:j + n]) < floor + 4: return (j - start) / SR
                    return None
                head = x[:lead][::-1]; tail = x[lead + len(body):]
                res = (o, c, mid, speech, floor, pause_after(head, 0), pause_after(tail, 0)); seen[key] = res
            o, c, mid, speech, floor, hh, tt = res
            flags = []
            if o > mid: flags.append("OPEN IN SPEECH, pause %s before the cut" % ("%.2fs (%d fr)" % (hh, round(hh * tfps)) if hh is not None else "not within %.1fs" % a.max_handle))
            if c > mid: flags.append("CLOSE IN SPEECH, pause %s after the cut" % ("%.2fs (%d fr)" % (tt, round(tt * tfps)) if tt is not None else "not within %.1fs" % a.max_handle))
            print(f"A{tr} @{st:5d} {os.path.basename(path)} open {o:6.1f} close {c:6.1f} (floor {floor:.0f}, speech {speech:.0f}) " + ("; ".join(flags) if flags else "clean"))
            if flags:
                flagged += 1
                if a.apply_fades:
                    f = it.GetFades() or {"FadeIn": 0, "FadeOut": 0}
                    fi = 2 if o > mid else f["FadeIn"]; fo = 3 if c > mid else f["FadeOut"]
                    print("    fades set:", it.SetFades({"FadeIn": fi, "FadeOut": fo}), it.GetFades())
    if a.apply_fades: print("saved", pm.SaveProject())
    print(f"{flagged} items with a cut inside speech")
    sys.exit(1 if flagged else 0)


if __name__ == "__main__":
    main()
