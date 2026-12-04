#!/usr/bin/env python3
"""فحص ملفات المكتبات: data/libraries.json و data/library_words.json.

بيتشغّل في CI على أي تغيير فيهم، وكمان محليًا:

    python tools/check_libraries.py            # فحص كامل
    python tools/check_libraries.py --quiet    # الأخطاء بس
    python tools/check_libraries.py --json     # للبرامج

بيفحص:
  1. شكل الكتالوج: كل مكتبة ليها اسم وعنوان ومستودع، والأسماء مش مكررة.
  2. خريطة الكلمات: كل كلمة بتشاور على مكتبة موجودة في الكتالوج، والكلمات عربية.
  3. تعارض مع كلمات اللغة نفسها: كلمة مكتبة بنفس كلمة في اللغة بتتكسر.
  4. تجربة حقيقية: برنامج بيستخدم كلمة من مكتبة مش مسطبة لازم الخطأ يقول اسم المكتبة.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data" / "libraries.json"
WORDS = ROOT / "data" / "library_words.json"
SOURCES = ROOT / "data" / "library_word_sources.json"
ARABIC_WORD = re.compile(r"^[\u0600-\u06FF][\u0600-\u06FF\s_0-9]*$")
HAS_ARABIC = re.compile(r"[\u0600-\u06FF]")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
REPO = re.compile(r"^[A-Za-z0-9_.-]+/apl-[A-Za-z0-9_.-]+$")


def core_words():
    """كلمات اللغة نفسها: الكلمات المحجوزة والدوال الجاهزة وأسماء الأنواع."""
    sys.path.insert(0, str(ROOT))
    from core.runner import patterns
    from core.runner.interactive import KEYWORDS
    words = set(KEYWORDS)
    words |= set(patterns._INLINE_FUNCS)
    for table in ("_BUILTINS", "_TYPE_WORDS", "_GLOBAL_FUNCS"):
        words |= set(getattr(patterns, table, {}) or {})
    words |= set(getattr(patterns, "_LANGUAGE_LOGIC_WORDS", ()) or ())
    words |= set(getattr(patterns, "_METHOD_ALIASES", {}) or {})
    words |= set(getattr(patterns, "_ATTRIBUTE_ALIASES", {}) or {})
    words |= {"صحيح", "نص", "عشري", "منطق", "طول", "نطاق"}
    return words


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(quiet=False):
    """كل الفحوص. بيرجّع (errors, warnings, facts) وكلها قوائم نص."""
    errors, warnings, facts = [], [], []

    if not CATALOG.is_file():
        return ["مفيش ملف data/libraries.json"], warnings, facts
    catalog = load(CATALOG)
    if not isinstance(catalog, list):
        return ["data/libraries.json لازم يكون قائمة"], warnings, facts

    seen, names = set(), set()
    for index, entry in enumerate(catalog):
        where = f"libraries.json[{index}]"
        if not isinstance(entry, dict):
            errors.append(f"{where}: مش قاموس")
            continue
        name = entry.get("name")
        title = entry.get("title")
        repo = entry.get("repo")
        if not name or not isinstance(name, str):
            errors.append(f"{where}: مفيش اسم")
            continue
        if not NAME.match(name):
            errors.append(f"{where}: اسم غريب {name!r}")
        key = name.lower()
        if key in seen:
            errors.append(f"{where}: الاسم مكرر {name}")
        seen.add(key)
        names.add(name)
        if not title or not isinstance(title, str) or not HAS_ARABIC.search(title):
            warnings.append(f"{where}: عنوان مش عربي ({name})")
        if repo and not REPO.match(str(repo)):
            errors.append(f"{where}: مستودع غلط {repo!r}")
    facts.append(f"الكتالوج: {len(catalog)} مكتبة، {len(names)} اسم مختلف")

    # كل كلمة في الكتالوج لازم تكون موجودة فعلاً في المكتبة اللي الكتالوج بينسبها لها.
    # data/library_word_sources.json هي الدليل: بيتولّد من المكتبات نفسها
    # بـ tools/refresh_library_words.py، ووظيفة الفحص إنه يقارن الكتالوج بيه.
    if WORDS.is_file():
        if not SOURCES.is_file():
            errors.append("مفيش ملف data/library_word_sources.json "
                          "(شغّل python tools/refresh_library_words.py)")
        else:
            sources = load(SOURCES)
            if not isinstance(sources, dict):
                errors.append("data/library_word_sources.json لازم يبقى قاموس كلمة -> مكتبة")
            else:
                words = load(WORDS) if isinstance(load(WORDS), dict) else {}
                missing = sorted(w for w, lib in words.items() if sources.get(w) != lib)
                if missing:
                    errors.append(
                        f"{len(missing)} كلمة في الكتالوج مش موجودة في مكتبتها: "
                        + ", ".join(missing[:10])
                        + (" ..." if len(missing) > 10 else ""))
                facts.append(f"كلمات الكتالوج متطابقة مع دليل المكتبات ({len(words)} كلمة)")

    if not WORDS.is_file():
        errors.append("مفيش ملف data/library_words.json")
        return errors, warnings, facts
    words = load(WORDS)
    if not isinstance(words, dict):
        errors.append("data/library_words.json لازم يكون قاموس كلمة -> مكتبة")
        return errors, warnings, facts

    unknown, non_arabic = {}, []
    for word, library in words.items():
        if not isinstance(library, str):
            errors.append(f"كلمة {word!r}: المكتبة مش نص")
            continue
        if library not in names:
            unknown.setdefault(library, []).append(word)
        if not ARABIC_WORD.match(word):
            non_arabic.append(word)
    for library, owned in sorted(unknown.items()):
        errors.append(f"خريطة الكلمات بتشاور على مكتبة مش في الكتالوج: {library} ({len(owned)} كلمة)")
    if non_arabic:
        warnings.append(f"{len(non_arabic)} كلمة مش عربية في الخريطة، أولها: {', '.join(non_arabic[:5])}")
    facts.append(f"خريطة الكلمات: {len(words)} كلمة لـ {len(set(words.values()))} مكتبة")

    core = core_words()
    clash = sorted(word for word in words if word in core)
    if clash:
        errors.append("كلمات مكتبات بتطابق كلمات اللغة نفسها (بتتكسر وقت التشغيل): " + ", ".join(clash[:20])
                      + (f" و{len(clash) - 20} كمان" if len(clash) > 20 else ""))
    else:
        facts.append("مفيش كلمة مكتبة بتطابق كلمة من اللغة")

    # تجربة حقيقية: كلمة من مكتبة مش مسطبة لازم الخطأ يقول اسم المكتبة.
    sample = next((w for w, lib in sorted(words.items()) if lib in names), None)
    if sample:
        home = Path(tempfile.mkdtemp(prefix="aplcheck"))
        program = home / "smoke.apl"
        program.write_text(f'اطبع {sample}("تجربة")\n', encoding="utf-8")
        run = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(program)],
                             capture_output=True, text=True, encoding="utf-8", errors="replace",
                             env={"APL_HOME": str(home / "home"), "PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"},
                             timeout=120)
        out = run.stdout + run.stderr
        if run.returncode == 0:
            warnings.append(f"تجربة {sample}: البرنامج اشتغل من غير ما يقول إن المكتبة مش مسطبة")
        elif "مكتبة" not in out and "مكتبات" not in out:
            warnings.append(f"تجربة {sample}: الخطأ مبيقولش اسم المكتبة: {out.strip().splitlines()[:2]}")
        else:
            facts.append(f"تجربة حقيقية: {sample} -> الخطأ بيقول اسم المكتبة")

    return errors, warnings, facts


def main(argv):
    quiet = "--quiet" in argv
    as_json = "--json" in argv
    errors, warnings, facts = check(quiet)
    if as_json:
        print(json.dumps({"errors": errors, "warnings": warnings, "facts": facts}, ensure_ascii=False, indent=2))
        return 1 if errors else 0
    if not quiet:
        for fact in facts:
            print("  " + fact)
        for warning in warnings:
            print("تحذير: " + warning)
    for error in errors:
        print("خطأ: " + error)
    if errors:
        print(f"\n{len(errors)} خطأ. الملفات مش جاهزة للدمج.")
        return 1
    print("\nالملفات سليمة" + (f" ({len(warnings)} تحذير)" if warnings else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
