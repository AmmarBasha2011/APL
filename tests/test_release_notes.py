"""ملاحظات الإصدار: التحذير اللي بينزل على صفحة التحميل، وأداة الفحص بتشغّله.

Usage:  python tests/test_release_notes.py
"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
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


def release_line(needle):
    """أمر الـworkflow نفسه (السطر اللي بيعمل الحاجة)، مش وصفه."""
    for line in workflow.splitlines():
        if needle in line:
            return line.strip()
    return ""


def posix_shell():
    """Shell يشغّل أمر الـworkflow. على ويندوز `bash` في System32 هو مشغّل WSL،
    ومابيشغّلش أمر لينكس (بيرمي رسالة «ثبّت توزيعة»)، فبندوّر على Git Bash."""
    if os.name != "nt":
        return shutil.which("bash") or shutil.which("sh")
    roots = (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
             r"C:\Program Files")
    for root in roots:
        if not root:
            continue
        for relative in (r"Git\bin\bash.exe", r"Git\usr\bin\bash.exe"):
            candidate = Path(root) / relative
            if candidate.is_file():
                return str(candidate)
    return None


def checksums_from_the_workflow(shell):
    """بيشغّل أمر البصمات بتاع الـworkflow على مثبّتات وهمية ويقرا اللي كتبه.

    بيرجّع (المثبّتات، {الملف: البصمة} اللي الأمر كتبها أو None، الملفات اللي
    سطر النشر هيرفعها أو None، تفاصيل للفشل).
    """
    line = release_line("sha256sum")
    if not line:
        return [], None, None, "مفيش سطر sha256sum في build.yml"
    if not shell:
        return [], None, None, "مفيش POSIX shell على الجهاز ده، والأمر اللي في الـworkflow أمر shell"
    upload = release_line("gh release create")
    work = Path(tempfile.mkdtemp(prefix="notes-sums-"))
    try:
        out = work / "out"
        out.mkdir()
        installers = {"APL-linux.deb": b"linux-installer", "APL-windows.exe": b"windows-installer"}
        for name, body in installers.items():
            (out / name).write_bytes(body)
        done = subprocess.run([shell, "-c", line], cwd=str(work), capture_output=True,
                              text=True, encoding="utf-8", errors="replace", env=env)
        written = out / "SHA256SUMS.txt"
        if done.returncode != 0 or not written.is_file():
            return [], None, None, "الأمر فشل (%s): %s\n%s" % (
                done.returncode, line, (done.stderr or done.stdout)[-400:])
        sums = {}
        for row in written.read_text(encoding="utf-8").splitlines():
            parts = row.split()
            if len(parts) == 2:
                sums[parts[1].lstrip("*")] = parts[0]
        patterns = [token for token in upload.split() if "*" in token] if upload else []
        published = sorted({item.name for pattern in patterns for item in work.glob(pattern)})
        return sorted(installers), sums, published, " ".join([line, upload])
    finally:
        shutil.rmtree(work, ignore_errors=True)


shell = posix_shell()
if shell is None:
    print("SKIP  الـworkflow بيولّد SHA256SUMS.txt  (مفيش POSIX shell على الجهاز ده)")
    print("SKIP  الـworkflow بيرفع كل اللي في out (ومعاهم SHA256SUMS.txt)  (نفس السبب)")
else:
    files, sums, published, detail = checksums_from_the_workflow(shell)
    expected = {name: hashlib.sha256(b"linux-installer" if name.endswith(".deb")
                                     else b"windows-installer").hexdigest()
                for name in files}
    check("الـworkflow بيولّد SHA256SUMS.txt", sums is not None and sums == expected, detail)
    check("الـworkflow بيرفع كل اللي في out (ومعاهم SHA256SUMS.txt)",
          published is not None and "SHA256SUMS.txt" in published and set(files) <= set(published),
          detail)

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
    # الأقسام دي بتتكتب بالعربي في كوميتات كتير، وكانت بتنزل في «تغييرات تانية».
    commit("لغة: فراغ — كلمة البلوك الفاضي (#904)")
    commit("أخطاء: ارفع ... من ... (#905)")
    commit("أصناف: دالة_إنشاء كنداء (#901)")
    commit("رسائل: اسم الخاصية بلغة المستخدم (#903)")
    commit("اختبارات: run_tests.py يشغّل كل الملفات (#886)")
    # عنوان إنجليزي ليه ترجمة، وعنوان مالوش ترجمة بيفضل إنجليزي.
    commit("feat(libraries): import a library when its name is used, not every one at startup (#882)")
    commit("Add 3 Arabized libraries, wave 3 (catalog 8429) (#892)")
    commit("Add 1 Arabized libraries, wave 3 (catalog 8454) (#911)")
    commit("Add 2 Arabized libraries, wave 3 (catalog 8450) (#910)")
    commit("Add 7 Arabized libraries, wave 3 (catalog 8300) (#909)")
    commit("Add 12 Arabized libraries, wave 3 (catalog 8200) (#908)")
    commit("feat(x): an unknown english title (#999)")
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
    features_part = notes.split("### الإصلاحات")[0]
    check("كوميت «لغة:» بينزل في الميزات من غير البادئة",
          "فراغ — كلمة البلوك الفاضي ([#904]" in features_part, features_part[:600])
    check("«أخطاء:» و«أصناف:» و«رسائل:» في الميزات",
          all(item in features_part for item in (
              "ارفع ... من ... ([#905]", "دالة_إنشاء كنداء ([#901]",
              "اسم الخاصية بلغة المستخدم ([#903]")), features_part[:900])
    tooling_part = ""
    if "### الأدوات والـCI" in notes:
        tooling_part = notes.split("### الأدوات والـCI")[-1].split("### تغييرات تانية")[0]
    check("«اختبارات:» في الأدوات والـCI",
          "اختبارات: run_tests.py يشغّل كل الملفات ([#886]" in tooling_part, tooling_part[:600])
    check("عنوان إنجليزي ليه ترجمة بيتكتب عربي",
          "المكتبة بتتستورد لما اسمها يتستخدم" in features_part, features_part[:900])
    check("دفعة المكتبات بتتكتب عربي بأرقامها",
          "إضافة 3 مكتبات معرّبة، موجة 3 (كتالوج 8429) ([#892]" in notes, notes[:1200])
    check("صيغة العدد: ١ مفرد و٢ مثنى و٣–١٠ جمع و١١+ مفرد",
          "إضافة مكتبة واحدة معرّبة" in notes and "إضافة مكتبتين معرّبتين" in notes
          and "إضافة 7 مكتبات معرّبة" in notes and "إضافة 12 مكتبة معرّبة" in notes,
          notes[:1600])
    check("عنوان إنجليزي مالوش ترجمة بيفضل زي ما هو",
          "an unknown english title ([#999]" in notes, notes[:1200])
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
