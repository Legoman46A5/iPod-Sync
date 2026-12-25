import ast
import pathlib
import string
import unittest

from ipodsync import downloads, i18n

PACKAGE = pathlib.Path(i18n.__file__).parent


def fields(text):
    return sorted(f for _, f, _, _ in string.Formatter().parse(text) if f)


class TranslationTest(unittest.TestCase):
    def test_every_text_has_an_english_version(self):
        keys = set(downloads.ACTIVE) | {downloads.DONE, downloads.FAILED, downloads.CANCELLED}
        for path in PACKAGE.glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if (isinstance(node, ast.Call) and getattr(node.func, "id", "") == "tr"
                        and node.args and isinstance(node.args[0], ast.Constant)):
                    keys.add(node.args[0].value)
        self.assertEqual(sorted(keys - set(i18n.EN)), [])

    def test_placeholders_match(self):
        for french, english in i18n.EN.items():
            self.assertEqual(fields(french), fields(english), french)
