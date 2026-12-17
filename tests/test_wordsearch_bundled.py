"""`عمار بحث-كلمة` has to work for someone who only installed APL.

That person has no source checkout to run tools/build_word_index.py, and no
APL_INDEX to point at. So the index ships inside the build and is found without
an environment variable. These checks run with HOME pointed at an empty folder
and APL_INDEX unset, which is the state a fresh install is in.

Usage:  python tests/test_wordsearch_bundled.py
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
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


def check(name, condition, detail=""):
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + detail if detail else ""))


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

    # البناء لازم يشحن الفهرس جوه الملف التنفيذي، مش يسيب الملفات على الأرض.
    spec = importlib.util.spec_from_file_location("build_exe", ROOT / "tools" / "build_exe.py")
    build_exe = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(ROOT / "tools"))
    spec.loader.exec_module(build_exe)
    fake_root = Path(tempfile.mkdtemp(prefix="apl-build-root-"))
    tiny_index(fake_root / "data" / "word_index")
    (fake_root / "apl.py").write_text("", encoding="utf-8")
    real_root = build_exe.ROOT
    try:
        build_exe.ROOT = fake_root
        command = build_exe.command()
    finally:
        build_exe.ROOT = real_root
    separator = ";" if sys.platform == "win32" else ":"
    # PyInstaller بينسخ محتوى المجلد في الوجهة، فلو الوجهة كانت `data` كان
    # meta.json بيوصل _MEIPASS/data والبحث بيدوّر في _MEIPASS/data/word_index،
    # والحزمة كانت بتقول «مفيش فهرس» لأي حد لسه مسطّب. الفحص بيثبّت الوجهة اللي
    # البحث بيدوّر فيها مش الوجهة اللي البناء بيبعتها.
    check("the build ships the index inside the executable",
          "data/word_index%sdata/word_index" % separator in command, str(command))

    workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
    check("the release build runs the index builder", "tools/build_word_index.py" in workflow)
    # كونسول ويندوز cp1252 قتل الخطوة دي مرتين: مرة في build_word_index.py ومرة
    # في السكربت اللي جواه الـworkflow. الحل اللي بيمنع التالت إن ترميز الخرج
    # يتظبط للوظيفة كلها، مش لكل سكربت على حدة.
    check("the build job pins python output to utf-8",
          "PYTHONIOENCODING: utf-8" in workflow, "no PYTHONIOENCODING in build.yml")
    check("the build checks the shipped index answers", "بحث-كلمة" in workflow)

    print()
    if FAILURES:
        print("%d bundled-index checks failed" % len(FAILURES))
        return 1
    print("all bundled-index checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
