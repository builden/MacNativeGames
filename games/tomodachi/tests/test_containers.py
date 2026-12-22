"""Validate trimmed XCI handling without accepting truncated NCA entries."""
import io
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from games.tomodachi.tools import extract_shared_fonts
from games.tomodachi.tools.extract_exefs import container_entries


def hfs(entries):
    strings = b""
    table = bytearray()
    payload = b""
    for name, data in entries:
        table.extend(struct.pack("<QQII", len(payload), len(data), len(strings), 0) + bytes(40))
        strings += name.encode() + b"\0"
        payload += data
    return b"HFS0" + struct.pack("<III", len(entries), len(strings), 0) + table + strings + payload


def card():
    header = bytearray(0x200)
    header[0x100:0x104] = b"HEAD"
    struct.pack_into("<Q", header, 0x130, len(header))
    update = hfs([("font.nca", bytes(0xc00))])
    secure = hfs([("program.nca", b"complete content")])
    data = header + hfs([("update", update), ("secure", secure)])
    secure_size_offset = len(header) + 16 + 64 + 8
    struct.pack_into("<Q", data, secure_size_offset, len(secure) + 512)
    return data, secure_size_offset


class TrimmedXci(unittest.TestCase):
    def test_last_secure_partition_may_omit_one_padding_sector(self):
        data, _ = card()
        kind, files = container_entries(io.BytesIO(data), len(data))
        self.assertEqual(kind, "xci")
        self.assertEqual(files[0][0], "program.nca")
        self.assertEqual(data[files[0][1]:files[0][1] + files[0][2]], b"complete content")
        complete = data + bytes(512)
        self.assertEqual(container_entries(io.BytesIO(complete), len(complete))[1], files)

        header = bytearray(0xc00)
        header[0x200:0x204] = b"NCA3"
        header[0x205] = 4
        struct.pack_into("<Q", header, 0x210, 0x0100000000000811)
        with tempfile.TemporaryDirectory() as temporary:
            image = Path(temporary) / "game.xci"
            image.write_bytes(data)
            with patch.object(extract_shared_fonts, "nca_header", return_value=header):
                self.assertIn("0100000000000811", extract_shared_fonts.xci_data_ncas(image, {}))

    def test_rejects_missing_nca_data_and_other_truncation(self):
        data, secure_size_offset = card()
        partial = data[:-1]
        size = struct.unpack_from("<Q", partial, secure_size_offset)[0]
        struct.pack_into("<Q", partial, secure_size_offset, size - 1)
        too_short = data[:-1]
        wrong_partition = data.replace(b"secure\0", b"normal\0", 1)
        for image in (partial, too_short, wrong_partition):
            with self.subTest(length=len(image)), self.assertRaises(ValueError):
                container_entries(io.BytesIO(image), len(image))


if __name__ == "__main__":
    unittest.main()
