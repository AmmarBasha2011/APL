#!/usr/bin/env python3
"""Regenerate playground/manifest.json.

The playground page runs APL in the browser: it downloads the interpreter's
Python files, writes them into the browser's filesystem and imports them. That
needs a list of files, and a hand-written list rots the first time a module is
added or renamed, so the page reads this generated manifest instead.

    python tools/build_playground.py          # write the manifest
    python tools/build_playground.py --check  # fail if it is stale

The same run writes `playground/lessons.json`: the lessons the terminal teaches
(`core/runner/lessons.py`), so the playground shows exactly the same ten and a
lesson can never be fixed in one place and stay broken in the other.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "playground" / "manifest.json"
LESSONS_FILE = ROOT / "playground" / "lessons.json"
SOURCES = ROOT / "core"
# Data the interpreter reads at run time. The browser gets the same file, so an
# error there can name the library a missing word belongs to, exactly as the
# command line does.
EXTRA = (ROOT / "data" / "library_words.json",)


def source_files() -> list[Path]:
    modules = [path for path in SOURCES.rglob("*.py") if "__pycache__" not in path.parts]
    return sorted(modules + [path for path in EXTRA if path.is_file()])


def build() -> dict:
    # المانيفست فيه لستة المسارات بس، مش محتوى الملفات ولا بصمة عليها. الصفحة
    # بتقرا entry.path وبس، والبصمة والأحجام كانت بتخلي الملف يتغيّر مع كل
    # تعديل في core/، فكل فرعين مفتوحين بيتعارضوا عليه حتى لو الكود بتاعهم
    # مابيتقاطعش. الحاجات اللي بتتغيّر دي بتتقاس وقت البناء (tools/prepublish
    # واختبارات الـplayground) مش بتتكتب في ملف متتبَّع.
    files = []
    for path in source_files():
        files.append({"path": path.relative_to(ROOT).as_posix()})
    return {
        "version": 1,
        "files": files,
    }


def lessons() -> dict:
    """الدروس زي ما هي في core/runner/lessons.py، من غير أي نسخة تانية."""
    sys.path.insert(0, str(ROOT))
    from core.runner.lessons import LESSONS
    return {'version': 1,
            'lessons': [{'title': str(item['title']), 'text': str(item['text']),
                         'code': str(item['code']), 'exercise': str(item['exercise'])}
                        for item in LESSONS]}


def main(argv: list[str]) -> int:
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أي طباعة عربي
    # ويوقف الأداة بعد ما الملفات اتكتبت خلاص (بناء alpha.27 وقف كده في
    # build_word_index). نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    manifest = build()
    lessons_text = json.dumps(lessons(), ensure_ascii=False, indent=2) + "\n"
    text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if "--check" in argv:
        stale = False
        current = MANIFEST.read_text(encoding="utf-8") if MANIFEST.is_file() else ""
        if current != text:
            print("playground/manifest.json is stale; run python tools/build_playground.py")
            stale = True
        current_lessons = LESSONS_FILE.read_text(encoding="utf-8") if LESSONS_FILE.is_file() else ""
        if current_lessons != lessons_text:
            print("playground/lessons.json is stale; run python tools/build_playground.py")
            stale = True
        if stale:
            return 1
        print(f"playground/manifest.json is current ({len(manifest['files'])} files); "
              f"playground/lessons.json is current")
        return 0
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(text, encoding="utf-8")
    LESSONS_FILE.write_text(lessons_text, encoding="utf-8")
    print(f"wrote playground/manifest.json: {len(manifest['files'])} files")
    print(f"wrote playground/lessons.json: {len(json.loads(lessons_text)['lessons'])} دروس")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
