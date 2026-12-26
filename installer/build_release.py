#!/usr/bin/env python3
"""Build the Resolving Door release zip.   python3 installer/build_release.py [--out dist]

Assembles dist/ResolvingDoor-<VERSION>/ (installer, skills, menu script, licences) and zips it with the
executable bits kept. Prints the sha256. Refuses to overwrite an existing build of the same version
(move it aside first). Does not publish anything."""
import hashlib, shutil, stat, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JUNK = {'.DS_Store', '__pycache__', 'node_modules', 'connection.json'}


def main(argv):
    out = ROOT / (argv[argv.index('--out') + 1] if '--out' in argv else 'dist')
    version = (ROOT / 'VERSION').read_text().strip()
    name = 'ResolvingDoor-%s' % version
    pkg, zpath = out / name, out / (name + '-macOS.zip')
    if pkg.exists() or zpath.exists():
        sys.exit('STOP: %s or %s already exists; move it aside first' % (pkg, zpath))
    pkg.mkdir(parents=True)

    def keep(p):
        return not any(part in JUNK or part.endswith(('.pyc', '.ccx', '.log')) or '.before-' in part for part in p.parts)

    for f in ('install.sh', 'uninstall.sh', 'Install Resolving Door.command', 'requirements.txt', 'README.txt'):
        shutil.copy2(ROOT / 'installer' / f, pkg / f)
    for f in ('LICENSE', 'NOTICE', 'CREDITS.md'):
        shutil.copy2(ROOT / f, pkg / f)
    for d in ('skills', 'menu', 'templates', 'THIRD_PARTY', 'premiere-bridge'):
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
    for f in ('install.sh', 'uninstall.sh', 'Install Resolving Door.command'):
        (pkg / f).chmod((pkg / f).stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(pkg.rglob('*')):
            if p.is_dir():
                continue
            info = zipfile.ZipInfo.from_file(p, p.relative_to(out))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, p.read_bytes())
    sha = hashlib.sha256(zpath.read_bytes()).hexdigest()
    (out / (name + '-macOS.zip.sha256')).write_text('%s  %s\n' % (sha, zpath.name))
    print('built %s (%d bytes)\nsha256 %s' % (zpath, zpath.stat().st_size, sha))


if __name__ == '__main__':
    main(sys.argv[1:])
