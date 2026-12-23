"""Chaque texte français passé à tr() ou trf() a une traduction anglaise, avec les mêmes emplacements {0}, {1}…"""
import ast
import glob
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIELD = re.compile(r"\{(\d+)")


def source_texts():
    for path in sorted(glob.glob(os.path.join(ROOT, "*.py"))):
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("tr", "trf")
                    and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                yield os.path.basename(path), node.args[0].value


class Translations(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "translations", "en.json"), encoding="utf-8") as fh:
            self.cat = json.load(fh)

    def test_every_text_is_translated(self):
        missing = sorted({(f, t) for f, t in source_texts() if re.search(r"[^\W\d_]{2}", t) and t not in self.cat})
        self.assertEqual(missing, [])

    def test_same_fields(self):
        bad = [t for _f, t in source_texts() if t in self.cat and set(FIELD.findall(t)) != set(FIELD.findall(self.cat[t]))]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
