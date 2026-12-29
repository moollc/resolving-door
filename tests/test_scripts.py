#!/usr/bin/env python3
"""Runs the scripts against a stand-in for Resolve, on any system. A real Resolve is never asked. Needs the packages in installer/requirements.txt and ffmpeg.

  python tests/test_scripts.py                  the skills in this repo
  SKILLS=<folder> python tests/test_scripts.py  an installed copy"""
import concurrent.futures
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = Path(os.environ.get('SKILLS') or ROOT / 'skills')
PYTHON = os.environ.get('TEST_PYTHON') or sys.executable
FAKE = ROOT / 'tests' / 'fake_resolve'
CORE, EDIT = SKILLS / 'resolve-core' / 'scripts', SKILLS / 'resolve-editing' / 'scripts'
NAME = 'Épisode 1 日本'


def run(*cmd, media=None, more=()):
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'FAKE_RESOLVE_MEDIA')}
    env.update(PYTHONPATH=os.pathsep.join(map(str, [FAKE, CORE, EDIT])), PYTHONDONTWRITEBYTECODE='1')
    if media:
        env['FAKE_RESOLVE_MEDIA'] = str(media)
    env.update(more)
    return subprocess.run([PYTHON, *map(str, cmd)], env=env, capture_output=True, encoding='utf-8', stdin=subprocess.DEVNULL, timeout=240, check=False)


class Scripts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import numpy as np
        import soundfile as sf
        cls.tmp = tempfile.TemporaryDirectory()
        cls.media = Path(cls.tmp.name)
        rate, rng = 48000, np.random.default_rng(1)
        t = np.arange(rate * 8) / rate
        speech = rng.normal(0, 0.1, t.size) * (np.sin(2 * np.pi * 3 * t) > 0)
        sf.write(cls.media / 'Café déjà 日本.wav', np.column_stack([speech, speech]), rate)
        sf.write(cls.media / 'music.wav', np.column_stack([0.1 * np.sin(2 * np.pi * 220 * t), 0.1 * np.sin(2 * np.pi * 220 * t)]), rate)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_script_starts(self):
        """Asked for help, or refusing politely because Resolve is not there. Never a crash."""
        files = [p for p in sorted(SKILLS.glob('*/scripts/**/*.py')) if p.name not in ('proxymity_scene_reel.py', 'f5_line.py')]  # they need Proxymity and F5
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for p, r in zip(files, pool.map(lambda p: run(p, '--help'), files)):
                with self.subTest(p.name):
                    last = (r.stderr.strip().splitlines() or [''])[-1]
                    self.assertFalse('Traceback' in r.stderr and 'Resolve' not in last, r.stderr[-900:])

    def test_snapshot_and_diff(self):
        snap = self.media / 'before.json'
        r = run(CORE / 'guard.py', 'snapshot', NAME, snap, media=self.media)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('Café déjà 日本.wav', json.dumps(json.loads(snap.read_text(encoding='utf-8')), ensure_ascii=False))
        r = run(CORE / 'guard.py', 'diff', NAME, snap, media=self.media)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_audio_check_reads_the_files(self):
        report = self.media / 'report.txt'
        r = run(EDIT / 'resolve_audition.py', '--json', '--text-file', report, media=self.media)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        data = json.loads(r.stdout)
        self.assertEqual((data['timeline'], data['layout']['dialogue_tracks'], data['layout']['music_tracks']), (NAME, [1], [2]))
        self.assertEqual(len([p for p in data['phases'] if p['status'] == 'PASS']), 2, data['phases'])
        self.assertIn(NAME, report.read_text(encoding='utf-8'))

    def test_files_open_with_what_each_system_has(self):
        code = ("import os, subprocess, sys; import show_file as u\n"
                "calls = []; subprocess.Popen = lambda cmd, **kw: calls.append(cmd)\n"
                "os.startfile = lambda p: calls.append(['startfile', p])\n"
                "for system in ('darwin', 'linux', 'win32'):\n"
                "    sys.platform = system; u.show_file('/x/a b.mp4')\n"
                "print(calls)")
        r = run('-c', code)
        self.assertEqual(r.stdout.strip(), str([['open', '/x/a b.mp4'], ['xdg-open', '/x/a b.mp4'], ['startfile', '/x/a b.mp4']]), r.stderr[-900:])
        mac_only = {'compound_gui.py', 'enable_subtitle_bg.py', 'show_file.py'}
        bad = [p.name for p in SKILLS.glob('*/scripts/**/*.py') if p.name not in mac_only and re.search(r'''\[\s*['"]open['"]''', p.read_text(encoding='utf-8'))]
        self.assertEqual(bad, [], 'these call the Mac open command, use show_file')

    def test_folders_follow_the_system(self):
        code = ("import os, sys; sys.platform = '%s'; os.name = 'nt' if sys.platform == 'win32' else 'posix'; "
                "import place_title; print(place_title.TEMPLATE_DIR.replace(chr(92), '/'))")
        self.assertTrue(run('-c', code % 'linux').stdout.strip().endswith('/.local/share/DaVinciResolve/Fusion/Templates/Edit/Titles'))
        self.assertIn('/Library/Application Support/', run('-c', code % 'darwin').stdout)
        self.assertIn('/Blackmagic Design/DaVinci Resolve/Support/Fusion/Templates/Edit/Titles',
                      run('-c', code % 'win32', more={'APPDATA': os.environ.get('APPDATA') or '/tmp/AppData/Roaming'}).stdout.replace('\\', '/'))

    def test_a_helper_app_is_offered_once_and_only_when_it_is_missing(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            env = {'HOME': d, 'USERPROFILE': d, 'LOCALAPPDATA': str(home / 'AppData' / 'Local'), 'ProgramFiles': str(home / 'pf'), 'PATH': d,
                   'RESOLVING_DOOR_PREFIX': str(home / 'door'), 'RESOLVING_DOOR_APPS': str(home / 'apps')}

            def ask(*args):
                r = run(CORE / 'companions.py', *args, more=env)
                self.assertEqual(r.returncode, 0, r.stderr)
                return r.stdout
            for job, name, link in (('proxies', 'Proxymity', 'https://github.com/moollc/proxymity'), ('cards', 'DITCopy', 'https://github.com/moollc/DITCopy/releases/latest')):
                self.assertTrue(ask(job).startswith('OFFER ONCE: ' + name))
                self.assertIn(link, ask(job))
                ask(job, '--no-thanks')
                self.assertTrue(ask(job).startswith('DO NOT OFFER'), 'a no is remembered')
            old = {'win32': 'AppData/Local/Programs/DitCopy', 'darwin': 'Applications/DitCopy.app'}.get(sys.platform, 'apps/ditcopy')
            (home / old).mkdir(parents=True)
            self.assertTrue(ask('cards').startswith('INSTALLED: DITCopy'), 'an older version counts too')
            app = {'win32': 'AppData/Local/Proxymity/app', 'darwin': 'Library/Application Support/Proxymity/app'}.get(sys.platform, '.local/share/Proxymity/app')
            (home / app).mkdir(parents=True)
            self.assertTrue(ask('proxies').startswith('INSTALLED: Proxymity'), 'an installed app is used, whatever was said before')

    def test_a_label_font_is_always_found(self):
        r = run('-c', "import words_vs_picture_sheet as w; w.FONTS[:] = ['/no/such.ttf']; print(w.label_font(14).getlength('Take 12') > 20)")
        self.assertEqual(r.stdout.strip(), 'True', r.stderr[-900:])

    @unittest.skipIf(sys.platform == 'darwin', 'resolve-tool finds the real Resolve on a Mac')
    def test_the_command_tool(self):
        r = run(EDIT / 'resolve_cli.py', 'audition', '--json', media=self.media)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        self.assertEqual(json.loads(r.stdout)['timeline'], NAME)

    @unittest.skipUnless(os.environ.get('MENU') and sys.platform != 'darwin', 'needs an installed Audio QC, a Mac would ask the real Resolve')
    def test_the_menu_entry(self):
        spec = importlib.util.spec_from_file_location('audio_qc', os.environ['MENU'])
        qc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(qc)
        said, opened = [], []
        qc.alert = lambda title, message, buttons=('OK',), **kw: said.append((title, message)) or buttons[0]
        qc.show = opened.append
        os.environ['FAKE_RESOLVE_MEDIA'] = str(self.media)
        try:
            self.assertEqual(qc.run(), 0, said)
        finally:
            del os.environ['FAKE_RESOLVE_MEDIA']
        self.assertEqual(said[0][0], 'Audio QC: ' + NAME)
        self.assertIn('Mono compatible', said[0][1])
        self.assertTrue(Path(opened[0]).is_file())

    @unittest.skipUnless(os.environ.get('MENU') and sys.platform.startswith('linux'), 'Linux only')
    def test_the_linux_message_boxes(self):
        """Each desktop's own box, with the text whole and none of Resolve's settings. Without a box the text opens as a file."""
        code = ("import importlib.util, sys\n"
                "s = importlib.util.spec_from_file_location('qc', sys.argv[1]); qc = importlib.util.module_from_spec(s); s.loader.exec_module(qc)\n"
                "print(qc.alert('Test 日本', 'Tom & <Jerry>\\nline 2', buttons=('View full report', 'OK')))\n"
                "qc.alert('Bad', 'Stopped', critical=True)\n")
        for tools, desktop, first in ((('zenity', 'kdialog'), 'GNOME', 'zenity'), (('zenity', 'kdialog'), 'KDE', 'kdialog'), ((), 'GNOME', 'xdg-open')):
            with self.subTest(first), tempfile.TemporaryDirectory() as d:
                seen = Path(d) / 'seen'
                for tool in (*tools, 'xdg-open'):
                    stub = Path(d) / tool
                    stub.write_text('#!/bin/sh\n{ echo "TOOL=%s LIB=$LD_LIBRARY_PATH PY=$PYTHONHOME"; for a in "$@"; do echo "$a"; done; } >> "%s"\n' % (tool, seen), encoding='utf-8')
                    stub.chmod(0o755)
                env = {**os.environ, 'PATH': d, 'LD_LIBRARY_PATH': '/wrong', 'XDG_CURRENT_DESKTOP': desktop, 'TMPDIR': d}
                r = subprocess.run([PYTHON, '-c', code, os.environ['MENU']], env=env, capture_output=True, encoding='utf-8', timeout=60, check=False)
                self.assertEqual(r.returncode, 0, r.stderr)
                for _ in range(50):
                    if seen.is_file():
                        break
                    time.sleep(0.1)
                said = seen.read_text(encoding='utf-8')
                self.assertTrue(said.startswith('TOOL=%s LIB= PY=\n' % first), said)
                if tools:
                    self.assertEqual(r.stdout.strip(), 'View full report')
                    self.assertIn('Tom & <Jerry>\nline 2', said)
                    self.assertIn('--error', said)
                else:
                    self.assertIn('Tom & <Jerry>\nline 2', r.stdout)

    @unittest.skipUnless(os.environ.get('MENU') and os.name == 'nt', 'Windows only')
    def test_the_message_box_is_real(self):
        code = ("import ctypes, importlib.util, sys, threading, time\n"
                "s = importlib.util.spec_from_file_location('qc', sys.argv[1]); qc = importlib.util.module_from_spec(s); s.loader.exec_module(qc)\n"
                "def press():\n"
                "    u = ctypes.windll.user32; u.FindWindowW.restype = ctypes.c_void_p\n"
                "    for _ in range(100):\n"
                "        w = u.FindWindowW(None, 'Test 日本')\n"
                "        if w: u.PostMessageW(ctypes.c_void_p(w), 0x111, 6, 0); return\n"
                "        time.sleep(0.1)\n"
                "threading.Thread(target=press, daemon=True).start()\n"
                "print(qc.alert('Test 日本', 'Hello', buttons=('View full report', 'OK')))\n")
        r = subprocess.run([PYTHON, '-c', code, os.environ['MENU']], capture_output=True, encoding='utf-8', timeout=60, check=False)
        self.assertEqual(r.stdout.strip(), 'View full report', r.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
