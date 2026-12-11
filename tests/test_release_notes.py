"""ملاحظات الإصدار: التحذير اللي بينزل على صفحة التحميل، وأداة الفحص بتشغّله.

Usage:  python tests/test_release_notes.py
"""
import os
import subprocess
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
failures = 0


def clean(text):
    for mark in ("\u202a", "\u202b", "\u202c", "\u200e", "\u200f"):
        text = text.replace(mark, "")
    return text


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:400]))
    failures += 0 if ok else 1


def git(*args):
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True,
                          text=True, encoding="utf-8").stdout.strip()


# الـclone في CI shallow وممكن ميكونش فيه tags؛ السكربت بياخد HEAD عادي.
tag = git("describe", "--tags", "--abbrev=0", "HEAD") or "HEAD"
env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
done = subprocess.run([sys.executable, str(ROOT / "tools" / "release_notes.py"), tag],
                      cwd=str(ROOT), capture_output=True, text=True,
                      encoding="utf-8", errors="replace", env=env)
out = clean(done.stdout)
check("سكربت الملاحظات بيشتغل", done.returncode == 0 and "الجديد في" in out,
      clean(done.stderr)[:300])
check("سطر التحذير من التوقيع في الملاحظات", "المثبّتات غير موقّعة" in out, out[-300:])
check("الملاحظات بتقول للمستخدم يتحقق بالبصمة", "SHA256SUMS.txt" in out, out[-300:])

workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
check("الـworkflow بيولّد SHA256SUMS.txt", "sha256sum * > SHA256SUMS.txt" in workflow)
check("الـworkflow بيرفع كل اللي في out (ومعاهم SHA256SUMS.txt)", "out/*" in workflow)

audit = subprocess.run([sys.executable, str(ROOT / "tools" / "feature_audit.py"),
                        "--ref", "HEAD", "--allow-any-ref"],
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
aout = clean(audit.stdout)
state = next((line for line in aout.splitlines() if line.startswith("complete")), "")
check("أداة الفحص بتحسب 48 مبنية", "partial 1 [47]" in state and "not built 0" in state,
      state or aout[:300])
check("48 مش في قايمة الجزئي", "[48]" not in state, state)
check("عدّاد فحوص «الملف موجود» بقى 20", "20 ميزة بتتفحص كده" in aout,
      [l for l in aout.splitlines() if "ميزة بتتفحص" in l])

print()
print("كل اختبارات ملاحظات الإصدار نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)
