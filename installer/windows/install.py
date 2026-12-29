#!/usr/bin/env python3
"""Resolving Door for Windows: install, check or uninstall. Started by the two .cmd files next to it.

  python install.py [--check] [--agents claude,codex|none]
  python install.py --uninstall

Nothing is deleted: files it replaces are renamed *.old-<time> and uninstall moves things to the Recycle Bin.
These folders can be changed with environment variables: RESOLVING_DOOR_PREFIX, _SCRIPTS_DIR, _TEMPLATES_DIR, _RESOLVE_APP,
_RESOLVE_MODULES, _AGENT_DIRS (separated by ;) and _TRASH (a folder to use in place of the Recycle Bin)."""
import argparse
import ast
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
HOME = Path(os.path.expanduser('~'))
RESOLVE = Path('Blackmagic Design') / 'DaVinci Resolve'
TEXT = {'.md', '.py', '.txt', '.json', '.sh', '.in'}
STARTUP = '''"""Loaded by this Python environment only. Clip names in any language print correctly and Resolve's library is found."""
import os
import sys

os.environ.setdefault('PYTHONUTF8', '1')
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, 'reconfigure'):
        stream.reconfigure(encoding='utf-8')
LIB = r'@LIB@'
if os.path.isfile(LIB):
    os.environ.setdefault('RESOLVE_SCRIPT_LIB', LIB)
'''
log = None


def say(text):
    print('Resolving Door: %s' % text, flush=True)
    if log:
        with open(log, 'a', encoding='utf-8') as fh:
            fh.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), text))


class Stop(Exception):
    def __init__(self, code, text):
        super().__init__(text)
        self.code = code


def setting(name, default):
    return Path(os.environ.get('RESOLVING_DOOR_' + name) or default)


class Places:
    def __init__(self):
        support = Path(os.environ.get('APPDATA') or HOME / 'AppData' / 'Roaming') / RESOLVE / 'Support' / 'Fusion'
        self.prefix = setting('PREFIX', HOME / '.resolving-door')
        self.scripts = setting('SCRIPTS_DIR', support / 'Scripts' / 'Utility')
        self.templates = setting('TEMPLATES_DIR', support / 'Templates' / 'Edit' / 'Generators')
        self.app = setting('RESOLVE_APP', Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / RESOLVE / 'Resolve.exe')
        self.modules = setting('RESOLVE_MODULES', Path(os.environ.get('ProgramData', 'C:/ProgramData')) / RESOLVE / 'Support/Developer/Scripting/Modules')
        self.skills = self.prefix / 'skills'
        self.venv = self.prefix / 'venv'
        self.python = self.venv / 'Scripts' / 'python.exe'
        self.replaced = self.prefix.with_name(self.prefix.name + '-replaced')
        self.menu = self.scripts / 'Audio QC.py'

    def agents(self, choice=None):
        custom = os.environ.get('RESOLVING_DOOR_AGENT_DIRS')
        if custom is not None:
            return [Path(d) for d in custom.split(';') if d]
        if choice == 'none':
            return []
        names = [n.strip() for n in choice.split(',')] if choice else [n for n in ('claude', 'codex') if (HOME / ('.' + n)).is_dir()]
        for n in names:
            if n not in ('claude', 'codex'):
                raise Stop(1, "Unknown agent '%s' (use claude, codex or none)." % n)
        return [HOME / ('.' + n) / 'skills' for n in names]


def link_target(path):
    """Where a link or junction points, or None for a real file or folder."""
    try:
        return Path(os.readlink(path).replace('\\\\?\\', '', 1))
    except (OSError, ValueError):
        return None


def exists(path):
    return os.path.lexists(path)


def move_aside(path, label, keep=None):
    if not exists(path):
        return
    folder = keep or path.parent
    folder.mkdir(parents=True, exist_ok=True)
    stamp, n = time.strftime('%Y%m%d-%H%M%S'), 0
    dest = folder / ('%s.old-%s' % (path.name, stamp))
    while exists(dest):
        n += 1
        dest = folder / ('%s.old-%s-%d' % (path.name, stamp, n))
    try:
        shutil.move(str(path), str(dest)) if link_target(path) is None else os.rename(path, dest)
    except OSError as e:
        raise Stop(1, 'Could not move the previous %s aside: %s (%s). Close programs that use it, then try again.' % (label, path, e))
    say('Moved the previous %s aside to: %s' % (label, dest))


def preflight(at):
    if os.name != 'nt':
        raise Stop(10, 'This installer only runs on Windows. On a Mac use Install Resolving Door.command.')
    say('This computer is running Windows %s.' % platform.version())
    if not at.app.is_file():
        raise Stop(11, 'DaVinci Resolve was not found at: %s\nInstall DaVinci Resolve Studio 21 or higher, or set RESOLVING_DOOR_RESOLVE_APP to its '
                       'Resolve.exe, then run this installer again.' % at.app)
    say('Found DaVinci Resolve at: %s' % at.app)
    v = sys.version_info
    if v < (3, 11) or sys.maxsize < 2 ** 32 or platform.machine().upper() not in ('AMD64', 'X86_64'):
        raise Stop(12, 'Python %d.%d (%s) cannot be used. It has to be 64-bit (x64) and 3.11 or newer: winget install Python.Python.3.13' % (v[0], v[1], platform.machine()))
    say('Found Python %s at: %s' % (platform.python_version(), sys.executable))
    for tool in ('ffmpeg', 'ffprobe'):
        found = shutil.which(tool)
        if not found:
            raise Stop(13, '%s was not found on your PATH. Install it with: winget install Gyan.FFmpeg\nThen open a new window and run this again.' % tool)
        say('Found %s at: %s' % (tool, found))


def fill(at, *roots):
    """Put this computer's folders into the skills. Forward slashes work in every shell and inside Python text."""
    for root in roots:
        for p in [root] if root.is_file() else sorted(root.rglob('*')):
            if p.suffix not in TEXT or not p.is_file():
                continue
            raw = p.read_bytes()
            new = raw.replace(b'@SKILLS@', at.skills.as_posix().encode()).replace(b'@PYTHON@', at.python.as_posix().encode())
            if new != raw:
                p.write_bytes(new)


def quiet(cmd, **kw):
    with open(log, 'a', encoding='utf-8') as fh:
        return subprocess.run([str(c) for c in cmd], stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, check=False, **kw).returncode


def install(at, agents):
    global log
    if not (SOURCE / 'skills').is_dir() or not (SOURCE / 'menu' / 'Audio QC.py').is_file():
        raise Stop(1, 'This installer cannot see the skills next to it. Unzip the download again and keep the files together.')
    dirs = at.agents(agents)
    at.prefix.mkdir(parents=True, exist_ok=True)
    log = at.prefix / 'install.log'
    say('Installing into: %s' % at.prefix)

    updates = at.skills / 'resolve-core' / 'scripts' / 'updates.py'
    own = {**os.environ, 'RESOLVING_DOOR_PREFIX': str(at.prefix), 'PYTHONDONTWRITEBYTECODE': '1'}
    if at.python.is_file() and updates.is_file():
        edited = subprocess.run([str(at.python), str(updates), 'changed'], env=own, capture_output=True, encoding='utf-8', stdin=subprocess.DEVNULL, check=False).stdout
        if '/' in edited:
            say('You changed these skill files since the last install. Your versions are kept in the old skills folder, ask your agent to carry them over:')
            for line in edited.splitlines():
                say('  ' + line)
    move_aside(at.skills, 'skills folder')
    shutil.copytree(SOURCE / 'skills', at.skills)
    for f in ('LICENSE', 'NOTICE', 'CREDITS.md', 'README.txt', 'VERSION'):
        if (SOURCE / f).is_file():
            shutil.copy2(SOURCE / f, at.prefix / f)
    if (SOURCE / 'THIRD_PARTY').is_dir():
        move_aside(at.prefix / 'THIRD_PARTY', 'third-party licences')
        shutil.copytree(SOURCE / 'THIRD_PARTY', at.prefix / 'THIRD_PARTY')
    say('Copied the skills and scripts.')

    move_aside(at.venv, 'Python environment')
    if quiet([sys.executable, '-m', 'venv', at.venv]):
        raise Stop(14, 'Could not create the Python environment. Details are in: %s' % log)
    say('Installing the Python packages (numpy, scipy, librosa and others). This can take a few minutes.')
    if quiet([at.python, '-m', 'pip', 'install', '--disable-pip-version-check', '--no-input', '-r', SOURCE / 'requirements.txt']):
        raise Stop(14, 'Could not install the Python packages. Details are in: %s' % log)
    site = at.venv / 'Lib' / 'site-packages'
    (site / 'resolving_door_startup.py').write_text(STARTUP.replace('@LIB@', str(at.app.with_name('fusionscript.dll'))), encoding='utf-8')
    (site / 'resolving_door.pth').write_text('import resolving_door_startup\n%s\n' % at.modules, encoding='utf-8')
    say('Installed the Python packages.')

    fill(at, at.skills)
    if quiet([at.python, updates, 'record'], env=own):
        say('Could not note the installed files. Updates still work.')
    tool = at.prefix / 'bin' / 'resolve-tool.cmd'
    tool.parent.mkdir(exist_ok=True)
    move_aside(tool, 'resolve-tool command')
    tool.write_text('@"%~dp0..\\venv\\Scripts\\python.exe" "%~dp0..\\skills\\resolve-editing\\scripts\\resolve_cli.py" %*\n', encoding='ascii')
    say('Installed the resolve-tool command: %s' % tool)

    at.scripts.mkdir(parents=True, exist_ok=True)
    move_aside(at.menu, 'Audio QC script', at.replaced / 'scripts')
    shutil.copy2(SOURCE / 'menu' / 'Audio QC.py', at.menu)
    fill(at, at.menu)
    say('Installed the Resolve menu entry: Workspace > Scripts > Audio QC')
    at.templates.mkdir(parents=True, exist_ok=True)
    for t in sorted((SOURCE / 'templates' / 'Edit' / 'Generators').glob('*.setting')):
        move_aside(at.templates / t.name, 'generator template ' + t.name, at.replaced / 'generators')
        shutil.copy2(t, at.templates / t.name)
        say('Installed the Resolve generator template: Effects > Toolbox > Generators > %s' % t.stem)

    import _winapi  # folder junctions need no administrator rights, symbolic links do
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
        for s in sorted(p for p in at.skills.iterdir() if p.is_dir()):
            link = d / s.name
            if link_target(link) == s:
                continue
            move_aside(link, 'skill ' + s.name, at.replaced / 'agents' / d.parent.name)
            _winapi.CreateJunction(str(s), str(link))
        say('Linked the skills into: %s' % d)
    if not dirs:
        say('No agent skills folder was linked. To use the skills, point your agent at: %s' % at.skills)
    verify(at, tool)


def verify(at, tool):
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
    if quiet([at.python, '-c', 'import numpy, scipy, soundfile, librosa, pystoi, PIL, matplotlib'], env=env):
        raise Stop(15, 'The install check failed: a Python package does not load. Details are in: %s' % log)
    for p in [*at.skills.rglob('*.py'), at.menu]:
        text = p.read_text(encoding='utf-8')
        ast.parse(text)
        if ('@' + 'SKILLS@') in text or ('@' + 'PYTHON@') in text:
            raise Stop(15, 'The install check failed: a path was not filled in: %s' % p)
    if quiet([tool, '-h'], env=env):
        raise Stop(15, 'The install check failed: resolve-tool does not start. Details are in: %s' % log)
    say('Checked the Python packages, every script, the resolve-tool command and the menu script.')
    if quiet([at.python, '-c', 'import DaVinciResolveScript as d; raise SystemExit(0 if d.scriptapp("Resolve") else 1)'], env=env):
        say('Resolve did not answer. That is fine if it is closed. In Resolve, set Preferences > System > General > External scripting using to Local.')
    else:
        say('Resolve answered over its scripting interface.')
    say('Done. Restart Resolve to see Workspace > Scripts > Audio QC.')
    say('Add this to your PATH to use resolve-tool in a terminal: %s' % tool.parent)


def recycle(path):
    """Move to the Recycle Bin. A link is only unlinked, what it points to stays."""
    if link_target(path) is not None:
        os.rmdir(path) if os.path.isdir(path) else os.unlink(path)
        say('Removed the link %s' % path)
        return
    trash = os.environ.get('RESOLVING_DOOR_TRASH')
    if trash:
        dest = Path(trash) / ('%s-%s' % (path.name, time.strftime('%Y%m%d-%H%M%S')))
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(dest))
    else:
        import ctypes
        from ctypes import wintypes

        class Operation(ctypes.Structure):
            _fields_ = [('hwnd', wintypes.HWND), ('wFunc', wintypes.UINT), ('pFrom', wintypes.LPCWSTR), ('pTo', wintypes.LPCWSTR), ('fFlags', ctypes.c_ushort),
                        ('fAnyOperationsAborted', wintypes.BOOL), ('hNameMappings', ctypes.c_void_p), ('lpszProgressTitle', wintypes.LPCWSTR)]
        # delete with undo, no questions except when something would be lost for good
        op = Operation(None, 3, str(path) + '\0', None, 0x40 | 0x10 | 0x4 | 0x400 | 0x4000, False, None, None)
        code = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        if code or op.fAnyOperationsAborted or exists(path):
            raise Stop(1, 'Could not move %s to the Recycle Bin (%d). Close programs that use it, then try again.' % (path, code))
    say('Moved %s to the Recycle Bin' % path)


def uninstall(at):
    if os.name != 'nt':
        raise Stop(10, 'This only runs on Windows.')
    moved = False
    for d in at.agents() if os.environ.get('RESOLVING_DOOR_AGENT_DIRS') is not None else [HOME / '.claude' / 'skills', HOME / '.codex' / 'skills']:
        for link in sorted(d.iterdir()) if d.is_dir() else []:
            target = link_target(link)
            if target is not None and at.skills in target.parents:
                recycle(link)
                moved = True
    if at.menu.is_file():
        if at.prefix.as_posix() + '/' in at.menu.read_text(encoding='utf-8', errors='replace'):
            recycle(at.menu)
            moved = True
        else:
            say('Left %s in place, because this install did not write it.' % at.menu)
    for p in (at.templates / 'Film Crop Bars.setting', at.prefix):
        if exists(p):
            recycle(p)
            moved = True
    if at.replaced.is_dir():
        say('Files the installer replaced earlier are still in: %s' % at.replaced)
    if not moved:
        say('Nothing is installed, so nothing was moved.')


def main():
    ap = argparse.ArgumentParser(description='Install Resolving Door on Windows.')
    ap.add_argument('--check', action='store_true', help='show what would be used, change nothing')
    ap.add_argument('--agents', help='claude,codex or none (default: the ones found)')
    ap.add_argument('--uninstall', action='store_true')
    args = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors='replace')
    at = Places()
    try:
        if args.uninstall:
            uninstall(at)
            return 0
        preflight(at)
        if args.check:
            say('Check finished. Nothing was changed.')
        else:
            install(at, args.agents)
        return 0
    except Stop as e:
        say(e)
        return e.code


if __name__ == '__main__':
    sys.exit(main())
