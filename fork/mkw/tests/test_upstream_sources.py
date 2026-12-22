import hashlib
import json
from pathlib import Path
import unittest

PORT = Path(__file__).resolve().parents[1]


class SharedSources(unittest.TestCase):
    def test_pinned_sources_are_present_in_the_port(self):
        sources = json.loads((PORT / 'upstream-sources.json').read_text())
        self.assertRegex(sources['revision'], r'^[a-f0-9]{40}$')
        self.assertTrue(sources['files'])
        for name, entry in sources['files'].items():
            with self.subTest(name=name):
                path = PORT / name
                self.assertFalse(path.is_symlink())
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), entry['sha256'])
