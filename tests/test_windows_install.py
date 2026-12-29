#!/usr/bin/env python3
"""Installs the built Windows package for real, in throwaway folders. Windows only. Run: python tests/test_windows_install.py <unzipped package>"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = Path(sys.argv[1]).resolve()
T = Path(tempfile.mkdtemp(prefix='rd-test-')).resolve()
APP = T / 'Program Files' / 'Resolve.exe'
APP.parent.mkdir()
APP.write_bytes(b'')
HOME = T / 'John Doe'  # a user name with a space plus the folders everybody gets
DOOR, KEPT = HOME / '.resolving-door', HOME / '.resolving-door-replaced'
FUSION = HOME / 'AppData' / 'Roaming' / 'Blackmagic Design' / 'DaVinci Resolve' / 'Support' / 'Fusion'
MENU, GENERATORS = FUSION / 'Scripts' / 'Utility' / 'Audio QC.py', FUSION / 'Templates' / 'Edit' / 'Generators'
AGENT = HOME / '.claude' / 'skills'
MINE = AGENT / 'resolve-core'
MINE.mkdir(parents=True)
(MINE / 'mine.txt').write_text('mine', encoding='utf-8')
ENV = {**os.environ, 'RESOLVING_DOOR_NO_PAUSE': '1', 'USERPROFILE': str(HOME), 'APPDATA': str(HOME / 'AppData' / 'Roaming'),
       'RESOLVING_DOOR_RESOLVE_APP': str(APP), 'RESOLVING_DOOR_RESOLVE_MODULES': str(ROOT / 'tests' / 'fake_resolve')}
ENV.pop('PYTHONUTF8', None)


def run(*cmd, code=0, **env):
    p = subprocess.run([str(c) for c in cmd], env={**ENV, **env}, capture_output=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL, check=False)
    print(p.stdout + p.stderr, flush=True)
    if p.returncode != code:
        log = DOOR / 'install.log'
        print(log.read_text(encoding='utf-8', errors='replace')[-4000:] if log.is_file() else '')
        sys.exit('FAIL: %s gave %s, expected %s' % (cmd, p.returncode, code))
    return p.stdout


def need(ok, what):
    print(('ok    ' if ok else 'FAIL  ') + what, flush=True)
    if not ok:
        sys.exit(1)


start, stop = PKG / 'Install Resolving Door.cmd', PKG / 'Uninstall Resolving Door.cmd'
run(start, '--check')
need(not DOOR.exists(), 'a check changes nothing')
run(start, '--check', code=11, RESOLVING_DOOR_RESOLVE_APP=str(T / 'none.exe'))
out = run(start)
need('Checked the Python packages' in out, 'it installs and passes its own check')
need((AGENT / 'resolve-core' / 'SKILL.md').is_file(), 'the agent sees the skills')
need(sorted(p.name for p in T.iterdir()) == ['John Doe', 'Program Files'] and not Path('C:/ResolvingDoor').exists(), 'it only writes inside the user folder')
tool = run(DOOR / 'bin' / 'resolve-tool.cmd', '-h')
need('Usage: resolve-tool' in tool, 'resolve-tool runs from a folder with a space')
kept = list(KEPT.rglob('mine.txt'))
need(len(kept) == 1, 'a skill that was there before is kept')
text = (DOOR / 'skills' / 'resolve-core' / 'SKILL.md').read_text(encoding='utf-8')
need(DOOR.as_posix() in text or '@SKILLS@' not in text, 'the guides name this computer\'s folders')
need('Audio QC' in MENU.read_text(encoding='utf-8'), 'the menu entry is there')
need((GENERATORS / 'Film Crop Bars.setting').is_file(), 'the generator is there')
venv = DOOR / 'venv' / 'Scripts' / 'python.exe'
p = subprocess.run([venv, '-c', 'print("日本 é")'], capture_output=True, env=ENV, check=True)
need(p.stdout.decode('utf-8').strip() == '日本 é', 'names in any language print correctly')
need((DOOR / 'installed-files.json').is_file(), 'it notes what it installed')
run(venv, ROOT / 'tests' / 'test_learning.py', SKILLS=str(DOOR / 'skills'))
run(venv, ROOT / 'tests' / 'test_scripts.py', SKILLS=str(DOOR / 'skills'), MENU=str(MENU), TEST_PYTHON=str(venv), PYTHONUTF8='1')
out = run(start)
need('Moved the previous skills folder aside' in out and len(list(DOOR.glob('skills.old-*'))) == 1, 'installing again keeps the earlier copy')
need(not list(KEPT.rglob('resolve-editing.old-*')), 'links that are right stay as they are')
run(stop)
need(not DOOR.exists() and not MENU.exists(), 'uninstall takes it away')
need(not any(AGENT.iterdir()), 'the agent links are gone')
need(kept[0].is_file(), 'your own skill is still there')
need('Nothing is installed' in run(stop), 'uninstalling twice is fine')
print('all good')
