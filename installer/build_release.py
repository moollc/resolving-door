#!/usr/bin/env python3
"""Build the Resolving Door downloads.   python3 installer/build_release.py [--out dist] [--for mac|windows|linux]

Assembles dist/ResolvingDoor-<VERSION>/ for the Mac, dist/ResolvingDoor-<VERSION>-Windows/ and dist/ResolvingDoor-<VERSION>-Linux/
(installer, skills, menu script, licences) and packs each with the executable bits kept: a zip, for Linux a tar.gz. On Windows
only the Windows one is built, the others would lose those bits. Prints the sha256. Refuses to overwrite an existing build of the same version
(move it aside first). Does not publish anything."""
import hashlib, os, shutil, stat, sys, tarfile, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JUNK = {'.DS_Store', '__pycache__', 'node_modules', 'connection.json'}


def main(argv):
    out = ROOT / (argv[argv.index('--out') + 1] if '--out' in argv else 'dist')
    only = argv[argv.index('--for') + 1] if '--for' in argv else 'windows' if os.name == 'nt' else None
    if only not in (None, 'mac', 'windows', 'linux'):
        sys.exit('STOP: --for takes mac, windows or linux')
    for system in [only] if only else ['mac', 'windows', 'linux']:
        build(out, system)


def build(out, system):
    mac, windows = system == 'mac', system == 'windows'
    version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
    name = 'ResolvingDoor-%s' % version + {'mac': '', 'windows': '-Windows', 'linux': '-Linux'}[system]
    pkg, zpath = out / name, out / (name + {'mac': '-macOS.zip', 'windows': '.zip', 'linux': '.tar.gz'}[system])
    if pkg.exists() or zpath.exists():
        sys.exit('STOP: %s or %s already exists; move it aside first' % (pkg, zpath))
    pkg.mkdir(parents=True)

    def keep(p):
        return not any(part in JUNK or part.endswith(('.pyc', '.ccx', '.log')) or '.before-' in part for part in p.parts)

    starters = () if windows else ('install.sh', 'uninstall.sh', *(['Install Resolving Door.command'] if mac else []))
    for f in (*starters, 'requirements.txt', *(['README.txt'] if mac else [])):
        shutil.copy2(ROOT / 'installer' / f, pkg / f)
    if system == 'linux':
        shutil.copy2(ROOT / 'installer' / 'linux' / 'README.txt', pkg / 'README.txt')
    for f in () if not windows else ('install.py', 'README.txt', 'Install Resolving Door.cmd', 'Uninstall Resolving Door.cmd'):
        text = (ROOT / 'installer' / 'windows' / f).read_text(encoding='utf-8')
        (pkg / f).write_bytes(text.replace('\n', '\r\n').encode() if not f.endswith('.py') else text.encode())
    for f in ('LICENSE', 'NOTICE', 'CREDITS.md', 'VERSION'):
        shutil.copy2(ROOT / f, pkg / f)
    for d in ('skills', 'menu', 'templates', 'THIRD_PARTY', *(['premiere-bridge'] if mac else [])):
        for src in sorted((ROOT / d).rglob('*')):
            rel = src.relative_to(ROOT)
            if not keep(rel):
                continue
            dst = pkg / rel
            if src.is_dir():
                dst.mkdir(parents=True, exist_ok=True)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
    for f in starters:
        (pkg / f).chmod((pkg / f).stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    files = [p for p in sorted(pkg.rglob('*')) if not p.is_dir()]
    if system == 'linux':
        def nobody(info):  # the builder's user name stays out of the download
            info.uid = info.gid = 0
            info.uname = info.gname = ''
            info.mode = 0o755 if info.mode & 0o100 else 0o644
            return info
        with tarfile.open(zpath, 'w:gz', format=tarfile.PAX_FORMAT) as t:
            for p in files:
                t.add(p, p.relative_to(out).as_posix(), filter=nobody)
    else:
        with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
            for p in files:
                info = zipfile.ZipInfo.from_file(p, p.relative_to(out))
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, p.read_bytes())
    sha = hashlib.sha256(zpath.read_bytes()).hexdigest()
    (out / (zpath.name + '.sha256')).write_text('%s  %s\n' % (sha, zpath.name), encoding='utf-8')
    print('built %s (%d bytes)\nsha256 %s' % (zpath, zpath.stat().st_size, sha))


if __name__ == '__main__':
    main(sys.argv[1:])
