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
    command = outcome.get("command") or []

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
        if artifact.is_file():
            elsewhere = tempfile.mkdtemp(prefix="apl-solo-")
            env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
            env.pop("PYTHONPATH", None)
            try:
                ran = subprocess.run([str(artifact)], cwd=elsewhere, capture_output=True,
                                     text=True, encoding="utf-8", errors="replace",
                                     env=env, timeout=600)
            finally:
                artifact.unlink()
            check("the built program runs and prints its output",
                  ran.returncode == 0 and "أهلاً يا عمار" in ran.stdout,
                  "rc=%s\n%s\n%s" % (ran.returncode, ran.stdout, ran.stderr[-600:]))
        else:
            check("the built program runs and prints its output", False, str(built))
    check("it uses the program name by default", "sample" in command, " ".join(command))
    entry = Path(outcome.get("entry") or "")
    check("it writes an entry program", entry.is_file())
    text = entry.read_text(encoding="utf-8") if entry.is_file() else ""
    check("the entry program carries the source",
          'اطبع(ترحيب("عمار"))' in text, text[:200])
    check("the entry program runs the real engine",
          "Compilation" in text and "execute" in text, text[:200])

    named = module.build(program, name="أداة", dry_run=True)
    check("a chosen name reaches the command", "أداة" in (named.get("command") or []),
          str(named.get("command")))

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
