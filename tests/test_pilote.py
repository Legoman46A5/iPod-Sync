"""Le relais suit l'iPod : branché, débranché, rebranché, ou impossible à ouvrir."""
import os
import tempfile
import unittest
from unittest import mock

from ipodsync import pilote
from tests.test_usbmux import FakeIPod


class Transport(FakeIPod):
    description = "faux"

    def __init__(self, path):
        super().__init__()


class PiloteTest(unittest.TestCase):
    def test_plug_unplug_and_refused(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, clear=False), \
                mock.patch("ipodsync.plateforme.data_dir", lambda: __import__("pathlib").Path(tmp)), \
                mock.patch("ipodsync.winusb.find", return_value=[("chemin", "a" * 40, 0x1293)]):
            os.environ.pop("USBMUXD_SOCKET_ADDRESS", None)
            with mock.patch("ipodsync.winusb.Transport", side_effect=OSError("erreur 50")):
                self.assertFalse(pilote.actualiser())
            self.assertNotIn("USBMUXD_SOCKET_ADDRESS", os.environ)
            with mock.patch("ipodsync.winusb.Transport", Transport):
                self.assertTrue(pilote.actualiser())
                self.assertIn("USBMUXD_SOCKET_ADDRESS", os.environ)
                first = pilote._mux
                first.transport.close()  # débranchement
                for _ in range(100):
                    if not first.alive:
                        break
                    __import__("time").sleep(0.01)
                with mock.patch("ipodsync.winusb.find", return_value=[]):
                    self.assertFalse(pilote.actualiser())
                self.assertNotIn("USBMUXD_SOCKET_ADDRESS", os.environ)
                self.assertTrue(pilote.actualiser())
                pilote._mux.close()
                pilote._server.close()
                pilote._mux = pilote._server = None


if __name__ == "__main__":
    unittest.main()
