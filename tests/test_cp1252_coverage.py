"""كل أداة في tools/ بتطبع عربي لازم يكون لها حالة في test_windows_encoding.py.

`tests/test_windows_encoding.py` بيشغّل الأدوات نفسها على كونسول cp1252، لكنه
بيمشي على جدول مكتوب بإيد: أداة جديدة بتطبع عربي ومش في الجدول بتعدّي من غير ما
حد ياخد باله، وده نفس اللي وقّف بناء alpha.27 — build_word_index.py كان بيطبع
عربي من غير ما يظبط خرجه، ومحدش لاحظ لحد ما البناء وقع بعد ٢٠ دقيقة.

الفحص ده بيحرس الجدول: بيقرا `tools/*.py` بـast، وبيطلّع كل أداة بيوصل فيها نص
عربي لـ`print` أو `say` أو `write` أو `sys.exit` (الـ`say` في الريبو دي بتعمل
`print` افتراضيًا، فالأداة اللي بتطبع من خلالها بتقع زي اللي بتطبع مباشرة).
وبعدين بيتأكد إن كل أداة زي دي ليها حالة في الجدول، أو سطر في ALLOWED بيقول ليه
مفيش حالة.

الفحص مش بيشغّل أي أداة: الحالات نفسها في test_windows_encoding.py، والفحص ده
بس بيمنع الجدول من إنه يبقى ناقص في السكات.

Usage: python tests/test_cp1252_coverage.py
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# نفس اللي tests/support.py بيعمله (utf8_streams)، مكتوب هنا لأن Pyre مش شايف
# tests/ كمصدر فبيعدّ `from support import ...` خطأ استيراد، وسقف الـratchet في
# .github/pyre-baseline.json واقف على 135 خطأ بالظبط.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

SWEEP = ROOT / "tests" / "test_windows_encoding.py"
ARABIC = re.compile(r"[\u0600-\u06FF]")
# الأسماء اللي الخرج بيخرج بيها: print مباشرة، وsay (بتعمل print افتراضيًا)،
# وwrite (على sys.stdout/sys.stderr)، وsys.exit (رسالته بتتطبع على stderr).
PRINTERS = {"print", "say", "write", "exit"}

# الأداة → اسم الحالة اللي بتغطيها في test_windows_encoding.py.
COVERS = {
    "build_doc_facts": "أرقام التوثيق على cp1252",
    "build_glossary": "المصطلحات على cp1252",
    "build_health": "تقرير الصحة على cp1252",
    "build_library_pages": "صفحات المكتبات على cp1252",
    "build_pages_site": "موقع الصفحات على cp1252",
    "build_playground": "الـplayground على cp1252",
    "build_program": "بناء برنامج على cp1252",
    "build_search_page": "صفحة البحث على cp1252",
    "build_word_index": "فهرس الكلمات على cp1252",
    "build_word_pages": "صفحات الكلمات على cp1252",
    "check_libraries": "فحص المكتبات على cp1252",
    "make_package_manifests": "ملفات مديري الحزم على cp1252",
    "perf_gate": "بوابة الأداء على cp1252",
    "prepublish_check": "فحص ما قبل النشر على cp1252",
    "release_notes": "ملاحظات الإصدار على cp1252",
}

# الأدوات اللي بتطبع عربي ومفيش لها حالة، والسبب. كل سبب بيقول إيه اللي ناقص
# عشان الحالة تتكتب، مش إن الأداة مش محتاجة تغطية.
ALLOWED = {
    "build_tutorials": "بتظبط ترميز خرجه خلاص، وناقصها حالة بس: كل بلوك كود "
                       "بيتشنّغّل على المترجم الحقيقي، فمحتاجة فيكستشر خاص بيها",
    "build_first_calls": "بتنادي GitHub بـurllib وبتسطّب مكتبات في APL home مؤقت، "
                         "فمحتاجة ردود مسجّلة زي APL_STALE_FIXTURES مش نداء شبكة",
    "catalog_deps_scan": "بتكلم PyPI وOSV على الشبكة، ومحتاجة ردود مسجّلة "
                         "(core/library_stale.py فيه نفس النمط)",
    "library_smoke": "بتسطّب مكتبات حقيقية بـapl.py، فمحتاجة مكتبة فيكستشر ومن غير شبكة",
    "verify_examples": "بتشغّل كل مثال مرتين على apl.py، فمحتاجة مجلد أمثلة مؤقت و--limit 1",
    "feature_audit": "بتقرا تاريخ git ومجموعة ملفات من origin/main، فمحتاجة مستودع مؤقت",
    "build_exe": "مابتطبعش عربي خالص (سطرها الوحيد إنجليزي)، فمفيش حاجة تتكسر على cp1252",
}

FAILURES = []
CHECKS = []


def check(name, condition, detail=""):
    CHECKS.append(name)
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + detail if detail else ""))


def arabic_in(node):
    """هل فيه نص عربي جوه الشجرة دي؟"""
    for child in ast.walk(node):
        if isinstance(child, ast.Constant) and isinstance(child.value, str):
            if ARABIC.search(child.value):
                return True
    return False


def prints_arabic(tree):
    """أسماء أدوات الطباعة اللي بيوصلها نص عربي في الشجرة دي."""
    hits = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name):
            name = func.id
        elif isinstance(func, ast.Attribute):
            name = func.attr
        else:
            continue
        if name in PRINTERS and arabic_in(node):
            hits.add(name)
    return hits


def detected():
    """كل أداة في tools/ بيطبع فيها نص عربي، مع أدوات الطباعة اللي وصلها."""
    found, broken = {}, []
    for path in sorted((ROOT / "tools").glob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError as error:  # ملف مش بيتقرا يعني مش بنعرف نغطيه
            broken.append(f"{path.name}: {error}")
            continue
        hits = prints_arabic(tree)
        if hits:
            found[path.stem] = sorted(hits)
    return found, broken


def sweep_cases():
    """أسماء الحالات من جدول CASES في test_windows_encoding.py."""
    tree = ast.parse(SWEEP.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "CASES" for target in node.targets):
            names = []
            for element in node.value.elts:
                if isinstance(element, ast.Tuple) and element.elts:
                    first = element.elts[0]
                    if isinstance(first, ast.Constant) and isinstance(first.value, str):
                        names.append(first.value)
            return names
    return []


def main() -> int:
    found, broken = detected()
    cases = sweep_cases()

    check("مفيش أداة في tools/ مش بتتقرا", not broken, "\n".join(broken))
    check("جدول الحالات في test_windows_encoding.py بيتقرا", bool(cases),
          "مفيش CASES في " + str(SWEEP))

    uncovered = sorted(tool for tool in found if tool not in COVERS and tool not in ALLOWED)
    check("كل أداة بتطبع عربي ليها حالة أو سبب مكتوب", not uncovered,
          "من غير تغطية: " + "، ".join(uncovered)
          + "\nضيف حالة في test_windows_encoding.py واسمها في COVERS، "
            "أو سطر في ALLOWED بالسبب.")

    both = sorted(set(COVERS) & set(ALLOWED))
    check("مفيش أداة في الجدول وفي المسموح لها في نفس الوقت", not both, "، ".join(both))

    stale_cover = sorted(tool for tool in COVERS if not (ROOT / "tools" / f"{tool}.py").is_file())
    check("كل أداة في COVERS موجودة في tools/", not stale_cover, "، ".join(stale_cover))

    stale_allow = sorted(tool for tool in ALLOWED if not (ROOT / "tools" / f"{tool}.py").is_file())
    check("كل أداة في ALLOWED موجودة في tools/", not stale_allow, "، ".join(stale_allow))

    # اسم الحالة في الجدول لازم يكون موجود فعلًا، وإلا التغطية ورق.
    missing_case = sorted(f"{tool} → {case}" for tool, case in COVERS.items() if case not in cases)
    check("كل اسم حالة في COVERS موجود في جدول CASES", not missing_case, "\n".join(missing_case))

    # الأدوات اللي COVERS بيسميها ومش ظاهرة في الفحص مقصودة: release_notes
    # بتطبع سطرها العربي من بيانات (عنوان الميزة من تاريخ git)، مش من نص ثابت
    # في نداء طباعة، فمفيش نص عربي في شجرة الـast بتاعتها.
    covered = len(COVERS)
    allowed = len(ALLOWED)
    print()
    print(f"أدوات بتطبع عربي: {len(found)} — ليها حالة: {covered}، "
          f"مسموح لها من غير حالة: {allowed}")
    print(f"{len(CHECKS) - len(FAILURES)}/{len(CHECKS)} cp1252 coverage checks passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
