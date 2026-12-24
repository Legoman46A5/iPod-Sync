import hashlib
import io
import struct
import tempfile
import unittest
import zlib

from ipodsync import analyze, backup


def fake_mhbd(body, compress=True):
    head = bytearray(0xF4)
    payload = zlib.compress(body, 1) if compress else body
    head[:4] = b"mhbd"
    struct.pack_into("<II", head, 4, len(head), len(head) + len(payload))
    struct.pack_into("<H", head, 0x30, 2)
    head[0x72:0x74] = b"\x01\x00"
    return bytes(head) + payload


def fake_cbk(data):
    blocks = b"".join(hashlib.sha1(data[i:i + 1024]).digest() for i in range(0, len(data), 1024))
    return b"\x01\x00" + bytes(44) + hashlib.sha1(blocks).digest() + blocks


class FakeAFC:
    def __init__(self, files):
        self.files = files

    def exists(self, p):
        return any(f.startswith(p + "/") for f in self.files)

    def walk(self, top):
        for p, data in self.files.items():
            if p.startswith(top + "/"):
                yield p, {"st_ifmt": "S_IFREG", "st_size": str(len(data))}

    def read_to(self, p, f):
        return f.write(self.files[p])


class Tests(unittest.TestCase):
    def test_mhbd_compressed(self):
        h = analyze.parse_mhbd(fake_mhbd(b"mhsd" + bytes(100)))
        self.assertTrue(h["compressed"])
        self.assertTrue(h["hash72_present"])
        self.assertEqual(h["first_chunk"], "mhsd")

    def test_mhbd_rejects_garbage(self):
        with self.assertRaises(ValueError):
            analyze.parse_mhbd(b"nope" * 100)

    def test_cbk(self):
        data = bytes(range(256)) * 16
        ok = analyze.check_cbk(fake_cbk(data), data)
        self.assertTrue(ok["blocks_match"] and ok["master_match"])
        self.assertFalse(analyze.check_cbk(fake_cbk(data), b"x" + data[1:])["blocks_match"])

    def test_backup_and_diff(self):
        files = {"/iTunes_Control/iTunes/iTunesCDB": b"a",
                 "/iTunes_Control/Music/F00/ABCD.mp3": b"audio"}
        with tempfile.TemporaryDirectory() as tmp:
            a = backup.backup(FakeAFC(files), tmp, {}, log=lambda *_: None)
            files["/iTunes_Control/iTunes/iTunesCDB"] = b"b"
            b = backup.backup(FakeAFC(files), tmp, {}, log=lambda *_: None)
            self.assertFalse((a / "fichiers/iTunes_Control/Music").exists())
            self.assertEqual(analyze.diff(a, b)["modifiés"], ["/iTunes_Control/iTunes/iTunesCDB"])


if __name__ == "__main__":
    unittest.main()
