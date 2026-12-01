"""Pure helpers behind the Update and Store windows."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.apps import store, updater  # noqa: E402

REL = [("v1.0.0-alpha.12", "n", "## x\n\n- A fix ([#1](https://x/1))\n- B\n- C\n", True),
       ("v1.0.0-alpha.9", "n", "", True)]


class Update(unittest.TestCase):
    def test_status(self):
        self.assertEqual(updater.status_of("v1.0.0-alpha.12", REL), ("latest", "v1.0.0-alpha.12"))
        self.assertEqual(updater.status_of("v1.0.0-alpha.9", REL)[0], "older")
        self.assertEqual(updater.status_of("", REL)[0], "unknown")
        self.assertEqual(updater.status_of("v1.0.0-alpha.10", REL)[0], "older")
        self.assertEqual(updater.status_of("v1.0.0-alpha.13", REL)[0], "latest")
        self.assertEqual(updater.status_of("v1", [])[0], "unknown")

    def test_short_notes(self):
        notes = updater.short_notes(REL[0][2], limit=2)
        self.assertEqual(notes, ["A fix", "B", "... و1 تغيير تاني"])
        self.assertEqual(updater.short_notes(""), [])

    def test_release_page(self):
        self.assertTrue(updater.release_page("v1").endswith("/tag/v1"))
        self.assertTrue(updater.release_page("").endswith("/releases"))


class Store(unittest.TestCase):
    def test_words_of_known_library(self):
        import json
        table = json.loads((Path(__file__).resolve().parents[1] / "data" / "library_words.json").read_text(encoding="utf-8"))
        lib = next(iter(table.values()))
        self.assertTrue(store.words_of(lib))
        self.assertEqual(store.words_of("no-such-library-xyz"), [])

    def test_details_without_network_still_describe(self):
        store.readme_of = lambda repo, timeout=8: ""
        text = store.details_of({"name": "charts", "title": "T", "repo": "AmmarBasha2011/apl-charts"})
        self.assertIn("T", text)
        self.assertIn("github.com/AmmarBasha2011/apl-charts", text)


if __name__ == "__main__":
    unittest.main()
