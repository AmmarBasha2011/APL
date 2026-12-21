"""ليه-مش-مقروءة: السبب، ومين المسؤول، والخطوة الجاية — مش رسالة من جوه المكتبة.

الفحص بيغطي اللي بيخلي التقرير مفيد:

1. مكتبة سليمة = مقروءة، وكود الخروج 0.
2. ملف المكتبة اتشال بعد التسطيب: المسؤول انت، والخطوة صلّح.
3. الملف اتعدّل محليًا وبقى فيه خطأ صياغة: التقرير بيقول السطر، والمسؤول انت.
4. apl-library.json اتشال: التقرير بيسّميه.
5. مفيش بصمة في القفل: ما بيخمّنش، بيقول مش معروف.
6. حزم بايثون ناقصة بس: بيقول إن المحتوى سليم والحزم هي الناقصة.
7. مكتبة مش مسطبة: بيقول كده، والخطوة تحميل.
8. من غير اسم: رسالة استخدام، وكود خروج 2.
9. --json بيرجّع نفس المعلومات.
10. بعد الصلّح: المكتبة بقت مقروءة.

Usage:  python tests/test_library_unreadable.py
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

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:700]))
    failures += 0 if ok else 1


def run(work, *args):
    env = dict(os.environ)
    env.update({
        "HOME": str(work / "home"),
        "USERPROFILE": str(work / "home"),
        "APL_LIBRARIES": str(work / "libs"),
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "APL_NO_CACHE": "1",
    })
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args], cwd=str(ROOT),
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=env, timeout=180)
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def make_source(work, requires=None):
    folder = work / "src" / "mylib"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "apl-library.json").write_text(json.dumps({
        "name": "mylib", "version": "1.0.0", "title": "مكتبة تجريبية",
        "entry": "mylib_funcs.py", "requires": requires or [],
    }, ensure_ascii=False), encoding="utf-8")
    (folder / "mylib_funcs.py").write_text("MYLIB_SUBSTITUTE = {}\n", encoding="utf-8")
    return folder


def lock_path(work):
    return work / "home" / ".apl" / "lock.json"


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="apl-unreadable-") as work:
        work = Path(work)
        source = make_source(work)
        run(work, "مكتبة", "تحميل", str(source))
        installed = work / "libs" / "mylib"

        code, out = run(work, "مكتبة", "ليه-مش-مقروءة", "mylib")
        check("مكتبة سليمة = 0 ومقروءة", code == 0 and "مقروءة" in out, out[-400:])

        (installed / "mylib_funcs.py").unlink()
        code, out = run(work, "مكتبة", "ليه-مش-مقروءة", "mylib")
        check("ملف اتشال = كود خروج 1", code == 1, out[-400:])
        check("ملف اتشال = بيسمّي الملف", "mylib_funcs.py" in out, out[-400:])
        check("ملف اتشال = المسؤول انت", "عندك انت" in out, out[-400:])
        check("ملف اتشال = الخطوة صلّح", "عمار مكتبة صلّح mylib" in out, out[-400:])

        # تعديل محلي فيه خطأ صياغة.
        (installed / "mylib_funcs.py").write_text("MYLIB_SUBSTITUTE = {\n", encoding="utf-8")
        code, out = run(work, "مكتبة", "ليه-مش-مقروءة", "mylib")
        check("خطأ صياغة = كود خروج 1", code == 1, out[-400:])
        check("خطأ صياغة = بيقول السطر", "خطأ صياغة" in out and "سطر" in out, out[-400:])
        check("خطأ صياغة = المسؤول انت", "عندك انت" in out, out[-400:])

        # بعد الصلّح بقت مقروءة تاني.
        code, _out = run(work, "مكتبة", "صلّح")
        code, out = run(work, "مكتبة", "ليه-مش-مقروءة", "mylib")
        check("بعد الصلّح = مقروءة", code == 0 and "مقروءة" in out, out[-400:])

        # apl-library.json اتشال.
        (installed / "apl-library.json").unlink()
        code, out = run(work, "مكتبة", "ليه-مش-مقروءة", "mylib")
        check("البيان اتشال = بيسمّي apl-library.json", code == 1 and "apl-library.json" in out,
              out[-400:])

        # من غير بصمة في القفل: ما بيخمّنش.
        data = json.loads(lock_path(work).read_text(encoding="utf-8"))
        data["mylib"].pop("hash", None)
        lock_path(work).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        code, out = run(work, "مكتبة", "ليه-مش-مقروءة", "mylib")
        check("من غير بصمة = مش معروف", code == 1 and "مش معروف" in out, out[-400:])

    # حزم بايثون ناقصة بس: المحتوى سليم.
    with tempfile.TemporaryDirectory(prefix="apl-unreadable-") as work:
        work = Path(work)
        source = make_source(work, requires=["aplunreadabletestpkg"])
        run(work, "مكتبة", "تحميل", str(source), "--بدون-اعتمادات")
        code, out = run(work, "مكتبة", "ليه-مش-مقروءة", "mylib")
        check("حزم ناقصة = كود خروج 1", code == 1, out[-400:])
        check("حزم ناقصة = بيقول إن المحتوى سليم", "المحتوى اللي عندك زي ما اتسطّب" in out,
              out[-400:])
        check("حزم ناقصة = الخطوة صلّح", "عمار مكتبة صلّح mylib" in out, out[-400:])

        code, out = run(work, "مكتبة", "ليه-مش-مقروءة", "ghost")
        check("مش مسطبة = بيقول كده", code == 1 and "مش مسطبة" in out, out[-400:])
        check("مش مسطبة = الخطوة تحميل", "عمار مكتبة تحميل ghost" in out, out[-400:])

        code, out = run(work, "مكتبة", "ليه-مش-مقروءة")
        check("من غير اسم = كود خروج 2", code == 2, out[-300:])

        code, out = run(work, "مكتبة", "ليه-مش-مقروءة", "mylib", "--json")
        try:
            rows = json.loads(out[out.index("["):out.rindex("]") + 1])
        except ValueError:
            rows = []
        check("--json بيرجّع صف لكل مكتبة", bool(rows) and rows[0].get("name") == "mylib", out[-400:])
        check("--json فيه المسؤول والخطوة",
              bool(rows) and rows[0].get("blame") == "you" and rows[0].get("next"),
              rows[0] if rows else out[-400:])

    print()
    print("كله نجح" if failures == 0 else "%d فشل" % failures)
    return 1 if failures != 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
