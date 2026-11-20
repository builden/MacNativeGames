"""Check that preparation retains the control data used to package the app."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from games.tomodachi import prepare
from games.tomodachi.tools import extract_exefs, extract_romfs, extract_shared_fonts


class PrepareControl(unittest.TestCase):
    def test_retains_verified_control_romfs_for_packaging(self):
        nacp = bytes(range(256)) * 64
        image = b"romfs header" + nacp + b"icon data"
        expected = {"control_nacp_sha256": hashlib.sha256(nacp).hexdigest()}
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            source = work / "game.xci"
            source.write_bytes(b"")
            record = {"content_type": 2, "title_id": prepare.TITLE_ID, "nca_offset": 0}
            with (
                patch.object(extract_exefs, "load_keys", return_value={}),
                patch.object(extract_exefs, "container_entries", return_value=("xci", [])),
                patch.object(extract_exefs, "common_tickets", return_value={}),
                patch.object(extract_exefs, "nca_inventory", return_value=[(record, None)]),
                patch.object(extract_shared_fonts, "Slice"),
                patch.object(extract_shared_fonts, "nca_romfs", side_effect=lambda _, __, path, ___: path.write_bytes(image)),
                patch.object(extract_romfs, "index_romfs", return_value=[{"path": "control.nacp", "offset": 12, "size": len(nacp)}]),
            ):
                prepare.prepare_control(source, work / "prod.keys", work, expected)
            self.assertEqual((work / "control/control.nacp").read_bytes(), nacp)
            self.assertEqual((work / "control/romfs.bin").read_bytes(), image)


class CheckExefs(unittest.TestCase):
    def test_accepts_only_known_metadata_with_pinned_modules(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "assets").mkdir()
            (root / "exefs").mkdir()
            original = b"original metadata"
            alternate = b"verified metadata variant"
            digest = lambda data: hashlib.sha256(data).hexdigest()
            expected = {"exefs_sha256": {"main": digest(b"main"), "main.npdm": digest(original)},
                        "additional_npdm_sha256": [digest(alternate)]}
            (root / "assets/expected-v1.0.0.json").write_text(json.dumps(expected))

            def check(main, metadata):
                files = {"main": main, "main.npdm": metadata}
                for name, data in files.items():
                    (root / "exefs" / name).write_bytes(data)
                (root / "extraction-manifest.json").write_text(json.dumps(
                    {"files": [{"name": name, "sha256": digest(data)} for name, data in files.items()]}))
                with patch.object(prepare, "HERE", root):
                    prepare.check_exefs(root)

            check(b"main", original)
            check(b"main", alternate)
            (root / "exefs/main.npdm").write_bytes(b"changed after extraction")
            with patch.object(prepare, "HERE", root), self.assertRaises(ValueError):
                prepare.check_exefs(root)
            with self.assertRaisesRegex(ValueError, "Unknown executable build"):
                check(b"main", b"unknown metadata")
            with self.assertRaisesRegex(ValueError, "Unknown executable build"):
                check(b"other code", alternate)


if __name__ == "__main__":
    unittest.main()
