"""إعدادات المشروع في apl.toml: وضع صارم وكلمات مفضّلة.

Usage:  python tests/test_project_settings.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

try:
    from core import project
    from core import wordprefs
except Exception as _import_error:  # noqa: BLE001
    project = None
    wordprefs = None

failures = 0
ESC = "\033"


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:400]))
    failures += 0 if ok else 1


def attempt(name, thunk):
    try:
        ok, detail = thunk()
    except Exception as exc:
        ok, detail = False, "%s: %s" % (type(exc).__name__, exc)
    check(name, ok, detail)


def clean(text):
    for mark in ("\u202a", "\u202b", "\u202c", "\u200e", "\u200f", "\u061c"):
        text = text.replace(mark, "")
    return text


def project_dir(config_text, program_text=None, name="main.apl"):
    work = Path(tempfile.mkdtemp(prefix="apl-settings-"))
    if config_text is not None:
        (work / "apl.toml").write_text(config_text, encoding="utf-8")
    if program_text is not None:
        (work / name).write_text(program_text, encoding="utf-8")
    return work


def run_cli(work, *args):
    env = {k: v for k, v in os.environ.items() if k not in ("APL_COLOR", "NO_COLOR")}
    env.update({"APL_HOME": str(work / "home"), "HOME": str(work / "home"),
                "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, cwd=str(work), timeout=120)
    return done.returncode, clean(done.stdout), clean(done.stderr)


# --- المجموعات والتحقق ---
def c_groups():
    groups = wordprefs.مجموعات()
    return (len(groups) >= 6 and all(len(words) >= 2 for words in groups.values()), groups)


def c_valid():
    good, problems = wordprefs.تحقق({"وإلا": "والا", "عدد": "عد"})
    return (good == {"وإلا": "والا", "عدد": "عد"} and problems == [], (good, problems))


def c_unknown_group():
    good, problems = wordprefs.تحقق({"كرر": "لكل"})
    return (good == {} and problems and "كرر" in problems[0][1], problems)


def c_word_not_in_group():
    good, problems = wordprefs.تحقق({"وإلا": "لكل"})
    return (good == {} and problems and "لكل" in problems[0][1]
            and "والا" in problems[0][1], problems)


def c_not_a_table():
    good, problems = wordprefs.تحقق(["وإلا"])
    return (good == {} and problems, problems)


def c_swap_table():
    table = wordprefs.جدول_التبديل({"وإلا": "والا", "عدد": "عدد"})
    return (table == {"وإلا": "والا", "عد": "عدد"}, table)


# --- إعادة الكتابة ---
def c_rewrite_basic():
    text, count = wordprefs.أعد_كتابة("لو س:\n    اطبع(1)\nوإلا:\n    اطبع(2)\n", {"وإلا": "والا"})
    return ("والا:" in text and "وإلا:" not in text and count == 1, (text, count))


def c_rewrite_strings():
    text, count = wordprefs.أعد_كتابة('اطبع("وإلا")\n', {"وإلا": "والا"})
    return (text == 'اطبع("وإلا")\n' and count == 0, (text, count))


def c_rewrite_comments():
    text, count = wordprefs.أعد_كتابة("اطبع(1)  # وإلا يعني else\n", {"وإلا": "والا"})
    return ("# وإلا" in text and count == 0, (text, count))


def c_rewrite_whole_word():
    """الكلمة جوه كلمة أطول ما بتتغيّرش: «سوالا_لو» مش «والا_لو»."""
    text, count = wordprefs.أعد_كتابة("سوالا_لو = 1\n", {"وإلا_لو": "وإلا_لو"})
    return (text == "سوالا_لو = 1\n" and count == 0, (text, count))


def c_rewrite_nothing():
    text, count = wordprefs.أعد_كتابة("وإلا:\n    اطبع(1)\n", {})
    return (text == "وإلا:\n    اطبع(1)\n" and count == 0, (text, count))


def c_preferred_word():
    return (wordprefs.المفضّل("وإلا", {"وإلا": "والا"}) == "والا"
            and wordprefs.المفضّل("اطبع", {"وإلا": "والا"}) == "اطبع", "المفضّل غلط")


# --- الملف نفسه ---
def c_reads_section():
    work = project_dir('name = "تجربة"\nentry = "main.apl"\nstrict = true\n\n[مفضّلة]\nوإلا = "والا"\n')
    return (project.preferred_words(work) == {"وإلا": "والا"}
            and project.strict_mode(work) is True, project.settings(work))


def c_no_project():
    work = project_dir(None)
    return (project.preferred_words(work) == {} and project.strict_mode(work) is False,
            "مشروع مش موجود بيرجّع إعدادات")


def c_strict_false():
    work = project_dir('name = "تجربة"\nstrict = false\n')
    return (project.strict_mode(work) is False, project.strict_mode(work))


def _toml_backend():
    """tomllib على 3.11+، وإلا tomli لو مسطّب (نفس القواعد بالظبط)."""
    try:
        import tomllib
        return tomllib
    except ModuleNotFoundError:
        pass
    try:
        import tomli
        return tomli
    except ModuleNotFoundError:
        return None


def c_toml_backend_reads_documented_file():
    """الملف بالشكل اللي في التوثيق (مفاتيح عربية من غير علامات تنزيل) لازم
    يتقري بمحرك TOML القياسي، مش بقارئنا الاحتياطي بس."""
    backend = _toml_backend()
    if backend is None:
        return (True, "مفيش محرك TOML على الجهاز، الفحص اتخطى")
    نص = 'name = "تجربة"\nstrict = true\n\n[مفضّلة]\nوإلا = "والا"\nعدد = "عد"\n'
    مقروء = backend.loads(project._quote_non_ascii_keys(نص))
    return (مقروء.get("مفضّلة") == {"وإلا": "والا", "عدد": "عد"}
            and مقروء.get("strict") is True, مقروء)


def c_both_readers_agree():
    """قارئنا الاحتياطي ومحرك TOML لازم يطلّعوا نفس الحاجة من نفس الملف."""
    backend = _toml_backend()
    if backend is None:
        return (True, "مفيش محرك TOML على الجهاز، الفحص اتخطى")
    نص = 'name = "تجربة"\nstrict = false\n\n[مفضّلة]\nادخل = "اقرأ_سطر"\n'
    ours = project._parse_toml(نص)
    theirs = backend.loads(project._quote_non_ascii_keys(نص))
    return (ours == theirs, (ours, theirs))


def c_bad_value():
    work = project_dir('name = "تجربة"\nstrict = كلام\n')
    try:
        project.settings(work)
    except ValueError as error:
        return (True, str(error))
    return (False, "قيمة غلط عدّت")


# --- من الطرفية ---
def c_cli_format_rewrites():
    work = project_dir('name = "x"\n[مفضّلة]\nوإلا = "والا"\n',
                       'لو 1 == 1:\n    اطبع("أ")\nوإلا:\n    اطبع("ب")\n')
    code, out, err = run_cli(work, "تنسيق", "main.apl")
    return (code == 0 and "والا:" in out and "وإلا:" not in out, (code, out, err))


def c_cli_format_refuses_meaning_change():
    """دالة باسم اقرأ_سطر: تحويلها لـ«ادخل» هيغيّر معنى البرنامج، فما بتتغيّرش."""
    work = project_dir('name = "x"\n[مفضّلة]\nادخل = "ادخل"\n',
                       'دالة اقرأ_سطر():\n    ارجع "س"\n\nاطبع(اقرأ_سطر())\n')
    code, out, err = run_cli(work, "تنسيق", "main.apl")
    return (code == 0 and "اقرأ_سطر()" in out and "ادخل()" not in out
            and "هيغيّر معنى الكود" in err, (code, out, err))


def c_cli_strict_blocks():
    work = project_dir('name = "x"\nstrict = true\n', 'استورد os\nos.system("echo hi")\n')
    code, out, err = run_cli(work, "شغل", "main.apl")
    return (code != 0 and "hi" not in out and "ماشتغلش" in out + err, (code, out, err))


def c_cli_flag_overrides_strict():
    work = project_dir('name = "x"\nstrict = true\n', 'استورد os\nos.system("echo hi")\n')
    code, out, err = run_cli(work, "شغل", "main.apl", "--بدون-أمان-صارم")
    return (code == 0 and "hi" in out, (code, out, err))


def c_cli_no_strict_key():
    work = project_dir('name = "x"\n', 'استورد os\nos.system("echo hi")\n')
    code, out, err = run_cli(work, "شغل", "main.apl")
    return (code == 0 and "hi" in out, (code, out, err))


def c_cli_hint_uses_preferred():
    work = project_dir('name = "x"\n[مفضّلة]\nادخل = "ادخل"\n', "اكتب(اقرء_سطر())\n")
    code, out, err = run_cli(work, "شغل", "main.apl")
    return (code != 0 and "هل تقصد: ادخل" in out + err, (code, (out + err)[-200:]))


def c_cli_hint_default_word():
    work = project_dir('name = "x"\n', "اكتب(اقرء_سطر())\n")
    code, out, err = run_cli(work, "شغل", "main.apl")
    return (code != 0 and "هل تقصد: اقرأ_سطر" in out + err, (code, (out + err)[-200:]))


attempt("المجموعات: ستة على الأقل وكل واحدة فيها كلمتين", c_groups)
attempt("تحقق: تفضيلات سليمة", c_valid)
attempt("تحقق: مجموعة مش موجودة", c_unknown_group)
attempt("تحقق: كلمة مش من المجموعة", c_word_not_in_group)
attempt("تحقق: مش جدول", c_not_a_table)
attempt("جدول_التبديل: الكلمات التانية بس", c_swap_table)
attempt("أعد_كتابة: وإلا ← والا", c_rewrite_basic)
attempt("أعد_كتابة: النصوص ما بتتلمسش", c_rewrite_strings)
attempt("أعد_كتابة: التعليقات ما بتتلمسش", c_rewrite_comments)
attempt("أعد_كتابة: كلمة كاملة بس", c_rewrite_whole_word)
attempt("أعد_كتابة: من غير تفضيلات", c_rewrite_nothing)
attempt("المفضّل: بيحوّل ويسب غير المعروف", c_preferred_word)
attempt("apl.toml: بيقرا [مفضّلة] و strict", c_reads_section)
attempt("apl.toml: من غير مشروع", c_no_project)
attempt("apl.toml: strict = false", c_strict_false)
attempt("apl.toml: محرك TOML القياسي بيقرا الملف", c_toml_backend_reads_documented_file)
attempt("apl.toml: القارئين بيتفقوا", c_both_readers_agree)
attempt("apl.toml: قيمة غلط بتترفض", c_bad_value)
attempt("تنسيق: بيكتب الكلمة المفضّلة", c_cli_format_rewrites)
attempt("تنسيق: بيرفض لو الاختيار هيغيّر المعنى", c_cli_format_refuses_meaning_change)
attempt("شغل: strict من apl.toml بيمنع", c_cli_strict_blocks)
attempt("شغل: --بدون-أمان-صارم بيغلب الملف", c_cli_flag_overrides_strict)
attempt("شغل: من غير strict بيمشي عادي", c_cli_no_strict_key)
attempt("الاقتراح: بيقول الكلمة المفضّلة", c_cli_hint_uses_preferred)
attempt("الاقتراح: من غير تفضيل بيقول الأصلية", c_cli_hint_default_word)

print()
print("كل اختبارات إعدادات المشروع نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)
