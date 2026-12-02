"""A folder named like a library must not hide the library name (packaging bug)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import cli  # noqa: E402


class LocalName(unittest.TestCase):
    def test_plain_name_with_same_folder_is_a_name(self):
        with tempfile.TemporaryDirectory() as d:
            old = os.getcwd()
            os.chdir(d)
            try:
                (Path(d) / "packaging").mkdir()
                self.assertFalse(cli._is_local_library("packaging"))
                self.assertTrue(cli._is_local_library("./packaging"))
                self.assertTrue(cli._is_local_library(str(Path(d) / "packaging")))
                (Path(d) / "packaging" / "apl-library.json").write_text("{}")
                self.assertTrue(cli._is_local_library("packaging"))
                self.assertFalse(cli._is_local_library("no_such_folder"))
            finally:
                os.chdir(old)


if __name__ == "__main__":
    unittest.main()
