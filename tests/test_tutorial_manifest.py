"""المانيفست المتحقّق من الدروس: كل درس وكل مثال مسجّل، وكلهم بيعدّوا في الـCI.

الدروس كانت بتتجرّب بس لما حد يفتكر يشغّل `عمار درس شغّل`. الفحص ده بيخلّي
الجَرْي جزء من الـCI على المانيفست المرفوع مع الكود:

1. المانيفست بيغطي الدروس اللي على الديسك بالظبط: مفيش درس ناقص ولا زيادة.
2. كود كل مثال وناتجه وترتيبه مطابقين للدرس، فأي تعديل في مثال من غير تجديد
   المانيفست بيتلقط — وكمان مثال اتشال من درس بيتلقط.
3. كل مثال بيتشغّل فعلًا، وناتجه بيتقارن بالناتج المكتوب في المانيفست، والفحص
   بيسمّي الدرس وترتيب المثال وأول سطر مختلف.

المانيفست مابيخترعش ناتج: الناتج بييجي من ملف الدرس، فتجديده بعد درس غلط بينقل
الغلط زي ما هو والفحص بيفضل أحمر. ومفيش فيه بصمات (sha256) عن قصد: سلسلة hex
طويلة في ملف في المستودع بتتقري كمفتاح مسرّب في فحص devskim، ومقارنة الكود
والناتج نفسهم بتلقط أي تغيير يهم.

Usage:  python tests/test_tutorial_manifest.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core import tutorials  # noqa: E402
from tools import build_tutorial_manifest as builder  # noqa: E402

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:700]))
    failures += 0 if ok else 1


def load_manifest():
    text = builder.MANIFEST.read_text(encoding="utf-8")
    return json.loads(text), text


def on_disk():
    """(رقم، مسار، نص) لكل درس على الديسك."""
    return [(number, path, path.read_text(encoding="utf-8"))
            for number, path in tutorials.lesson_paths()]


def main() -> int:
    if not builder.MANIFEST.is_file():
        check("المانيفست موجود", False, str(builder.MANIFEST))
        return 1
    manifest, text = load_manifest()
    disk = on_disk()

    check("المانيفست بيقول نسخته", manifest.get("version") == builder.VERSION,
          manifest.get("version"))
    check("المانيفست فيه دروس", len(disk) > 0, "مفيش دروس على الديسك")
    check("عدد الدروس زي الديسك", len(manifest["lessons"]) == len(disk),
          "%d في المانيفست، %d على الديسك" % (len(manifest["lessons"]), len(disk)))

    numbers_manifest = [lesson["number"] for lesson in manifest["lessons"]]
    numbers_disk = [number for number, _path, _text in disk]
    check("أرقام الدروس زي الديسك", numbers_manifest == numbers_disk,
          "%s != %s" % (numbers_manifest, numbers_disk))

    by_number = {number: (path, content) for number, path, content in disk}
    files_ok = True
    titles_ok = True
    examples_ok = True
    detail_file = ""
    detail_title = ""
    detail_example = ""
    for lesson in manifest["lessons"]:
        number = lesson["number"]
        path, content = by_number[number]
        if path.name != lesson["file"]:
            files_ok = False
            detail_file = detail_file or "الدرس %d: الملف «%s» مش «%s»" % (
                number, path.name, lesson["file"])
        if builder.heading(content, number) != lesson["title"]:
            titles_ok = False
            detail_title = detail_title or "الدرس %d: العنوان «%s» مش «%s»" % (
                number, builder.heading(content, number), lesson["title"])
        parsed = tutorials.parse(content)
        if len(parsed) != len(lesson["examples"]):
            examples_ok = False
            detail_example = detail_example or "الدرس %d: %d مثال في المانيفست، %d في الدرس" % (
                number, len(lesson["examples"]), len(parsed))
            continue
        for example, saved in zip(parsed, lesson["examples"]):
            same = (example.index == saved["index"]
                    and example.line == saved["line"]
                    and example.code == saved["code"]
                    and (example.expected or None) == saved["expected"])
            if not same:
                examples_ok = False
                detail_example = detail_example or "الدرس %d، المثال %d: الكود أو الناتج اتغيّر" % (
                    number, example.index)
                break
    check("اسم ملف كل درس زي المانيفست", files_ok, detail_file)
    check("عناوين الدروس زي المانيفست", titles_ok, detail_title)
    check("كل مثال في المانيفست زي اللي في الدرس", examples_ok, detail_example)

    check("المانيفست محدّث (build == الملف)", builder.render(builder.build()) == text,
          "شغّل python tools/build_tutorial_manifest.py")

    # كل مثال بيتشغّل على الناتج اللي في المانيفست، مثال مثال.
    total = 0
    passed = 0
    for lesson in manifest["lessons"]:
        number = lesson["number"]
        for saved in lesson["examples"]:
            total += 1
            output, _code = tutorials.run_code(saved["code"])
            if saved["expected"] is None:
                passed += 1
                continue
            ok, line_no, wanted, got = tutorials.compare(saved["expected"], output)
            if ok:
                passed += 1
            else:
                print("      الدرس %d، المثال %d: أول سطر مختلف %d: متوقع «%s» وجالك «%s»"
                      % (number, saved["index"], line_no, wanted, got))
    check("كل أمثلة المانيفست عدّت", total > 0 and passed == total,
          "%d/%d عدّى" % (passed, total))

    # تجديد المانيفست بعد تعديل درس بينقل التعديل، والفحص بيلاحظه.
    with tempfile.TemporaryDirectory(prefix="apl-manifest-") as work:
        folder = Path(work)
        for number, path, content in disk:
            (folder / path.name).write_text(content, encoding="utf-8")
        changed = folder / disk[0][1].name
        changed.write_text(changed.read_text(encoding="utf-8").replace(
            "```text", "```text\n", 1), encoding="utf-8")
        moved = builder.render(builder.build(folder))
        check("تعديل مثال في الدرس بيلقطه المانيفست", moved != text,
              "درس اتغيّر والمانيفست ماحسّش")

    # مثال اتشال من درس بيلقطه عدد الأمثلة.
    with tempfile.TemporaryDirectory(prefix="apl-manifest-") as work:
        folder = Path(work)
        for number, path, content in disk:
            (folder / path.name).write_text(content, encoding="utf-8")
        first = folder / disk[0][1].name
        lines = first.read_text(encoding="utf-8").splitlines()
        start = next(i for i, line in enumerate(lines) if line.strip() == "```apl")
        end = next(i for i in range(start + 1, len(lines)) if lines[i].strip().startswith("```"))
        first.write_text("\n".join(lines[:start] + lines[end + 1:]) + "\n", encoding="utf-8")
        fewer = builder.build(folder)
        check("مثال اتشال بيلقطه العدد",
              len(fewer["lessons"][0]["examples"]) < len(manifest["lessons"][0]["examples"]),
              fewer["lessons"][0]["examples"])

    # المانيفست مابيخترعش ناتج: ناتج غلط في المانيفست = فحص أحمر.
    ok, line_no, _wanted, _got = tutorials.compare("5\n2.5", "5\n2.6")
    check("مقارنة الناتج بتمسك الفرق", not ok and line_no == 2, (ok, line_no))

    # الأداة نفسها: --check بيقول محدّث، وبيقبل مجلد دروس تاني.
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "build_tutorial_manifest.py"),
                           "--check"], capture_output=True, text=True, encoding="utf-8",
                          cwd=str(ROOT))
    check("--check بيرجع 0 على مانيفست محدّث", done.returncode == 0,
          done.stdout + done.stderr)

    # وبيقبل مجلد دروس تاني: نسخة معدّلة من الدروس = مانيفست قديم.
    with tempfile.TemporaryDirectory(prefix="apl-manifest-") as work:
        folder = Path(work)
        for number, path, content in disk:
            (folder / path.name).write_text(content, encoding="utf-8")
        stale = folder / disk[0][1].name
        stale.write_text(stale.read_text(encoding="utf-8").replace(
            "```text", "```text\n", 1), encoding="utf-8")
        done = subprocess.run([sys.executable, str(ROOT / "tools" / "build_tutorial_manifest.py"),
                               "--check", "--lessons", str(folder)], capture_output=True,
                              text=True, encoding="utf-8", cwd=str(ROOT))
        check("--check بيرجع 1 على دروس اتغيّرت", done.returncode == 1,
              "%d %s" % (done.returncode, done.stdout + done.stderr))

    print()
    print("كله نجح" if failures == 0 else "%d فشل" % failures)
    return 1 if failures != 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
