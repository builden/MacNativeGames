import hashlib
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location('build_mkw', SCRIPTS / 'build_mkw.py')
build_mkw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_mkw)


class ExtractedRomfsTests(unittest.TestCase):
    def test_sorted_virtual_image_skips_finder_and_ftp_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'romfs'
            (source / 'a').mkdir(parents=True)
            (source / 'a' / 'x').write_bytes(b'first')
            (source / 'aZ').write_bytes(b'second')
            (source / 'empty').write_bytes(b'')
            (source / '.listing').write_text('FTP output')
            (source / 'a' / '.DS_Store').write_bytes(b'Finder output')
            output = Path(tmp) / 'index'

            manifest = build_mkw.index_romfs_directory(source, output)

            self.assertEqual([f['path'] for f in manifest['files']], ['a/x', 'aZ', 'empty'])
            self.assertEqual([f['offset'] for f in manifest['files']], [0, 5, 11])
            self.assertEqual(manifest['romfs_size'], 11)
            self.assertEqual(manifest['romfs_sha256'], hashlib.sha256(b'firstsecond').hexdigest())
            self.assertEqual((output / 'romfs.source').read_text(), f'directory {source.resolve()}\n')

    def test_external_app_reads_the_indexed_dump_without_bundling_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dump = root / 'Original Dump'
            source = dump / 'romfs'
            source.mkdir(parents=True)
            data = source / 'track.bin'
            data.write_bytes(b'original')
            work = root / 'work'
            build_mkw.index_romfs_directory(source, work / 'extracted/mkw/romfs')
            app = root / 'MKW.app'
            romfs = app / 'Contents/Resources/totk/extracted/mkw/romfs'
            romfs.mkdir(parents=True)

            with patch.object(build_mkw, 'data_bundle') as bundle:
                build_mkw.stage_app_romfs(work, dump, app, romfs, root / 'logs', external_romfs=True)
                bundle.assert_not_called()

            self.assertEqual((romfs / 'romfs.source').read_text(), f'directory {source.resolve()}\n')
            self.assertFalse((app / 'Contents/Helpers').exists())
            data.write_bytes(b'changed!')
            with self.assertRaisesRegex(build_mkw.BuildError, 'unchanged extracted directory'):
                build_mkw.stage_app_romfs(work, dump, app, romfs, root / 'logs', external_romfs=True)


if __name__ == '__main__':
    unittest.main()
