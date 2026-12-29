#!/usr/bin/env python3
"""Installs the built Mac or Linux package for real, in throwaway folders. Run: python3 tests/test_unix_install.py <unpacked package>
RESOLVING_DOOR_PYTHON picks the Python it builds with. The real Resolve is never asked, a stand-in takes its place."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = Path(sys.argv[1]).resolve()
LINUX = sys.platform.startswith('linux')
T = Path(tempfile.mkdtemp(prefix='rd-test-')).resolve()
HOME = T / 'home' / 'someone'
DOOR, KEPT = HOME / '.resolving-door', HOME / '.resolving-door-replaced'
FUSION = HOME / ('.local/share/DaVinciResolve/Fusion' if LINUX else 'Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion')
MENU, GENERATORS = FUSION / 'Scripts/Utility/Audio QC.py', FUSION / 'Templates/Edit/Generators'
TRASH = HOME / ('.local/share/Trash/files' if LINUX else '.Trash')
APP = T / 'opt' / 'resolve' / 'bin' / 'resolve'
APP.parent.mkdir(parents=True)
APP.write_bytes(b'')
AGENT = HOME / '.claude' / 'skills'
(AGENT / 'resolve-core').mkdir(parents=True)
(AGENT / 'resolve-core' / 'mine.txt').write_text('mine', encoding='utf-8')
ENV = {k: v for k, v in os.environ.items() if not k.startswith(('PYTHON', 'XDG_'))}
ENV.update(HOME=str(HOME), RESOLVING_DOOR_RESOLVE_APP=str(APP), RESOLVING_DOOR_RESOLVE_MODULES=str(ROOT / 'tests' / 'fake_resolve'))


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


start, stop = ('bash', PKG / 'install.sh'), ('bash', PKG / 'uninstall.sh')
run(*start, '--check')
need(not DOOR.exists(), 'a check changes nothing')
out = run(*start, '--check', code=11, RESOLVING_DOOR_RESOLVE_APP=str(T / 'none'))
need('was not found at' in out, 'it says when Resolve is not there')
empty = {'PATH': '/usr/bin:/bin', 'RESOLVING_DOOR_SEARCH_DIRS': '', 'RESOLVING_DOOR_PYTHON': '/no/python'}
need('run: ' in run(*start, '--check', code=12, **empty), 'it names the command that gets Python')
out = run(*start)
need('Checked the Python packages' in out, 'it installs and passes its own check')
need((AGENT / 'resolve-core' / 'SKILL.md').is_file(), 'the agent sees the skills')
need('Usage: resolve-tool' in run(DOOR / 'bin' / 'resolve-tool', '-h'), 'resolve-tool runs')
kept = list(KEPT.rglob('mine.txt'))
need(len(kept) == 1, 'a skill that was there before is kept')
need(not [p for p in (DOOR / 'skills').rglob('*.md') if '@SKILLS@' in p.read_text(encoding='utf-8')], "the guides name this computer's folders")
need(str(DOOR) in MENU.read_text(encoding='utf-8'), 'the menu entry is there')
need((GENERATORS / 'Film Crop Bars.setting').is_file(), 'the generator is there')
venv = DOOR / 'venv' / 'bin' / 'python'
if LINUX:
    clean = {k: v for k, v in ENV.items() if k != 'RESOLVING_DOOR_RESOLVE_MODULES'}
    p = subprocess.run([venv, '-c', 'import DaVinciResolveScript as d; print(d.__file__)'], env=clean, capture_output=True, encoding='utf-8', check=False)
    need(p.stdout.strip().startswith(str(ROOT / 'tests')), "every script finds Resolve's module by itself")
need(DOOR.joinpath('installed-files.json').is_file(), 'it notes what it installed')
run(venv, ROOT / 'tests' / 'test_learning.py', SKILLS=str(DOOR / 'skills'))
(DOOR / 'learned').mkdir()
(DOOR / 'learned' / 'journal.jsonl').write_text('{}', encoding='utf-8')
with open(DOOR / 'skills/resolve-core/SKILL.md', 'a', encoding='utf-8') as f:
    f.write('mine\n')
run(venv, ROOT / 'tests' / 'test_scripts.py', SKILLS=str(DOOR / 'skills'), MENU=str(MENU), TEST_PYTHON=str(venv))
out = run(*start)
need('  resolve-core/SKILL.md' in out and out.count('.md') == 1, 'it names the one skill file that was edited')
need((DOOR / 'learned' / 'journal.jsonl').read_text(encoding='utf-8') == '{}', 'what it learned stays')
need('Moved the previous skills folder aside' in out and len(list(DOOR.glob('skills.old-*'))) == 1, 'installing again keeps the earlier copy')
need(not list(KEPT.rglob('resolve-editing.old-*')), 'links that are right stay as they are')
run(*stop)
need(not DOOR.exists() and not MENU.exists(), 'uninstall takes it away')
need((TRASH / '.resolving-door').is_dir(), 'it is in the Trash')
if LINUX:
    note = (TRASH.parent / 'info' / 'Audio QC.py.trashinfo').read_text(encoding='utf-8')
    need(note.startswith('[Trash Info]\nPath=%s\nDeletionDate=2' % str(MENU).replace(' ', '%20')), 'the desktop can put it back')
need(not any(AGENT.iterdir()), 'the agent links are gone')
need(kept[0].is_file(), 'your own skill is still there')
need('Nothing is installed' in run(*stop), 'uninstalling twice is fine')
print('all good')
