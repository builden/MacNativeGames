import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SYNC = Path(__file__).resolve().parents[1] / 'sync.py'


class TopicReplay(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / 'main'
        self.repo.mkdir()
        self.candidate = Path(temp.name) / 'candidate with spaces'
        self.env = {**os.environ, 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull}
        self.git(self.repo, 'init', '-qb', 'main')
        self.git(self.repo, 'config', 'user.name', 'Fork sync fixture')
        self.git(self.repo, 'config', 'user.email', 'fixture@example.invalid')
        self.script = self.repo / 'fork' / 'sync.py'
        self.script.parent.mkdir()
        shutil.copyfile(SYNC, self.script)
        (self.repo / 'shared.txt').write_text('base\n')
        self.commit('Base')
        self.base = self.git(self.repo, 'rev-parse', 'HEAD')
        self.git(self.repo, 'branch', 'fork/base', self.base)

    def git(self, cwd, *args):
        return subprocess.check_output(['git', '-C', cwd, *args], text=True, env=self.env).strip()

    def commit(self, message):
        self.git(self.repo, 'add', '.')
        self.git(self.repo, 'commit', '-qm', message)

    def replay(self):
        result = subprocess.run([sys.executable, self.script, self.candidate, '--upstream', 'incoming'],
                                cwd=self.repo, text=True, capture_output=True, env=self.env)
        self.assertEqual(self.git(self.repo, 'rev-parse', 'HEAD'), self.base)
        self.assertEqual((self.repo / 'scratch.txt').read_text(), 'unrelated work\n')
        return result

    def set_branches(self, conflict):
        self.git(self.repo, 'switch', '-qc', 'fork/patches')
        (self.repo / ('shared.txt' if conflict else 'port.txt')).write_text('fork\n')
        self.commit('First topic')
        (self.repo / 'accounts.txt').write_text('fork account\n')
        self.commit('Second topic')
        self.git(self.repo, 'switch', '-qc', 'incoming', self.base)
        (self.repo / ('shared.txt' if conflict else 'upstream.txt')).write_text('upstream\n')
        self.commit('Upstream change')
        self.git(self.repo, 'switch', '-q', 'main')
        (self.repo / 'scratch.txt').write_text('unrelated work\n')

    def test_replays_only_topics_in_order_above_incoming(self):
        self.set_branches(conflict=False)
        result = self.replay()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.git(self.candidate, 'log', 'incoming..HEAD', '--reverse', '--format=%s').splitlines(),
                         ['First topic', 'Second topic'])
        self.assertEqual((self.candidate / 'upstream.txt').read_text(), 'upstream\n')
        self.assertEqual((self.candidate / 'port.txt').read_text(), 'fork\n')

    def test_preserves_the_candidate_for_review_when_a_patch_conflicts(self):
        self.set_branches(conflict=True)
        result = self.replay()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(self.candidate), result.stderr)
        self.assertIn('UU shared.txt', self.git(self.candidate, 'status', '--short'))
        self.assertFalse((self.candidate / 'accounts.txt').exists())

    def test_refuses_an_upstream_older_than_the_recorded_base(self):
        self.set_branches(conflict=False)
        self.git(self.repo, 'branch', '-f', 'fork/base', 'incoming')
        result = subprocess.run([sys.executable, self.script, self.candidate, '--upstream', self.base],
                                cwd=self.repo, text=True, capture_output=True, env=self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('recorded upstream base', result.stderr)
        self.assertFalse(self.candidate.exists())
