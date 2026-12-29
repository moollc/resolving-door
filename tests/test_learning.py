#!/usr/bin/env python3
"""Learning from the user, the weekly update check and sharing. Needs only Python 3.11 or newer. A local page stands in for GitHub.

  python tests/test_learning.py                  the skills in this repo
  SKILLS=<folder> python tests/test_learning.py  an installed copy"""
import hashlib
import http.server
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path

SKILLS = Path(os.environ.get('SKILLS') or Path(__file__).resolve().parents[1] / 'skills')
SUFFIX = {'win32': '-Windows', 'darwin': ''}.get(sys.platform, '-Linux')


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name) / 'home'
        self.door = self.home / 'door'
        shutil.copytree(SKILLS / 'resolve-core' / 'scripts', self.door / 'skills' / 'resolve-core' / 'scripts', ignore=shutil.ignore_patterns('__pycache__'))
        keep = ('PATH', 'SYSTEMROOT', 'TEMP', 'TMP', 'TMPDIR', 'LANG')
        self.env = {k: v for k, v in os.environ.items() if k.upper() in keep}
        self.env.update(HOME=str(self.home), USERPROFILE=str(self.home), APPDATA=str(self.home / 'AppData'), RESOLVING_DOOR_PREFIX=str(self.door), PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')

    def run_script(self, name, *args, code=0, **env):
        r = subprocess.run([sys.executable, str(self.door / 'skills/resolve-core/scripts' / name), *args], env={**self.env, **env}, cwd=self.home,
                           capture_output=True, encoding='utf-8', stdin=subprocess.DEVNULL, timeout=60, check=False)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout + r.stderr


class Learning(Base):
    def note(self, verdict, job, key='breath-before-cut'):
        return self.run_script('learn.py', 'note', key, '--area', 'cuts', '--verdict', verdict, '--rule', 'Leave a breath before a cut', '--job', job)

    def test_a_pattern_becomes_a_preference_and_can_stop_being_one(self):
        self.assertIn('No preferences', self.run_script('learn.py', 'show'))
        self.assertIn('Not a pattern yet', self.note('yes', 'Secret Client A'))
        self.assertIn('Not a pattern yet', self.note('yes', 'Secret Client A'))
        self.assertIn('Not a pattern yet', self.note('yes', 'Secret Client A'), 'three times in one job is that job, not a habit')
        self.assertIn('NEW PREFERENCE', self.note('yes', 'Job B'))
        self.assertIn('Leave a breath', self.run_script('learn.py', 'show', 'cuts'))
        self.assertNotIn('Leave a breath', self.run_script('learn.py', 'show', 'color'))
        self.assertIn('NO LONGER', self.note('no', 'Job C'))
        self.assertNotIn('Leave a breath', self.run_script('learn.py', 'show'))
        self.assertIn('NEW PREFERENCE', self.note('yes', 'Job D'), 'one no among many does not end a habit')

    def test_what_the_user_rejects_never_becomes_a_rule(self):
        for i in range(4):
            self.note('yes', 'Job %d' % i, 'half-half')
            self.note('no', 'Job %d' % i, 'half-half')
        self.assertIn('Not a pattern', self.note('yes', 'Job 9', 'half-half'))

    def test_said_outright_and_taken_back(self):
        args = ('--area', 'titles', '--rule', 'No drop shadows')
        self.assertIn('NEW PREFERENCE', self.run_script('learn.py', 'always', 'no-shadows', *args))
        self.assertIn('NO LONGER', self.run_script('learn.py', 'forget', 'no-shadows'))
        self.assertIn('No preferences', self.run_script('learn.py', 'show'))
        self.run_script('learn.py', 'forget', 'never-noted', code=1)

    def test_a_damaged_note_loses_only_itself(self):
        self.run_script('learn.py', 'always', 'no-shadows', '--area', 'titles', '--rule', 'No drop shadows')
        with open(self.door / 'learned/journal.jsonl', 'a', encoding='utf-8') as f:
            f.write('{"kind": "yes", "key"\n')
        self.assertIn('No drop shadows', self.run_script('learn.py', 'show'))

    def test_sharing_is_only_for_people_on_github_and_leaves_names_out(self):
        for job in ('Secret Client A', 'Secret Client A', 'Job B'):
            self.note('yes', job)
        self.assertIn('DO NOT OFFER', self.run_script('learn.py', 'share'))
        config = self.home / 'gh'
        config.mkdir()
        (config / 'hosts.yml').write_text('github.com:\n    oauth_token: private-token\n', encoding='utf-8')
        said = self.run_script('learn.py', 'share', GH_CONFIG_DIR=str(config))
        self.assertIn('Leave a breath before a cut (approved 3 times in 2 jobs', said)
        self.assertIn('Nothing has been sent', said)
        self.assertNotIn('Secret', said)
        self.assertNotIn('private-token', said)


class Updates(Base):
    def setUp(self):
        super().setUp()
        (self.door / 'VERSION').write_text('0.2.0\n', encoding='utf-8')
        site = self.home / 'site'
        site.mkdir()
        name = 'ResolvingDoor-0.3.0' + SUFFIX
        files = {'__MACOSX/._x': b'x', name + '/install.sh': b'#!/bin/bash\n', name + '/Install Resolving Door.cmd': b'@echo off\r\n'}
        self.package = site / (name + {'win32': '.zip', 'darwin': '-macOS.zip'}.get(sys.platform, '.tar.gz'))
        if self.package.suffix == '.zip':
            with zipfile.ZipFile(self.package, 'w') as z:
                for n, data in files.items():
                    info = zipfile.ZipInfo(n)
                    info.external_attr = 0o755 << 16
                    z.writestr(info, data)
        else:
            with tarfile.open(self.package, 'w:gz') as t:
                for n, data in files.items():
                    src = self.home / 'one'
                    src.write_bytes(data)
                    t.add(src, n)
        self.asked = asked = []

        class Page(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a):
                super().__init__(*a, directory=str(site))

            def log_message(self, *a):
                asked.append((self.path, dict(self.headers)))
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Page)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = 'http://127.0.0.1:%d/' % server.server_port
        self.site = site
        self.release = {'tag_name': 'v0.3.0', 'body': 'Better cuts', 'assets': [
            {'name': self.package.name, 'browser_download_url': url + self.package.name, 'digest': 'sha256:' + hashlib.sha256(self.package.read_bytes()).hexdigest()}]}
        self.publish()
        self.env['RESOLVING_DOOR_RELEASES'] = url + 'latest'

    def publish(self):
        (self.site / 'latest').write_text(json.dumps(self.release), encoding='utf-8')

    def test_it_asks_first_then_looks_once_a_week_and_sends_nothing(self):
        self.assertIn('ASK ONCE', self.run_script('updates.py'))
        self.run_script('updates.py', 'off')
        self.assertEqual(self.run_script('updates.py'), '')
        self.assertEqual(self.asked, [], 'nothing is asked without a yes')
        self.run_script('updates.py', 'on')
        said = self.run_script('updates.py')
        self.assertIn('v0.3.0 is out, this is 0.2.0', said)
        self.assertIn('Better cuts', said)
        self.assertEqual(self.run_script('updates.py'), '', 'not again the same week')
        self.assertEqual(len(self.asked), 1)
        self.assertEqual({k.lower(): v for k, v in self.asked[0][1].items() if k.lower() not in ('host', 'connection', 'accept-encoding')}, {'user-agent': 'resolving-door'})
        state = json.loads((self.door / 'updates.json').read_text(encoding='utf-8'))
        (self.door / 'updates.json').write_text(json.dumps({**state, 'last': int(time.time()) - 8 * 86400}), encoding='utf-8')
        self.assertIn('v0.3.0', self.run_script('updates.py'), 'a week later it looks again')

    def test_no_internet_and_older_releases_stay_quiet(self):
        self.run_script('updates.py', 'on')
        self.assertEqual(self.run_script('updates.py', RESOLVING_DOOR_RELEASES='http://127.0.0.1:9/none'), '')
        self.release['tag_name'] = 'v0.1.0'
        self.publish()
        self.assertEqual(self.run_script('updates.py'), '')

    def test_an_update_is_checked_and_names_what_was_edited(self):
        self.assertIn('Not known', self.run_script('updates.py', 'changed'))
        self.run_script('updates.py', 'record')
        self.assertIn('No skill file', self.run_script('updates.py', 'changed'))
        with open(self.door / 'skills/resolve-core/scripts/guard.py', 'a', encoding='utf-8') as f:
            f.write('# mine\n')
        said = self.run_script('updates.py', 'get')
        self.assertIn('READY', said)
        self.assertNotIn('__MACOSX', said)
        self.assertIn('- resolve-core/scripts/guard.py', said)
        self.assertEqual(len(list((self.door / 'updates').glob('*/*/install.sh'))), 1)
        self.release['assets'][0]['digest'] = 'sha256:' + '0' * 64
        self.publish()
        self.assertIn('does not match', self.run_script('updates.py', 'get', code=1))


if __name__ == '__main__':
    unittest.main(verbosity=2)
