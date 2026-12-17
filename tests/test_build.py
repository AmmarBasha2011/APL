"""Check `عمار بناء` without waiting for a real build.

A full PyInstaller build takes seconds and needs PyInstaller installed, so the
suite checks the parts that decide whether a build would be right: the command
line, the generated entry program, and the refusals (a missing file, a program
that does not compile).

Usage:  python tests/test_build.py
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "build_program.py"

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

FAILURES = []
CHECKS = []
SKIPPED = []


def check(name, condition, detail=""):
    CHECKS.append(name)
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + detail if detail else ""))


def skip(name, reason):
    SKIPPED.append(name)
    print("SKIP  " + name + "\n" + reason)


def run_artifact(path):
    """Run a built program from a folder with no APL source in it, as a user would."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    env.pop("PYTHONPATH", None)
    return subprocess.run([str(path)], cwd=tempfile.mkdtemp(prefix="apl-solo-"),
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=600)


def load():
    spec = importlib.util.spec_from_file_location("apl_build_program", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    module = load()
    work = Path(tempfile.mkdtemp(prefix="apl-build-test-"))
    program = work / "sample.apl"
    program.write_text('دالة ترحيب(الاسم):\n    ارجع f"أهلاً يا {الاسم}"\n\nاطبع(ترحيب("عمار"))\n',
                       encoding="utf-8")

    outcome = module.build(program, dry_run=True)
    check("a program that compiles plans a build", outcome.get("ok") is True,
          str(outcome))

    # الفحص اللي بيقيس السلوك: البناء بيطلّع ملف تنفيذي واحد، والملف ده بيتشغّل
    # من مجلد تاني (من غير نسخة APL جنبه) وبيطبع ناتج البرنامج. قبل كده كان
    # الفحص بيقري سطر أوامر PyInstaller (`--onefile` و`core`)، وسطر الأوامر
    # بيفضل صح حتى لما الملف اللي المستخدم بياخده يطلع مش شغال.
    built = module.build(program)
    artifact = Path(built.get("path") or "")
    if built.get("needs") == "pyinstaller":
        skip("the build makes one file",
             "PyInstaller مش متسطّب على الجهاز ده، فمفيش ملف تنفيذي يتبني. "
             "الفحص بيشتغل في build.yml وفي أي جهاز فيه PyInstaller.")
        skip("the built program runs and prints its output",
             "PyInstaller مش متسطّب على الجهاز ده، فمفيش ملف تنفيذي يتبني.")
    else:
        check("the build makes one file", built.get("ok") is True and artifact.is_file(),
              str(built))
        check("it uses the program name by default", artifact.stem == "sample", str(artifact))
        if artifact.is_file():
            try:
                ran = run_artifact(artifact)
            finally:
                artifact.unlink()
            check("the built program runs and prints its output",
                  ran.returncode == 0 and "أهلاً يا عمار" in ran.stdout,
                  "rc=%s\n%s\n%s" % (ran.returncode, ran.stdout, ran.stderr[-600:]))
        else:
            check("the built program runs and prints its output", False, str(built))

        # الاسم اللي المستخدم بيختاره لازم يوصل للملف اللي بيتعمل، والملف ده بيتشغّل.
        named = module.build(program, name="أداة")
        chosen = Path(named.get("path") or "")
        check("a chosen name reaches the artifact",
              chosen.is_file() and chosen.stem == "أداة", str(named))
        if chosen.is_file():
            try:
                ran = run_artifact(chosen)
            finally:
                chosen.unlink()
            check("the program built with a chosen name runs too",
                  ran.returncode == 0 and "أهلاً يا عمار" in ran.stdout,
                  "rc=%s\n%s\n%s" % (ran.returncode, ran.stdout, ran.stderr[-600:]))
        else:
            check("the program built with a chosen name runs too", False, str(named))
    # برنامج الدخول المولّد: بيتشغّل فعلاً وبينادي المحرّك الحقيقي على مصدر
    # البرنامج. قراءة نصه كانت بتثبّت شكل السكربت مش إنه بيعمل حاجة.
    entry = Path(outcome.get("entry") or "")
    check("it writes an entry program", entry.is_file())
    if entry.is_file():
        env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        ran = subprocess.run([sys.executable, str(entry)],
                             cwd=tempfile.mkdtemp(prefix="apl-entry-"),
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace", env=env, timeout=300)
        check("the entry program runs the program's source",
              ran.returncode == 0 and "أهلاً يا عمار" in ran.stdout,
              "rc=%s\n%s\n%s" % (ran.returncode, ran.stdout, ran.stderr[-600:]))
    else:
        check("the entry program runs the program's source", False, str(outcome))

    broken = work / "broken.apl"
    broken.write_text('لو س = 5\n    اطبع(س)\n', encoding="utf-8")
    outcome = module.build(broken, dry_run=True)
    check("a program that does not compile is refused",
          outcome.get("ok") is False and "خطأ" in str(outcome.get("error")), str(outcome))

    missing = module.build(work / "nothing.apl", dry_run=True)
    check("a missing file is refused",
          missing.get("ok") is False and "مفيش ملف" in str(missing.get("error")), str(missing))

    cli = subprocess.run([sys.executable, str(ROOT / "apl.py"), "بناء"],
                         capture_output=True, text=True, encoding="utf-8")
    check("the command asks for a file when given none",
          cli.returncode != 0 and "حدد الملف" in (cli.stdout + cli.stderr),
          cli.stdout + cli.stderr)

    print()
    total = len(CHECKS)
    print(f"{total - len(FAILURES)}/{total} build checks passed")
    if SKIPPED:
        print(f"{len(SKIPPED)} skipped (PyInstaller مش متسطّب هنا)")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
