"""Packing a program together with the files it uses."""
import base64
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import standalone  # noqa: E402


class Files(unittest.TestCase):
    def make(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        root = Path(d.name)
        (root / "lib").mkdir()
        (root / "main.apl").write_text('اطبع(open("data.txt").read())\n', encoding="utf-8")
        (root / "lib" / "helper.apl").write_text('x = 1\n', encoding="utf-8")
        (root / "data.txt").write_text("hello", encoding="utf-8")
        (root / "other.bin").write_bytes(b"zz")
        (root / "assets").mkdir()
        (root / "assets" / "a.png").write_bytes(b"png")
        (root / ".git").mkdir()
        (root / ".git" / "x.apl").write_text("no", encoding="utf-8")
        return root

    def test_collects_imports_and_named_data(self):
        root = self.make()
        files, notes = standalone.collect_files(root / "main.apl")
        self.assertEqual(sorted(files), ["data.txt", "lib/helper.apl"])
        self.assertEqual(notes, [])

    def test_extra_folder_and_outside_ignored(self):
        root = self.make()
        files, notes = standalone.collect_files(root / "main.apl", [str(root / "assets"), "/etc/hostname", "nope"])
        self.assertIn("assets/a.png", files)
        self.assertNotIn("other.bin", files)
        self.assertEqual(len(notes), 2)

    def test_pack_roundtrip_and_old_payload(self):
        root = self.make()
        files, _ = standalone.collect_files(root / "main.apl")
        exe = root / "fake"
        exe.write_bytes(b"EXE")
        out = standalone.pack(exe, "src", "main.apl", root / "out", files)
        data = standalone.read_payload(out)
        self.assertEqual(base64.b64decode(data["files"]["data.txt"]), b"hello")
        out2 = standalone.pack(exe, "src", "main.apl", root / "out2")
        self.assertNotIn("files", standalone.read_payload(out2))

    def test_extract_blocks_path_escape(self):
        b = lambda x: base64.b64encode(x).decode()
        folder = standalone.extract_files({"a/b.txt": b(b"1"), "../evil.txt": b(b"2")}, "n.apl")
        self.assertTrue((folder / "a" / "b.txt").is_file())
        self.assertFalse((folder.parent / "evil.txt").exists())


if __name__ == "__main__":
    unittest.main()
