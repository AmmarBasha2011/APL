#!/usr/bin/env python3
"""One bad fetch must not fail the whole read.

On 25 Dec the merge gate for PR #844 went red on مقارنة خريطة الكلمات بالمكتبات with exit 2 -
"could not read" - for a map that had not drifted: the same tree read locally gave "no drift" and
exit 0, and the re-run was green. The tool now retries the failures once inside the same run
before calling anything unreadable, and each fetch gets five attempts instead of three.

This drives collect() with a fake fetch: one library fails once and then succeeds, one fails
always. The first must end up read, the second must end up reported as unreadable.

Run: python3 pypi/test_word_read_retry.py
"""
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The tool lives in tools/, not next to the test. Resolving it as HERE / "refresh_library_words.py"
# worked only because the local run had both files in one directory, and CI failed on it with
# FileNotFoundError - the test was hiding the layout it actually runs in.
SOURCE = HERE.parent / "tools" / "refresh_library_words.py"


def _load():
    spec = importlib.util.spec_from_file_location("rlw_under_test", SOURCE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    mod = _load()
    tmp = Path(tempfile.mkdtemp(prefix="rlw-test-"))
    catalog = tmp / "libraries.json"
    catalog.write_text(json.dumps([
        {"name": "steady", "repo": "AmmarBasha2011/apl-steady"},
        {"name": "flaky", "repo": "AmmarBasha2011/apl-flaky"},
        {"name": "dead", "repo": "AmmarBasha2011/apl-dead"},
    ]), encoding="utf-8")
    mod.CATALOG = catalog
    mod.PROGRESS = tmp / "progress.json"
    mod.WORKERS = 2

    calls = {}

    def fake_fetch(repo, name):
        calls[name] = calls.get(name, 0) + 1
        if name == "steady":
            return "ok", {"كلمة_ثابتة"}
        if name == "flaky":
            return ("error", set()) if calls[name] == 1 else ("ok", {"كلمة_عابرة"})
        return "error", set()

    mod.fetch = fake_fetch
    found, missing, failed = mod.collect()

    problems = []
    if "flaky" not in found:
        problems.append("a fetch that failed once was not retried inside the run")
    if calls.get("flaky") != 2:
        problems.append("the flaky library was fetched %r times, expected 2" % calls.get("flaky"))
    if "dead" not in failed:
        problems.append("a library that never reads was not reported as unreadable")
    if "steady" not in found:
        problems.append("a library that read first time was lost")

    if problems:
        for p in problems:
            print("FAIL %s" % p)
        return 1
    print("ok: a transient fetch failure is retried in the same run; a permanent one is reported")
    return 0


if __name__ == "__main__":
    sys.exit(main())
