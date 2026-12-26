import pathlib
import re
import unittest

from ipodsync import __version__, maj


class UpdateTest(unittest.TestCase):
    def test_newer(self):
        self.assertTrue(maj.newer("v0.10.0", "0.9.9"))
        self.assertFalse(maj.newer("v0.3.0", "0.3.0"))
        self.assertFalse(maj.newer("v0.2.0", "0.3.0"))
        self.assertFalse(maj.newer("essai-usb", "0.3.0"))

    def test_one_version_number(self):
        project = (pathlib.Path(__file__).parent.parent / "pyproject.toml").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'^version = "(.+)"$', project, re.M)[1], __version__)


if __name__ == "__main__":
    unittest.main()
