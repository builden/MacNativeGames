import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build_mkw import BuildError, sha256, stage_shader_seed


class StartupShaderSeed(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.cache = Path(self.directory.name) / 'cache'
        self.seed = self.cache.with_name('seed')
        self.cache.mkdir()
        self.shader = 'a' * 64
        self.variant = self.shader + '-0123456789ab'
        (self.cache / f'{self.shader}.variants').write_text(json.dumps([{'variant': self.variant, 'deps': {}}]))
        (self.cache / f'{self.variant}_b.metal').write_text('kernel void main0() {}')
        (self.cache / f'{self.variant}_b.json').write_text(json.dumps({'key': self.variant + '_b', 'chain': 'current', 'route': 'B'}))
        (self.cache / f'{self.variant}.code').write_bytes(b'guest code')
        (self.cache / 'pso_collected.tsv').write_text(f'C\t{self.variant}_b\n')

    def test_seed_only_packages_runtime_files(self):
        stage_shader_seed(self.cache, self.seed, 'current')
        manifest = json.loads((self.seed / 'seed-manifest.json').read_text())
        names = {f'{self.shader}.variants', f'{self.variant}_b.metal', f'{self.variant}_b.json', 'pso_manifest.tsv'}
        self.assertEqual(manifest['files'], {name: sha256(self.seed / name) for name in names})
        self.assertEqual(manifest['chain'], 'current')
        self.assertEqual(manifest['shaders'], 1)
        self.assertEqual({file.name for file in self.seed.iterdir()}, names | {'seed-manifest.json'})

    def test_different_chain_has_no_manifest(self):
        with self.assertRaisesRegex(BuildError, 'different chain'):
            stage_shader_seed(self.cache, self.seed, 'next')
        self.assertFalse((self.seed / 'seed-manifest.json').exists())
