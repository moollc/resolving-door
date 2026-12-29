#!/usr/bin/env python3
"""Enable Subtitle Track Background in DaVinci Resolve's Edit Page Inspector via GUI automation.

Requires macOS Screen Recording + Accessibility permissions for Terminal/agent and `cliclick`.
Uses the open timeline and seeks to an active subtitle cue on `--track`,
then clicks the subtitle clip, switches to the Inspector `Track` tab, scrolls to `Background`
and toggles it on (default Resolve Background: Black, 50% Opacity, 0.010 Corner Radius).
"""

import argparse
import subprocess
import sys
import time

from pathlib import Path

CORE = Path(__file__).resolve().parents[2] / 'resolve-core' / 'scripts'
sys.path.insert(0, str(CORE))
import resolve_util as ru


def cliclick(*args):
    for arg in args:
        if arg.startswith('w:'):
            time.sleep(int(arg[2:])/1000)
        else:
            subprocess.run([str(CORE / 'gui_safe.sh'), 'click', *arg[2:].split(',')], check=True)


def activate_resolve():
    subprocess.run(['osascript', '-e', 'tell application "DaVinci Resolve" to activate'], check=True)
    time.sleep(0.35)


def main():
    ap = argparse.ArgumentParser(description='Toggle Subtitle Track Background on in Resolve Inspector.')
    ap.add_argument('timeline', help='Exact timeline name')
    ap.add_argument('--track', type=int, default=3, help='Subtitle track index (default: 3)')
    ap.add_argument('--clip-xy', help='Logical x,y of a visible subtitle clip on the track')
    ap.add_argument('--track-tab-xy', help='Logical x,y of the Inspector Track tab')
    ap.add_argument('--collapse-xy', help='Logical x,y to collapse Character section')
    ap.add_argument('--scroll-xy', help='Logical x,y on Inspector scrollbar track')
    ap.add_argument('--bg-toggle-xy', help='Logical x,y of the Background toggle pill')
    ap.add_argument('--save', action='store_true', help='Save project after toggling')
    ap.add_argument('--dry-run', action='store_true', help='Report the target without seeking or clicking')
    ap.add_argument('--allow-gui', action='store_true', help='Confirm GUI permission, layout and Background currently off')
    args = ap.parse_args()
    if not args.dry_run and (not args.allow_gui or not all((args.clip_xy, args.track_tab_xy, args.collapse_xy, args.scroll_xy, args.bg_toggle_xy))):
        ap.error('confirm GUI permission and provide the verified coordinates for every step')

    resolve, pm, proj = ru.connect()
    tl = ru.timeline_by_name(proj, args.timeline)
    if not tl:
        raise SystemExit(f'Timeline not found: {args.timeline!r}')

    items = tl.GetItemListInTrack('subtitle', args.track) or []
    if not items:
        raise SystemExit(f'No subtitle items on ST{args.track} of {args.timeline!r}')

    if proj.GetCurrentTimeline().GetName() != args.timeline or resolve.GetCurrentPage() != 'edit':
        raise SystemExit('STOP: open the named timeline on the Edit page first')

    mid_frame = (items[0].GetStart() + items[0].GetEnd()) // 2
    fps = float(tl.GetSetting('timelineFrameRate') or 24)
    tc = ru.tc_from_rel(mid_frame, round(fps), 0)
    print(f'Selected {args.timeline!r} ST{args.track} at {tc} ({items[0].GetName()!r})')

    if args.dry_run:
        print('Dry run: skipping GUI clicks.')
        return

    ru.set_timecode_verified(tl, tc)
    activate_resolve()
    cliclick(f'c:{args.clip_xy}', 'w:150', f'c:{args.clip_xy}')
    time.sleep(0.3)
    cliclick(f'c:{args.track_tab_xy}')
    time.sleep(0.3)
    cliclick(f'c:{args.collapse_xy}')
    time.sleep(0.2)
    cliclick(f'c:{args.scroll_xy}')
    time.sleep(0.3)
    cliclick(f'c:{args.bg_toggle_xy}')
    time.sleep(0.4)

    if args.save:
        print('SaveProject:', pm.SaveProject())


if __name__ == '__main__':
    if sys.platform != 'darwin' and not {'-h', '--help'} & set(sys.argv):
        sys.exit('STOP: this script clicks in the Resolve window with macOS tools, so it only runs on a Mac. Do this step by hand.')
    main()
