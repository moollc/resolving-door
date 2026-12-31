"""Tell the assistant whether Proxymity (proxies, dailies reels) or DITCopy (camera cards) is installed, or may be offered to the user once.

usage: companions.py proxies|cards               read only. Prints INSTALLED, OFFER ONCE or DO NOT OFFER, with what to do.
       companions.py proxies|cards --no-thanks   remembers that the user said no, so nobody asks again
It never downloads or installs anything. The user decides and installs."""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

HOME = Path.home()
APPS = os.environ.get('RESOLVING_DOOR_APPS')  # a folder to use in place of the system's, for tests
HERE = Path(__file__).resolve().parents[3]  # the install folder, when this runs from an installed copy
DOOR = Path(os.environ.get('RESOLVING_DOOR_PREFIX') or (HERE if (HERE / 'venv').is_dir() else HOME / '.resolving-door'))
ANSWERS = DOOR / 'companions.json'

NAMES = ('DITCopy', 'DitCopy')  # versions up to 0.1.3 used the second spelling, some disks tell them apart


def proxymity():
    if os.environ.get('PROXYMITY_APP'):
        return [Path(os.environ['PROXYMITY_APP'])]
    if sys.platform == 'win32':
        return [Path(os.environ.get('LOCALAPPDATA') or HOME / 'AppData' / 'Local') / 'Proxymity' / 'app']
    return [HOME / ('Library/Application Support' if sys.platform == 'darwin' else '.local/share') / 'Proxymity' / 'app']


def ditcopy():
    if sys.platform == 'win32':
        roots = [Path(os.environ.get('LOCALAPPDATA') or HOME / 'AppData' / 'Local') / 'Programs', Path(os.environ.get('ProgramFiles', 'C:/Program Files'))]
        return [r / name for r in roots for name in NAMES]
    if sys.platform == 'darwin':
        return [r / (name + '.app') for r in (Path(APPS or '/Applications'), HOME / 'Applications') for name in NAMES]
    return [Path(APPS or '/opt') / 'ditcopy', *[Path(p) for p in [shutil.which('ditcopy')] if p]]


JOBS = {
    'proxies': ('Proxymity', proxymity, 'makes and checks proxies and dailies reels while you keep working, with burn-ins and the audio channels mapped',
                'https://github.com/moollc/proxymity', "make proxies with Resolve's own Generate Proxy Media or ffmpeg, as the proxy guides say"),
    'cards': ('DITCopy', ditcopy, 'copies a camera card to several drives at once and checks every file against the card',
              'https://github.com/moollc/DITCopy/releases/latest', 'copy the whole card folder, compare checksums of every file on both sides and never move, rename or wipe the card'),
}


def answers():
    try:
        saved = json.loads(ANSWERS.read_text(encoding='utf-8'))
        return saved if isinstance(saved, dict) else {}
    except (OSError, ValueError):
        return {}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('job', choices=JOBS)
    ap.add_argument('--no-thanks', action='store_true', help='the user said no, remember it')
    args = ap.parse_args()
    name, places, does, link, without = JOBS[args.job]
    if args.no_thanks:
        ANSWERS.parent.mkdir(parents=True, exist_ok=True)
        ANSWERS.write_text(json.dumps({**answers(), args.job: 'no'}, indent=1) + '\n', encoding='utf-8')
        print('Noted. %s will not be offered again. Without it: %s.' % (name, without))
        return
    found = next((p for p in places() if p.exists()), None)
    if found:
        print('INSTALLED: %s at %s. Use it for this job.' % (name, found))
    elif answers().get(args.job) == 'no':
        print('DO NOT OFFER %s, the user already said no. Without it: %s.' % (name, without))
    else:
        print('OFFER ONCE: %s is not installed. It is free and %s.\n'
              'Ask the user one short question: install it, or carry on without it? Never install it yourself unless they say yes.\n'
              'Its page has the install steps, look there first and say so if it has no ready download for this system: %s\n'
              'If they say no, run this again with --no-thanks and carry on: %s.' % (name, does, link, without))


if __name__ == '__main__':
    main()
