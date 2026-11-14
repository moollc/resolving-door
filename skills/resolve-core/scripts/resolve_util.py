"""Shared DaVinci Resolve scripting helpers.

Built from code that ran on a real project, Resolve Studio 21.1.2.10, 9 Nov 2026.
Import from a script in this folder:  from resolve_util import *

Tested as run on 9 Nov: connect, timeline_by_name, signature, tc_from_rel, grab_stills,
clear_marks, insert_native_title (same logic, run inline; the wrapper was not re-run).

Rules baked in (details in references/api-recipes.md):
- fetch the target timeline by name, never assume GetCurrentTimeline()
- exports and file paths must be absolute
- never delete anything here; disable instead
- every write helper restores track locks, marks and playhead in a finally block
"""
import sys
import os
import time
import json
import hashlib

sys.path.append('/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules')
import DaVinciResolveScript as D  # noqa: E402


def connect():
    """Return (resolve, project_manager, project). Raises if Resolve is not reachable."""
    r = D.scriptapp('Resolve')
    if not r:
        raise RuntimeError('Resolve not reachable')
    pm = r.GetProjectManager()
    return r, pm, pm.GetCurrentProject()


def timeline_by_name(project, name):
    """Find a timeline by exact name (None if absent). Does not make it current."""
    for i in range(1, project.GetTimelineCount() + 1):
        t = project.GetTimelineByIndex(i)
        if t.GetName() == name:
            return t
    return None


def current_timeline_named(name):
    """Return (resolve, pm, project, timeline) and assert the OPEN timeline is `name`.

    Writes (enable states, inserts, marks, locks) are refused on a timeline that is not current."""
    r, pm, p = connect()
    tl = p.GetCurrentTimeline()
    if not tl or tl.GetName() != name:
        raise SystemExit(
            'STOP: the open timeline is %r, not %r. Writes are refused on a timeline that is not open, and the '
            'editor switched it. Do NOT switch timelines yourself. Tell the user, and ask which timeline to use '
            '(or to open %r).' % (tl and tl.GetName(), name, name))
    return r, pm, p, tl


def tc_from_rel(rel, fps=24, start_hour=1):
    """Frame offset from timeline start -> timecode string (non-drop). Timeline start 01:00:00:00 by default."""
    ff = rel % fps
    s = (rel // fps) % 60
    m = (rel // (fps * 60)) % 60
    h = rel // (fps * 3600) + start_hour
    return '%02d:%02d:%02d:%02d' % (h, m, s, ff)


def signature(tl, video_tracks=None, audio=True):
    """Hash of (kind, track, name, start, end, enabled) for the chosen tracks. Use before and after a write
    to prove that everything you did not mean to touch is unchanged. Returns (sha1, item_count)."""
    rows = []
    vt = video_tracks if video_tracks is not None else range(1, tl.GetTrackCount('video') + 1)
    for k in vt:
        for it in tl.GetItemListInTrack('video', k) or []:
            rows.append(('v', k, it.GetName(), it.GetStart(), it.GetEnd(), it.GetClipEnabled()))
    if audio:
        for k in range(1, tl.GetTrackCount('audio') + 1):
            for it in tl.GetItemListInTrack('audio', k) or []:
                rows.append(('a', k, it.GetName(), it.GetStart(), it.GetEnd(), it.GetClipEnabled()))
    return hashlib.sha1(json.dumps(sorted(rows), default=str).encode()).hexdigest(), len(rows)


def clear_marks(tl):
    """Clear timeline in/out marks (Timeline.ClearMarkInOut exists on 21.1). Use after any Insert that needs marks."""
    return tl.ClearMarkInOut('all')


def grab_stills(timeline_name, rel_frames, outdir, tag, settle=0.5):
    """Export viewer stills at timeline offsets. ABSOLUTE outdir only.

    Needs the Color page (the viewer follows the playhead there; on Edit the same frame comes back), so it
    switches page and restores page and playhead afterwards. The first export after a page switch can be stale:
    a warm-up export is made and discarded. Tell the editor the viewer will jump. Returns [(frame, ok, path)]."""
    assert os.path.isabs(outdir), 'outdir must be absolute'
    r, pm, p, tl = current_timeline_named(timeline_name)
    os.makedirs(outdir, exist_ok=True)
    page = r.GetCurrentPage()
    tc0 = tl.GetCurrentTimecode()
    out = []
    try:
        r.OpenPage('color')
        time.sleep(0.8)
        tl.SetCurrentTimecode(tc_from_rel(rel_frames[0]))
        time.sleep(0.4)
        p.ExportCurrentFrameAsStill(os.path.join(outdir, '_warm.png'))
        time.sleep(0.4)
        for f in rel_frames:
            tl.SetCurrentTimecode(tc_from_rel(f))
            time.sleep(settle)
            path = os.path.join(outdir, '%s_%05d.png' % (tag, f))
            out.append((f, p.ExportCurrentFrameAsStill(path), path))
            time.sleep(0.2)
    finally:
        r.OpenPage(page)
        tl.SetCurrentTimecode(tc0)
    return out


def insert_native_title(tl, template, work_track, in_rel, out_rel_inclusive, final_track=None):
    """Insert an installed Fusion title template over [in_rel, out_rel_inclusive] (offsets from timeline start).

    Measured rule (21.1.2.10): InsertFusionTitleIntoTimeline lands on the LOWEST UNLOCKED video track.
    So lock every video track below `work_track` and all audio, insert, unlock. A title can NOT be inserted on a
    higher track by locking the lower ones when `work_track` is also locked or when a locked track sits above
    with items; to end up higher, insert on `work_track` and pass `final_track` to MoveItems it up.
    Returns the item. Marks, locks and playhead are restored. Raises AssertionError if the insert returns None
    (nothing was added; check the lock rule before retrying)."""
    S = tl.GetStartFrame()
    tc0 = tl.GetCurrentTimecode()
    locks = []
    item = None
    try:
        for n in range(1, work_track):
            assert tl.SetTrackLock('video', n, True)
            locks.append(('video', n))
        for n in range(1, tl.GetTrackCount('audio') + 1):
            if not tl.GetIsTrackLocked('audio', n):
                assert tl.SetTrackLock('audio', n, True)
                locks.append(('audio', n))
        assert tl.SetMarkInOut(in_rel, out_rel_inclusive, 'video')
        item = tl.InsertFusionTitleIntoTimeline(template)
    finally:
        for kind, n in locks:
            tl.SetTrackLock(kind, n, False)
        tl.ClearMarkInOut('all')
        tl.SetCurrentTimecode(tc0)
    assert item, 'insert failed (lowest-unlocked-track rule?)'
    if final_track and final_track != work_track:
        assert tl.MoveItems([item], {'trackIndex': final_track}), 'MoveItems failed'
    return item


def macro_inputs(item):
    """For a title built as a MacroOperator template: (macro_tool, {input name: [INPS_ID, ...]}).
    Names repeat (colour channels show as 'Green 1'), so keep the list per name."""
    comp = item.GetFusionCompByIndex(1)
    macro = [t for t in comp.GetToolList(False).values() if t.ID == 'MacroOperator'][0]
    names = {}
    for v in macro.GetInputList().values():
        a = v.GetAttrs()
        names.setdefault(a.get('INPS_Name'), []).append(a.get('INPS_ID'))
    return macro, names


def set_macro_input(item, name, value, index=0):
    """Set a published macro input by its Inspector name and return (ok, readback)."""
    macro, names = macro_inputs(item)
    iid = names[name][index]
    ok = macro.SetInput(iid, value)
    return ok, macro.GetInput(iid)
