"""Make one dailies reel (burn-ins, from the R3D) for one scene bin with Proxymity's own worker.

usage: proxymity_scene_reel.py "<reel name>" "<bin>[,<bin>...]" --out /abs/reels [--dry]   (merge bins into one reel, clip-name order, source audio muted)
Read-only on Resolve (bins and clip properties). Writes only under the chosen output directory.
Run with the Proxymity venv python and PYTHONPATH set to the Proxymity app folder.
"""
import argparse, json, os, subprocess, sys, time, uuid
from pathlib import Path

APP = Path(os.environ.get('PROXYMITY_APP') or (os.path.join(os.environ['LOCALAPPDATA'], 'Proxymity', 'app') if os.name == 'nt'
                                               else '~/.local/share/Proxymity/app' if sys.platform.startswith('linux')
                                               else '~/Library/Application Support/Proxymity/app')).expanduser()
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import resolve_util as ru
from proxymity.production import resolve_snapshot_for
from proxymity.burnin_layout import layout_for

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('name')
parser.add_argument('bins', help='Comma-separated scene bins')
parser.add_argument('--out', type=Path, required=True, help='Absolute output directory')
parser.add_argument('--parent-bin', default='00_SCENES')
parser.add_argument('--dry', action='store_true')
args = parser.parse_args()
if not args.out.is_absolute() or Path(args.name).name != args.name or args.name in ('', '.', '..'):
    parser.error('use an absolute output directory and a simple reel name')
OUT = args.out
RUNS = OUT / '.reel-jobs'
STYLE = 'dailies'
scene_name = args.name
bin_names = args.bins.split(',')
dry = args.dry

r = ru.connect(); resolve = r[0] if isinstance(r, (tuple, list)) else r
proj = resolve.GetProjectManager().GetCurrentProject()
root = proj.GetMediaPool().GetRootFolder()
scenes = next(f for f in root.GetSubFolderList() if f.GetName() == args.parent_bin)
items = []
def walk(f):
    items.extend(f.GetClipList() or [])
    for s in f.GetSubFolderList() or []: walk(s)
for bn in bin_names: walk(next(f for f in scenes.GetSubFolderList() if f.GetName() == bn))
seen, wanted = set(), []
for it in items:
    p = it.GetClipProperty('File Path') or ''
    if not p or p in seen: continue
    seen.add(p); wanted.append({'clip_id': it.GetUniqueId(), 'path': p, 'name': it.GetName()})
snap, missing = resolve_snapshot_for(resolve, wanted)
def muted(n):
    # keep Resolve's own embedded channel count (the worker refuses a count that differs from ffprobe) and mute every track
    return {'embedded_audio_channels': n, 'linked_audio': {}, 'track_mapping': {str(i): {'channel_idx': [i], 'mute': True} for i in range(1, n + 1)}}
for c in snap['clips']:      # user: no audio on the reels. Silent clips already get a silent track; clips with sound are muted track by track
    n = int((c.get('audio_mapping') or {}).get('embedded_audio_channels') or 0)
    c['audio_mapping'] = muted(n); c['audio_mapping_raw'] = json.dumps(c['audio_mapping'])
    print('mute', c.get('name') or c.get('clip_id'), 'channels', n)
print(f'{scene_name}: {len(wanted)} clips in bin, {len(snap["clips"])} in snapshot, missing {missing}')
if dry: sys.exit(0)

OUT.mkdir(parents=True, exist_ok=True); RUNS.mkdir(parents=True, exist_ok=True)
stamp = time.strftime('%Y%m%d-%H%M%S'); run_dir = RUNS / f'{stamp}-{scene_name}-{uuid.uuid4().hex[:6]}'
run_dir.mkdir()
work = OUT / '.Proxymity-reel-parts' / f'{scene_name}-{os.urandom(3).hex()}'
work.mkdir(parents=True)
order_ids = [c['clip_id'] for c in snap['clips']]
reel = {'name': scene_name, 'container': 'mov', 'audio': 'stereo', 'tc_start': '00:00:00:00', 'order': 'name', 'mode': 'only', 'use_existing': False,
        'folder': str(OUT), 'order_ids': order_ids, 'existing': {}, 'work_root': str(work)}
cfg = {'request': {'snapshot': snap, 'duplicates': {}, 'output_root': str(work), 'reel': reel, 'run_root': str(run_dir),
                   'format': 'h264_allI', 'prores_encoder': 'ffmpeg', 'lut': None, 'bitrates': {'24p': 7777, '60p': 9999}, 'scale_divisor': 4,
                   'burnin_filename': True, 'burnin_timecode': True, 'burnin_frame': True, 'burnin_rate': True, 'burnin_res': False, 'burnin_custom': '',
                   'burnin_enabled': True, 'burnin_style': STYLE, 'burnin_layout': layout_for(STYLE), 'decode_method': 'frames',
                   'verify_full_hash': False, 'hw_decode': False, 'replicate_levels': 0},
       'report': str(run_dir / 'report.json'), 'progress': str(run_dir / 'progress.json'), 'cancel': str(run_dir / 'CANCEL'),
       'worker_spec': str(run_dir / 'worker.json'), 'voice_pref': str(run_dir / 'voice-off.json')}
(run_dir / 'voice-off.json').write_text('{"on": false}', encoding='utf-8')
(run_dir / 'request.json').write_text(json.dumps(cfg, indent=2) + '\n', encoding='utf-8')
env = dict(os.environ, SPEAK='0', PYTHONPATH=str(APP))
log = (run_dir / 'worker.log').open('w')
t0 = time.time()
rc = subprocess.run([*([] if os.name == 'nt' else ['nice', '-n', '10']), sys.executable, '-m', 'proxymity.production_worker', str(run_dir / 'request.json')], cwd=str(APP), env=env, stdout=log, stderr=subprocess.STDOUT).returncode
rep = json.loads((run_dir / 'report.json').read_text(encoding='utf-8')) if (run_dir / 'report.json').exists() else {}
print(f'worker rc={rc} status={rep.get("status")} error={rep.get("error")!r} wall={time.time()-t0:.0f}s run={run_dir}')
for rl in (rep.get('reels') or {}).get('reels', []):
    print('REEL', rl['file'], rl['frames'], 'frames', rl['seconds'], 's', rl['tracks'], 'audio tracks', 'verified', rl['verified']['ok'])
print('refused', (rep.get('reels') or {}).get('refused'), 'notes', (rep.get('reels') or {}).get('notes'), 'burn_in_notes', rep.get('burn_in_notes'))
sys.exit(0 if rc == 0 and not rep.get('error') and (rep.get('reels') or {}).get('reels') else 2)
