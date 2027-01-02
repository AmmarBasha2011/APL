#!/usr/bin/env python3
"""فحص ملفات المكتبات: data/libraries.json و data/library_words.json.

بيتشغّل في CI على أي تغيير فيهم، وكمان محليًا:

    python tools/check_libraries.py            # فحص كامل
    python tools/check_libraries.py --quiet    # الأخطاء بس
    python tools/check_libraries.py --json     # للبرامج
    python tools/check_libraries.py --base f   # قايمة أسماء قديمة تانية (نادرة: للاختبار)
    python tools/check_libraries.py --rows     # كل صفوف جداول كل المكتبات مقابل كلمات اللغة (بيحتاج نت)

بيفحص:
  1. شكل الكتالوج: كل مكتبة ليها اسم وعنوان ومستودع، والأسماء مش مكررة.
  2. خريطة الكلمات: كل كلمة بتشاور على مكتبة موجودة في الكتالوج، والكلمات عربية.
  3. تعارض مع كلمات اللغة نفسها: كلمة مكتبة بنفس كلمة في اللغة بتتكسر.
  4. تجربة حقيقية: برنامج بيستخدم كلمة من مكتبة مش مسطبة لازم الخطأ يقول اسم المكتبة.
  5. أسماء جديدة: نفس شروط المثبّت (حروف وأرقام و_ بس، من غير __، وبأقصى 64
     حرف)، وزايد إن الاسم مش يبدأ برقم لأن «استورد <اسم>» بيتحوّل لـ`import <اسم>`.
     الأرقام بعد أول حرف مسموحة (cdk8s_plus_37 اسم سليم). الأسماء القديمة اللي
     بتكسر القاعدة مش بتتفحص، عشان تغييرها بيكسر روابط منشورة.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GRANDFATHER = ROOT / "tools" / "known_names.json"
CATALOG = ROOT / "data" / "libraries.json"
WORDS = ROOT / "data" / "library_words.json"
SOURCES = ROOT / "data" / "library_word_sources.json"
ARABIC_WORD = re.compile(r"^[\u0600-\u06FF][\u0600-\u06FF\s_0-9]*$")
HAS_ARABIC = re.compile(r"[\u0600-\u06FF]")
#: لاحقة تقنية لاتينية مسموحة في آخر كلمة عربية. اللغة نفسها بتسمّي «اقرأ_json»
#: و«اكتب_json» و«اقرأ_csv» و«اكتب_csv» (docs/language.md)، فالكلمة اللي بتبدأ
#: عربي وتنتهي بواحدة من دول كلمة عربية مش لاتينية. القايمة مقفولة بالقصد: أي
#: لاحقة تانية بتفضل تحذير، عشان القاعدة ماتبقاش باب مفتوح.
TECH_SUFFIXES = frozenset({"json", "csv", "html", "xml", "sql", "pdf"})


def is_arabic_word(word: str) -> bool:
    """كلمة عربية، بلاحقة تقنية لاتينية معروفة أو من غيرها."""
    if not isinstance(word, str) or not word:
        return False
    if ARABIC_WORD.match(word):
        return True
    head, sep, tail = word.rpartition("_")
    return bool(sep) and tail.lower() in TECH_SUFFIXES and bool(ARABIC_WORD.match(head))
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
REPO = re.compile(r"^[A-Za-z0-9_.-]+/apl-[A-Za-z0-9_.-]+$")
#: الأسماء الجديدة بتحكمها نفس شروط المثبّت (core/cli.py: _valid_library_name)،
#: وزايد عليها شرط واحد من اللغة: الاسم بيدخل في «استورد <اسم>» اللي بيتحوّل
#: لسطر `import <اسم>`، فمش ينفع يبدأ برقم. الأرقام بعد أول حرف مسموحة في أي
#: مكان (`import cdk8s_plus_37` بيتقرا). الشرطة والنقطة والأقواس بتكسر واحد من
#: الاتنين، فمرفوضة.
BRACKETS = "()[]{}"
STRICT_HINT = ("لازم يبدأ بحرف أو _، من غير شرطة (-) أو نقطة (.) أو أقواس ( ) [ ] { }، "
               "وبأقصى 64 حرف")
MAX_NAME = 64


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


BARE_TABLES = ("FUNCS", "CONSTANTS", "CONSTS")
DOT_TABLES = ("METHODS", "PROPS")


def language_words():
    """(bare, dot): the language's own words as the transpiler sees them.

    bare = words typed on their own: statement keywords, built-in functions, types,
    constants and I/O words. dot = words typed after a dot (method and attribute
    aliases). Everything is read from the transpiler's own tables; the statement
    keywords are the ones transpiler.py tests for, collected from its source, so
    there is no hand-copied list to drift.
    """
    sys.path.insert(0, str(ROOT))
    from core.runner import patterns
    dot = set(getattr(patterns, "_METHOD_ALIASES", {}) or {}) | set(getattr(patterns, "_ATTRIBUTE_ALIASES", {}) or {})
    # core_words() also holds the dot aliases; a bare call of one of those is not a clash
    bare = set(core_words()) - dot
    for table in ("TYPE_ALIASES", "_CONSTANTS", "_IO_ALIASES", "_TYPE_NAMES"):
        bare |= set(getattr(patterns, table, {}) or {})
    source = (ROOT / "core" / "runner" / "transpiler.py").read_text(encoding="utf-8")
    word = r"([\u0600-\u06FF][\u0600-\u06FF_]*[\u0600-\u06FF])"
    for pattern in (r'_kw\(stripped, "' + word + r'"\)', r'startswith\("' + word + r'"\)',
                    r'stripped == "' + word + r'"'):
        bare |= set(re.findall(pattern, source))
    # الكلمات اللي المترجم بيعرفها من غير ما تتحط في _kw/startswith (زي «استثناء»
    # و«تأكد» اللي جوه tuples): بنسأل المترجم نفسه. الكلمة اللي ترجمتها مابتغيّرش
    # حاجة مش كلمة لغة، فمفيش اسم بيتحسب بالغلط.
    bare |= confirmed_words(bare | set(re.findall(r'"' + word + r'"', source)))
    return bare, dot


def confirmed_words(words):
    """الكلمات اللي المترجم بيعمل منها كود مختلف فعلًا."""
    sys.path.insert(0, str(ROOT))
    from core.runner.compiler import transpile
    confirmed = set()
    for word in words:
        for shape in (word, word + " 1:", word + " 1", word + "(1)", word + '("x")'):
            try:
                code = transpile(shape)
            except Exception:  # noqa: BLE001 - كلمة مش مفهومة مش كلمة لغة
                code = None
            if code is None:
                continue
            body = code.split("# apl-source:1", 1)[-1].strip()
            if body and body != shape.strip():
                confirmed.add(word)
                break
    return confirmed


def table_rows(source):
    """{table name: [keys]} for the word tables of a funcs file; None if it does not parse."""
    import ast
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.endswith(BARE_TABLES + DOT_TABLES):
                    out[target.id] = [k.value for k in node.value.keys
                                      if isinstance(k, ast.Constant) and isinstance(k.value, str)]
    return out


def row_clashes(source, words=None):
    """(errors, warnings): table words that equal a language word of the same kind.

    A bare word in FUNCS/CONSTS equal to a language bare word can never be reached
    (the language word wins), so it is an error. A dot word in METHODS/PROPS equal to
    a language dot alias is only a warning until it is classified at runtime.
    """
    bare, dot = words or language_words()
    rows = table_rows(source)
    if rows is None:
        return [], []
    errors, warnings = set(), set()
    for table, keys in rows.items():
        if table.endswith(BARE_TABLES):
            errors |= {k for k in keys if k in bare}
        else:
            warnings |= {k for k in keys if k in dot}
    return sorted(errors), sorted(warnings)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def name_problems(name):
    """عيوب الاسم الجديد، بالعربي، وقائمة فاضية معناه الاسم سليم.

    القاعدة هي اللي المثبّت واللغة بيفرضوها، مش أكتر: الاسم بيدخل في
    `عمار مكتبة تحميل <اسم>`، وفي مجلد `~/.apl/libraries/<الاسم>/`، وفي سطر
    «استورد <اسم>» اللي بيتحوّل لـ`import <اسم>`. يعني شروط المثبّت نفسها
    (core/cli.py: _valid_library_name: اسم واحد حروف وأرقام و_ بس، مش بيبدأ
    بـ__، وبأقصى 64 حرف)، وزايد إنه مش يبدأ برقم، لأن `import 2captcha_python`
    مش سطر بايثون صالح. الأرقام بعد أول حرف مسموحة في أي مكان.
    """
    if not isinstance(name, str) or not name:
        return ["الاسم فاضي"]
    problems = []
    if len(name) > MAX_NAME:
        problems.append(f"أطول من {MAX_NAME} حرف ({len(name)})")
    if name.startswith("__"):
        problems.append("بيبدأ بـ__ (اسم محجوز)")
    if "-" in name:
        problems.append("فيه شرطة (-)")
    if "." in name:
        problems.append("فيه نقطة (.)، والاسم ملف واحد مش مسار")
    found = [ch for ch in BRACKETS if ch in name]
    if found:
        problems.append("فيه قوس (" + " ".join(found) + ")")
    first = name[0]
    if first.isdigit():
        problems.append(f"بيبدأ برقم ({first})، و«استورد {name}» مش سطر بايثون صالح")
    elif not (first.isalpha() or first == "_"):
        problems.append(f"بيبدأ بـ«{first}»، والاسم لازم يبدأ بحرف أو _")
    bad = [ch for ch in name if not (ch.isalnum() or ch == "_")]
    if bad:
        problems.append("فيه حرف مش مسموح (" + " ".join(dict.fromkeys(bad)) + ")")
    if not problems:
        # المثبّت هو الحكم الأخير: لو شروطي فوّتت حاجة، حكمه هو اللي بيمشي.
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from core.cli import _valid_library_name
        if not _valid_library_name(name):
            problems.append("المثبّت بيرفضه (core/cli.py: _valid_library_name)")
    return problems


def grandfathered(path=None):
    """الأسماء القديمة المسموح لها تكسر قاعدة الاسم، من ملف متتبَّع في الريبو.

    الملف ده هو المصدر الوحيد: مفيش قراءة من git وقت التشغيل، فالفحص بيعمل نفس
    الحاجة في CI وعلى جهاز المطوّر. ولو الملف مش موجود أو مش بيتقرا، الفحص
    بيرجّع None وصاحبه بيفشل: السكوت هنا معناه إن أسماء ممنوعة بتعدّي.
    """
    source = Path(path) if path else GRANDFATHER
    try:
        data = load(source)
    except (OSError, ValueError):
        return None
    # الشكل المتتبَّع {"names": {الاسم: السبب}}. ولو حد مرّر ملف كتالوج كامل
    # (قايمة فيها name) بنقراه كمان، عشان --base يفضل شغال زي ما كان.
    if isinstance(data, list):
        return {str(item.get("name", "")).lower(): "من ملف أساس"
                for item in data if isinstance(item, dict) and item.get("name")}
    rows = data.get("names") if isinstance(data, dict) else None
    if not isinstance(rows, dict):
        return None
    return {str(name).lower(): str(reason) for name, reason in rows.items()}


def check(quiet=False, base=None, strict=True):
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

    # قواعد الأسماء الجديدة: بتتطبّق على الأسماء اللي اتضافت بعد الأساس بس،
    # لأن الكتالوج فيه أسماء قديمة فيها شرطة أو نقطة، وتغييرها بيكسر روابط منشورة.
    if strict:
        allowed = grandfathered(base)
        if allowed is None:
            # فشل مقصود، مش تخطّي: لو القايمة مش موجودة أو مش بتتقرا، مفيش حاجة
            # تمنع اسم ممنوع من إنه يعدّي، فالسكوت هنا أسوأ من الفشل.
            errors.append("ملف الأسماء القديمة tools/known_names.json مش موجود أو مش بيتقرا، "
                          "فالفحص مرفوض: قاعدة الاسم مابتتخطّاش في السكوت")
        else:
            checked = sorted(name for name in names if name.lower() not in allowed)
            bad = []
            for name in checked:
                problems = name_problems(name)
                if problems:
                    bad.append(f"اسم جديد «{name}»: " + "، ".join(problems) + " — " + STRICT_HINT)
            errors.extend(bad)
            facts.append(f"أسماء قديمة مسموح لها: {len(allowed)}، "
                         f"أسماء بتتفحص: {len(checked)}، سليمة: {len(checked) - len(bad)}")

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
        if not is_arabic_word(word):
            non_arabic.append(word)
    for library, owned in sorted(unknown.items()):
        errors.append(f"خريطة الكلمات بتشاور على مكتبة مش في الكتالوج: {library} ({len(owned)} كلمة)")
    if non_arabic:
        warnings.append(f"{len(non_arabic)} كلمة مش عربية في الخريطة، أولها: {', '.join(non_arabic[:5])}")
    facts.append(f"خريطة الكلمات: {len(words)} كلمة لـ {len(set(words.values()))} مكتبة")

    # كلمة مكتبة تطابق كلمة لغة = خطأ: اللغة بتحجز كلماتها، والمكتبة لازم تغيّر
    # كلمتها. المقارنة على كلمات اللغة الحقيقية (language_words)، مش على قايمة
    # مكتوبة بالإيد، عشان كلمة زي «تأكد» أو «استثناء» ماتعديش من غير ما حد يشوفها.
    core = language_words()[0]
    clash = sorted((word, words[word]) for word in words if word in core)
    if clash:
        for word, library in clash[:20]:
            errors.append(f"«{word}» (مكتبة {library}): الكلمة دي محجوزة للغة، المكتبة لازم تغيّرها")
        if len(clash) > 20:
            errors.append(f"و{len(clash) - 20} كلمة كمان بنفس المشكلة")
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


def scan_rows(catalog, workers=24):
    """Every table row of every published library against the language words.

    Needs the network (reads <name>_funcs.py of each library, writes nothing).
    Returns ({library: [bare clashes]}, {library: [dot clashes]}, [unreadable]).
    """
    import urllib.request
    from concurrent.futures import ThreadPoolExecutor
    words = language_words()

    def one(item):
        url = f"https://raw.githubusercontent.com/{item['repo']}/main/{item['name']}_funcs.py"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "apl-check"}), timeout=40) as r:
                source = r.read().decode("utf-8", "replace")
        except Exception:  # noqa: BLE001 - reported as unreadable
            return item["name"], None
        return item["name"], row_clashes(source, words)

    hard, soft, bad = {}, {}, []
    with ThreadPoolExecutor(workers) as pool:
        for name, found in pool.map(one, catalog):
            if found is None:
                bad.append(name)
                continue
            if found[0]:
                hard[name] = found[0]
            if found[1]:
                soft[name] = found[1]
    return hard, soft, bad


KNOWN = ROOT / "tools" / "known_clashes.json"


def apply_known(hard, known):
    """Split hard clashes into (new, known). `known` is {library: [words]}: clashes the owner has
    seen and not renamed yet. A word not in that list, or a library not in it, is new."""
    new, old = {}, {}
    for name, words in hard.items():
        listed = set(known.get(name, ()))
        fresh = [w for w in words if w not in listed]
        if fresh:
            new[name] = fresh
        if len(fresh) != len(words):
            old[name] = [w for w in words if w in listed]
    return new, old


def main(argv):
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أي طباعة عربي
    # ويوقف الأداة (بناء alpha.27 وقف كده). نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if "--rows" in argv:
        hard, soft, bad = scan_rows(load(CATALOG))
        if "--known" in argv:
            known = json.loads(Path(argv[argv.index("--known") + 1] if argv.index("--known") + 1 < len(argv) and not argv[argv.index("--known") + 1].startswith("--") else KNOWN).read_text(encoding="utf-8"))
            hard, old = apply_known(hard, known)
            for name, found in sorted(old.items()):
                print(f"معروف (مش هيفشل): {name}: " + "، ".join(found))
        for name, found in sorted(hard.items()):
            print(f"خطأ: {name}: كلمات بتطابق كلمات اللغة: " + "، ".join(found))
        for name, found in sorted(soft.items()):
            print(f"تحذير: {name}: دوال بعد النقطة بنفس اسم في اللغة: " + "، ".join(found))
        print(f"\n{len(hard)} مكتبة فيها تعارض، {len(soft)} تحذير، {len(bad)} مكتبة مش مقروءة")
        return 1 if hard else 0
    quiet = "--quiet" in argv
    as_json = "--json" in argv
    base = None
    if "--base" in argv:
        index = argv.index("--base")
        if index + 1 < len(argv):
            base = argv[index + 1]
    errors, warnings, facts = check(quiet, base=base, strict="--no-strict" not in argv)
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
