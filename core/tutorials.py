"""الدروس المكتوبة بتتجرّب: كل مثال بيتشغّل وناتجه بيتقارن باللي الدرس بيقوله.

`docs/tutorials/` فيه تسع دروس مكتوبة markdown: كل مثال جواه بلوك `apl`، وبعده
بلوك `text` فيه الناتج المتوقع. الملفات دي كانت بتتقري بس — محدش بيشغّلها، فأي
مثال باظ (كلمة اتغيّرت، أمر اتشال، مخرجات اختلفت) بيفضل غلط لحد ما قارئ يلاقيه.

الأداة دي بتقرا، وبتشغّل، وبتقارن. **مابتكتبش في ملف الدرس أبدًا**: الدرس اللي
محتاج تصليح بيتصلح بإيد في كوميت لوحده، عشان الأداة ماتقدرش تخلّي اختبارها يعدّي.

التقرير لكل مثال لوحده: رقم الدرس، ترتيب المثال جواه، وأول سطر مختلف — مش نجاح
أو فشل للملف كله، لأن اللي بيتعلم عايز يعرف أي مثال من الاثناشر هو اللي وقع.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

#: علامات الاتجاه اللي APL بيحطها حوالين كل سطر؛ بتتشال قبل المقارنة.
BIDI = "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f"

FENCE = re.compile(r"^```(\w*)\s*$")


def lessons_dir():
    """مجلد الدروس: APL_TUTORIALS لو اتحدد، وإلا من نسخة المصدر أو APL-Docs."""
    override = os.environ.get("APL_TUTORIALS")
    if override and Path(override).is_dir():
        return Path(override)
    here = Path(__file__).resolve().parent.parent
    for candidate in (here / "docs" / "tutorials",
                      here / "APL-Docs" / "docs" / "tutorials",
                      here / "package" / "APL-Docs" / "docs" / "tutorials"):
        if candidate.is_dir():
            return candidate
    return None


def lesson_paths():
    """الدروس المرقّمة بالترتيب: [(رقم، مسار)]."""
    folder = lessons_dir()
    if folder is None:
        return []
    found = []
    for path in folder.glob("*.md"):
        if path.stem.isdigit():
            found.append((int(path.stem), path))
    return sorted(found)


@dataclass
class Example:
    """مثال واحد: كود APL، والناتج اللي الدرس بيقوله، ورقم السطر في الملف."""

    index: int
    code: str
    expected: str | None
    line: int
    intro: str = ""


@dataclass
class Result:
    """نتيجة مثال: عدّى، ولا أول سطر مختلف."""

    example: Example
    ok: bool
    output: str = ""
    line_no: int = 0
    wanted: str = ""
    got: str = ""

    def describe(self, lesson):
        if self.ok:
            return "الدرس %d، المثال %d: تمام" % (lesson, self.example.index)
        if self.example.expected is None:
            return "الدرس %d، المثال %d: مفيش ناتج متوقع في الدرس (اتشغّل وبس)" % (
                lesson, self.example.index)
        return ("الدرس %d، المثال %d: فشل — أول سطر مختلف %d: متوقع «%s» وجالك «%s»"
                % (lesson, self.example.index, self.line_no, self.wanted, self.got))


def _paragraph_before(lines, index):
    """الفقرة اللي قبل سطر الكود: الشرح اللي الدرس بيقول فيه المثال بيعمل إيه."""
    collected = []
    position = index - 1
    # الفقرة في الدروس بتفصلها سطور فاضية عن بلوك الكود، فبنعدّيها الأول.
    while position >= 0 and not lines[position].strip():
        position -= 1
    while position >= 0:
        line = lines[position].strip()
        if not line or line.startswith("#") or line.startswith("```"):
            break
        if line.startswith("[") and "](" in line:
            position -= 1
            continue
        collected.append(line)
        position -= 1
    return " ".join(reversed(collected)).strip()


def hint(number, exercise=1):
    """تلميح لمثال: كلام الدرس نفسه عن المثال، وأول كلمة في الكود.

    اللي بيحل عايز يعرف المثال بيعلم إيه، مش بس إن ناتجه مختلف. التلميح بياخد
    شرح الدرس (مش كلام من عندنا) وأول كلمة في المثال، عشان يعرف يبص فين.
    """
    examples = parse(dict(lesson_paths())[int(number)].read_text(encoding="utf-8"))
    if not 1 <= int(exercise) <= len(examples):
        raise IndexError('الدرس %d فيه %d مثال' % (int(number), len(examples)))
    example = examples[int(exercise) - 1]
    first = example.code.split("(")[0].split()[0].strip().rstrip(":") if example.code.strip() else ""
    return {"intro": example.intro, "word": first, "code": example.code}


def parse(text):
    """أمثلة الدرس: كل بلوك apl، والناتج المتوقع هو أول بلوك text بعده."""
    lines = text.splitlines()
    examples = []
    i = 0
    while i < len(lines):
        opened = FENCE.match(lines[i].strip())
        if not opened or opened.group(1) != "apl":
            i += 1
            continue
        start = i + 1
        body = []
        i = start
        while i < len(lines) and not lines[i].strip().startswith("```"):
            body.append(lines[i])
            i += 1
        code = "\n".join(body).strip("\n")
        # الناتج المتوقع: أول بلوك text بعد البلوك ده، قبل أي بلوك apl تاني.
        expected = None
        j = i + 1
        while j < len(lines):
            other = FENCE.match(lines[j].strip())
            if other and other.group(1) == "apl":
                break
            if other and other.group(1) == "text":
                got = []
                j += 1
                while j < len(lines) and not lines[j].strip().startswith("```"):
                    got.append(lines[j])
                    j += 1
                expected = "\n".join(got).strip("\n")
                break
            j += 1
        examples.append(Example(index=len(examples) + 1, code=code,
                                expected=expected, line=start + 1,
                                intro=_paragraph_before(lines, start - 1)))
        i = max(i, start)
    return examples


def clean(text):
    """الخرج للمقارنة زي ما القارئ بيشوفه.

    APL بيحط حوالين كل سطر علامتي اتجاه (RLE/PDF) ومعاهم مسافة جوه الحواف:
    `\u202b سطر \u202c`. العلامات دي مخفية والمسافتين بتاعتها مش جزء من الناتج،
    فاللي بيتقارن هو النص اللي القارئ بيشوفه، مش البايتات.
    """
    text = text.replace("\u202b ", "").replace(" \u202c", "")
    text = text.translate({ord(ch): None for ch in BIDI})
    return "\n".join(line.rstrip() for line in text.splitlines()).strip("\n")


def run_code(code, timeout=60, cwd=None):
    """يشغّل كود APL في عملية لوحدها، وبيرجّع (الخرج، كود الخروج)."""
    root = Path(__file__).resolve().parent.parent
    entry = root / "apl.py"
    with tempfile.TemporaryDirectory(prefix="apl-lesson-") as work:
        program = Path(work) / "lesson.apl"
        program.write_text(code + "\n", encoding="utf-8")
        env = dict(os.environ, APL_HOME=str(Path(work) / "home"),
                   PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        try:
            done = subprocess.run([sys.executable, str(entry), str(program)],
                                  cwd=str(cwd or work), capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", env=env,
                                  timeout=timeout)
        except subprocess.TimeoutExpired:
            return "مهلته خلصت (%d ثانية)" % timeout, 124
        return (done.stdout or "") + (done.stderr or ""), done.returncode


def compare(expected, output):
    """(عدّى؟، رقم أول سطر مختلف، المتوقع، اللي جالنا) — سطر بسطر."""
    wanted = clean(expected).splitlines()
    got = clean(output).splitlines()
    for number, (want, have) in enumerate(zip(wanted, got), 1):
        if want != have:
            return False, number, want, have
    if len(wanted) != len(got):
        number = min(len(wanted), len(got)) + 1
        want = wanted[number - 1] if number <= len(wanted) else "(مفيش سطر)"
        have = got[number - 1] if number <= len(got) else "(مفيش سطر)"
        return False, number, want, have
    return True, 0, "", ""


def check_lesson(number):
    """نتايج أمثلة درس واحد، من غير أي كتابة في الملف.

    بتيجي برقم الدرس مش بمسار: المسار بيتحدد جوه من مجلد الدروس، فالأداة
    مابتقراش ملف بره الدروس حتى لو حد بعتلها مسار.
    """
    path = dict(lesson_paths()).get(int(number))
    if path is None:
        raise KeyError('الدرس %s مش موجود' % number)
    text = path.read_text(encoding="utf-8")
    results = []
    for example in parse(text):
        output, _ = run_code(example.code)
        if example.expected is None:
            results.append(Result(example=example, ok=True, output=output))
            continue
        ok, line_no, wanted, got = compare(example.expected, output)
        results.append(Result(example=example, ok=ok, output=output,
                              line_no=line_no, wanted=wanted, got=got))
    return results


def run_lessons(numbers=None):
    """(النتايج لكل درس، عدّاد) — الدروس المطلوبة أو كلها."""
    picked = lesson_paths()
    if numbers:
        wanted = {int(number) for number in numbers}
        picked = [(number, path) for number, path in picked if number in wanted]
    report = []
    for number, _path in picked:
        report.append((number, check_lesson(number)))
    return report


def summary(report):
    """(عدد الأمثلة، عدد اللي عدّى) على كل الدروس اللي اتجرّبت."""
    total = sum(len(results) for _, results in report)
    passed = sum(1 for _, results in report for result in results if result.ok)
    return total, passed


@dataclass
class LessonProgress:
    """سطر تقدّم لدرس: كام مثال، كام عدّى، وأول مثال وقع."""

    number: int
    title: str
    total: int
    passed: int
    first_failure: str = ""

    @property
    def ok(self):
        return self.total == self.passed

    def line(self):
        if self.ok:
            return "الدرس %d: %d/%d ✓" % (self.number, self.passed, self.total)
        return "الدرس %d: %d/%d ✗ — %s" % (self.number, self.passed, self.total,
                                            self.first_failure)


def lesson_title(number):
    """عنوان الدرس من أول سطر في الملف."""
    path = dict(lesson_paths()).get(int(number))
    if path is None:
        return ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            return line.lstrip("#").strip()
    return ""


def progress(numbers=None):
    """تقدّم كل درس: العدّاد وأول مثال وقع، من غير ما تتوقف عند أول فشل."""
    report = run_lessons(numbers)
    rows = []
    for number, results in report:
        failed = [result for result in results if not result.ok]
        rows.append(LessonProgress(
            number=number,
            title=lesson_title(number),
            total=len(results),
            passed=len(results) - len(failed),
            first_failure=failed[0].describe(number) if failed else "",
        ))
    return rows
def compare_with_column(expected, output):
    """زي compare، وكمان عمود أول حرف مختلف في أول سطر مختلف.

    العمود مهم للي بيحل: «متوقع 5 وجالك 6» مش زي «الفرق في الحرف الخامس من
    السطر التاني»، وخصوصًا في سطر فيه نص عربي طويل.
    """
    ok, line_no, want, have = compare(expected, output)
    if ok:
        return True, 0, 0, "", ""
    column = 0
    for position, (left, right) in enumerate(zip(want, have), 1):
        if left != right:
            column = position
            break
    if column == 0:
        column = min(len(want), len(have)) + 1
    return False, line_no, column, want, have


def run_file(path):
    """يشغّل ملف APL بتاع المستخدم بنفس المحرّك اللي `عمار شغل` بيستخدمه.

    مفيش عملية جديدة ولا أوامر نظام: الملف بيتنفّذ في نفس العملية وخرجه بيتجمع،
    وده نفس اللي بيحصل لما المستخدم بيشغّل برنامجه بنفسه.
    """
    import contextlib
    import io
    from core.runner.execution import execute_file
    buffer = io.StringIO()
    code = 0
    try:
        with contextlib.redirect_stdout(buffer):
            code = execute_file(str(path)) or 0
    except SystemExit as exit_error:
        code = exit_error.code if isinstance(exit_error.code, int) else 1
    except Exception as error:  # noqa: BLE001 - خطأ في حل المستخدم، بنقارنه مش بنموت
        buffer.write("%s: %s\n" % (type(error).__name__, error))
        code = 1
    return buffer.getvalue(), code


def check_answer(number, exercise, answer_path):
    """يقارن حل المستخدم بناتج مثال في درس.

    بيرجّع (عدّى؟، رقم السطر، العمود، المتوقع، اللي جالنا).
    """
    examples = parse(dict(lesson_paths())[int(number)].read_text(encoding="utf-8"))
    if not 1 <= int(exercise) <= len(examples):
        raise IndexError('الدرس %d فيه %d مثال' % (int(number), len(examples)))
    expected = examples[int(exercise) - 1].expected
    if expected is None:
        raise ValueError('المثال %d في الدرس %d مالوش ناتج متوقع' % (int(exercise), int(number)))
    output, _code = run_file(answer_path)
    return compare_with_column(expected, output)
