"""مكتبة اعرض: المكتبة بتضيف إيه قبل التسطيب، من غير تنزيل.

الفحص بيغطي اللي بيخلي الأمر مفيد قبل التسطيب:

1. مكتبة في الكتالوج: بيقول اسمها وفئتها ورخصتها وعدد كلماتها.
2. الكلمات بتيجي من فهرس الكلمات المرفوع، مش من مكتبة مسطّبة.
3. مكتبة مسطّبة: بيقول كده، وبيوري حزم بايثون من بيانها، وأمر التجربة.
4. مكتبة مش مسطّبة: مفيش سطر حزم، وفيه أمر التسطيب.
5. اسم بحروف كبيرة بيتلقط.
6. اسم مش في الكتالوج: رسالة واضحة، وكود خروج 1.
7. من غير اسم: رسالة استخدام، وكود خروج 2.
8. `--json` بيرجّع نفس المعلومات.
9. الأمر مابيسطّبش ومابينزّلش: مجلد المكتبات بيفضل زي ما هو.

Usage:  python tests/test_library_show.py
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

from core import library_show  # noqa: E402

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:700]))
    failures += 0 if ok else 1


def sample_library():
    """اسم مكتبة من الكتالوج ليها كلمات في الفهرس — من غير ما نعتمد على اسم واحد."""
    for row in library_show.catalog_rows():
        name = str(row.get('name') or '')
        if name and library_show.words_for(name):
            return name
    return ''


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


def install_fake(work, name, requires=("requests",)):
    """مكتبة مسطّبة على الديسك، من غير تنزيل: مجلد وبيان بس."""
    folder = work / "libs" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "apl-library.json").write_text(json.dumps({
        "name": name, "version": "1.0.0", "entry": f"{name}_funcs.py",
        "requires": list(requires),
    }, ensure_ascii=False), encoding="utf-8")
    (folder / f"{name}_funcs.py").write_text(f"{name.upper()}_SUBSTITUTE = {{}}\n", encoding="utf-8")
    return folder


def main() -> int:
    name = sample_library()
    check("فيه مكتبة في الكتالوج ليها كلمات", bool(name), "مفيش ولا مكتبة بكلمات في الفهرس")

    with tempfile.TemporaryDirectory(prefix="apl-show-") as work:
        work = Path(work)
        code, out = run(work, "مكتبة", "اعرض", name)
        check("مكتبة في الكتالوج = 0", code == 0, out[-500:])
        check("بيقول الاسم", name in out, out[-500:])
        check("بيقول الفئة والرخصة", "الفئة:" in out and "الرخصة:" in out, out[-500:])
        check("بيقول عدد الكلمات", "كلمة عربية" in out, out[-500:])
        words = library_show.words_for(name)
        check("بيوري كلمات من الفهرس", any(word in out for word in words[:3]), out[-500:])
        check("مش مسطبة = أمر التسطيب", "عمار مكتبة تحميل " + name in out, out[-500:])
        check("مش مسطبة = مفيش سطر حزم", "بتسطّب معاها" not in out, out[-500:])
        check("مكتبة مش موجودة = كود خروج 1",
              run(work, "مكتبة", "اعرض", "مكتبة-مش-موجودة-خالص")[0] == 1)
        check("مكتبة مش موجودة = رسالة فيها البحث",
              "عمار مكتبة بحث" in run(work, "مكتبة", "اعرض", "مكتبة-مش-موجودة-خالص")[1])
        check("من غير اسم = كود خروج 2", run(work, "مكتبة", "اعرض")[0] == 2)
        code, out = run(work, "مكتبة", "اعرض", name.upper())
        check("اسم بحروف كبيرة بيتلقط", code == 0, out[-400:])

        # مسطّبة: حزم بايثون من بيانها، وأمر التجربة.
        install_fake(work, name)
        code, out = run(work, "مكتبة", "اعرض", name)
        check("مسطّبة = 0", code == 0, out[-500:])
        check("مسطّبة = بيقول مسطبة", "مسطبة عندك" in out, out[-500:])
        check("مسطّبة = بيوري حزم بايثون", "بتسطّب معاها: requests" in out, out[-500:])
        check("مسطّبة = أمر جرّب", "عمار مكتبة جرّب " + name in out, out[-500:])

        code, out = run(work, "مكتبة", "اعرض", name, "--json")
        try:
            rows = json.loads(out[out.index("["):out.rindex("]") + 1])
        except ValueError:
            rows = []
        check("--json بيرجّع صف", bool(rows) and rows[0].get("name") == name, out[-400:])
        check("--json فيه الكلمات والحزم",
              bool(rows) and rows[0].get("sample") and rows[0].get("python") == ["requests"],
              rows[0] if rows else out[-400:])

        # مابيسطّبش ومابينزّلش: المجلد اللي عملناه هو الوحيد.
        folders = sorted(item.name for item in (work / "libs").iterdir())
        check("مابيسطّبش حاجة", folders == [name], folders)

    print()
    print("كله نجح" if failures == 0 else "%d فشل" % failures)
    return 1 if failures != 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
