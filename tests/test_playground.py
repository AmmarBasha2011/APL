"""Check the browser playground without a browser.

Three things can rot quietly in `playground/`:

1. the file manifest, when a module is added or renamed;
2. the page's wiring, if an element id or the Pyodide URL changes;
3. the Python half of the page, which no Python tool runs by default.

So this test regenerates the manifest and compares it, reads the page for the
pieces it must contain, and then runs the page's own bootstrap code here in
CPython against a copy of `core/` - the same calls the browser makes after it
writes the files into Pyodide's filesystem.

Usage:  python tests/test_playground.py
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "playground" / "index.html"
MANIFEST = ROOT / "playground" / "manifest.json"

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


def offline_checks(page: str) -> None:
    """الملعب بلا نت: خدمة عمل بتخزّن الصفحة، ومانيفست تطبيق، والتسجيل في الصفحة."""
    worker = (ROOT / "playground" / "sw.js")
    manifest = ROOT / "playground" / "app.webmanifest"
    check("فيه خدمة عمل للملعب", worker.is_file())
    check("الصفحة بتسجّل خدمة العمل", "serviceWorker" in page and "register('sw.js'" in page)
    check("الصفحة مربوطة بمانيفست التطبيق", 'rel="manifest" href="app.webmanifest"' in page)
    app = {}
    if manifest.is_file():
        try:
            app = json.loads(manifest.read_text(encoding="utf-8"))
        except ValueError as error:
            app = {}
            print(f"      app.webmanifest مش JSON: {error}")
    check("مانيفست التطبيق JSON فيه اسم وبداية",
          bool(app.get("name")) and app.get("start_url") == "./" and app.get("display") == "standalone",
          app)
    icons = [item.get("src", "") for item in app.get("icons", [])]
    check("أيقونات المانيفست موجودة على القرص",
          bool(icons) and all((ROOT / "playground" / icon).resolve().is_file() for icon in icons), icons)

    # السلوك مش النص: بنشغّل خدمة العمل نفسها في node على مخزن مؤقت وشبكة
    # بنطفيها، وبنطلب الصفحة والشبكة مقطوعة.
    if shutil.which("node") and worker.is_file():
        ran = subprocess.run(["node", str(ROOT / "tests" / "playground_sw_node.js"),
                              str(ROOT / "playground")],
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
        try:
            result = json.loads(ran.stdout)
        except ValueError:
            result = {}
        check("خدمة العمل بتخزّن الصفحة والمانيفست", ran.returncode == 0 and
              "index.html" in result.get("cached", []) and "manifest.json" in result.get("cached", []),
              ran.stdout + ran.stderr[-500:])
        check("لما النت يرجع الصفحة بتتحدّث بدل المخزّن القديم", bool(result.get("updatesWhenOnline")), result)
        check("الصفحة بتفتح والشبكة مقطوعة", bool(result.get("offlinePageHasPlayground")), result)
        check("ملف مش متخزّن بيفشل بلا نت بدل ما يهنج", bool(result.get("unknownFailsOffline")), result)
    else:
        print("SKIP  node not installed")

def package_checks(page: str) -> None:
    """حزم بايثون في الملعب (micropip): واجهة، واسم محقوق، ونداء حقيقي."""
    check("فيه خانة وزرار لتحميل حزمة بايثون",
          'id="pkg"' in page and 'id="pkginstall"' in page and 'id="pkgstatus"' in page)
    check("الصفحة بتستخدم micropip", 'loadPackage("micropip")' in page and "micropip.install" in page)
    check("زرار الحزمة بيتفعّل بعد تحميل المحرك", "packageButton.disabled = false" in page)
    check("الفوتر مابقاش بيقول إن مفيش حزم خارجية", "المكتبات الخارجية مش متسطّبة" not in page)
    harness = ROOT / "tests" / "playground_packages_node.js"
    if not shutil.which("node"):
        print("SKIP  node not installed")
        return
    ran = subprocess.run(["node", str(harness), str(PAGE)], capture_output=True, text=True,
                         encoding="utf-8", errors="replace")
    try:
        result = json.loads(ran.stdout)
    except ValueError:
        result = {}
    check("installPackage بيحمّل micropip وبعدين بيسطّب الحزمة بالاسم",
          result.get("calls") == ["load:micropip", "install:numpy", "destroy"], ran.stdout + ran.stderr[-400:])
    check("اسم مش اسم حزمة (رابط أو مسار أو فراغ) بيترفض قبل أي تحميل",
          result.get("rejected") == [True] * 6 and result.get("noExtraCalls") is True, result)
    check("اسم==إصدار بيتقبل", result.get("pinned") is True, result)
    # على Pyodide حقيقي: بيتعمل wheel صغير، يتقدّم من سيرفر محلي، ويتسطّب بـ
    # micropip فعلاً. محتاج نت مرة لتحميل micropip نفسه، فبيشتغل بس لو
    # APL_PYODIDE_DIR مضبوط على مجلد pyodide من npm.
    real_dir = os.environ.get("APL_PYODIDE_DIR")
    if real_dir:
        ran = subprocess.run(["node", str(harness), str(PAGE), "--real", real_dir],
                             capture_output=True, text=True, encoding="utf-8", errors="replace",
                             timeout=300)
        check("حزمة اتسطّبت بـ micropip على Pyodide حقيقي واتنادى منها",
              '"result":42' in ran.stdout, ran.stdout + ran.stderr[-500:])
    else:
        print("SKIP  APL_PYODIDE_DIR not set: the real micropip install runs only on request")


def lesson_checks(page: str) -> None:
    """دروس المختبر (الميزة 43): نفس دروس الطرفية، وبتشتغل في المتصفح، والتقدم بيتحفظ."""
    check("فيه قسم دروس في الصفحة",
          'id="lessonlist"' in page and 'id="lessonbody"' in page
          and 'id="lessonrun"' in page and 'id="lessondone"' in page)
    check("الصفحة بتقرا الدروس المولّدة", 'lessons.json' in page)
    worker = (ROOT / "playground" / "sw.js").read_text(encoding="utf-8")
    check("خدمة العمل بتخزّن الدروس كمان", "./lessons.json" in worker)
    lessons_file = ROOT / "playground" / "lessons.json"
    check("lessons.json موجود", lessons_file.is_file())
    data = {}
    if lessons_file.is_file():
        data = json.loads(lessons_file.read_text(encoding="utf-8"))
    listed = data.get("lessons") or []
    sys.path.insert(0, str(ROOT))
    from core.runner.lessons import LESSONS
    check("الدروس في الملعب هي دروس الطرفية نفسها",
          [item.get("title") for item in listed] == [item["title"] for item in LESSONS]
          and [item.get("code") for item in listed] == [item["code"] for item in LESSONS],
          f"ملعب={[item.get('title') for item in listed]}")
    check("كل درس فيه نص وكود وتمرين",
          bool(listed) and all(str(item.get("text", "")).strip() and str(item.get("code", "")).strip()
                               and str(item.get("exercise", "")).strip() for item in listed))
    harness = ROOT / "tests" / "playground_lessons_node.js"
    if not shutil.which("node"):
        print("SKIP  node not installed")
        return
    ran = subprocess.run(["node", str(harness), str(PAGE), str(lessons_file)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        result = json.loads(ran.stdout)
    except ValueError:
        result = {}
    check("العشرة بيتحمّلوا واللي بيتعرض نص الدرس وكوده",
          result.get("loaded") == len(LESSONS) and result.get("listItems") == len(LESSONS)
          and result.get("firstCodeMatches") is True and result.get("thirdCodeMatches") is True
          and result.get("exerciseShown") is True, ran.stdout + ran.stderr[-400:])
    check("زرار «شغّل الدرس» بيحط كود الدرس في المحرر ويشغّله",
          result.get("ranCode") is True, result)
    check("«خلصت الدرس» بيحفظ التقدم ويفتح اللي بعده",
          result.get("savedAfterDone") == "[2]" and result.get("progressAfterDone") == "1/10"
          and result.get("advancedTo") == 0 and result.get("doneMarked") is True, result)
    check("التقدم بيفضل بعد ما الصفحة تتفتح تاني",
          result.get("progressAfterReload") == "1/10" and result.get("reloadKeepsDone") is True, result)
    check("من غير lessons.json الصفحة بتقول إن الدروس مش متاحة",
          "مش متاحة" in str(result.get("offlineMessage", "")), result)


def bootstrap_source(page: str) -> str:
    """Pull the page's BOOTSTRAP template literal out and unescape it."""
    match = re.search(r"const BOOTSTRAP = `(.*?)`;", page, re.S)
    if not match:
        return ""
    code = match.group(1)
    return code.replace("\\\\n", "\\n").replace('\\\\"', '\\"').replace("\\\\", "\\")


def main() -> int:
    page = PAGE.read_text(encoding="utf-8") if PAGE.is_file() else ""
    check("the playground page exists", bool(page))
    check("it loads Pyodide from a pinned version",
          bool(re.search(r"pyodide/v\d+\.\d+\.\d+/full/pyodide\.js", page)))
    for element in ("source", "output", "run", "status"):
        check(f"the page has the #{element} element", f'id="{element}"' in page)
    check("it reads the generated manifest", "manifest.json" in page)
    offline_checks(page)

    package_checks(page)
    lesson_checks(page)
    check("it falls back to the raw sources when the page is hosted elsewhere",
          "raw.githubusercontent.com/AmmarBasha2011/APL/main/" in page)
    # The page is served from playground/, so the sources are one level up. A
    # base of "./" silently 404s on every module: that was a real bug, and this
    # check is what makes it visible without a browser.
    check("it looks for the sources one level above the page, not beside it",
          'new URL("../", location.href).href' in page
          and 'new URL("./", location.href)' not in page,
          "the page must resolve the interpreter from ../, the repository root")
    check("it probes a file that really exists before trusting a base",
          'const PROBE = "core/__init__.py"' in page
          and (ROOT / "core" / "__init__.py").is_file())
    # البحث في كلمات المكتبات جوه الصفحة: صندوق ونتايج، وفهرس منشور، وكود
    # بايثون بيدوّر بنفس قطع core/wordsearch.py.
    check("the page has the word-search box and results",
          'id="wq"' in page and 'id="wout"' in page and 'id="wsearch"' in page)
    check("it searches the published word index",
          "ammarbasha2011.github.io/APL-Docs/search/index/" in page)
    check("the page carries the browser word search",
          "apl_words" in page and "apl_index_letters" in page and "apl_table_words" in page)

    check("manifest.json exists", MANIFEST.is_file())
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.is_file() else {"files": []}
    listed = {item["path"] for item in manifest.get("files", [])}
    on_disk = {path.relative_to(ROOT).as_posix()
               for path in (ROOT / "core").rglob("*.py")
               if "__pycache__" not in path.parts}
    modules = {path for path in listed if path.startswith("core/")}
    check("the manifest lists exactly the interpreter's modules", modules == on_disk,
          f"missing={sorted(on_disk - modules)} extra={sorted(modules - on_disk)}")
    check("the manifest carries the library word map",
          "data/library_words.json" in listed
          and (ROOT / "data" / "library_words.json").is_file())
    check("the manifest lists the transpiler and the runtime",
          "core/runner/main.py" in listed and "core/runner/transpiler.py" in listed)

    fresh = subprocess.run([sys.executable, str(ROOT / "tools" / "build_playground.py"), "--check"],
                           capture_output=True, text=True, encoding="utf-8")
    check("the manifest is not stale", fresh.returncode == 0, fresh.stdout + fresh.stderr)
    # المانيفست مسارات بس: أي حاجة متحسوبة من المحتوى (أحجام، بصمة) بتخلي
    # الملف يتغيّر مع كل تعديل في core/، فكل فرعين مفتوحين بيتعارضوا عليه.
    # الصفحة بتقرا entry.path، فمفيش حاجة بتضيع.
    check("the manifest carries paths only",
          set(manifest) == {"version", "files"}
          and all(set(item) == {"path"} for item in manifest.get("files", [])),
          "a content-derived field in the manifest makes every open branch conflict on it")

    code = bootstrap_source(page)
    check("the page carries its Python bootstrap", "def apl_run" in code)
    if not code:
        return 1

    # Run the page's own Python here: copy the sources the browser would write
    # into Pyodide's filesystem, then call the same function the page calls.
    work = Path(tempfile.mkdtemp(prefix="apl-playground-"))
    try:
        shutil.copytree(ROOT / "core", work / "core",
                        ignore=shutil.ignore_patterns("__pycache__"))
        check("the bootstrap puts the downloaded sources on the path", '"/apl"' in code)
        # The browser writes the sources to /apl inside Pyodide's filesystem;
        # here they live in the temporary directory, so point the same line at it.
        local_code = code.replace('"/apl-index"', json.dumps(str(work / "apl-index")))
        local_code = local_code.replace('"/apl-tables"', json.dumps(str(work / "apl-tables")))
        local_code = local_code.replace('"/apl"', json.dumps(str(work)))
        namespace: dict = {}
        exec(compile(local_code, "<playground-bootstrap>", "exec"), namespace)
        run = namespace.get("apl_run")
        check("the bootstrap defines apl_run", callable(run))
        if not callable(run):
            return 1

        good = 'اطبع("أهلاً")\nاطبع(طول("أربعة"))\nاطبع(٢+٢)\n'
        output = run(good)
        check("a working program prints its output",
              "أهلاً" in output and "5" in output and "4" in output, repr(output))

        bad = 'لو س = 5:\n    اطبع(س)\n'
        output = run(bad)
        check("a broken program reports the compiler's error",
              "APL-" in output or "خطأ" in output, repr(output))

        empty = run("# كومنت بس\n")
        check("a program that prints nothing returns empty text", empty.strip() == "", repr(empty))

        # A browser has no stdin, no files and no installed libraries. Programs
        # that need them must say so, not show a raw traceback.
        hint = namespace.get("apl_hint")
        check("the bootstrap defines apl_hint", callable(hint))
        if callable(hint):
            waiting = hint('اسم = ادخل("اسمك: ")\n', "")
            check("a program waiting for input is explained", "إدخال" in waiting, repr(waiting))
            files = hint('محتوى = اقرأ("ملف.txt")\n', "")
            check("a program using files is explained", "ملفات" in files, repr(files))
            library = hint("اطبع(1)\n", "ModuleNotFoundError: No module named 'tabulate'")
            check("a missing library is named as the reason", "مكتبة" in library, repr(library))
            check("a working program gets no hint", hint(good, "أهلاً") == "",
                  repr(hint(good, "أهلاً")))
        check("the page shows the hint after a run",
              "apl_hint(apl_source_text, apl_output_text)" in page)

        # البحث في كلمات المكتبات: نفس قطع core/wordsearch.py، على فهرس صغير
        # بنبنيه هنا في مجلد مؤقت بدل ما الصفحة تنزّله من الشبكة.
        index = work / "apl-index"
        tables = work / "apl-tables"
        (index / "words").mkdir(parents=True)
        tables.mkdir()
        (index / "meta.json").write_text(json.dumps({
            "libs": [{"n": "demo", "t": "مكتبة تجربة", "w": 2}],
            "shards": {"ق": "shard-0642.json"},
            "segments": 1,
            "unreadable": [],
        }, ensure_ascii=False), encoding="utf-8")
        (index / "shard-0642.json").write_text(
            json.dumps({"قراءة": [0]}, ensure_ascii=False), encoding="utf-8")
        (index / "words" / "demo.txt").write_text("قراءة_ملف", encoding="utf-8")
        (tables / "demo.py").write_text(
            'DEMO_FUNCS = {\n    "قراءة_ملف": "demo.read_file",\n}\n', encoding="utf-8")
        words = namespace.get("apl_words")
        letters = namespace.get("apl_index_letters")
        check("the bootstrap defines apl_words", callable(words))
        if callable(words):
            rows = json.loads(words("قراءة ملف") or "[]")
            check("a word search finds the library that has the word",
                  bool(rows) and rows[0]["library"] == "demo", repr(rows))
            check("it names the Python target the word maps to",
                  bool(rows) and bool(rows[0]["best"])
                  and rows[0]["best"][0]["target"] == "demo.read_file", repr(rows))
        if callable(letters):
            asked = letters("قراءة ملف")
            check("it asks for the shards of the query's letters",
                  "ق" in asked and "م" in asked, repr(asked))
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print()
    total = len(CHECKS)
    print(f"{total - len(FAILURES)}/{total} playground checks passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
