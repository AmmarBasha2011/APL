"""tools/check_libraries.py keeps the catalogue and the word map honest.

Usage:  python tests/test_check_libraries.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "check_libraries.py"
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

import check_libraries as tool  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:600]))
    if not condition:
        FAILURES.append(name)


def run_tool(*args):
    return subprocess.run([sys.executable, str(TOOL)] + list(args), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=300)


def with_files(catalog, words):
    """Run the checks against temporary files instead of the repo's own."""
    work = Path(tempfile.mkdtemp(prefix="aplcheck-test"))
    cat = work / "libraries.json"
    cat.write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
    wrd = work / "library_words.json"
    wrd.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    saved = tool.CATALOG, tool.WORDS
    tool.CATALOG, tool.WORDS = cat, wrd
    try:
        return tool.check(quiet=True)
    finally:
        tool.CATALOG, tool.WORDS = saved


# 1. The repository as it is now is clean.
result = run_tool()
check("the repo passes", result.returncode == 0, result.stdout + result.stderr)
check("it reports the catalogue size", "مكتبة" in result.stdout, result.stdout)

# 2. The machine-readable form parses.
result = run_tool("--json")
data = json.loads(result.stdout) if result.returncode == 0 else {}
check("--json gives errors, warnings and facts",
      isinstance(data.get("errors"), list) and isinstance(data.get("facts"), list), result.stdout[:300])
check("--json reports no errors on the repo", data.get("errors") == [], data.get("errors"))

# 3. A duplicated name and a wrong repo are errors.
errors, _warnings, _facts = with_files(
    [{"name": "demo", "repo": "AmmarBasha2011/apl-demo", "title": "مكتبة تجريبية"},
     {"name": "Demo", "repo": "someone/other", "title": "مكتبة تانية"}],
    {"أضف": "demo"})
check("a duplicated name is an error", any("مكرر" in e for e in errors), errors)
check("a wrong repo is an error", any("مستودع" in e for e in errors), errors)

# 4. A word pointing at a library that is not in the catalogue is an error.
errors, _warnings, _facts = with_files(
    [{"name": "demo", "repo": "AmmarBasha2011/apl-demo", "title": "مكتبة تجريبية"}],
    {"أضف": "ghost"})
check("a word from an unknown library is an error", any("ghost" in e for e in errors), errors)

# 5. A library word that equals a language word is an error.
errors, _warnings, _facts = with_files(
    [{"name": "demo", "repo": "AmmarBasha2011/apl-demo", "title": "مكتبة تجريبية"}],
    {"ادخل": "demo"})
check("a library word that is a language word is an error",
      any("محجوزة للغة" in e and "ادخل" in e for e in errors), errors)

# 5b. الكلمة المحجوزة للغة بتتقفل حتى لو مش في KEYWORDS: «تأكد» كلمة في المترجم
# (commit في sqlite3) ومش معلنة في KEYWORDS، فالقايمة المكتوبة بالإيد كانت
# بتسيبها تعدي. المترجم نفسه هو اللي بيتسأل دلوقتي.
errors, _warnings, _facts = with_files(
    [{"name": "demo", "repo": "AmmarBasha2011/apl-demo", "title": "مكتبة تجريبية"}],
    {"تأكد": "demo"})
check("a library word that is a reserved keyword is an error",
      any("تأكد" in e and "محجوزة للغة" in e for e in errors), errors)

# 5c. خريطة الكلمات الحقيقية في الريبو مافيهاش ولا كلمة محجوزة.
errors, _warnings, _facts = tool.check(quiet=True)
check("the word map in the repo has no word the language reserves",
      not any("محجوزة للغة" in e for e in errors), [e for e in errors if "محجوزة" in e][:5])

# 6. A word map that is not a map is refused instead of crashing.
errors, _warnings, _facts = with_files(
    [{"name": "demo", "repo": "AmmarBasha2011/apl-demo", "title": "مكتبة تجريبية"}], ["أضف"])
check("a broken word map is reported", any("قاموس" in e for e in errors), errors)

# 7. A missing file is reported, not raised.
saved = tool.CATALOG
tool.CATALOG = Path(tempfile.mkdtemp()) / "nope.json"
try:
    errors, _warnings, _facts = tool.check(quiet=True)
finally:
    tool.CATALOG = saved
check("a missing catalogue is reported", any("مفيش" in e for e in errors), errors)

# 8. A library word is no longer mangled by the keyword من.
from core.runner.transpiler import transpile_line  # noqa: E402

check("من() is still isinstance", "isinstance(" in transpile_line('لو من(س, صحيح):'),
      transpile_line('لو من(س, صحيح):'))
check("a name ending in من is left alone", "آisinstance" not in transpile_line('اطبع آمن("س")'),
      transpile_line('اطبع آمن("س")'))

# نفس الفكرة لكلمات الإدخال/الإخراج: "اطلب" كلمة مكتبة requests، وجواها "طلب"
# اللي بتتقابل لـ_apl_fetch. قبل كده كانت بتطلع "ا_apl_fetch" واسم مش معرّف.
library_call = transpile_line('رد = اطلب("get", "u")')
check("a library word ending in طلب is left alone", "_apl_fetch" not in library_call, library_call)
check("طلب() itself is still fetch", "_apl_fetch(" in transpile_line('رد = طلب("u")'),
      transpile_line('رد = طلب("u")'))
check("اقرأ() is still read", "_apl_read(" in transpile_line('س = اقرأ("f")'),
      transpile_line('س = اقرأ("f")'))
check("ادخل() is still input", "input(" in transpile_line('س = ادخل("؟ ")'),
      transpile_line('س = ادخل("؟ ")'))

# 9. أسماء جديدة: الاسم يبدأ بحرف، من غير شرطة ومن غير قوس. الأرقام بعد أول حرف
# مسموحة، لأن «استورد <اسم>» بيتحوّل لـ`import <اسم>` و`import cdk8s_plus_37` سطر صالح.
check("a hyphen is refused in a new name", any("شرطة" in p for p in tool.name_problems("foo-bar")),
      tool.name_problems("foo-bar"))
check("a bracket is refused in a new name", any("قوس" in p for p in tool.name_problems("foo(bar)")),
      tool.name_problems("foo(bar)"))
check("a segment starting with a digit passes", tool.name_problems("cdk8s_plus_37") == [],
      tool.name_problems("cdk8s_plus_37"))
check("a digit inside a segment passes", tool.name_problems("lib_2go") == [],
      tool.name_problems("lib_2go"))
check("a name starting with a digit is refused",
      any("برقم" in p for p in tool.name_problems("2captcha_python")), tool.name_problems("2captcha_python"))
check("a plain name passes", tool.name_problems("django_rest_knox") == [],
      tool.name_problems("django_rest_knox"))
check("a leading underscore passes", tool.name_problems("_x") == [], tool.name_problems("_x"))
check("a leading __ is refused like the installer refuses it",
      any("__" in p for p in tool.name_problems("__x")), tool.name_problems("__x"))
check("a dotted name is refused like the installer refuses it",
      any("نقطة" in p for p in tool.name_problems("zope.interface")), tool.name_problems("zope.interface"))
check("64 characters pass", tool.name_problems("a" * 64) == [], tool.name_problems("a" * 64))
check("65 characters are refused like the installer refuses them",
      any("64" in p for p in tool.name_problems("a" * 65)), tool.name_problems("a" * 65))

# 9ب. الفحص هو حكم المثبّت (core/cli.py: _valid_library_name) + حكم اللغة
# (سطر `import <الاسم>`)، والاختبار ده هو الإثبات: على كل اسم في الكتالوج وعلى
# حالات حدّية، القاعدة بتوافق الاتنين مع بعض.
import ast  # noqa: E402
from core.cli import _valid_library_name  # noqa: E402


def import_parses(name):
    try:
        ast.parse(f"import {name}")
        return True
    except SyntaxError:
        return False


def accepted(name):
    """اللي المثبّت بيقبله واللغة بتقبله، الاتنين مع بعض."""
    return bool(name) and _valid_library_name(name) and import_parses(name)


check("استورد is the language's own import statement",
      transpile_line("استورد cdk8s_plus_37").strip() == "import cdk8s_plus_37",
      transpile_line("استورد cdk8s_plus_37"))
check("a digit-led name is not a python import", not import_parses("2captcha_python"), "2captcha_python")
check("a digit inside a name is a python import", import_parses("cdk8s_plus_37"), "cdk8s_plus_37")
catalog_names = [entry["name"] for entry in json.loads(
    (ROOT / "data" / "libraries.json").read_text(encoding="utf-8")) if entry.get("name")]
probes = ["_x", "_2x", "x_2y", "lib_2go", "cdk8s_plus_37", "2captcha_python", "foo.bar", "__x",
          "a" * 64, "a" * 65, "foo-bar", "foo(bar)", "foo bar", "مكتبة", "django_rest_knox"]
mismatch = [(n, tool.name_problems(n), accepted(n)) for n in catalog_names + probes
            if (tool.name_problems(n) == []) != accepted(n)]
check("the name rule equals the installer plus the language's import, on the catalogue and on edge cases",
      mismatch == [], mismatch[:6])

# 10. القواعد الجديدة بتمسك المضاف بس، والاسم القديم بيفضل زي ما هو.
base_file = Path(tempfile.mkdtemp(prefix="aplcheck-base")) / "base.json"
base_file.write_text(json.dumps([{"name": "old-lib", "repo": "AmmarBasha2011/apl-old-lib",
                                 "title": "مكتبة قديمة"}], ensure_ascii=False), encoding="utf-8")
new_catalog = Path(tempfile.mkdtemp(prefix="aplcheck-cli")) / "libraries.json"
new_catalog.write_text(json.dumps(
    [{"name": "old-lib", "repo": "AmmarBasha2011/apl-old-lib", "title": "مكتبة قديمة"},
     {"name": "new-lib", "repo": "AmmarBasha2011/apl-new-lib", "title": "مكتبة جديدة"}],
    ensure_ascii=False), encoding="utf-8")
saved = tool.CATALOG
saved_words = tool.WORDS
tool.CATALOG, tool.WORDS = new_catalog, Path(tempfile.mkdtemp()) / "none.json"
try:
    errors, _warnings, _facts = tool.check(quiet=True, base=str(base_file))
finally:
    tool.CATALOG, tool.WORDS = saved, saved_words
errors = [e for e in errors if "اسم جديد" in e]
check("an old name with a hyphen is grandfathered", not any("old-lib" in e for e in errors), errors)
check("a new name with a hyphen is an error", any("new-lib" in e for e in errors), errors)

# 10ب. الأسماء القديمة من ملف متتبَّع، والفحص بيفشل مش بيتخطّى لو الملف مش موجود.
allowed = tool.grandfathered()
check("the committed grandfather list is readable", isinstance(allowed, dict), allowed)
check("the list is empty now that the rows it exempted are gone", allowed == {}, sorted(allowed or {}))
check("a digit inside a name needs no exemption",
      "cdk8s_plus_37" not in (allowed or {}) and tool.name_problems("cdk8s_plus_37") == [], sorted(allowed or {}))
retired = json.loads((ROOT / "tools" / "known_names.json").read_text(encoding="utf-8"))
check("the file says the exemptions retired because the rows did",
      retired.get("names") == {} and "الكتالوج" in retired.get("why", ""), retired.get("why", "")[:200])

saved = tool.CATALOG
saved_words = tool.WORDS
saved_list = tool.GRANDFATHER
digit_catalog = Path(tempfile.mkdtemp(prefix="aplcheck-digits")) / "libraries.json"
digit_catalog.write_text(json.dumps(
    [{"name": "2captcha_python", "repo": "AmmarBasha2011/apl-2captcha_python", "title": "مكتبة قديمة"},
     {"name": "2leadtest", "repo": "AmmarBasha2011/apl-2leadtest", "title": "مكتبة جديدة"}],
    ensure_ascii=False), encoding="utf-8")
# الملف المتتبَّع فاضي، فالاسم اللي بيبدأ برقم بيفشل. الاستثناء نفسه لسه متغطّي
# بملف مؤقت، عشان الميكانيزم يفضل مختبَر من غير ما الريبو يبقى فيه استثناء.
exempt_file = Path(tempfile.mkdtemp(prefix="aplcheck-exempt")) / "names.json"
exempt_file.write_text(json.dumps({"why": "اختبار", "names": {"2captcha_python": "بيبدأ برقم"}},
                                  ensure_ascii=False), encoding="utf-8")
tool.CATALOG, tool.WORDS = digit_catalog, Path(tempfile.mkdtemp()) / "none.json"
try:
    errors, _warnings, _facts = tool.check(quiet=True)
    name_errors = [e for e in errors if "اسم جديد" in e]
    check("with an empty tracked list a digit-led name fails",
          any("2captcha_python" in e for e in name_errors), name_errors)
    check("a new digit name fails", any("2leadtest" in e for e in name_errors), name_errors)

    tool.GRANDFATHER = exempt_file
    errors, _warnings, _facts = tool.check(quiet=True)
    name_errors = [e for e in errors if "اسم جديد" in e]
    check("a listed name is still exempt when the list has one",
          not any("2captcha_python" in e for e in name_errors), name_errors)
    check("the exemption does not cover other digit names",
          any("2leadtest" in e for e in name_errors), name_errors)

    # القايمة مش موجودة: فشل، مش تخطّي.
    tool.GRANDFATHER = Path(tempfile.mkdtemp()) / "missing.json"
    errors, _warnings, _facts = tool.check(quiet=True)
    check("a missing grandfather list fails the check",
          any("known_names.json" in e and "مش موجود" in e for e in errors), errors)
    check("a missing grandfather list does not skip the name rule silently",
          not any("ماتفحصتش" in w for w in _warnings), _warnings)
finally:
    tool.CATALOG, tool.WORDS, tool.GRANDFATHER = saved, saved_words, saved_list

# 11. --base ملف بيشتغل، و--no-strict بيطفي الفحص.
saved = tool.CATALOG
saved_words = tool.WORDS
tool.CATALOG, tool.WORDS = new_catalog, Path(tempfile.mkdtemp()) / "none.json"
try:
    errors, _warnings, _facts = tool.check(quiet=True, base=str(base_file))
    check("--base reads the baseline from a file", any("new-lib" in e for e in errors), errors)
    errors, _warnings, _facts = tool.check(quiet=True, base=str(base_file), strict=False)
    check("--no-strict skips the name rules", not any("اسم جديد" in e for e in errors), errors)
finally:
    tool.CATALOG, tool.WORDS = saved, saved_words

# 12. كلمات الجداول مقابل كلمات اللغة: بنفس النوع بس (عارية مع عارية، بعد النقطة مع بعد النقطة).
bare, dot = tool.language_words()
check("language bare words come from the transpiler tables",
      {"ادخل", "قاموس", "فتح", "طلب", "ارفع", "تأكد", "دالة", "صواب"} <= bare, sorted(bare)[:10])
check("a dot alias is not a bare word", "استبدال" not in bare and "استبدال" in dot, "استبدال" in bare)
hard, soft = tool.row_clashes('R_FUNCS = {"ادخل": "requests.post", "قراءة_ملف": "x"}\n')
check("a bare table word equal to a language word is an error", hard == ["ادخل"] and soft == [], (hard, soft))
hard, soft = tool.row_clashes('R_FUNCS = {"استبدال": "dataclasses.replace"}\n')
check("a bare call of a method alias is not a clash", hard == [] and soft == [], (hard, soft))
hard, soft = tool.row_clashes('R_METHODS = {"استبدال": "replace", "x": "y"}\n')
check("a dot table word equal to a method alias is only a warning", hard == [] and soft == ["استبدال"], (hard, soft))
check("a clean table has no clash", tool.row_clashes('R_FUNCS = {"قراءة_ملف": "x"}\nR_CONSTS = {}\n') == ([], []))
check("an unparsable file gives no clash", tool.row_clashes("def (") == ([], []))

new, old = tool.apply_known({"flask": ["خطأ"], "unittest": ["صحيح", "ليس"], "fresh": ["دالة"]}, {"flask": ["خطأ"], "unittest": ["صحيح"]})
check("known clashes are split from new ones", new == {"unittest": ["ليس"], "fresh": ["دالة"]} and old == {"flask": ["خطأ"], "unittest": ["صحيح"]}, (new, old))
check("with only known clashes nothing is new", tool.apply_known({"flask": ["خطأ"]}, {"flask": ["خطأ"]})[0] == {})
known_file = json.loads((ROOT / "tools" / "known_clashes.json").read_text(encoding="utf-8"))
check("known_clashes.json no longer lists the four renamed words", not ({"حاول", "أخيرا", "دالة", "ليس"} & {w for ws in known_file.values() for w in ws}))

# 13. لاحقة تقنية لاتينية معروفة بعد كلمة عربية مسموحة: اللغة نفسها بتسمّي
# «اقرأ_json» و«اكتب_csv»، فالكلمة دي عربية مش لاتينية. أي لاحقة تانية بتفضل تحذير.
check("a known tech suffix passes", tool.is_arabic_word("اكتب_csv") and tool.is_arabic_word("رد_json")
      and tool.is_arabic_word("رد_html"), [w for w in ("اكتب_csv", "رد_json", "رد_html") if not tool.is_arabic_word(w)])
check("a plain arabic word still passes", tool.is_arabic_word("نزّل_ملف"))
check("an unknown latin suffix still warns", not tool.is_arabic_word("ارسل_mail"))
check("a word starting with latin is still not arabic", not tool.is_arabic_word("write_csv"))
check("a latin segment in the middle still warns", not tool.is_arabic_word("رد_json_سريع"))
errors, warnings, _facts = with_files(
    [{"name": "demo", "repo": "AmmarBasha2011/apl-demo", "title": "مكتبة تجريبية"}],
    {"اكتب_csv": "demo", "رد_json": "demo"})
check("a word map with a known tech suffix carries no warning",
      not any("مش عربية" in w for w in warnings), warnings)
errors, warnings, _facts = with_files(
    [{"name": "demo", "repo": "AmmarBasha2011/apl-demo", "title": "مكتبة تجريبية"}],
    {"ارسل_mail": "demo"})
check("a word map with an unknown latin suffix still warns",
      any("مش عربية" in w for w in warnings), warnings)

print()
if FAILURES:
    print(f"{len(FAILURES)} فشل: " + ", ".join(FAILURES))
    sys.exit(1)
print("كل فحوص المكتبات نجحت")
