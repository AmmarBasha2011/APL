"""The verifier's spread-out sample.

A sample that only takes the first N programs says nothing about the rest of
the folder, which is what CI needs to check.

Usage:  python tests/test_verifier.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from verify_examples import (  # noqa: E402
    classify, example_order, looks_like_error, report, run_playground, spread,
)

failures = 0


def check(name: str, condition: bool, detail: str = "") -> None:
    global failures
    if condition:
        print("PASS  " + name)
    else:
        failures += 1
        print("FAIL  " + name + ("  " + detail if detail else ""))


items = [f"{i:04d}-x.apl" for i in range(1, 121)]

same = spread(items, 120)
check("a sample as big as the folder is the whole folder", same == items)

bigger = spread(items, 500)
check("a sample bigger than the folder stays the whole folder", bigger == items)

none = spread(items, 0)
check("a sample of zero is empty", none == [], repr(none))

one = spread(items, 1)
check("a sample of one is the first program", one == [items[0]], repr(one))

sample = spread(items, 12)
check("the sample has the requested size", len(sample) == 12, str(len(sample)))
check("the sample has no duplicates", len(set(sample)) == len(sample))
check("the sample starts at the beginning", sample[0] == items[0])
check("the sample reaches the end", sample[-1] >= items[110], sample[-1])
gaps = [items.index(b) - items.index(a) for a, b in zip(sample, sample[1:])]
check("the sample is evenly spaced", max(gaps) - min(gaps) <= 1, str(gaps))

# What a failure means: an example that needs something is not a broken example.
kind, extra = classify("NameError: name 'مفرز' is not defined")
check("a word from an uninstalled library is a library need", kind == "library", str((kind, extra)))
kind, _ = classify('الكلمة "ألحق" من مكتبة apl-advanced.')
check("the language's own hint names the library", kind == "library", kind)
kind, _ = classify("EOFError: EOF when reading a line")
check("a program waiting for input is an input need", kind == "input", kind)
kind, _ = classify("ConnectionError: no route to host")
check("a program reaching the network is a network need", kind == "network", kind)
kind, _ = classify("NameError: name 'س' is not defined")
check("a plain typo is not explained away", kind is None, str(kind))


def record(name, ok, needs=None):
    stage = {"ok": ok, "stage": "run", "detail": ""}
    if needs:
        stage["needs"] = needs
    return {"example": name, "interpreter": stage}


import contextlib  # noqa: E402
import io  # noqa: E402


def verdict(results, baseline=None):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = report(results, False, False, baseline)
    return code, buffer.getvalue()


code, _ = verdict([record("a.apl", True), record("b.apl", False)])
check("a failure fails the run", code == 1, str(code))

code, _ = verdict([record("a.apl", False, "library"), record("b.apl", True)])
check("a library need does not fail the run", code == 0, str(code))

code, _ = verdict([record("a.apl", False)], baseline=["a.apl"])
check("a known-broken example does not fail the run", code == 0, str(code))

code, text = verdict([record("a.apl", False)], baseline=["a.apl"])
check("a known-broken example is reported as known", "معروف" in text, text)

code, text = verdict([record("a.apl", True)], baseline=["a.apl"])
check("an example that got fixed is pointed at the baseline", "شيله" in text, text)

code, _ = verdict([record("a.apl", False)], baseline=["other.apl"])
check("a new failure still fails next to a baseline", code == 1, str(code))

# A program's own output must never be read as an APL error. «خطأ» is an
# ordinary Arabic word, and the runtime wraps Arabic lines in RTL marks, so a
# substring search flagged real examples (see issue #629).
check("Arabic data containing خطأ is not an error",
      looks_like_error("\u202b خطأ تحضير \u202c\n") == "",
      repr(looks_like_error("\u202b خطأ تحضير \u202c\n")))
check("a real APL error line is still an error",
      looks_like_error("[APL-E009] خطأ: متغير غير معروف: الاسم") != "")
check("an APL- line without brackets is still an error",
      looks_like_error("APL-SyntaxError: file.apl:3:1") != "")
check("the word error inside ordinary text is not an error",
      looks_like_error("note: this is not an Error message") == "")

# End to end, through the playground runner itself, so the fix cannot be
# undone by making the check toothless in the other direction.
import shutil  # noqa: E402
import tempfile  # noqa: E402

WORK = Path(tempfile.mkdtemp(prefix="verifier-test-"))
try:
    shutil.copytree(ROOT / "core", WORK / "apl" / "core",
                    ignore=shutil.ignore_patterns("__pycache__"))

    good = WORK / "prints-word-error.apl"
    good.write_text('اطبع("خطأ تحضير")\n', encoding="utf-8")
    result = run_playground(good, WORK, 60)
    check("playground accepts a program that prints خطأ", result["ok"], repr(result))

    bad = WORK / "real-error.apl"
    bad.write_text("اطبع(اسم_غير_معرف_اطلاقا)\n", encoding="utf-8")
    result = run_playground(bad, WORK, 60)
    check("playground still fails a program with a real error", not result["ok"], repr(result))
finally:
    shutil.rmtree(WORK, ignore_errors=True)

# --- the order examples run in: number first, not the text of the name ---
names = ["10-ten.apl", "2-two.apl", "100-hundred.apl", "x-none.apl", "1-one.apl"]
ordered = [p.name for p in sorted((Path(n) for n in names), key=example_order)]
check("examples sort by their number, not as text",
      ordered == ["x-none.apl", "1-one.apl", "2-two.apl", "10-ten.apl", "100-hundred.apl"],
      str(ordered))
check("an example with no number sorts before the numbered ones",
      example_order(Path("x-none.apl")) == (-1, "x-none.apl"),
      str(example_order(Path("x-none.apl"))))
check("a zero-padded number still sorts on its value",
      example_order(Path("007-bond.apl")) == (7, "007-bond.apl"),
      str(example_order(Path("007-bond.apl"))))

total = 8 + 12 + 4 + 3
print()
print(f"{total - failures}/{total} checks passed")
raise SystemExit(1 if failures else 0)

