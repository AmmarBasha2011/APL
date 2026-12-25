"""مين صاحب الخطأ: رسالة الخطأ بتقول لو وقع جوه مكتبة، والقديمة زي ما هي.

الفحص بيغطي اللي بيخلي الإضافة أمينة:

1. خطأ في سطر المستخدم: مفيش سطر زيادة، والرسالة القديمة زي ما هي بالحرف.
2. خطأ إطاره جوه مكتبة مسطّبة: سطر بيسمّي المكتبة وأمر التحقق وأمر الصلّح.
3. خطأ إطاره جوه حزمة بايثون جت مع مكتبة: بيتنسب للمكتبة اللي بتلف الحزمة.
4. مفيش مكتبات مسطّبة: مفيش سطر، ومفيش سقوط.
5. الرسالة القديمة (الكود والسطر والمؤشر) لسه بتتطبع تحت السطر الجديد.

Usage:  python tests/test_library_traceback.py
"""
from __future__ import annotations

import importlib.util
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


def make_library(work, name, body, requires=()):
    """مكتبة مسطّبة على الديسك: مجلد وبيان وملف كود."""
    folder = work / "libs" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "apl-library.json").write_text(json.dumps({
        "name": name, "version": "1.0.0", "entry": f"{name}_funcs.py",
        "requires": list(requires),
    }, ensure_ascii=False), encoding="utf-8")
    (folder / f"{name}_funcs.py").write_text(body, encoding="utf-8")
    return folder


def raise_from(path, function):
    """يشغّل دالة من ملف بعينه ويرجّع الخطأ اللي طلع منها."""
    spec = importlib.util.spec_from_file_location("probe_" + Path(path).stem, str(path))
    if spec is None or spec.loader is None:
        raise AssertionError("مش قادر أحمّل الملف: %s" % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        getattr(module, function)()
    except Exception as error:  # noqa: BLE001 - ده اللي بنختبره
        return error
    raise AssertionError("الدالة ماطلعتش خطأ")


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
                          env=env, timeout=120)
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="apl-owner-") as work:
        work = Path(work)
        # المكتبة المسطّبة اللي الخطأ بيطلع من جواها.
        folder = make_library(work, "libowner",
                              "def بوظ():\n    raise RuntimeError('خلل جوه المكتبة')\n")
        os.environ["APL_LIBRARIES"] = str(work / "libs")
        from core import library_owner

        error = raise_from(folder / "libowner_funcs.py", "بوظ")
        note = library_owner.note(error)
        check("خطأ من جوه مكتبة = فيه سطر", bool(note), note)
        check("السطر بيسمّي المكتبة", "libowner" in note, note)
        check("السطر بيقول إنه مش في سطرك", "مش في سطرك" in note, note)
        check("السطر بيوري أمر التحقق", "عمار مكتبة تحقق libowner" in note, note)
        check("السطر بيوري أمر الصلّح", "عمار مكتبة صلّح libowner" in note, note)
        check("الملكية = مجلد المكتبة", library_owner.owner(error)[1] == "folder",
              library_owner.owner(error))

        # الرسالة اللي بتتطبع فعلًا: السطر فوق، والقديم تحته زي ما هو.
        from core.runner import execution
        text = execution.diagnostic(error, source='بوظ()', filename='برنامج.apl')
        check("الرسالة المطبوعة فيها السطر الجديد", "جوه مكتبة libowner" in text, text[:400])
        check("السطر فوق الرسالة القديمة",
              text.index("جوه مكتبة libowner") < text.index("APL-RuntimeError"), text[:400])
        check("الرسالة القديمة لسه موجودة", "APL-RuntimeError" in text and "^" in text, text[:400])

        # خطأ في سطر المستخدم: مفيش سطر زيادة.
        try:
            raise ValueError("مش من مكتبة")
        except ValueError as plain:
            check("خطأ عادي = مفيش سطر", library_owner.note(plain) == "", library_owner.note(plain))

        # حزمة بايثون جت مع مكتبة: الخطأ إطاره جوه الحزمة.
        package = work / "site" / "requests"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text("", encoding="utf-8")
        (package / "api.py").write_text(
            "def اطلب():\n    raise RuntimeError('الحزمة نفسها وقعت')\n", encoding="utf-8")
        wrapper = make_library(work, "weblib",
                               "WEBLIB_SUBSTITUTE = {}\n", requires=["requests"])
        os.environ["APL_LIBRARIES"] = str(work / "libs")
        error = raise_from(package / "api.py", "اطلب")
        note = library_owner.note(error)
        check("خطأ من جوه حزمة = بيتنسب للمكتبة", "weblib" in note, note)
        check("الملكية = حزمة", library_owner.owner(error)[1] == "package",
              library_owner.owner(error))

        # مفيش مكتبات مسطّبة: مفيش سطر ومفيش سقوط.
        os.environ["APL_LIBRARIES"] = str(work / "empty")
        try:
            raise RuntimeError("بره أي مكتبة")
        except RuntimeError as alone:
            check("من غير مكتبات = مفيش سطر", library_owner.note(alone) == "",
                  library_owner.note(alone))

    # الرسالة القديمة زي ما هي على مستوى الأمر، والسطر الجديد فوقها.
    with tempfile.TemporaryDirectory(prefix="apl-owner-") as work:
        work = Path(work)
        make_library(work, "libowner",
                     "def بوظ():\n    raise RuntimeError('خلل جوه المكتبة')\n")
        program = work / "برنامج.apl"
        program.write_text("اطبع 1 / 0\n", encoding="utf-8")
        code, out = run(work, str(program))
        check("خطأ عادي = الرسالة القديمة موجودة",
              "[APL-E001]" in out and "^" in out and "اطبع 1 / 0" in out, out[-400:])
        check("خطأ عادي = مفيش سطر مكتبة", "جوه مكتبة" not in out, out[-400:])

    print()
    print("كله نجح" if failures == 0 else "%d فشل" % failures)
    return 1 if failures != 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
