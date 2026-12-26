#!/usr/bin/env python3
"""Guard and lint Fusion motion graphics against control removal, hidden-control traps and user-edit regression.

  python3 gfx_guard.py snapshot "<timeline>" /abs/gfx_before.json [--track 6]
  python3 gfx_guard.py lint     "<timeline>" [--track 6] [--setting-dir "/abs/path/to/Templates"]
  python3 gfx_guard.py diff     "<timeline>" /abs/gfx_before.json [--track 6] [--allow-removed Op.Input] [--allow-value-change Op.Param]
  python3 gfx_guard.py diff-setting /abs/before.setting /abs/after.setting [--allow-removed Name1,Name2]
  python3 gfx_guard.py inspect  "<timeline>" <track> <start_rel>
  python3 gfx_guard.py replace-in-place "<timeline>" <track> <start_rel> /abs/path/Template.setting --registered-template /abs/path/Installed.setting [--backup-track N] [--preserve-transform] [--set "Key=Val" ...]

Rules enforced:
1. Maximum User Control Mandate: Every active TextPlus, Card Mask, Card/BG Color, Logo Transform/Merge and Master Transform must expose its full set of editable controls in the Edit Page Inspector unless the user explicitly requested removal.
2. Hidden-Control Trap Check:
   - Never bind TextPlus.LineSpacing or TextPlus.CharacterSpacing (which live on the Transform tab and hide when SelectTransform != 2 or != 0). Always bind LineSpacingClone and CharacterSpacingClone (Page=Text, INPB_IgnoreVisible=1).
   - Never bind TextPlus.Red1/Green1/Blue1 alone without Clone when SelectElement=2; always bind Red1Clone, Green1Clone, Blue1Clone, Alpha1Clone.
   - Always set SelectElement=2 and Select=2 on TextPlus so Drop Shadow (Alpha3, SoftnessX3, Offset3) has INPB_IC_Visible=True.
   - Never leave CtrlWShown = false on inner interactive tools in .setting files (causes Resolve to hide controls in the Edit Page Inspector).
3. Zero Regression Check (diff):
   - Fails if any previously published control (SourceOp.Source) or inner tool was removed without --allow-removed.
   - Fails if any live user-edited parameter value (text, size, position, spacing, font, color, card size) regressed during a re-wrap or template upgrade.
"""
import sys
import os
import re
import json
import math
import fnmatch
import tempfile

WORK = tempfile.mkdtemp(prefix='gfx_guard_')


def matches_any_pattern(val, patterns):
    return any(fnmatch.fnmatchcase(val, pat) for pat in patterns)


def values_equal(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(float(a), float(b), abs_tol=1e-5)
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(values_equal(a[k], b[k]) for k in a)
    return a == b

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from resolve_util import connect, timeline_by_name  # noqa: E402

REQUIRED_TEXTPLUS_SOURCES = [
    'StyledText',
    'Font',
    'Style',
    'Red1Clone',
    'Green1Clone',
    'Blue1Clone',
    'Alpha1Clone',
    'Size',
    'LineSpacingClone',
    'CharacterSpacingClone',
    'VerticalJustificationTop',
    'VerticalJustificationCenter',
    'VerticalJustificationBottom',
    'VerticalTopCenterBottom',
    'HorizontalJustificationLeft',
    'HorizontalJustificationCenter',
    'HorizontalJustificationRight',
    'HorizontalLeftCenterRight',
    'Strikeout',
    'Underline',
    'Center',
    'Alpha3',
    'SoftnessX3',
    'Offset3',
]

FORBIDDEN_TEXTPLUS_SOURCES = {
    'LineSpacing': 'Use LineSpacingClone (LineSpacing on Transform page has INPB_IC_Visible=False when SelectTransform!=2)',
    'CharacterSpacing': 'Use CharacterSpacingClone (CharacterSpacing on Transform page hides when SelectTransform=2)',
    'Red1': 'Use Red1Clone (Red1 on Shading page hides when SelectElement=2)',
    'Green1': 'Use Green1Clone (Green1 on Shading page hides when SelectElement=2)',
    'Blue1': 'Use Blue1Clone (Blue1 on Shading page hides when SelectElement=2)',
}

UPGRADE_EQUIVALENTS = {
    'LineSpacing': 'LineSpacingClone',
    'CharacterSpacing': 'CharacterSpacingClone',
    'Red1': 'Red1Clone',
    'Green1': 'Green1Clone',
    'Blue1': 'Blue1Clone',
}


def parse_published_inputs_from_group(grp):
    """Extract ordered list of (input_id, label, source_op, source_input) from a live GroupOperator."""
    tmp = os.path.join(WORK, 'group.setting')
    grp.SaveSettings(tmp)
    with open(tmp, 'r', encoding='utf-8') as f:
        txt = f.read()
    m = re.search(r'Inputs\s*=\s*ordered\(\)\s*\{\s*(.*?)\n\t\t\t\},\s*\n\t\t\tOutputs', txt, re.S)
    if not m:
        return []
    inp_block = m.group(1)
    out = []
    for im in re.finditer(r'(\w+)\s*=\s*InstanceInput\s*\{(.*?)\}', inp_block, re.S):
        iid = im.group(1)
        body = im.group(2)
        sop = re.search(r'SourceOp\s*=\s*"([^"]+)"', body)
        src = re.search(r'Source\s*=\s*"([^"]+)"', body)
        nm = re.search(r'Name\s*=\s*"([^"]+)"', body)
        pg = re.search(r'Page\s*=\s*"([^"]+)"', body)
        out.append({
            'id': iid,
            'source_op': sop.group(1) if sop else None,
            'source': src.group(1) if src else None,
            'name': nm.group(1) if nm else None,
            'page': pg.group(1) if pg else None,
        })
    return out


def capture_tool_values(t):
    """Capture user-editable parameter values for a live Fusion tool."""
    tid = t.ID
    attrs = t.GetAttrs()
    passthru = bool(attrs.get('TOOLB_PassThrough', False))
    vals = {'id': tid, 'pass_through': passthru, 'params': {}}
    if tid == 'TextPlus':
        for k in ['StyledText', 'Font', 'Style', 'Size', 'LineSpacingClone', 'CharacterSpacingClone',
                  'Center', 'Red1', 'Green1', 'Blue1', 'Alpha3', 'SoftnessX3', 'Offset3',
                  'SelectElement', 'HorizontalLeftCenterRight', 'VerticalTopCenterBottom']:
            vals['params'][k] = t.GetInput(k)
        vals['vis'] = {
            k: bool(getattr(t, k, None) and getattr(t, k).GetAttrs().get('INPB_IC_Visible'))
            for k in ('LineSpacingClone', 'CharacterSpacingClone', 'Red1Clone', 'Alpha3', 'SoftnessX3')
        }
    elif tid == 'RectangleMask':
        for k in ['Center', 'Width', 'Height', 'CornerRadius']:
            vals['params'][k] = t.GetInput(k)
    elif tid == 'Background':
        for k in ['Type', 'TopLeftRed', 'TopLeftGreen', 'TopLeftBlue', 'TopLeftAlpha',
                  'TopRightRed', 'TopRightGreen', 'TopRightBlue', 'TopRightAlpha']:
            vals['params'][k] = t.GetInput(k)
    elif tid in ('Merge', 'Transform'):
        for k in ['Center', 'Size']:
            vals['params'][k] = t.GetInput(k)
    elif tid == 'Shadow':
        for k in ['Alpha', 'Softness']:
            vals['params'][k] = t.GetInput(k)
    anims = {}
    try:
        inps = t.GetInputList() or {}
        for inp in inps.values():
            ia = inp.GetAttrs() or {}
            iid = ia.get('INPS_ID')
            if not iid:
                continue
            conn = inp.GetConnectedOutput()
            if conn is not None:
                ctool = conn.GetTool() if hasattr(conn, 'GetTool') else None
                anims[iid] = {'connected': ctool.ID if ctool else 'Connected', 'tool_name': ctool.Name if ctool else ''}
            expr = inp.GetExpression() if hasattr(inp, 'GetExpression') else None
            if expr:
                anims.setdefault(iid, {})['expression'] = expr
    except Exception:
        pass
    if anims:
        vals['animations'] = anims
    return vals


def find_all_gfx_tracks(tl, track_arg=None):
    if track_arg is not None:
        return [track_arg]
    tracks = []
    for tr in range(tl.GetTrackCount('video'), 0, -1):
        items = [it for it in (tl.GetItemListInTrack('video', tr) or []) if it.GetClipEnabled() and it.GetFusionCompCount() > 0]
        if items:
            tracks.append(tr)
    if not tracks:
        raise SystemExit('STOP: no enabled Fusion video track found on timeline %r' % tl.GetName())
    return tracks


def find_target_track(tl, track_arg):
    return find_all_gfx_tracks(tl, track_arg)[0]


def dump_comp_state(tl, track_idx, include_disabled=False):
    s = tl.GetStartFrame()
    items = [
        it for it in (tl.GetItemListInTrack('video', track_idx) or [])
        if (include_disabled or it.GetClipEnabled()) and it.GetFusionCompCount() > 0
    ]
    out = []
    for it in items:
        comp = it.GetFusionCompByIndex(1)
        tools = comp.GetToolList(False)
        grp = None
        inner_tools = {}
        for t in tools.values():
            if t.ID in ('GroupOperator', 'MacroOperator'):
                grp = t
            elif t.ID != 'MediaOut':
                inner_tools[t.Name] = capture_tool_values(t)
        pub_inputs = parse_published_inputs_from_group(grp) if grp else []
        all_props = it.GetProperty() or {}
        xf = {k: all_props.get(k) for k in ('Pan', 'Tilt', 'ZoomX', 'ZoomY', 'ZoomGang', 'RotationAngle', 'Opacity')}
        out.append({
            'start_rel': it.GetStart() - s,
            'end_rel': it.GetEnd() - s,
            'clip_name': it.GetName(),
            'group_name': grp.Name if grp else None,
            'transform': xf,
            'published_inputs': pub_inputs,
            'tools': inner_tools,
        })
    return out


def lint_items(items_state, setting_dir=None):
    errors = []
    for item in items_state:
        span = f"[{item['start_rel']}-{item['end_rel']}] ({item['group_name'] or item['clip_name']})"
        if not item['group_name']:
            errors.append(f"{span}: Missing GroupOperator/MacroOperator wrapper (multi-node comps without GroupOperator only expose 1 tool on the Edit Page)")
            continue

        pub_pairs = {(p['source_op'], p['source']) for p in item['published_inputs']}

        # 1. Check forbidden hidden TextPlus sources
        for p in item['published_inputs']:
            sop, src = p['source_op'], p['source']
            tinfo = item['tools'].get(sop)
            if tinfo and tinfo['id'] == 'TextPlus' and src in FORBIDDEN_TEXTPLUS_SOURCES:
                errors.append(f"{span}: Forbidden hidden binding {sop}.{src} -> {FORBIDDEN_TEXTPLUS_SOURCES[src]}")

        # 2. Check every active tool for required published controls
        for tname, tinfo in item['tools'].items():
            if tinfo['pass_through']:
                continue
            tid = tinfo['id']
            if tid == 'TextPlus':
                for req in REQUIRED_TEXTPLUS_SOURCES:
                    if (tname, req) not in pub_pairs:
                        errors.append(f"{span}: Active TextPlus '{tname}' is missing published control '{req}'")
                vis = tinfo.get('vis', {})
                for vk, is_vis in vis.items():
                    if not is_vis:
                        errors.append(f"{span}: TextPlus '{tname}' control '{vk}' has INPB_IC_Visible=False (ensure SelectElement=2 and use *Clone inputs)")
            elif tid == 'RectangleMask' and ('Card' in tname or 'Panel' in tname or 'Frame' in tname):
                for req in ['Center', 'Width', 'Height', 'CornerRadius']:
                    if (tname, req) not in pub_pairs:
                        errors.append(f"{span}: Card mask '{tname}' is missing published control '{req}'")
            elif tid == 'Background' and ('Card' in tname or 'BG_Sponsor' in tname):
                for req in ['TopLeftRed', 'TopLeftGreen', 'TopLeftBlue', 'TopLeftAlpha']:
                    if (tname, req) not in pub_pairs:
                        errors.append(f"{span}: Background '{tname}' is missing published color control '{req}'")
            elif tid == 'Merge' and tname.startswith('Place_Logo_'):
                for req in ['Center', 'Size']:
                    if (tname, req) not in pub_pairs:
                        errors.append(f"{span}: Sponsor logo '{tname}' is missing published control '{req}'")
            elif tid == 'Transform' and 'Master' in tname:
                for req in ['Center', 'Size']:
                    if (tname, req) not in pub_pairs:
                        errors.append(f"{span}: Master transform '{tname}' is missing published control '{req}'")

    if setting_dir and os.path.isdir(setting_dir):
        for fn in sorted(os.listdir(setting_dir)):
            if not fn.endswith('.setting'):
                continue
            fpath = os.path.join(setting_dir, fn)
            with open(fpath, 'r', encoding='utf-8') as f:
                stxt = f.read()
            if re.search(r'^\s*CtrlWShown\s*=\s*false,', stxt, re.M):
                errors.append(f"Setting file {fn}: Contains 'CtrlWShown = false,' which suppresses inner tool controls in the Edit Page Inspector")
    return errors


def get_tl(name, allow_switch=False):
    r, pm, p = connect()
    tl = timeline_by_name(p, name)
    if tl is None:
        raise SystemExit('no timeline named %r' % name)
    cur = p.GetCurrentTimeline()
    cur_name = cur.GetName() if cur else None
    if cur_name != name and not allow_switch:
        raise SystemExit(f"STOP: target timeline {name!r} is not the open timeline ({cur_name!r}). Do not switch timelines while the user is editing.")
    return p, tl, (cur_name == name)


def cmd_snapshot(tl_name, path, track_arg, allow_switch=False):
    assert os.path.isabs(path), 'path must be absolute'
    p, tl, is_open = get_tl(tl_name, allow_switch=allow_switch)
    prev_tl = p.GetCurrentTimeline() if not is_open else None
    if not is_open:
        p.SetCurrentTimeline(tl)
    try:
        tr = find_target_track(tl, track_arg)
        items_state = dump_comp_state(tl, tr, include_disabled=(track_arg is not None))
        data = {'timeline': tl_name, 'track': tr, 'items': items_state}
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, default=str)
        total_pub = sum(len(x['published_inputs']) for x in items_state)
        print(f"gfx_guard snapshot: {len(items_state)} GFX items on V{tr} ({total_pub} published controls) -> {path}")
    finally:
        if prev_tl is not None:
            p.SetCurrentTimeline(prev_tl)


def cmd_lint(tl_name, track_arg, setting_dir, allow_switch=False):
    p, tl, is_open = get_tl(tl_name, allow_switch=allow_switch)
    prev_tl = p.GetCurrentTimeline() if not is_open else None
    if not is_open:
        p.SetCurrentTimeline(tl)
    try:
        tracks = find_all_gfx_tracks(tl, track_arg)
        all_errors = []
        total_items = 0
        total_pub = 0
        for tr in tracks:
            items_state = dump_comp_state(tl, tr, include_disabled=(track_arg is not None))
            total_items += len(items_state)
            total_pub += sum(len(x['published_inputs']) for x in items_state)
            for e in lint_items(items_state, setting_dir=setting_dir):
                all_errors.append(f"V{tr} {e}")
        if all_errors:
            for e in all_errors:
                print("CHECK FAILED:", e)
            print(f"STOP: {len(all_errors)} motion graphics lint failure(s) on {tl_name} (tracks {tracks}).")
            return 1
        print(f"OK: {total_items} GFX items on {tl_name} (tracks {tracks}) passed all control & visibility checks ({total_pub} published controls verified).")
        return 0
    finally:
        if prev_tl is not None:
            p.SetCurrentTimeline(prev_tl)


def cmd_diff(tl_name, path, track_arg, allow_removed, allow_val_change, setting_dir, allow_switch=False):
    before = json.load(open(path, 'r', encoding='utf-8'))
    p, tl, is_open = get_tl(tl_name, allow_switch=allow_switch)
    prev_tl = p.GetCurrentTimeline() if not is_open else None
    if not is_open:
        p.SetCurrentTimeline(tl)
    try:
        tr = track_arg if track_arg is not None else before.get('track')
        tr = find_target_track(tl, tr)
        now_items = dump_comp_state(tl, tr, include_disabled=(tr is not None))
        errors = lint_items(now_items, setting_dir=setting_dir)

        before_by_span = {(x['start_rel'], x['end_rel']): x for x in before['items']}
        now_by_span = {(x['start_rel'], x['end_rel']): x for x in now_items}

        for span, b_item in before_by_span.items():
            if span not in now_by_span:
                errors.append(f"[{span[0]}-{span[1]}]: GFX item existed before but is missing on V{tr}")
                continue
            n_item = now_by_span[span]

            # 0. Check Edit Page Transform if captured
            if 'transform' in b_item and 'transform' in n_item:
                for xk, bv in b_item['transform'].items():
                    vkey = f"Clip.{xk}"
                    if matches_any_pattern(vkey, allow_val_change):
                        continue
                    nv = n_item['transform'].get(xk)
                    if not values_equal(bv, nv):
                        errors.append(f"[{span[0]}-{span[1]}]: EDIT PAGE TRANSFORM REGRESSED on {vkey}: before={bv!r} -> after={nv!r}")

            # 1. Check for removed published controls
            n_pairs = {(p['source_op'], p['source']) for p in n_item['published_inputs']}
            for p_old in b_item['published_inputs']:
                sop, src = p_old['source_op'], p_old['source']
                key = f"{sop}.{src}"
                upgraded_src = UPGRADE_EQUIVALENTS.get(src, src)
                if (sop, src) not in n_pairs and (sop, upgraded_src) not in n_pairs and key not in allow_removed:
                    errors.append(f"[{span[0]}-{span[1]}]: REMOVED CONTROL {key} ({p_old.get('name')})")

            # 2. Check for removed inner tools, removed animations, or regressed user-edited values
            for tname, b_tinfo in b_item['tools'].items():
                if tname not in n_item['tools']:
                    if tname not in allow_removed:
                        errors.append(f"[{span[0]}-{span[1]}]: REMOVED INNER TOOL '{tname}' (disable with TOOLB_PassThrough=True instead of deleting)")
                    continue
                n_tinfo = n_item['tools'][tname]
                for ak, b_anim in b_tinfo.get('animations', {}).items():
                    vkey = f"{tname}.{ak}"
                    if matches_any_pattern(vkey, allow_val_change):
                        continue
                    n_anim = n_tinfo.get('animations', {}).get(ak)
                    if n_anim != b_anim:
                        errors.append(f"[{span[0]}-{span[1]}]: ANIMATION/MODIFIER REGRESSED on {vkey}: before={b_anim!r} -> after={n_anim!r}")
                for pk, b_val in b_tinfo.get('params', {}).items():
                    if pk == 'SelectElement':
                        continue
                    vkey = f"{tname}.{pk}"
                    if matches_any_pattern(vkey, allow_val_change):
                        continue
                    n_val = json.loads(json.dumps(n_tinfo.get('params', {}).get(pk), default=str))
                    if not values_equal(b_val, n_val):
                        errors.append(f"[{span[0]}-{span[1]}]: USER VALUE REGRESSED on {vkey}: before={b_val!r} -> after={n_val!r}")

        if errors:
            for e in errors:
                print("CHECK FAILED:", e)
            print(f"STOP: {len(errors)} regression/lint failure(s) detected on {tl_name} V{tr}.")
            return 1
        print(f"OK: 0 regressions across {len(now_items)} GFX items on {tl_name} V{tr}; all controls and user edits preserved.")
        return 0
    finally:
        if prev_tl is not None:
            p.SetCurrentTimeline(prev_tl)


# ============================================================================
# Reusable GroupOperator Builder & In-Place Replacement Helpers
# ============================================================================

def extract_tool_block(tool, section_label=None, num_inputs=24):
    """Extract a live Fusion tool's block via SaveSettings, strip CtrlWShown=false,
    ensure SelectElement=2 on TextPlus and optionally inject a collapsible LabelControl header."""
    if tool.ID == 'TextPlus':
        tool.SetInput('SelectElement', 2)
        tool.SetInput('Select', 2)
    tmp = os.path.join(WORK, 'tool.setting')
    tool.SaveSettings(tmp)
    with open(tmp, 'r', encoding='utf-8') as f:
        txt = f.read().strip()
    m = re.search(r'Tools\s*=\s*ordered\(\)\s*\{\s*(.*)\s*\}\s*\}$', txt, re.S)
    assert m, f"Failed to parse SaveSettings for {tool.Name}"
    block = m.group(1)
    block = re.sub(r'^\s*CtrlWShown\s*=\s*false,\s*\n', '', block, flags=re.M)
    if section_label is not None:
        block = re.sub(
            r'(Inputs\s*=\s*\{\s*\n)',
            r'\1\t\t\t\tSectionHeader = Input { Value = 1, },\n',
            block,
            count=1
        )
        uc = (
            f',\n\t\t\tUserControls = ordered() {{\n'
            f'\t\t\t\tSectionHeader = {{\n'
            f'\t\t\t\t\tINP_Integer = false,\n'
            f'\t\t\t\t\tLBLC_DropDownButton = true,\n'
            f'\t\t\t\t\tLINKID_DataType = "Number",\n'
            f'\t\t\t\t\tLBLC_NumInputs = {num_inputs},\n'
            f'\t\t\t\t\tINPID_InputControl = "LabelControl",\n'
            f'\t\t\t\t\tLINKS_Name = "{section_label}",\n'
            f'\t\t\t\t\tINP_Default = 1,\n'
            f'\t\t\t\t}}\n'
            f'\t\t\t}}\n\t\t}}'
        )
        block = re.sub(r'\n\t\t\}\s*$', uc, block)
    return block


def make_input_line(idx, src_op, src_id, label=None, page=None, cgroup=None):
    parts = [f'SourceOp = "{src_op}"', f'Source = "{src_id}"']
    if page is not None:
        parts.append(f'Page = "{page}"')
    if label is not None:
        parts.append(f'Name = "{label}"')
    if cgroup is not None:
        parts.append(f'ControlGroup = {cgroup}')
    return f'\t\t\t\tInput{idx} = InstanceInput {{ {", ".join(parts)}, }},'


def add_text_controls(inputs, idx, cg, op_name, prefix):
    """Append the standard 24 visible Text+ Inspector controls under a collapsible section header."""
    inputs.append(make_input_line(idx, op_name, "SectionHeader", prefix, page="Controls")); idx += 1
    inputs.append(make_input_line(idx, op_name, "StyledText", f"{prefix} Text")); idx += 1
    inputs.append(make_input_line(idx, op_name, "Font", f"{prefix} Font", cgroup=cg)); idx += 1
    inputs.append(make_input_line(idx, op_name, "Style", f"{prefix} Style", cgroup=cg)); idx += 1; cg += 1
    inputs.append(make_input_line(idx, op_name, "Red1Clone", f"{prefix} Color", cgroup=cg)); idx += 1
    inputs.append(make_input_line(idx, op_name, "Green1Clone", None, cgroup=cg)); idx += 1
    inputs.append(make_input_line(idx, op_name, "Blue1Clone", None, cgroup=cg)); idx += 1
    inputs.append(make_input_line(idx, op_name, "Alpha1Clone", None, cgroup=cg)); idx += 1; cg += 1
    inputs.append(make_input_line(idx, op_name, "Size", f"{prefix} Size")); idx += 1
    inputs.append(make_input_line(idx, op_name, "LineSpacingClone", f"{prefix} Line Spacing")); idx += 1
    inputs.append(make_input_line(idx, op_name, "CharacterSpacingClone", f"{prefix} Tracking")); idx += 1
    inputs.append(make_input_line(idx, op_name, "VerticalJustificationTop", f"{prefix} V Anchor", cgroup=cg)); idx += 1
    inputs.append(make_input_line(idx, op_name, "VerticalJustificationCenter", None, cgroup=cg)); idx += 1
    inputs.append(make_input_line(idx, op_name, "VerticalJustificationBottom", None, cgroup=cg)); idx += 1; cg += 1
    inputs.append(make_input_line(idx, op_name, "VerticalTopCenterBottom", None)); idx += 1
    inputs.append(make_input_line(idx, op_name, "HorizontalJustificationLeft", f"{prefix} H Anchor", cgroup=cg)); idx += 1
    inputs.append(make_input_line(idx, op_name, "HorizontalJustificationCenter", None, cgroup=cg)); idx += 1
    inputs.append(make_input_line(idx, op_name, "HorizontalJustificationRight", None, cgroup=cg)); idx += 1; cg += 1
    inputs.append(make_input_line(idx, op_name, "HorizontalLeftCenterRight", None)); idx += 1
    inputs.append(make_input_line(idx, op_name, "Strikeout", f"{prefix} Emphasis", cgroup=cg)); idx += 1
    inputs.append(make_input_line(idx, op_name, "Underline", f"{prefix} Emphasis", cgroup=cg)); idx += 1; cg += 1
    inputs.append(make_input_line(idx, op_name, "Center", f"{prefix} Position")); idx += 1
    inputs.append(make_input_line(idx, op_name, "Alpha3", f"{prefix} Shadow Opacity")); idx += 1
    inputs.append(make_input_line(idx, op_name, "SoftnessX3", f"{prefix} Shadow Softness")); idx += 1
    inputs.append(make_input_line(idx, op_name, "Offset3", f"{prefix} Shadow Offset")); idx += 1
    return idx, cg


def add_color_controls(inputs, idx, cg, op_name, label, prefix="TopLeft"):
    inputs.append(make_input_line(idx, op_name, f"{prefix}Red", label, cgroup=cg)); idx += 1
    inputs.append(make_input_line(idx, op_name, f"{prefix}Green", None, cgroup=cg)); idx += 1
    inputs.append(make_input_line(idx, op_name, f"{prefix}Blue", None, cgroup=cg)); idx += 1
    inputs.append(make_input_line(idx, op_name, f"{prefix}Alpha", None, cgroup=cg)); idx += 1; cg += 1
    return idx, cg


def refresh_loader_cache(comp):
    """Force Fusion Loader nodes in comp to reload updated PNGs from disk instead of serving stale cached bitmaps."""
    for t in comp.GetToolList(False).values():
        if t.ID == 'Loader':
            clip_path = t.GetInput('Clip')
            if clip_path:
                t.SetInput('Clip', '')
                t.SetInput('Clip', clip_path)
                t.SetInput('Loop', 1)


def replace_gfx_item_in_place(tl, old_item, setting_txt, active_track, reg_setting_path, backup_track=5, fades=(12, 12)):
    """Replace a Fusion Title item on active_track in-place without creating new tracks or deleting clips.
    Parks old_item disabled at the tail of backup_track, inserts the updated .setting at tail, moves it onto
    active_track at the exact original frame range and restores marks and playhead.
    reg_setting_path is any title template Resolve already lists. Its file is swapped during the insert and put back,
    because Resolve reads template names at startup but reads the file again on every insert."""
    import shutil
    if not callable(getattr(tl, 'MoveItems', None)):
        raise SystemExit('STOP: this Resolve build has no Timeline.MoveItems. Nothing was changed.')
    if not os.path.isabs(reg_setting_path) or not os.path.isfile(reg_setting_path):
        raise SystemExit(f'STOP: the registered template must be an existing absolute file: {reg_setting_path!r}')
    reg_template_name = os.path.splitext(os.path.basename(reg_setting_path))[0]
    S = tl.GetStartFrame()
    start_rel = old_item.GetStart() - S
    dur = old_item.GetEnd() - old_item.GetStart()
    col = old_item.GetClipColor()

    backup_file = os.path.join(WORK, 'registered_template_backup.setting')
    shutil.copy2(reg_setting_path, backup_file)
    print('template backup', backup_file)
    orig_tc = None
    orig_marks = None
    try:
        with open(reg_setting_path, 'w', encoding='utf-8') as f:
            f.write(setting_txt)
        old_item.SetClipEnabled(False)
        tl.MoveItems([old_item], {'trackIndex': backup_track, 'startFrame': tl.GetEndFrame() + 300})

        orig_tc = tl.GetCurrentTimecode()
        orig_marks = tl.GetMarkInOut()
        tail_in = (tl.GetEndFrame() - S) + 120
        tl.SetMarkInOut(tail_in, tail_in + dur - 1, 'video')
        new_it = tl.InsertFusionTitleIntoTimeline(reg_template_name)
        tl.ClearMarkInOut('all')
        assert new_it is not None, f"Failed to insert {reg_template_name}"
        tl.MoveItems([new_it], {'trackIndex': active_track, 'startFrame': S + start_rel})
        new_it.SetClipColor(col)
        new_it.SetFades(fades[0], fades[1])
        return new_it
    finally:
        shutil.copy2(backup_file, reg_setting_path)
        if orig_marks and orig_marks.get('video') and 'in' in orig_marks['video']:
            tl.SetMarkInOut(orig_marks['video']['in'], orig_marks['video']['out'], 'all')
        if orig_tc:
            tl.SetCurrentTimecode(orig_tc)


def verify_and_export(tl, frames, outdir, tag, track_idx=None, setting_dir=None, sheet=True):
    """Single-process helper: lints active GFX track, exports verification stills via ExportFrame and builds a contact sheet."""
    tr = find_target_track(tl, track_idx)
    items_state = dump_comp_state(tl, tr)
    errors = lint_items(items_state, setting_dir=setting_dir)
    if errors:
        for e in errors:
            print("CHECK FAILED:", e)
        raise RuntimeError(f"{len(errors)} motion graphics lint failure(s) on {tl.GetName()} V{tr}")
    total_pub = sum(len(x['published_inputs']) for x in items_state)
    print(f"OK: {len(items_state)} GFX items on {tl.GetName()} V{tr} passed all checks ({total_pub} published controls).")

    os.makedirs(outdir, exist_ok=True)
    paths = []
    for f in frames:
        pth = os.path.join(outdir, f"{tag}_{f:05d}.png")
        res = tl.ExportFrame(f, {'outputType': 'file', 'filePath': pth, 'maxDimension': 0})
        ok = bool(res and res.get('success'))
        print(f, 'ok' if ok else 'FAILED', pth)
        if ok:
            paths.append(pth)
    if sheet and paths:
        from resolve_util import make_contact_sheet
        sheet_path = os.path.join(outdir, f"{tag}_sheet.jpg")
        make_contact_sheet(paths, sheet_path, width=640)
        print('sheet', sheet_path)
    return paths


def _find_item_at(tl, track, start_rel):
    s0 = tl.GetStartFrame()
    matches = [it for it in (tl.GetItemListInTrack('video', track) or []) if it.GetStart() - s0 == start_rel]
    if len(matches) != 1:
        raise SystemExit(f"STOP: expected 1 item on V{track} at frame {start_rel}, found {len(matches)}")
    return matches[0]


def cmd_inspect(tl_name, track, start_rel):
    from resolve_util import connect, timeline_by_name
    _, _, p = connect()
    tl = timeline_by_name(p, tl_name)
    if tl is None:
        raise SystemExit(f"no timeline named {tl_name!r}")
    it = _find_item_at(tl, track, start_rel)
    all_props = it.GetProperty() or {}
    props = {k: all_props.get(k) for k in ('Pan', 'Tilt', 'ZoomX', 'ZoomY', 'ZoomGang', 'RotationAngle', 'Opacity')}
    state = dump_comp_state(tl, track)
    item_state = [x for x in state if x['start_rel'] == start_rel]
    print(json.dumps({'name': it.GetName(), 'track': track, 'start': start_rel, 'end': it.GetEnd() - tl.GetStartFrame(),
                      'enabled': bool(it.GetClipEnabled()), 'transform': props, 'comp': item_state[0] if item_state else None}, indent=2, default=str))


def _setting_inventory(setting_txt):
    """Extract top-level tool names, InstanceInput SourceOp.Source pairs and BezierSpline/animation blocks from a .setting file."""
    tools = set(re.findall(r'^\t{2,3}([A-Za-z0-9_]+)\s*=\s*[A-Za-z0-9_]+\s*\{', setting_txt, re.M))
    pub_inputs = set()
    for m in re.finditer(r'InstanceInput\s*\{([^}]+)\}', setting_txt, re.S):
        blk = m.group(1)
        op_m = re.search(r'SourceOp\s*=\s*"([^"]+)"', blk)
        src_m = re.search(r'Source\s*=\s*"([^"]+)"', blk)
        if op_m and src_m:
            pub_inputs.add(f"{op_m.group(1)}.{src_m.group(1)}")
    splines = set(re.findall(r'^\t{2,3}([A-Za-z0-9_]+)\s*=\s*(?:BezierSpline|StyledTextFollower|PolylineMask|Path|Perturb|Shake)\s*\{', setting_txt, re.M))
    return tools, pub_inputs, splines


def diff_setting_texts(before_txt, after_txt, allow_removed=()):
    """Compare two .setting files and return errors for any removed tools, published inputs, or animation/modifier blocks."""
    b_tools, b_inputs, b_splines = _setting_inventory(before_txt)
    a_tools, a_inputs, a_splines = _setting_inventory(after_txt)
    errors = []
    for sp in sorted(b_splines - a_splines):
        if not matches_any_pattern(sp, allow_removed):
            errors.append(f"REMOVED ANIMATION/MODIFIER '{sp}' in .setting")
    for t in sorted((b_tools - b_splines) - a_tools):
        if not matches_any_pattern(t, allow_removed):
            errors.append(f"REMOVED TOOL '{t}' in .setting")
    for inp in sorted(b_inputs - a_inputs):
        op, src = inp.split('.', 1)
        upgraded = f"{op}.{UPGRADE_EQUIVALENTS.get(src, src)}"
        if upgraded not in a_inputs and not matches_any_pattern(inp, allow_removed):
            errors.append(f"REMOVED PUBLISHED INPUT '{inp}' in .setting")
    return errors


def cmd_diff_setting(before_path, after_path, allow_removed):
    with open(before_path, 'r', encoding='utf-8') as f:
        b_txt = f.read()
    with open(after_path, 'r', encoding='utf-8') as f:
        a_txt = f.read()
    errs = diff_setting_texts(b_txt, a_txt, allow_removed=allow_removed)
    if errs:
        for e in errs:
            print("CHECK FAILED:", e)
        print(f"STOP: {len(errs)} .setting regression(s) detected.")
        return 1
    print(f"OK: 0 regressions in {os.path.basename(after_path)} vs {os.path.basename(before_path)}.")
    return 0


def _parse_cli_val(v):
    if v.lower() in ('true', 'false'):
        return v.lower() == 'true'
    if ',' in v:
        x, y = v.split(',', 1)
        return {1: float(x), 2: float(y), 3: 0.0}
    try:
        return float(v)
    except ValueError:
        return v.replace('\\n', '\n')


def cmd_replace_in_place(tl_name, track, start_rel, setting_path, reg_setting_path, backup_track=None, preserve_transform=False, kv_sets=(), fades=(0, 0)):
    from resolve_util import current_timeline_named, set_macro_input
    if not os.path.isabs(setting_path) or not os.path.isfile(setting_path):
        raise SystemExit(f"STOP: setting_path must be an existing absolute file: {setting_path!r}")
    _, pm, _, tl = current_timeline_named(tl_name)
    old_item = _find_item_at(tl, track, start_rel)
    xf_keys = ('ZoomGang', 'ZoomX', 'ZoomY', 'Pan', 'Tilt', 'RotationAngle')
    old_props = old_item.GetProperty() or {}
    saved_xf = {k: old_props.get(k) for k in xf_keys} if preserve_transform else {}
    old_state = [x for x in dump_comp_state(tl, track) if x['start_rel'] == start_rel]
    with open(setting_path, 'r', encoding='utf-8') as f:
        setting_txt = f.read()
    new_it = replace_gfx_item_in_place(
        tl, old_item, setting_txt, active_track=track, reg_setting_path=reg_setting_path,
        backup_track=backup_track if backup_track is not None else track, fades=fades,
    )
    if preserve_transform:
        copied = False
        if hasattr(old_item, 'CopyAttributes'):
            try:
                copied = bool(old_item.CopyAttributes([new_it], {
                    'position': True, 'rotationAngle': True, 'allZoomAttributes': True, 'opacity': True,
                }))
            except Exception:
                copied = False
        if not copied:
            for k, v in saved_xf.items():
                if v is not None:
                    new_it.SetProperty(k, v)
    from resolve_util import purge_fusion_cache
    purge_fusion_cache()
    for kv in kv_sets:
        k, v = kv.split('=', 1)
        val = _parse_cli_val(v)
        if k.startswith('Clip.'):
            prop = k[5:]
            ok = bool(new_it.SetProperty(prop, val))
            rb = (new_it.GetProperty() or {}).get(prop)
            print(f"{'ok  ' if ok else 'FAIL'} {k} = {rb!r}")
        else:
            ok, rb = set_macro_input(new_it, k, val)
            print(f"{'ok  ' if ok else 'FAIL'} {k} = {rb!r}")
    items_state = [x for x in dump_comp_state(tl, track) if x['start_rel'] == start_rel]
    errors = lint_items(items_state)
    if old_state and items_state and old_state[0].get('group_name') == items_state[0].get('group_name'):
        b_item, n_item = old_state[0], items_state[0]
        n_pairs = {(p['source_op'], p['source']) for p in n_item['published_inputs']}
        for p_old in b_item['published_inputs']:
            sop, src = p_old['source_op'], p_old['source']
            if (sop, src) not in n_pairs and (sop, UPGRADE_EQUIVALENTS.get(src, src)) not in n_pairs:
                errors.append(f"[{start_rel}]: REMOVED CONTROL {sop}.{src} ({p_old.get('name')})")
        for tname, b_tinfo in b_item['tools'].items():
            if tname not in n_item['tools']:
                errors.append(f"[{start_rel}]: REMOVED INNER TOOL '{tname}'")
                continue
            for ak, b_anim in b_tinfo.get('animations', {}).items():
                if n_item['tools'][tname].get('animations', {}).get(ak) != b_anim:
                    errors.append(f"[{start_rel}]: ANIMATION/MODIFIER REGRESSED on {tname}.{ak}")
    if errors:
        for e in errors:
            print("CHECK FAILED:", e)
        return 1
    pm.SaveProject()
    pub_cnt = len(items_state[0]['published_inputs']) if items_state else 0
    print(f"OK: replaced V{track} [{start_rel}] with {os.path.basename(setting_path)} ({pub_cnt} published controls) and saved.")
    return 0


if __name__ == '__main__':
    argv = sys.argv[1:]
    if not argv or argv[0] not in ('snapshot', 'lint', 'diff', 'diff-setting', 'inspect', 'replace-in-place'):
        raise SystemExit(__doc__)

    def opt_str(flag):
        return argv[argv.index(flag) + 1] if flag in argv else None

    def opt_int(flag):
        return int(argv[argv.index(flag) + 1]) if flag in argv else None

    def opt_set(flag):
        return set(argv[argv.index(flag) + 1].split(',')) if flag in argv else set()

    def opt_multi(flag):
        return [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == flag]

    cmd = argv[0]
    if cmd == 'snapshot':
        if len(argv) < 3:
            raise SystemExit(__doc__)
        cmd_snapshot(argv[1], argv[2], opt_int('--track'))
    elif cmd == 'lint':
        if len(argv) < 2:
            raise SystemExit(__doc__)
        sys.exit(cmd_lint(argv[1], opt_int('--track'), opt_str('--setting-dir')))
    elif cmd == 'diff':
        if len(argv) < 3:
            raise SystemExit(__doc__)
        sys.exit(cmd_diff(
            argv[1],
            argv[2],
            opt_int('--track'),
            opt_set('--allow-removed'),
            opt_set('--allow-value-change'),
            opt_str('--setting-dir'),
        ))
    elif cmd == 'diff-setting':
        if len(argv) < 3:
            raise SystemExit(__doc__)
        sys.exit(cmd_diff_setting(argv[1], argv[2], opt_set('--allow-removed')))
    elif cmd == 'inspect':
        if len(argv) < 4:
            raise SystemExit(__doc__)
        cmd_inspect(argv[1], int(argv[2]), int(argv[3]))
    elif cmd == 'replace-in-place':
        if len(argv) < 5 or not opt_str('--registered-template'):
            raise SystemExit(__doc__)
        sys.exit(cmd_replace_in_place(
            argv[1],
            int(argv[2]),
            int(argv[3]),
            argv[4],
            opt_str('--registered-template'),
            backup_track=opt_int('--backup-track'),
            preserve_transform='--preserve-transform' in argv,
            kv_sets=opt_multi('--set'),
        ))
