"""مكتبة صلّح: التسطيب المكسور بيتصلّح، ومابيركّبش أي حاجة من الشبكة على طول.

الفحص بيغطي اللي بيخلي الأمر أمين مش بس شغّال:

1. التسطيب بيسجّل بصمة محتوى المكتبة في القفل.
2. مكتبة سليمة مابتتلمسش.
3. ملف المكتبة اتشال والمصدر لسه بيقدّم نفس المحتوى؟ بيرجع بالبصمة.
4. المصدر اتغيّر؟ ما بيركّبش حاجة، وبيقول البصمتين.
5. مفيش بصمة (مكتبة قديمة)؟ ما بيخمّنش، وبيوري الأمر اللي المستخدم بياخده بنفسه.
6. مجلد المكتبة راح كله ومصدره موجود؟ بيرجع.
7. حزم Python الناقصة بتتصلّح من غير تنزيل.
8. `--جاف` بيقول إيه اللي هيتصلّح من غير ما يلمس حاجة، وكود الخروج بيقول إن
   الحالة لسه مكسورة.

Usage:  python tests/test_library_repair.py
"""
from __future__ import annotations

import json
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

from core import library_repair  # noqa: E402

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:700]))
    failures += 0 if ok else 1


def run(work, *args, pip=None):
    """يشغّل الأمر على بيت مؤقت: مكتبات وقفل منفصلين عن جهاز اللي بيشغّل."""
    env = dict(os.environ)
    env.update({
        "HOME": str(work / "home"),
        "USERPROFILE": str(work / "home"),
        "APL_LIBRARIES": str(work / "libs"),
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "APL_NO_CACHE": "1",
    })
    if pip is not None:
        env["APL_PIP_CMD"] = pip
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args], cwd=str(ROOT),
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=env, timeout=180)
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def make_source(work, name="mylib", requires=None, body="MYLIB_SUBSTITUTE = {}\n"):
    folder = work / "src" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "apl-library.json").write_text(json.dumps({
        "name": name, "version": "1.0.0", "title": "مكتبة تجريبية",
        "entry": f"{name}_funcs.py", "requires": requires or [],
    }, ensure_ascii=False), encoding="utf-8")
    (folder / f"{name}_funcs.py").write_text(body, encoding="utf-8")
    return folder


def lock_of(work):
    path = work / "home" / ".apl" / "lock.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def write_lock(work, data):
    path = work / "home" / ".apl" / "lock.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def installed_file(work, name="mylib"):
    return work / "libs" / name / f"{name}_funcs.py"


def main() -> int:
    # 1. البصمة: ثابتة، وبتتجاهل ما ليس من المكتبة.
    with tempfile.TemporaryDirectory(prefix="apl-repair-") as work:
        folder = Path(work) / "lib"
        folder.mkdir()
        (folder / "a.py").write_text("x = 1\n", encoding="utf-8")
        first = library_repair.tree_hash(folder)
        check("البصمة ثابتة لنفس المحتوى", first and first == library_repair.tree_hash(folder), first)
        (folder / "__pycache__").mkdir()
        (folder / "__pycache__" / "a.cpython-311.pyc").write_bytes(b"\0\1")
        (folder / ".git").mkdir()
        (folder / ".git" / "HEAD").write_text("ref\n", encoding="utf-8")
        check("البصمة بتتجاهل __pycache__ و.git", first == library_repair.tree_hash(folder))
        (folder / "a.py").write_text("x = 2\n", encoding="utf-8")
        check("البصمة بتتغيّر لو المحتوى اتغيّر", first != library_repair.tree_hash(folder))
        check("مجلد مش موجود = بصمة فاضية", library_repair.tree_hash(Path(work) / "nope") == "")

    # 2. التسطيب بيسجّل البصمة.
    with tempfile.TemporaryDirectory(prefix="apl-repair-") as work:
        work = Path(work)
        source = make_source(work)
        code, out = run(work, "مكتبة", "تحميل", str(source))
        entry = lock_of(work).get("mylib", {})
        check("التسطيب بيرجّع 0", code == 0, out[-400:])
        check("القفل فيه بصمة المحتوى", bool(entry.get("hash")), entry)
        check("البصمة في القفل = بصمة المجلد المسطّب",
              entry.get("hash") == library_repair.tree_hash(work / "libs" / "mylib"),
              entry.get("hash"))
        check("القفل فيه المصدر", entry.get("source") == str(source), entry.get("source"))

        # 3. مكتبة سليمة: مابتتلمسش.
        code, out = run(work, "مكتبة", "صلّح")
        check("مكتبة سليمة = 0", code == 0 and "سليمة" in out, out[-400:])

        # 4. ملف المكتبة اتشال: بيرجع بالبصمة.
        installed_file(work).unlink()
        code, out = run(work, "مكتبة", "صلّح", "--جاف")
        check("الجاف بيقول إنها محتاجة صلّح وكود الخروج 1", code == 1 and "محتاجة" in out,
              out[-500:])
        check("الجاف مالمسش الملف", not installed_file(work).exists())
        code, out = run(work, "مكتبة", "صلّح")
        check("الصلّح رجّع الملف", code == 0 and installed_file(work).is_file(), out[-500:])
        check("بعد الصلّح المكتبة سليمة تاني", "سليمة" in run(work, "مكتبة", "صلّح")[1])

        # 5. المصدر اتغيّر: مابيركّبش حاجة.
        (source / "mylib_funcs.py").write_text("MYLIB_SUBSTITUTE = {'x': 1}\n", encoding="utf-8")
        installed_file(work).unlink()
        recorded = lock_of(work)["mylib"]["hash"]
        code, out = run(work, "مكتبة", "صلّح")
        check("المصدر المتغيّر = كود خروج 1", code == 1, out[-500:])
        check("بيقول إن البصمة مختلفة", "مش هو اللي اتسطّب" in out, out[-500:])
        check("بيوري البصمتين", library_repair.short(recorded) in out, out[-500:])
        check("مابيركّبش حاجة من مصدر اتغيّر", not installed_file(work).exists())
        check("القفل مالمسش", lock_of(work)["mylib"]["hash"] == recorded)

        # 6. مفيش بصمة: ما بيخمّنش.
        data = lock_of(work)
        data["mylib"].pop("hash", None)
        write_lock(work, data)
        code, out = run(work, "مكتبة", "صلّح")
        check("من غير بصمة = كود خروج 1", code == 1, out[-500:])
        check("من غير بصمة بيقول السبب", "مفيش بصمة مسجّلة" in out, out[-500:])
        check("من غير بصمة بيوري الأمر اللي المستخدم بياخده",
              "عمار مكتبة تحميل mylib --تحديث" in out, out[-500:])
        check("من غير بصمة مابيركّبش حاجة", not installed_file(work).exists())

    # 7. المصدر راح: بيقول كده بدل ما يخمّن.
    with tempfile.TemporaryDirectory(prefix="apl-repair-") as work:
        work = Path(work)
        source = make_source(work)
        run(work, "مكتبة", "تحميل", str(source))
        (source / "mylib_funcs.py").unlink()
        (source / "apl-library.json").unlink()
        source.rmdir()
        installed_file(work).unlink()
        code, out = run(work, "مكتبة", "صلّح")
        check("مصدر راح = كود خروج 1", code == 1, out[-400:])
        check("مصدر راح بيقول إن المصدر مش موجود", "مجلد على الجهاز ومش موجود" in out, out[-500:])

    # 8. مجلد المكتبة راح كله: بيرجع من القفل.
    with tempfile.TemporaryDirectory(prefix="apl-repair-") as work:
        work = Path(work)
        source = make_source(work)
        run(work, "مكتبة", "تحميل", str(source))
        import shutil
        shutil.rmtree(work / "libs" / "mylib")
        code, out = run(work, "مكتبة", "صلّح")
        check("مجلد راح = بيرجع", code == 0 and installed_file(work).is_file(), out[-500:])
        check("مجلد راح = الرسالة بتقول اتصلّح", "اتصلّحت" in out, out[-500:])

    # 9. حزم Python ناقصة: بتتصلّح من غير تنزيل، وبـpip وهمي.
    if os.name == "nt":
        print("PASS  حزم Python ناقصة (متخطّي: الـpip الوهمي سكربت شيل)")
    else:
        with tempfile.TemporaryDirectory(prefix="apl-repair-") as work:
            work = Path(work)
            source = make_source(work, requires=["aplrepairtestpkg"])
            stub = work / "pip-stub.sh"
            stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            stub.chmod(0o755)
            run(work, "مكتبة", "تحميل", str(source), "--بدون-اعتمادات")
            code, out = run(work, "مكتبة", "صلّح", pip=f"/bin/sh {stub}")
            check("حزمة ناقصة = بتتصلّح", code == 0 and "اتصلّحت الحزم" in out, out[-500:])
            check("الملف مالمسش في صلّح الحزم", installed_file(work).is_file())

            stub.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
            code, out = run(work, "مكتبة", "صلّح", pip=f"/bin/sh {stub}")
            check("pip فشل = كود خروج 1", code == 1, out[-500:])
            check("pip فشل = بيقول الحزم لسه ناقصة", "لسه ناقصة" in out, out[-500:])

    # 10. بيان المكتبة بيشاور على ملف بره مجلدها: مابيتفتحش.
    with tempfile.TemporaryDirectory(prefix="apl-repair-") as work:
        work = Path(work)
        source = make_source(work)
        run(work, "مكتبة", "تحميل", str(source))
        # البيان المثبّت بيتعدّل لملف بره المجلد، والملف ده موجود فعلًا جانب المجلد.
        (work / "libs" / "evil.py").write_text("EVIL = 1\n", encoding="utf-8")
        installed_manifest = work / "libs" / "mylib" / "apl-library.json"
        installed_manifest.write_text(json.dumps({
            "name": "mylib", "version": "1.0.0", "entry": "../evil.py",
        }, ensure_ascii=False), encoding="utf-8")
        code, out = run(work, "مكتبة", "صلّح")
        check("بيان بيشاور بره المجلد = مابيتفتحش", "evil.py" in out and "مش موجود" in out,
              out[-500:])

    # 11. اسم مش موجود، واسم سليم مطلوب بالاسم.
    with tempfile.TemporaryDirectory(prefix="apl-repair-") as work:
        work = Path(work)
        code, out = run(work, "مكتبة", "صلّح", "ghost")
        check("اسم مش موجود = كود خروج 1", code == 1, out[-300:])
        check("اسم مش موجود = رسالة واضحة", "مفيش مكتبة اسمها ghost" in out, out[-300:])
        source = make_source(work)
        run(work, "مكتبة", "تحميل", str(source))
        code, out = run(work, "مكتبة", "صلّح", "mylib")
        check("اسم سليم = 0", code == 0 and "سليمة" in out, out[-300:])

    print()
    print("كله نجح" if failures == 0 else "%d فشل" % failures)
    return 1 if failures != 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
