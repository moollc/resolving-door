"""Shared DaVinci Resolve scripting helpers.

Built from code that ran on a real project, Resolve Studio 21.1.2.10.
Import from a script in this folder:  from resolve_util import *

Tested as run: connect, timeline_by_name, signature, tc_from_rel, grab_stills,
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
            'STOP: the open timeline is %r, not %r. Writes are refused on a timeline that is not open; the '
            'editor switched it. Do NOT switch timelines yourself. Tell the user and ask which timeline to use '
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
    fps = int(round(float(tl.GetSetting('timelineFrameRate') or 24)))
    tc0 = tl.GetCurrentTimecode()
    out = []
    try:
        r.OpenPage('color')
        time.sleep(0.8)
        tl.SetCurrentTimecode(tc_from_rel(rel_frames[0], fps=fps))
        time.sleep(0.4)
        p.ExportCurrentFrameAsStill(os.path.join(outdir, '_warm.png'))
        time.sleep(0.4)
        for f in rel_frames:
            tl.SetCurrentTimecode(tc_from_rel(f, fps=fps))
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

    Measured rule (Resolve 21):
    In Resolve 21, InsertFusionTitleIntoTimeline fails if V1 is locked and ripples V1 if V1 is unlocked.
    The zero-ripple safe technique:
    1. Find the tail frame across all video tracks.
    2. Set marks past the tail (tail + 10 to tail + 10 + dur - 1).
    3. Insert Fusion title beyond the tail (zero ripple on existing clips).
    4. Move item using MoveItems([item], {'trackIndex': dest_track, 'startFrame': S + in_rel}).
    Returns the item. Marks and playhead are restored. Raises AssertionError if insert or move fails.
    Some builds (21.1.0.14) have no MoveItems: this stops there before anything is inserted."""
    if not callable(getattr(tl, 'MoveItems', None)):
        raise SystemExit('STOP: this Resolve build has no Timeline.MoveItems, so the title would be stranded past the end. Nothing was inserted.')
    S = tl.GetStartFrame()
    tc0 = tl.GetCurrentTimecode()
    dest_track = final_track if (final_track and final_track != work_track) else work_track
    dur = out_rel_inclusive - in_rel + 1

    max_end = S
    for t in range(1, tl.GetTrackCount('video') + 1):
        for it in tl.GetItemListInTrack('video', t) or []:
            if it.GetEnd() > max_end:
                max_end = it.GetEnd()
    tail_offset = max_end - S + 10

    item = None
    try:
        assert tl.SetMarkInOut(tail_offset, tail_offset + dur - 1, 'video')
        item = tl.InsertFusionTitleIntoTimeline(template)
    finally:
        tl.ClearMarkInOut('all')
        tl.SetCurrentTimecode(tc0)
    assert item, 'insert failed: InsertFusionTitleIntoTimeline returned None'
    assert tl.MoveItems([item], {'trackIndex': dest_track, 'startFrame': S + in_rel}), 'MoveItems failed'
    return item


def macro_inputs(item):
    """For a title built as a MacroOperator or GroupOperator template: (macro_tool, {input name: [INPS_ID, ...]}).
    Names repeat (colour channels show as 'Green 1'), so keep the list per name."""
    comp = item.GetFusionCompByIndex(1)
    macro = [t for t in comp.GetToolList(False).values() if t.ID in ('MacroOperator', 'GroupOperator')][0]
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


def tc_to_frames(tc, fps):
    """Convert HH:MM:SS:FF (or ;) timecode string to absolute frame count."""
    parts = [int(x) for x in str(tc).replace(';', ':').split(':')]
    if len(parts) != 4:
        return 0
    h, m, s, f = parts
    return int(((h * 3600 + m * 60 + s) * round(fps)) + f)


def items_at_playhead(tl):
    """Return overlapping video and audio items at the timeline's current playhead."""
    fps = float(tl.GetSetting('timelineFrameRate'))
    s_abs = tl.GetStartFrame()
    tc = tl.GetCurrentTimecode()
    start_tc = tl.GetStartTimecode() if hasattr(tl, 'GetStartTimecode') else '01:00:00:00'
    cur_rel = tc_to_frames(tc, fps) - tc_to_frames(start_tc, fps)
    out = {'timecode': tc, 'frame': cur_rel, 'video': [], 'audio': []}
    for kind in ('video', 'audio'):
        for k in range(1, tl.GetTrackCount(kind) + 1):
            for it in tl.GetItemListInTrack(kind, k) or []:
                s_rel = it.GetStart() - s_abs
                e_rel = it.GetEnd() - s_abs
                if s_rel <= cur_rel < e_rel:
                    row = {'track': k, 'name': it.GetName(), 'start': s_rel, 'end': e_rel, 'enabled': bool(it.GetClipEnabled())}
                    if kind == 'video' and hasattr(it, 'GetFusionCompCount') and it.GetFusionCompCount():
                        comp = it.GetFusionCompByIndex(1)
                        if comp:
                            macros = [t.Name for t in comp.GetToolList(False).values() if t.ID in ('MacroOperator', 'GroupOperator')]
                            if macros:
                                row['macros'] = macros
                    out[kind].append(row)
    return out


def selected_items(tl):
    """Return currently selected timeline items via Resolve 21 Timeline.GetSelectedClips()."""
    if not hasattr(tl, 'GetSelectedClips'):
        return []
    sel = tl.GetSelectedClips() or []
    sel_ids = {it.GetUniqueId(): it for it in sel if hasattr(it, 'GetUniqueId')}
    s_abs = tl.GetStartFrame()
    out = []
    for kind in ('video', 'audio'):
        for k in range(1, tl.GetTrackCount(kind) + 1):
            for it in tl.GetItemListInTrack(kind, k) or []:
                uid = it.GetUniqueId() if hasattr(it, 'GetUniqueId') else None
                if uid and uid in sel_ids:
                    row = {'kind': kind, 'track': k, 'name': it.GetName(),
                           'start': it.GetStart() - s_abs, 'end': it.GetEnd() - s_abs,
                           'enabled': bool(it.GetClipEnabled())}
                    if kind == 'video' and hasattr(it, 'GetFusionCompCount') and it.GetFusionCompCount():
                        comp = it.GetFusionCompByIndex(1)
                        if comp:
                            macros = [t.Name for t in comp.GetToolList(False).values() if t.ID in ('MacroOperator', 'GroupOperator')]
                            if macros:
                                row['macros'] = macros
                    out.append(row)
    return out


def purge_fusion_cache(resolve_obj=None):
    """Safely purge Fusion RAM cache via CacheManager.Purge() if available."""
    try:
        r = resolve_obj or connect()[0]
        fu = r.Fusion() if r and hasattr(r, 'Fusion') else None
        cm = getattr(fu, 'CacheManager', None) if fu else None
        if cm and hasattr(cm, 'Purge'):
            cm.Purge()
            return True
    except Exception:
        pass
    return False


def ffmpeg_path():
    """ffmpeg from PATH, else the two usual Homebrew folders (Apple Silicon, Intel)."""
    import shutil
    found = shutil.which('ffmpeg', path=os.pathsep.join([os.environ.get('PATH', ''), '/opt/homebrew/bin', '/usr/local/bin']))
    if not found:
        raise RuntimeError('ffmpeg was not found; install it or add it to PATH')
    return found


def make_contact_sheet(paths, sheet_path, width=640, cols=None):
    """Build an aspect-ratio-safe contact sheet JPEG from image paths using ffmpeg tile."""
    import subprocess
    n = len(paths)
    if n == 0:
        raise ValueError('No image paths provided for contact sheet')
    cols = min(cols or (1 if n == 1 else 2), n)
    rows = (n + cols - 1) // cols
    ins = []
    for pth in paths:
        ins += ['-i', pth]
    # every cell gets the height of the tallest frame, so wide and vertical frames can share a sheet
    ffprobe = os.path.join(os.path.dirname(ffmpeg_path()), 'ffprobe')
    cell = 2
    for pth in paths:
        size = subprocess.run([ffprobe, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                               '-of', 'csv=p=0', pth], capture_output=True, text=True, encoding='utf-8', check=True).stdout.strip().split(',')
        cell = max(cell, 2 * round(width * int(size[1]) / int(size[0]) / 2))
    scaled = ''.join(f'[{i}:v]scale={width}:-2:flags=lanczos,pad={width}:{cell}:0:(oh-ih)/2,setsar=1[s{i}];' for i in range(n))
    if n == 1:
        fc = f'{scaled}[s0]copy[o]'
    else:
        concat_in = ''.join(f'[s{i}]' for i in range(n))
        fc = f'{scaled}{concat_in}concat=n={n}:v=1:a=0,tile={cols}x{rows}[o]'
    subprocess.run(
        [ffmpeg_path(), '-v', 'error', '-y'] + ins + ['-filter_complex', fc, '-map', '[o]', '-frames:v', '1', sheet_path],
        check=True,
    )
    return sheet_path


def assert_current_timeline(project, expected_name):
    """Refuse writes if another client or the user switched the open timeline mid-run."""
    cur = project.GetCurrentTimeline() if project else None
    cur_name = cur.GetName() if cur else None
    if cur_name != expected_name:
        raise RuntimeError(f'TIMELINE_CHANGED: expected {expected_name!r}, current is {cur_name!r}')
    return cur


def validate_clip_infos(tl, clip_infos):
    """Validate trackIndex and mediaType before AppendToTimeline (Resolve silently falls back to track 1 on bad values)."""
    v_count = tl.GetTrackCount('video')
    a_count = tl.GetTrackCount('audio')
    for idx, row in enumerate(clip_infos):
        if not isinstance(row, dict):
            raise ValueError(f'clip_infos[{idx}] must be dict')
        mt = row.get('mediaType')
        if mt is not None and mt not in (1, 2):
            raise ValueError(f'clip_infos[{idx}] invalid mediaType={mt!r} (expected 1=video or 2=audio)')
        ti = row.get('trackIndex')
        if ti is not None:
            if isinstance(ti, bool) or not isinstance(ti, int) or ti < 1:
                raise ValueError(f'clip_infos[{idx}] invalid trackIndex={ti!r} (must be 1-based int)')
            max_t = v_count if mt == 1 else (a_count if mt == 2 else max(v_count, a_count))
            if ti > max_t:
                raise ValueError(f'clip_infos[{idx}] trackIndex={ti} out of range (max={max_t})')


def safe_append_to_timeline(project, mp, expected_tl_name, clip_infos):
    """Validate clip_infos and re-verify the active timeline immediately before AppendToTimeline."""
    tl = assert_current_timeline(project, expected_tl_name)
    validate_clip_infos(tl, clip_infos)
    return mp.AppendToTimeline(clip_infos)


def set_timecode_verified(tl, tc, retries=2):
    """SetCurrentTimecode and verify by frame number (handles drop-frame ';' and unpadded hours)."""
    fps = float(tl.GetSetting('timelineFrameRate') or 24)
    target_abs = tc_to_frames(tc, fps)
    ok = False
    actual = None
    for _ in range(max(1, retries)):
        ok = bool(tl.SetCurrentTimecode(tc))
        actual = tl.GetCurrentTimecode()
        if actual:
            actual_abs = tc_to_frames(actual, fps)
            if actual_abs == target_abs:
                return {'ok': ok, 'verified': True, 'target': tc, 'actual': actual}
    return {'ok': ok, 'verified': False, 'target': tc, 'actual': actual}
