"""`عمار بحث-كلمة` has to work for someone who only installed APL.

That person has no source checkout to run tools/build_word_index.py, and no
APL_INDEX to point at. So the index ships inside the build and is found without
an environment variable. These checks run with HOME pointed at an empty folder
and APL_INDEX unset, which is the state a fresh install is in.

الفحص الأخير بيبني الملف التنفيذي بنفس أدوات البناء (tools/build_exe.py) وبيشغّله
ويقرا اللي بيرجّعه. إنك تقرا سطر أوامر PyInstaller أو نص الـworkflow مبيقولش حاجة
عن الملف اللي المستخدم بينزّله: بناء alpha.27 فشل والملف التنفيذي بيقول «مفيش فهرس»،
وكل الفحوص اللي كانت بتقيس النصوص فضلت خضرا.

Usage:  python tests/test_wordsearch_bundled.py
        APL_EXE=<ملف تنفيذي مبني> python tests/test_wordsearch_bundled.py
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from support import clean_text, utf8_streams  # noqa: E402

utf8_streams()

FAILURES = []
SKIPPED = []


def check(name, condition, detail=""):
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + detail if detail else ""))


def skip(name, reason):
    SKIPPED.append(name)
    print("SKIP  " + name + "\n" + reason)


def tiny_index(folder):
    """A real index in the format tools/build_word_index.py writes, two words."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    shard = {"اقرا": [0], "ملف": [0]}
    (folder / ("shard-%04x.json" % ord("ا"))).write_text(
        json.dumps(shard, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    meta = {
        "libs": [{"n": "csv_funcs", "t": "CSV", "w": 2}],
        "shards": {"ا": "shard-%04x.json" % ord("ا")},
        "segments": 2,
        "unreadable": [],
    }
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    return folder


def pyinstaller_ready():
    """Whether a real build can run here."""
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        return False
    return True


def packaged_tree(work, index_folder):
    """A copy of what the build reads, so a test build never writes in the checkout."""
    src = Path(work) / "src"
    src.mkdir(parents=True)
    shutil.copy2(ROOT / "apl.py", src / "apl.py")
    for name in ("core", "data"):
        shutil.copytree(ROOT / name, src / name, ignore=shutil.ignore_patterns("__pycache__"))
    tiny_index(index_folder)
    return src


def build_executable(src):
    """Build with the same code the release build runs; returns (exe, log)."""
    spec = importlib.util.spec_from_file_location("build_exe", ROOT / "tools" / "build_exe.py")
    build_exe = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(ROOT / "tools"))
    spec.loader.exec_module(build_exe)
    real_root = build_exe.ROOT
    try:
        build_exe.ROOT = Path(src)
        command = build_exe.command()
    finally:
        build_exe.ROOT = real_root
    done = subprocess.run(command, cwd=str(src), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=1800)
    exe = Path(src) / "dist" / ("apl.exe" if os.name == "nt" else "apl")
    log = (done.stdout or "") + (done.stderr or "")
    if done.returncode != 0 or not exe.is_file():
        return None, log
    return exe, log


def ask_the_binary(exe):
    """What the executable answers for «اقرا ملف» from an empty home, as JSON.

    Returns (returncode, parsed JSON or None, everything it printed).
    """
    home = Path(tempfile.mkdtemp(prefix="apl-clean-home-"))
    env = {key: value for key, value in os.environ.items() if key != "APL_INDEX"}
    env["HOME"] = str(home)
    env["USERPROFILE"] = str(home)
    env["PYTHONIOENCODING"] = "utf-8"
    done = subprocess.run([str(exe), "بحث-كلمة", "اقرا", "ملف", "--بدون-نت", "--json"],
                          cwd=str(home), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, timeout=600)
    printed = clean_text((done.stdout or "") + (done.stderr or ""))
    try:
        answers = json.loads(done.stdout or "")
    except ValueError:
        answers = None
    return done.returncode, answers, printed


def check_the_built_binary():
    """Run the executable the release build ships and read its answer."""
    given = os.environ.get("APL_EXE")
    if given:
        # البناء بيبعت الملف اللي اتبني فعلاً (بفهرسه الحقيقي)، فبنقيسه هو.
        exe = Path(given).resolve()
        if not exe.is_file():
            check("the packaged executable answers from its own index", False,
                  "APL_EXE مش موجود: %s" % exe)
            return
    elif not pyinstaller_ready():
        skip("the packaged executable answers from its own index",
             "PyInstaller مش متسطّب على الجهاز ده، فمفيش ملف تنفيذي يتبني. "
             "الفحص بيشتغل في بناء الإصدار (build.yml) وفي أي جهاز فيه PyInstaller.")
        return
    else:
        work = Path(tempfile.mkdtemp(prefix="apl-exe-build-"))
        try:
            src = packaged_tree(work, work / "src" / "data" / "word_index")
            exe, log = build_executable(src)
            if exe is None:
                check("the packaged executable answers from its own index", False,
                      "البناء فشل:\n" + log[-1500:])
                return
            code, answers, printed = ask_the_binary(exe)
            check("the packaged executable answers from its own index",
                  code == 0 and isinstance(answers, list) and bool(answers)
                  and answers[0].get("library") == "csv_funcs"
                  and "مفيش فهرس" not in printed, printed)
            return
        finally:
            shutil.rmtree(work, ignore_errors=True)
    # APL_EXE: فهرس البناء الحقيقي مش معروف للملف ده، فالفحص إن الأمر لقى فهرس
    # وجاوب JSON، مش إنه رد مكتبة بعينها.
    code, answers, printed = ask_the_binary(exe)
    check("the packaged executable answers from its own index",
          isinstance(answers, list) and "مفيش فهرس" not in printed
          and (code == 0 or answers == []), printed)


def main() -> int:
    from core import wordsearch

    clean_home = Path(tempfile.mkdtemp(prefix="apl-clean-home-"))
    bundled = tiny_index(Path(tempfile.mkdtemp(prefix="apl-bundled-index-")))
    before = {key: os.environ.get(key) for key in ("HOME", "USERPROFILE", "APL_INDEX")}
    real_bundled = wordsearch.bundled_dirs
    try:
        os.environ.pop("APL_INDEX", None)
        os.environ["HOME"] = str(clean_home)
        os.environ["USERPROFILE"] = str(clean_home)
        wordsearch.bundled_dirs = lambda: [bundled]

        chosen = wordsearch.index_dir()
        check("a clean install finds the bundled index", chosen == bundled, str(chosen))

        results = wordsearch.find("اقرا ملف")
        check("the bundled index answers a search", bool(results), json.dumps(results, ensure_ascii=False))
        check("the search names the library", results and results[0]["library"] == "csv_funcs",
              json.dumps(results[:1], ensure_ascii=False))

        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = wordsearch.main(["اقرا", "ملف", "--بدون-نت"])
        printed = clean_text(buffer.getvalue())
        check("the command does not say the index is missing", "مفيش فهرس" not in printed, printed)
        check("the command succeeds", code == 0, printed + "\n" + str(code))

        # فهرس المستخدم اللي بناه بنفسه يغلب المشحون.
        mine = tiny_index(clean_home / ".apl" / "index")
        check("your own index wins over the bundled one", wordsearch.index_dir() == mine,
              str(wordsearch.index_dir()))

        # APL_INDEX يغلب الاتنين.
        os.environ["APL_INDEX"] = str(bundled)
        check("APL_INDEX still wins", wordsearch.index_dir() == bundled, str(wordsearch.index_dir()))
    finally:
        wordsearch.bundled_dirs = real_bundled
        for key, value in before.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
    # كونسول ويندوز cp1252 قتل الخطوة دي مرتين: مرة في build_word_index.py ومرة
    # في السكربت اللي جواه الـworkflow. الحل اللي بيمنع التالت إن ترميز الخرج
    # يتظبط للوظيفة كلها، مش لكل سكربت على حدة. الفحص ده مقصود إنه يفضل على نص
    # الـworkflow: مفيش ملف بيتشغّل هنا يبان منه إعداد الترميز.
    check("the build job pins python output to utf-8",
          "PYTHONIOENCODING: utf-8" in workflow, "no PYTHONIOENCODING in build.yml")

    check_the_built_binary()

    print()
    if FAILURES:
        print("%d bundled-index checks failed" % len(FAILURES))
        return 1
    if SKIPPED:
        print("%d bundled-index checks skipped (no PyInstaller here)" % len(SKIPPED))
        return 0
    print("all bundled-index checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
