"""Check how `عمار مثال قائمة` and `عمار مثال بحث` present the examples.

The examples repository is thousands of examples, so the list has to be a page
with a way to narrow it, not a wall of text. The index is replaced with a fake
one here, so the suite needs no network.

Usage:  python tests/test_examples_list.py
"""
from __future__ import annotations

import io
import os
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

FAILURES = []
CHECKS = []


def check(name, condition, detail=""):
    CHECKS.append(name)
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + detail if detail else ""))


def main() -> int:
    import core.cli as cli

    items = [{"number": f"{number:03d}", "name": f"example-{number}",
              "file": f"{number:03d}-example.apl",
              "summary": f"مثال {number}" + (" مصفوفة" if number % 7 == 0 else "")}
             for number in range(1, 201)]
    cli._examples_index = lambda force=False: items

    def run(*args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli._example(list(args))
        return code, out.getvalue(), err.getvalue()

    code, out, _ = run("قائمة")
    lines = out.splitlines()
    check("the list is a page, not the whole repository",
          len(lines) < 50 and "200" in lines[0], out[:200])
    check("it says how many are left and how to see them",
          "وفيه 160 كمان" in out and "--الكل" in out, out[-200:])

    code, out, _ = run("قائمة", "--الكل")
    check("--الكل prints every example", len(out.splitlines()) >= 201, str(len(out.splitlines())))

    code, out, _ = run("بحث", "مصفوفة")
    check("search finds the matching examples", code == 0 and "أمثلة فيها" in out, out[:200])
    check("search shows only matches", "مثال 7" in out and "مثال 8 " not in out, out[:300])

    code, out, err = run("بحث", "ززززز")
    check("a search with no match fails clearly", code == 1 and "مفيش مثال" in err, err)

    code, out, err = run("بحث")
    check("search without a word asks for one", code == 1 and "الكلمة" in err, err)

    check("the search helper ignores an empty word", cli._search_examples(items, "  ") == [])

    # A number matches exactly: 15 is never 152, and missing numbers say so.
    sparse = [{"number": n, "name": "ex-" + n, "file": n + "-ex.apl", "summary": ""}
              for n in ("06", "11", "152", "155", "1000")]
    check("exact number matches", cli._match_example(sparse, "152")["number"] == "152")
    check("leading zeros still match", cli._match_example(sparse, "6")["number"] == "06")
    for wanted in ("1", "10", "15", "100", "15"):
        check("number %s does not match by prefix" % wanted, cli._match_example(sparse, wanted) is None)
    check("a name still matches by part", cli._match_example(sparse, "ex-155")["number"] == "155")

    # A stale cached index (examples renumbered since) must refresh and retry, not 404.
    import urllib.error
    old_items = [{"number": "155", "name": "old", "file": "155-old.apl", "summary": "s"}]
    new_items = [{"number": "155", "name": "new", "file": "155-new.apl", "summary": "s"}]
    calls = []
    real_index, real_fetch = cli._examples_index, cli._fetch_example_file
    def fake_index(force=False):
        return new_items if force else old_items
    def fake_fetch(item):
        calls.append(item["file"])
        if item["file"] == "155-old.apl":
            return None, urllib.error.HTTPError("u", 404, "Not Found", None, None)
        return "print".encode(), None
    cli._examples_index, cli._fetch_example_file = fake_index, fake_fetch
    try:
        import os, tempfile
        here = os.getcwd(); os.chdir(tempfile.mkdtemp())
        code = cli._example(["حمل", "155"])
        os.chdir(here)
    finally:
        cli._examples_index, cli._fetch_example_file = real_index, real_fetch
    check("a 404 from a stale index refreshes it and retries", code == 0 and calls == ["155-old.apl", "155-new.apl"], str(calls))

    # الميزة 49: المثال اللي جاي من النت بيتشغّل في الرمل افتراضيًا، والكلمة
    # اللي بترفعه مكتوبة في الخرج. السلوك بيتأكد بتشغيل فعلي: مثال بيحاول
    # يشغّل برنامج خارجي لازم يتمنع، مش بس نص في الرسالة.
    programs = {
        "001-hello.apl": 'اطبع("أهلاً من المثال")\n',
        "002-escape.apl": 'استورد os\nos.system("echo هاي")\n',
    }
    sandbox_items = [{"number": "001", "name": "hello", "file": "001-hello.apl", "summary": "s"},
                     {"number": "002", "name": "escape", "file": "002-escape.apl", "summary": "s"}]
    cli._examples_index = lambda force=False: sandbox_items
    cli._fetch_example_file = lambda item: (programs[item["file"]].encode("utf-8"), None)
    def run_with_child_output(*args):
        """زي run()، وكمان بيمسك خرج العملية المنفصلة: الرمل بيشغّل البرنامج في
        عملية تانية بتكتب على fd 1 و2 الحقيقيين، مش على sys.stdout."""
        text, errors = io.StringIO(), io.StringIO()
        handle, log = tempfile.mkstemp(prefix="apl-sandbox-child-")
        saved = os.dup(1), os.dup(2)
        try:
            os.dup2(handle, 1)
            os.dup2(handle, 2)
            with redirect_stdout(text), redirect_stderr(errors):
                code = cli._example(list(args))
            os.fsync(handle)
        finally:
            os.dup2(saved[0], 1)
            os.dup2(saved[1], 2)
            os.close(saved[0])
            os.close(saved[1])
            os.close(handle)
        child = Path(log).read_text(encoding="utf-8", errors="replace")
        Path(log).unlink()
        return code, text.getvalue() + child, errors.getvalue()

    here = os.getcwd()
    folder = tempfile.mkdtemp(prefix="apl-example-sandbox-")
    os.chdir(folder)
    try:
        code, out, err = run_with_child_output("جرب", "1")
        check("جرب بيشتغل في الرمل افتراضيًا وبيطبع ناتج البرنامج",
              code == 0 and "الرمل:" in out and "أهلاً من المثال" in out, out + err)
        check("الخرج بيقول الكلمة اللي بترفع الرمل", "--بدون-رمل" in out, out)
        check("المثال بيتنزّل في المجلد الحالي زي الأول",
              (Path(folder) / "001-hello.apl").is_file())
        code, out, err = run_with_child_output("جرب", "1", "--بدون-رمل")
        check("--بدون-رمل بيشغّله على الجهاز وبيقوال كده",
              code == 0 and "بلا رمل" in out and "الرمل:" not in out, out + err)
        code, out, err = run_with_child_output("جرب", "2")
        check("مثال بيحاول يشغّل برنامج خارجي بيتمنع في الرمل",
              code == 7 and "الرمل منع" in out + err, f"code={code}\n{out}\n{err}")
    finally:
        os.chdir(here)
        cli._examples_index, cli._fetch_example_file = real_index, real_fetch

    # functools cache info has Arabic names; the English ones keep working.
    import subprocess, sys, tempfile, os
    prog = ("@كاش_مؤقت_دالة\nدالة ف(ن):\n    لو ن < 2:\n        ارجع ن\n    ارجع ف(ن - 1) + ف(ن - 2)\n"
            "ف(30)\nم = ف.معلومات_الكاش()\nاطبع م.إصابات, م.إخفاقات, م.الحجم_الحالي, ف.cache_info().hits\n"
            "ف.امسح_الكاش()\nاطبع ف.معلومات_الكاش().الحجم_الحالي\n")
    handle, path = tempfile.mkstemp(suffix=".apl"); os.close(handle)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(prog)
    done = subprocess.run([sys.executable, str(Path(cli.__file__).resolve().parent.parent / "apl.py"), "شغل", path],
                          capture_output=True, text=True, encoding="utf-8")
    os.unlink(path)
    lines = [l.strip("\u202b\u202c ").strip() for l in done.stdout.strip().splitlines()]
    check("cache_info has Arabic names (hits, misses, size, clear)", lines == ["28 31 31 28", "0"], done.stdout + done.stderr)

    print()
    total = len(CHECKS)
    print(f"{total - len(FAILURES)}/{total} example list checks passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
