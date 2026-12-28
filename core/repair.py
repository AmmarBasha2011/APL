"""APL Repair: look for what breaks an install and fix what can be fixed safely.

Each check returns a Check with a status (ok, warn, bad), a short message and,
when there is a safe fix, a fix() that undoes the problem. Nothing here deletes
user programs or libraries: only caches and APL's own copies of files.
"""
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from core import pyenv


@dataclass
class Check:
    key: str
    title: str
    status: str = "ok"          # ok | warn | bad
    message: str = ""
    fix: Optional[Callable[[], str]] = None


def _python():
    check = Check("python", "بايثون الخاص بـ APL")
    try:
        python = pyenv.find_python()
    except Exception as error:
        python = None
        check.message = str(error)
    if python:
        check.message = "شغال: %s" % python
        return check
    host = '%d.%d' % sys.version_info[:2]
    if not pyenv._frozen() and host != pyenv.DEFAULT_PYTHON:
        # من الكود المصدري على إصدار مختلف: APL بينزّل نسخته لوحده أول ما
        # تحتاج حزمة، فده مش عطل. قبل كده كان بيقول "مش لاقي بايثون" وده
        # بيوهم إن التسطيب بايظ وهو سليم.
        check.status = "warn"
        check.message = ("إنت شغال على بايثون %s من الكود المصدري، وAPL بيستخدم %s. "
                         "مش محتاج تعمل حاجة: أول `عمار مكتبة تحميل` بينزّل %s لوحده."
                         % (host, pyenv.DEFAULT_PYTHON, pyenv.DEFAULT_PYTHON))
        return check
    check.status = "bad"
    check.message = check.message or "مش لاقي بايثون شغال ومعاه pip"

    def fix():
        folder = pyenv.bootstrap(say=lambda *a: None)
        return "اتنزل بايثون جديد في %s" % folder
    check.fix = fix
    return check


def _site():
    check = Check("packages", "مجلد حزم المكتبات")
    folder = pyenv.site_dir()
    if folder.is_dir() and os.access(folder, os.W_OK):
        check.message = "%s (%d عنصر)" % (folder, len(list(folder.iterdir())))
        return check
    check.status = "warn"
    check.message = "المجلد مش موجود أو مش قابل للكتابة: %s" % folder

    def fix():
        folder.mkdir(parents=True, exist_ok=True)
        return "اتعمل المجلد %s" % folder
    check.fix = fix
    return check


def _libraries():
    check = Check("libraries", "المكتبات المثبتة")
    try:
        from core.libraries import registry
        entries = list(registry.ENTRIES)
    except Exception as error:
        check.status, check.message = "bad", "تعذر قراءة المكتبات: %s" % error
        return check
    broken = []
    for entry in entries:
        try:
            registry.module(entry)
        except Exception as error:
            broken.append("%s (%s)" % (entry.get("name"), str(error)[:60]))
    if broken:
        check.status = "bad"
        check.message = "مكتبات فيها مشكلة: " + "، ".join(broken)
    else:
        check.message = "%d مكتبة سليمة" % len(entries)
    return check


def _catalog():
    check = Check("catalog", "قائمة المكتبات المحفوظة")
    from core import library_catalog
    path = library_catalog.cache_path()
    if not path.exists():
        check.message = "لسه ما اتحفظتش (عادي)"
        return check
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not library_catalog._valid(data):
            raise ValueError("شكل غلط")
        check.message = "سليمة"
        return check
    except (OSError, ValueError) as error:
        check.status, check.message = "warn", "الملف تالف: %s" % error

    def fix():
        path.unlink(missing_ok=True)
        return "اتمسحت، وهتتحمل من جديد"
    check.fix = fix
    return check


def _cache():
    check = Check("cache", "ملفات الترجمة المخزنة")
    check.message = "ممكن تتمسح لو في سلوك غريب"

    def fix():
        from core.runner.cache import clear
        return "اتمسح %d ملف" % clear()
    check.fix = fix
    check.status = "ok"
    return check


def _path():
    check = Check("path", "الأمر apl على PATH")
    folder = str(pyenv.install_dir())
    entries = [p.strip().lower().rstrip("\\/") for p in os.environ.get("PATH", "").split(os.pathsep)]
    if folder.lower().rstrip("\\/") in entries or not getattr(sys, "frozen", False):
        check.message = "تمام" if getattr(sys, "frozen", False) else "بتشغّل من الكود المصدري، مفيش حاجة تتفحص"
        return check
    check.status = "warn"
    check.message = "مجلد التثبيت مش على PATH (افتح ترمنال جديد لو لسه مثبت حالاً)"
    if sys.platform == "win32":
        def fix():
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0,
                                winreg.KEY_READ | winreg.KEY_WRITE) as key:
                try:
                    old, kind = winreg.QueryValueEx(key, "Path")
                except FileNotFoundError:
                    old, kind = "", winreg.REG_EXPAND_SZ
                winreg.SetValueEx(key, "Path", 0, kind, (old + ";" if old else "") + folder)
            return "اتضاف %s، افتح ترمنال جديد" % folder
        check.fix = fix
    return check


def _project():
    """The project in the current folder (or above): file, entry program, needed libraries."""
    check = Check("project", "المشروع الحالي")
    from core import project
    root = project.find_root()
    if root is None:
        check.message = "مفيش مشروع هنا (عادي لو مش جوه مشروع)"
        return check
    try:
        name, config = project.load_config(root)
    except Exception as error:
        check.status, check.message = "bad", "ملف المشروع مش مفهوم: %s" % error
        return check
    problems = []
    entry = str(config.get("entry") or config.get("main") or "main.apl")
    if not (root / entry).is_file():
        problems.append("الملف الرئيسي %s مش موجود" % entry)
    wanted = [str(x) for x in (config.get("libraries") or [])]
    if wanted:
        try:
            from core.libraries import registry
            have = {e.get("name") for e in registry.ENTRIES}
        except Exception:
            have = set()
        missing = [w for w in wanted if w not in have]
        if missing:
            problems.append("مكتبات المشروع الناقصة: %s (عمار مكتبة تحميل <اسم>)" % "، ".join(missing))
    if problems:
        check.status = "warn"
        check.message = "%s في %s: %s" % (name, root, "؛ ".join(problems))
    else:
        check.message = "%s سليم (%s)" % (name, root)
    return check


def core_words():
    """Every word the language itself owns (a library word must not equal one)."""
    from core.runner import patterns
    words = set(patterns.TYPE_ALIASES) | set(patterns._INLINE_FUNCS) | set(patterns._METHOD_ALIASES)
    words |= set(patterns._ATTRIBUTE_ALIASES) | set(patterns._CONSTANTS) | set(patterns._IO_ALIASES)
    words |= set(patterns._KW_ALIASES) | set(patterns._KW_ALIASES_CALL)
    return words


def word_owners(entries, vocabulary):
    """{word: [library names]} for the words installed libraries define."""
    owners = {}
    for entry in entries:
        for word in vocabulary(entry):
            owners.setdefault(word, []).append(entry.get("name"))
    return owners


def _library_vocabulary(entry):
    from core.libraries import registry
    mod = registry.module(entry)
    full = entry["name"].upper() + "_"
    words = set()
    for prefix in [full] + registry._short_prefixes(mod, full):
        for _pattern, table, _opens in registry._vocabulary(mod, prefix):
            words.update(str(k) for k in table)
    return words


def _clashes():
    check = Check("clashes", "تعارض كلمات المكتبات")
    try:
        from core.libraries import registry
        entries = list(registry.ENTRIES)
        owners = word_owners(entries, _library_vocabulary)
        core = core_words()
    except Exception as error:
        check.status, check.message = "warn", "تعذر الفحص: %s" % error
        return check
    shared = {w: n for w, n in owners.items() if len(set(n)) > 1}
    over_core = {w: n for w, n in owners.items() if w in core}
    if not shared and not over_core:
        check.message = "مفيش كلمة مكررة بين %d مكتبة وكلمات اللغة" % len(entries)
        return check
    check.status = "warn"
    parts = []
    for word, names in list(shared.items())[:5]:
        parts.append("%s في %s" % (word, "، ".join(sorted(set(names)))))
    for word, names in list(over_core.items())[:5]:
        parts.append("%s (كلمة اللغة) في %s" % (word, "، ".join(sorted(set(names)))))
    check.message = ("%d كلمة مكررة بين مكتبات، %d بتطابق كلمة في اللغة. أمثلة: " % (len(shared), len(over_core))
                     + "؛ ".join(parts) + ". الكلمة المتكررة ممكن تتحول غلط: شيل واحدة من المكتبتين.")
    return check


def _last_crash():
    check = Check("crash", "آخر عطل متسجّل")
    from core import crash
    data = crash.load()
    if not data:
        check.message = "مفيش"
        return check
    check.message = "%s: %s (للبلاغ: عمار بلاغ)" % (data.get("type", "?"), str(data.get("message", ""))[:80])
    check.status = "warn"

    def fix():
        crash.path_file().unlink(missing_ok=True)
        return "اتمسح سجل العطل"
    check.fix = fix
    return check


def _version():
    check = Check("version", "إصدار APL")
    try:
        from core.apps.updater import current_tag, current_version
        tag = current_tag()
        check.message = "%s (%s)" % (current_version(), tag or "كود مصدري")
    except Exception as error:
        check.status, check.message = "warn", "تعذر قراءة الإصدار: %s" % error
    return check


CHECKS = (_version, _python, _site, _libraries, _clashes, _catalog, _cache, _project, _last_crash, _path)


def run_checks():
    results = []
    for make in CHECKS:
        try:
            results.append(make())
        except Exception as error:  # a broken check must not hide the others
            results.append(Check(make.__name__.strip("_"), make.__name__.strip("_"), "bad", str(error)))
    return results


def apply_fixes(checks, only=None):
    """Run the fix of every check that needs one (status warn/bad), or those in `only`."""
    report = []
    for check in checks:
        if not check.fix or (only and check.key not in only) or (not only and check.status == "ok"):
            continue
        try:
            report.append((check, True, check.fix()))
        except Exception as error:
            report.append((check, False, str(error)))
    return report


MARK = {"ok": "تمام", "warn": "تحذير", "bad": "مشكلة"}


def main(argv):
    fix = any(a in argv for a in ("--fix", "--أصلح", "--اصلح", "اصلح", "أصلح"))
    checks = run_checks()
    for check in checks:
        print("[%s] %s: %s" % (MARK[check.status], check.title, check.message))
    if fix:
        print()
        for check, ok, text in apply_fixes(checks):
            print("%s %s: %s" % ("تم" if ok else "فشل", check.title, text))
        print("\nاتفحص تاني:")
        for check in run_checks():
            print("[%s] %s: %s" % (MARK[check.status], check.title, check.message))
    elif any(c.status != "ok" for c in checks):
        print("\nلإصلاح اللي ينفع يتصلح: عمار طبيب --fix   (نفس الأمر: عمار إصلاح --fix)")
    return 1 if any(c.status == "bad" for c in run_checks() if fix) else 0
