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


CHECKS = (_python, _site, _libraries, _catalog, _cache, _path)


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
    fix = "--fix" in argv or "اصلح" in argv or "أصلح" in argv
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
        print("\nلإصلاح اللي ينفع يتصلح: عمار إصلاح --fix")
    return 1 if any(c.status == "bad" for c in run_checks() if fix) else 0
