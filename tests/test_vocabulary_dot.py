"""A member pattern that starts with a dot keeps the dot when it is replaced."""
import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.libraries.registry import _apply_vocabulary  # noqa: E402


class Dot(unittest.TestCase):
    def mod(self):
        m = types.ModuleType("fake")
        m.XML_METHOD_PATTERN = r"\.(ابحث_عنصر)\("
        m.XML_METHODS = {"ابحث_عنصر": "find"}
        m.XML_PROP_PATTERN = r"\.(نص_العنصر)\b"
        m.XML_PROPS = {"نص_العنصر": "text"}
        return m

    def test_method_keeps_dot(self):
        self.assertEqual(_apply_vocabulary("ج.ابحث_عنصر(x)", self.mod(), "XML_"), "ج.find(x)")

    def test_prop_keeps_dot(self):
        self.assertEqual(_apply_vocabulary("ج.نص_العنصر", self.mod(), "XML_"), "ج.text")

    def test_pattern_without_dot_unchanged(self):
        m = types.ModuleType("f2")
        m.A_PATTERN = r"(جذر)\("
        m.A_FUNCS = {"جذر": "math.sqrt"}
        self.assertEqual(_apply_vocabulary("جذر(4)", m, "A_"), "math.sqrt(4)")


if __name__ == "__main__":
    unittest.main()
