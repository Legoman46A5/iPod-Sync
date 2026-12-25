import pathlib
import tempfile
import threading
import time
import unittest

from ipodsync import backup, downloads


def wait(condition):
    for _ in range(500):
        if condition():
            return
        time.sleep(0.01)
    raise AssertionError("délai dépassé")


class QueueTests(unittest.TestCase):
    def test_batch_failure_cancel_retry(self):
        gate, broken = threading.Event(), {"b"}

        def download(song, folder, log, progress):
            if song["id"] == "c":
                while not gate.is_set():
                    progress(1, 10)
                    time.sleep(0.01)
            if song["id"] in broken:
                raise IOError("réseau")
            out = folder / "x.m4a"
            out.write_bytes(b"x")
            return out

        q = downloads.Queue(download, pause=0)
        self.assertEqual(q.add([{"id": i} for i in "abca"]), 3)
        a, b, c = q.jobs
        wait(lambda: a.state == downloads.READY and b.state == downloads.FAILED)
        self.assertEqual(q.take_batch(), [])  # c se télécharge encore
        q.cancel(c)
        wait(lambda: c.state == downloads.CANCELLED)
        batch = q.take_batch()
        self.assertEqual(batch, [a])
        q.cancel(a)
        self.assertEqual(a.state, downloads.SENDING)  # plus annulable
        q.finish(batch)
        self.assertFalse(a.folder.exists())
        broken.clear()
        q.retry(b)
        wait(lambda: b.state == downloads.READY)
        q.shutdown()


    def test_one_automatic_retry(self):
        attempts = []

        def download(song, folder, log, progress):
            attempts.append(folder)
            if len(attempts) == 1:
                raise IOError("coupure passagère")
            out = folder / "x.m4a"
            out.write_bytes(b"x")
            return out

        q = downloads.Queue(download, pause=0)
        q.add([{"id": "a"}])
        wait(lambda: q.jobs[0].state == downloads.READY)
        self.assertEqual(len(attempts), 2)
        self.assertFalse(attempts[0].exists())  # le dossier du premier essai est effacé
        q.shutdown()


class BackupReuseTests(unittest.TestCase):
    def test_prune_keeps_recent_and_ignores_other_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            names = [f"20260101-0000{n:02d}-000000" for n in range(5)]
            for name in names + ["apres-essai", "20250101-000000-000000"]:
                (root / name).mkdir()
            for name in names + ["apres-essai"]:
                (root / name / "manifeste.json").write_text("{}")
            self.assertEqual(backup.prune(root, keep=2), 3)
            self.assertEqual(sorted(p.name for p in root.iterdir()),
                             ["20250101-000000-000000", *names[3:], "apres-essai"])

    def test_unchanged_artwork_is_not_read_again(self):
        path = "/iTunes_Control/Artwork/F3005_100.ithmb"
        reads = []

        class AFC:
            def exists(self, p):
                return p == "/iTunes_Control"

            def walk(self, top):
                yield path, {"st_ifmt": "S_IFREG", "st_size": "3", "st_mtime": "1"}

            def read_to(self, p, f):
                reads.append(p)
                return f.write(b"abc")

        with tempfile.TemporaryDirectory() as tmp:
            backup.backup(AFC(), tmp, {}, log=lambda *_: None)
            second = backup.backup(AFC(), tmp, {}, log=lambda *_: None)
            self.assertEqual((second / "fichiers" / path.lstrip("/")).read_bytes(), b"abc")
        self.assertEqual(len(reads), 1)


if __name__ == "__main__":
    unittest.main()
