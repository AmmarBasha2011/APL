#!/usr/bin/env python3
"""Glossary: every APL word next to the Python it becomes.

The glossary is generated, never written by hand, because a hand-written one
drifts the moment a table changes. Every row here comes from the module that
actually does the translation, and every statement row carries a sample line
that is run through the real transpiler before the row is printed: if a word
stops translating the way the table claims, the build fails instead of
publishing a wrong glossary.

    python tools/build_glossary.py                    # print the Markdown
    python tools/build_glossary.py --out docs/المصطلحات.md
    python tools/build_glossary.py --check            # verify only, exit 1 on drift
    python tools/build_glossary.py --json             # the same rows for programs
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

#: كلمات الجمل: (عربي، مقابل بايثون، مثال يتّرجم، الجزء المتوقع في الناتج).
#: المثال بيتشغّل فعلاً على المترجم قبل ما السطر يتطبع.
STATEMENTS = [
    ("اطبع", "print", "اطبع \"أهلاً\"", "print("),
    ("اطبع_بدون", "print(..., end='')", "اطبع_بدون \"أ\"", "end=''"),
    ("لو", "if", "لو س > 0:", "if "),
    ("إذا", "if", "إذا س > 0:", "if "),
    ("والا", "else", "والا:", "else"),
    ("والا لو", "elif", "والا لو س > 0:", "elif "),
    ("طالما", "while", "طالما س < 3:", "while "),
    ("لكل", "for", "لكل ع في نطاق(3):", "for ع in range(3)"),
    ("ارجع", "return", "ارجع 1", "return 1"),
    ("توقف", "break", "توقف", "break"),
    ("اكمل", "continue", "اكمل", "continue"),
    ("حاول", "try", "حاول:", "try:"),
    ("امسك", "except", "امسك:", "except"),
    ("امسك مثل", "except Exception as", "امسك مثل خطأ:", "except Exception as"),
    ("أخيراً", "finally", "أخيراً:", "finally:"),
    ("ارفع", "raise", "ارفع ValueError(\"خطأ\")", "raise ValueError"),
    ("استورد", "import", "استورد json", "import json"),
    ("من ... استورد", "from ... import", "من json استورد loads", "from json import loads"),
    ("صنف", "class", "صنف كلب:", "class "),
    ("دالة", "def", "دالة جمع(أ, ب):", "def جمع(أ, ب)"),
    ("دالة_إنشاء", "def __init__", "دالة_إنشاء(ذات):", "__init__"),
    ("دالة_غير_متزامنة", "async def", "دالة_غير_متزامنة رئيسي():", "async def "),
    ("ترقب", "await", "س = ترقب ف()", "await "),
    ("خاصية", "@property", "خاصية:", "@property"),
    ("محدد", "@x.setter", "محدد اسم:", ".setter"),
    ("محدد_حذف", "@x.deleter", "محدد_حذف اسم:", ".deleter"),
    ("قيمة", "case", "قيمة 1:", "case 1"),
    ("تأكد", "assert", "تأكد س == 1", "assert "),
    ("اخرج", "exit()", "اخرج", "exit()"),
    ("و", "and", "لو س > 0 و س < 3:", " and "),
    ("أو", "or", "لو س == 0 أو س == 1:", " or "),
    ("ليس", "not", "لو ليس س:", "not "),
    ("في", "in", "لو س في قائمة:", " in "),
    ("مثل", "as", "مع open(\"f\") مثل ملف:", " as ملف"),
]

#: (اسم القسم، اسم الجدول، شرح القسم). الجدول بيتقرأ من core.runner.patterns.
TABLES = [
    ("الأنواع", "TYPE_ALIASES", "اسم النوع العربي اللي بيتكتب جوه القوسين أو بعد النقطتين"),
    ("الدوال المضمنة", "_INLINE_FUNCS", "دوال بتتكتب زي أي كلمة"),
    ("دوال بعد النقطة", "_METHOD_ALIASES", "دوال الكائنات: س.عدد() بتصير s.count()"),
    ("خصائص بعد النقطة", "_ATTRIBUTE_ALIASES", "خصائص من غير قوسين"),
    ("الثوابت", "_CONSTANTS", "قيم جاهزة"),
    ("الإدخال والإخراج", "_IO_ALIASES", "الملفات والطرفية"),
    ("حجج بالاسم", "_KW_ALIASES", "أسماء الحجج اللي بتتكتب بالاسم"),
    ("حجج النداءات", "_KW_ALIASES_CALL", "أسماء حجج شائعة بتترجم جوه نداء المكتبة بس"),
    ("المزخرفات", "_DECORATOR_ALIASES", "سطر بيبدأ بـ @"),
]


def _patterns():
    from core.runner import patterns
    return patterns


def _transpiler():
    from core.runner import transpiler
    return transpiler


def table_rows():
    """كل الأقسام اللي جاية من الجداول: [(القسم، الشرح، [(عربي، بايثون)])]."""
    patterns = _patterns()
    transpiler = _transpiler()
    out = []
    for title, attribute, note in TABLES:
        source = getattr(patterns, attribute, None)
        if source is None:
            source = getattr(transpiler, attribute, None)
        rows = sorted((str(k), str(v)) for k, v in (source or {}).items())
        out.append((title, note, rows))
    return out


def verify_statements():
    """بيتأكد إن كل كلمة جملة بتتّرجم زي ما الجدول بيقول. بيرجّع قائمة المشاكل."""
    transpile_line = _transpiler().transpile_line
    problems = []
    for arabic, python, sample, expected in STATEMENTS:
        try:
            produced = transpile_line(sample)
        except Exception as error:  # noqa: BLE001 - أي عطل في المترجم بيتبلّغ
            problems.append(f"«{arabic}»: المترجم رفع خطأ على «{sample}»: {error}")
            continue
        if expected not in produced:
            problems.append(f"«{arabic}»: «{sample}» طلّع {produced!r} بدل حاجة فيها {expected!r}")
    return problems


def error_rows():
    """أخطاء بايثون الشائعة بشرحها العربي، من core.explain."""
    from core import explain
    rows = []
    for name in explain.ORDER:
        topic = explain.TOPICS[name]
        rows.append((name, topic.get("name", ""), topic.get("fix", "")))
    return rows


def build():
    """كل صفوف المصطلحات + المشاكل. بيرجّع (الأقسام، المشاكل)."""
    problems = verify_statements()
    sections = [("كلمات الجمل", "الكلمة اللي بتبدأ بيها السطر، ومقابلها في بايثون",
                 [(arabic, python) for arabic, python, _sample, _expected in STATEMENTS])]
    sections.extend(table_rows())
    return sections, problems


def as_markdown(sections, problems):
    total = sum(len(rows) for _title, _note, rows in sections)
    errors = error_rows()
    lines = [
        "# المصطلحات: من العربي لبايثون",
        "",
        "الجدول ده بيتولّد من كود المترجم نفسه، مش مكتوب بإيد. كل كلمة جملة هنا",
        "اتجرّبت على المترجم الحقيقي قبل ما السطر يتكتب، فلو كلمة اتغيّرت الجدول",
        "بيتولّد من جديد بدل ما يفضل غلط.",
        "",
        f"العدد: **{total}** مصطلح في {len(sections)} أقسام، و**{len(errors)}** خطأ شائع مشروح بالعربي.",
        "",
    ]
    for title, note, rows in sections:
        lines.append(f"## {title} ({len(rows)})")
        lines.append("")
        if note:
            lines.append(note + ".")
            lines.append("")
        lines.append("| العربي | بايثون |")
        lines.append("|---|---|")
        for arabic, python in rows:
            cell = python.replace("|", "\\|")
            lines.append(f"| `{arabic}` | `{cell}` |")
        lines.append("")
    lines.append(f"## الأخطاء الشائعة ({len(errors)})")
    lines.append("")
    lines.append("شرح كل خطأ كامل بالأمثلة في `عمار شرح-خطأ`، ومن غير نت.")
    lines.append("")
    lines.append("| الخطأ | اسمه بالعربي | الحل |")
    lines.append("|---|---|---|")
    for name, arabic, fix in errors:
        lines.append(f"| `{name}` | {arabic} | {fix.replace('|', chr(92) + '|')} |")
    lines.append("")
    if problems:
        lines.append("## مشاكل في التوليد")
        lines.append("")
        lines.extend(f"- {problem}" for problem in problems)
        lines.append("")
    return "\n".join(lines)


def as_json(sections, problems):
    return {
        "sections": [{"title": title, "note": note,
                      "rows": [{"arabic": a, "python": p} for a, p in rows]}
                     for title, note, rows in sections],
        "errors": [{"name": n, "arabic": a, "fix": f} for n, a, f in error_rows()],
        "problems": problems,
        "total": sum(len(rows) for _t, _n, rows in sections),
    }


def main(argv):
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أي طباعة عربي
    # ويوقف الأداة (بناء alpha.27 وقف كده). نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sections, problems = build()
    if "--json" in argv:
        print(json.dumps(as_json(sections, problems), ensure_ascii=False, indent=2))
        return 1 if problems else 0
    if "--check" in argv:
        for problem in problems:
            print("خطأ: " + problem)
        total = sum(len(rows) for _t, _n, rows in sections)
        if problems:
            print(f"\n{len(problems)} كلمة في المصطلحات مش زي ما المترجم بيعمل.")
            return 1
        print(f"المصطلحات مطابقة للمترجم ({total} مصطلح)")
        return 0
    text = as_markdown(sections, problems)
    if "--out" in argv:
        index = argv.index("--out")
        target = Path(argv[index + 1]) if index + 1 < len(argv) else None
        if target is None:
            print("--out محتاج مسار ملف", file=sys.stderr)
            return 2
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text + "\n", encoding="utf-8")
        print(f"كتبت {target} ({len(text.splitlines())} سطر)")
    else:
        print(text)
    for problem in problems:
        print("خطأ: " + problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
