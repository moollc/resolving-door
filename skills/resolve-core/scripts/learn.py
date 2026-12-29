"""Learn how this user likes to work from what they approve and reject. Kept on this computer, never sent anywhere.

usage: learn.py show [AREA]                                   the preferences to follow now, read this before creative work
       learn.py note KEY --area AREA --verdict yes|no --rule "what is better" --job NAME
                                                              write down one approval (yes) or rejection (no) of that way of working
       learn.py always KEY --area AREA --rule "..."           the user said it outright, follow it from now on
       learn.py forget KEY                                    the user no longer wants it
       learn.py share                                         text for a pull request, only for people who already use GitHub
A way of working becomes a preference after 3 approvals in at least 2 jobs, as long as rejections stay rare and the last word was
an approval. It stops being one by itself when that changes. Preferences are taste. The rules in resolve-core always win."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
HERE = Path(__file__).resolve().parents[3]  # the install folder, when this runs from an installed copy
DOOR = Path(os.environ.get('RESOLVING_DOOR_PREFIX') or (HERE if (HERE / 'venv').is_dir() else HOME / '.resolving-door'))
JOURNAL = DOOR / 'learned' / 'journal.jsonl'
AREAS = ('cuts', 'story', 'pacing', 'titles', 'subtitles', 'color', 'audio', 'music', 'media', 'delivery', 'reports')
APPROVALS, JOBS, REJECTED_PER_APPROVED = 3, 2, 0.25


def journal():
    rows = []
    if JOURNAL.is_file():
        for line in JOURNAL.read_text(encoding='utf-8').splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue  # a line cut off by a crash loses that one note only
    return rows


def preferences(rows):
    """What the notes add up to: {key: {...}}, each with holds True or False. Worked out fresh every time, so it can always be undone."""
    found = {}
    for r in rows:
        p = found.setdefault(r['key'], {'key': r['key'], 'yes': 0, 'no': 0, 'jobs': set(), 'told': False, 'last': None})
        p['area'], p['rule'] = r.get('area') or p.get('area'), r.get('rule') or p.get('rule')
        if r['kind'] == 'forget':
            p.update(yes=0, no=0, jobs=set(), told=False, last=None)
        elif r['kind'] == 'always':
            p.update(told=True, no=0, last='yes')
        else:
            p[r['kind']] += 1
            p['last'] = r['kind']
            if r['kind'] == 'yes':
                p['jobs'].add(r.get('job') or '')
    for p in found.values():
        pattern = p['yes'] >= APPROVALS and len(p['jobs']) >= JOBS
        p['holds'] = p['last'] == 'yes' and (p['told'] or pattern) and p['no'] <= REJECTED_PER_APPROVED * max(p['yes'], 1 if not p['told'] else 4)
    return found


def add(row):
    before = preferences(journal())
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    with open(JOURNAL, 'a', encoding='utf-8') as f:
        f.write(json.dumps({'when': time.strftime('%Y-%m-%d'), **row}, ensure_ascii=False) + '\n')
    p, old = preferences(journal())[row['key']], before.get(row['key'])
    was = bool(old and old['holds'])
    if p['holds'] and not was:
        print('NEW PREFERENCE: %s\nFollow it from now on. Tell the user in one line, with how to undo it: they only have to say so.' % p['rule'])
    elif was and not p['holds']:
        print('NO LONGER A PREFERENCE: %s\nStop doing this by default. Tell the user in one line.' % p['rule'])
    elif p['holds']:
        print('Noted. Still a preference: %s' % p['rule'])
    else:
        print('Noted (%d yes in %d job(s), %d no). Not a pattern yet, do not treat it as a rule.' % (p['yes'], len(p['jobs']), p['no']))


def github_ready():
    """Whether this person already uses GitHub here. Looks at files and settings on this computer only and prints none of them."""
    if os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN'):
        return True
    config = Path(os.environ.get('GH_CONFIG_DIR') or (Path(os.environ.get('APPDATA', HOME)) / 'GitHub CLI' if os.name == 'nt'
                                                     else Path(os.environ.get('XDG_CONFIG_HOME') or HOME / '.config') / 'gh'))
    try:
        if 'github.com' in (config / 'hosts.yml').read_text(encoding='utf-8'):
            return True
    except OSError:
        pass
    if not shutil.which('git'):
        return False
    r = subprocess.run(['git', 'remote', '-v'], capture_output=True, encoding='utf-8', errors='replace', check=False)
    return bool(re.search(r'github\.com[:/].*\(push\)', r.stdout))


def share(held):
    if not github_ready():
        print('DO NOT OFFER sharing. This user does not use GitHub here, so do not mention it.')
        return
    if not held:
        print('Nothing to share yet.')
        return
    print('OFFER ONCE, sharing is up to the user. Nothing has been sent. Show them this exact text and send it only after a yes, as a pull\n'
          'request to https://github.com/moollc/resolving-door (see CONTRIBUTING.md there). The maintainers decide what goes in. Take out\n'
          'names of people, clients and projects first.\n')
    for p in held:
        print('- %s: %s (approved %d times in %d jobs, rejected %d times)' % (p['area'], p['rule'], p['yes'], len(p['jobs']), p['no']))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='do', required=True)
    show = sub.add_parser('show')
    show.add_argument('area', nargs='?', choices=AREAS)
    for name in ('note', 'always'):
        p = sub.add_parser(name)
        p.add_argument('key', help='a short name for this way of working, for example breath-before-cut. Use the same one every time')
        p.add_argument('--area', choices=AREAS, required=True)
        p.add_argument('--rule', required=True, help='one general sentence, no names of people, clients or projects')
        if name == 'note':
            p.add_argument('--verdict', choices=('yes', 'no'), required=True)
            p.add_argument('--job', required=True, help='the timeline or project, to tell one job from several. Stays on this computer')
    sub.add_parser('forget').add_argument('key')
    sub.add_parser('share')
    args = ap.parse_args()
    if getattr(args, 'key', None) and not re.fullmatch(r'[a-z0-9][a-z0-9-]{2,40}', args.key):
        ap.error('KEY is 3 to 41 small letters, digits and hyphens, for example breath-before-cut')
    if args.do == 'note':
        add({'kind': args.verdict, 'key': args.key, 'area': args.area, 'rule': ' '.join(args.rule.split()), 'job': args.job})
    elif args.do == 'always':
        add({'kind': 'always', 'key': args.key, 'area': args.area, 'rule': ' '.join(args.rule.split())})
    elif args.do == 'forget':
        if args.key not in preferences(journal()):
            sys.exit('STOP: nothing is noted under %s. Run show to see the names.' % args.key)
        add({'kind': 'forget', 'key': args.key})
    else:
        held = sorted((p for p in preferences(journal()).values() if p['holds']), key=lambda p: (p['area'], p['key']))
        if args.do == 'share':
            share(held)
            return
        held = [p for p in held if args.area in (None, p['area'])]
        print('Follow these unless the user says otherwise today. They never override the rules in resolve-core.' if held else 'No preferences learned yet.')
        for p in held:
            print('- [%s] %s (%s)' % (p['area'], p['rule'], p['key']))


if __name__ == '__main__':
    main()
