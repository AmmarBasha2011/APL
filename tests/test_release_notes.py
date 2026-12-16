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

# الملاحظات بتتقسّم مجموعات، والميزة بتتسمّى من غير البادئة، ورقم الميزة
# "(#16)" مش بيتحول للينك PR. بنعمل مستودع مؤقت علشان الاختبار ما يتعلّقش
# بتاريخ الريبو نفسه.
import shutil  # noqa: E402
import tempfile  # noqa: E402

tmp = tempfile.mkdtemp(prefix="notes-")
try:
    def g(*args):
        return subprocess.run(["git", *args], cwd=tmp, capture_output=True, text=True)

    g("init", "-q")
    g("config", "user.email", "t@example.com")
    g("config", "user.name", "t")

    def commit(subject):
        g("commit", "-q", "--allow-empty", "-m", subject)

    commit("Language: أول ميزة (#5)")
    g("tag", "v0")
    commit("Add 12 Arabized libraries, wave 1 (#601)")
    commit("feat(sort): ترتيب عربي (#652)")
    commit("feat(sort): ترتيب عربي (#652)")
    commit("fix(build): إصلاح السكربت (#660)")
    commit("ci: تثبيت الأدوات (#649)")
    commit("Tests: --عمّال يشغّل الاختبارات متوازية (#16)")
    g("tag", "v1")

    made = subprocess.run([sys.executable, str(ROOT / "tools" / "release_notes.py"), "v1", "v0"],
                          cwd=tmp, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env)
    notes = clean(made.stdout)
    check("الملاحظات اتقسمت مجموعات", made.returncode == 0 and "### الميزات" in notes
          and "### الإصلاحات" in notes and "### المكتبات" in notes, notes[:300])
    check("الميزة اتسمّت من غير البادئة", "ترتيب عربي ([#652]" in notes, notes[:400])
    check("الميزة المتكررة اتكتبت مرة", notes.count("ترتيب عربي ([#652]") == 1, notes[:400])
    check("الإصلاح في مكانه", "### الإصلاحات" in notes and "إصلاح السكربت ([#660]" in notes, notes[:400])
    check("رقم الميزة مش لينك PR", "(ميزة 16)" in notes and "/pull/16)" not in notes, notes[:600])
    check("لينك PR الحقيقي موجود", "/pull/652)" in notes, notes[:400])
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# ملف «أهم الجديد» بيتحط أول الملاحظات. الاختبار بمستودع مؤقت ومجلد مؤقت
# علشان ما يتعلّقش بالوسوم الموجودة في الـclone (CI بينزل shallow من غير tags).
tmp2 = tempfile.mkdtemp(prefix="notes-hl-")
try:
    def g2(*args):
        return subprocess.run(["git", *args], cwd=tmp2, capture_output=True, text=True)

    g2("init", "-q")
    g2("config", "user.email", "t@example.com")
    g2("config", "user.name", "t")
    g2("commit", "-q", "--allow-empty", "-m", "feat(x): ميزة أولى (#700)")
    g2("tag", "v1")
    g2("commit", "-q", "--allow-empty", "-m", "feat(y): ميزة تانية (#701)")
    g2("tag", "v2")
    notes_dir = Path(tmp2) / "releases"
    notes_dir.mkdir()
    (notes_dir / "v2.md").write_text("- أهم حاجة في الإصدار", encoding="utf-8")
    shown = subprocess.run([sys.executable, str(ROOT / "tools" / "release_notes.py"), "v2", "v1"],
                           cwd=tmp2, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=dict(env, APL_RELEASE_NOTES_DIR=str(notes_dir)))
    text = clean(shown.stdout)
    check("أهم الجديد قبل القايمة", shown.returncode == 0 and "### أهم الجديد" in text
          and text.index("### أهم الجديد") < text.index("### الميزات"), text[:300] or clean(shown.stderr)[:300])
finally:
    shutil.rmtree(tmp2, ignore_errors=True)

print()
print("كل اختبارات ملاحظات الإصدار نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)
