#!/usr/bin/env python3
"""يبني docs/tutorials/manifest.json من ملفات الدروس.

    python tools/build_tutorial_manifest.py                 يكتب المانيفست
    python tools/build_tutorial_manifest.py --check         يفشل لو المانيفست قديم
    python tools/build_tutorial_manifest.py --lessons DIR   يقرا دروس من مجلد تاني

المانيفست بيقول أنهي دروس وأنهي أمثلة موجودة بالظبط، وبصمة كل ملف وكل مثال.
الاختبار في الريبو (tests/test_tutorial_manifest.py) بيقارن الدروس بالمانيفست
عشان يلاحظ إن درس اتغيّر أو مثال اتشال من غير ما حد ياخد باله، وبيشغّل كل مثال
على الناتج المكتوب في المانيفست.

المانيفست مابيخترعش ناتج: الناتج المتوقع بيتاخد من ملف الدرس زي ما هو. يعني
تجديد المانيفست بعد درس غلط بينقل الغلط زي ما هو، والاختبار بيفضل أحمر — التجديد
مش طريق لتصليح درس.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import tutorials  # noqa: E402

MANIFEST = ROOT / "docs" / "tutorials" / "manifest.json"
VERSION = 1


def digest(text: str) -> str:
    """بصمة نص: بنقارن بيها الملفات والأمثلة."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def heading(text: str, number: int) -> str:
    """عنوان الدرس من غير رقمه: «الدرس 1: أول برنامج» -> «أول برنامج»."""
    for line in text.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            prefix = "الدرس %d:" % number
            if title.startswith(prefix):
                title = title[len(prefix):].strip()
            return title
    return ""


def build(folder: Path | None = None) -> dict:
    """المانيفست من ملفات الدروس: دروس، أمثلة، وبصمات."""
    paths = tutorials.lesson_paths()
    if folder is not None:
        found = [(int(path.stem), path) for path in folder.glob("*.md") if path.stem.isdigit()]
        paths = sorted(found)
    lessons = []
    for number, path in paths:
        text = path.read_text(encoding="utf-8")
        examples = []
        for example in tutorials.parse(text):
            examples.append({
                "index": example.index,
                "line": example.line,
                "sha256": digest(example.code + "\x00" + (example.expected or "")),
                "code": example.code,
                "expected": example.expected,
            })
        lessons.append({
            "number": number,
            "title": heading(text, number),
            "file": path.name,
            "sha256": digest(text),
            "examples": examples,
        })
    return {"version": VERSION, "lessons": lessons}


def render(manifest: dict) -> str:
    """نص المانيفست زي ما بيتكتب في الملف."""
    return json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"


def main(argv) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    folder = None
    if "--lessons" in argv:
        folder = Path(argv[argv.index("--lessons") + 1])
        if not folder.is_dir():
            print("مفيش مجلد دروس بالاسم ده: %s" % folder)
            return 2
    text = render(build(folder))
    if "--check" in argv:
        current = MANIFEST.read_text(encoding="utf-8") if MANIFEST.is_file() else ""
        if current == text:
            print("مانيفست الدروس محدّث: %d درس" % len(build(folder)["lessons"]))
            return 0
        print("مانيفست الدروس قديم — شغّل python tools/build_tutorial_manifest.py")
        return 1
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(text, encoding="utf-8")
    print("كتبت %s" % MANIFEST)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
