"""قواميس وعدّادات: قاموس بقيمة افتراضية وعدّ تكرار العناصر.

Usage:  python tests/test_dict_helpers.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.runner.runtime import _RUNTIME  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apldict"))
env = dict(os.environ, APL_HOME=str(work / "home"), PYTHONIOENCODING="utf-8",
           PYTHONUTF8="1")
failures = 0


def clean(text):
    for mark in ("\u202a", "\u202b", "\u202c", "\u200e", "\u200f"):
        text = text.replace(mark, "")
    return text


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:400]))
    failures += 0 if ok else 1


def run(src):
    path = work / "case.apl"
    path.write_text(src, encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(path)],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=120)
    return done.returncode, clean(done.stdout), clean(done.stderr)


namespace = {}
exec(compile(_RUNTIME, "<runtime>", "exec"), namespace)
قاموس_بافتراضي = namespace.get("قاموس_بافتراضي")
عدّاد = namespace.get("عدّاد")
عدّ_عناصر = namespace.get("عدّ_عناصر")


def safe(fn, *args):
    return None if fn is None else fn(*args)


def lookup(قاموس, مفتاح, افتراضي=None):
    # القراءة بمفتاح مش موجود لازم ترجّع قيمة، مش توقف الاختبار كله.
    try:
        return قاموس[مفتاح]
    except Exception:
        return افتراضي


check("الدوال التلاتة موجودة",
      قاموس_بافتراضي is not None and عدّاد is not None and عدّ_عناصر is not None,
      (قاموس_بافتراضي, عدّاد, عدّ_عناصر))

قاموس = safe(قاموس_بافتراضي, 0)
check("قاموس_بافتراضي(0) بيرجّع قاموس", isinstance(قاموس, dict), type(قاموس))
check("المفتاح المش موجود بيرجّع الافتراضي",
      lookup(قاموس, "مش موجود", "غايب") == 0, lookup(قاموس, "مش موجود", "غايب"))
if قاموس is not None:
    قاموس["أ"] = 5
check("القيمة اللي اتكتبت بتفضل", lookup(قاموس, "أ", "غايب") == 5,
      lookup(قاموس, "أ", "غايب"))
check("القراءة ما بتضيفش مفتاح", قاموس is not None and len(قاموس) == 1, قاموس)
دالة = safe(قاموس_بافتراضي, list)
check("الافتراضي الدالة بتتنادى كل مرة",
      lookup(دالة, "أ") is not None and lookup(دالة, "أ") is not lookup(دالة, "أ"),
      "نفس القايمة اترجعت مرتين")
بلاافتراضي = safe(قاموس_بافتراضي)
check("من غير افتراضي بيرجّع None",
      بلاافتراضي is not None and lookup(بلاافتراضي, "x", "غايب") is None,
      lookup(بلاافتراضي, "x", "غايب"))

عداد = safe(عدّاد, ["أ", "ب", "أ", "ج", "أ"])
check("عدّاد قايمة بيعدّ صح", عداد is not None and dict(عداد) == {"أ": 3, "ب": 1, "ج": 1},
      عداد)
check("عدّاد نص بيعدّ الحروف",
      safe(عدّاد, "أبأ") is not None and dict(safe(عدّاد, "أبأ")) == {"أ": 2, "ب": 1},
      safe(عدّاد, "أبأ"))
check("عدّاد من غير حاجة فاضي", safe(عدّاد) == {}, safe(عدّاد))
check("عدّاد من قاموس بينسخه",
      safe(عدّاد, {"أ": 4}) is not None and dict(safe(عدّاد, {"أ": 4})) == {"أ": 4},
      safe(عدّاد, {"أ": 4}))

عداد2 = safe(عدّاد)
زد = getattr(عداد2, "زد", None)
check("زد بيضيف عنصر جديد", safe(زد, "أ") == 1 if زد else False, عداد2)
check("زد بيزوّد الموجود", safe(زد, "أ") == 2 if زد else False, عداد2)
check("زد بمقدار", safe(زد, "ب", 3) == 3 if زد else False, عداد2)

عداد3 = safe(عدّاد, ["أ", "ب", "أ", "ج"])
الأكثر = getattr(عداد3, "الأكثر", None)
check("الأكثر بيرجّع الأعلى تكرارًا",
      safe(الأكثر) == ("أ", 2) if الأكثر else False, safe(الأكثر))
أعلى = safe(الأكثر, 2)
check("الأكثر(2) بيرجّع قايمة مرتبة",
      isinstance(أعلى, list) and len(أعلى) == 2 and أعلى[0] == ("أ", 2), أعلى)
check("الأكثر على عدّاد فاضي بيرجّع None",
      safe(getattr(safe(عدّاد), "الأكثر", None)) is None if safe(عدّاد) is not None else False,
      "مش None")
مقلوب = safe(عدّاد, ["ب", "ب", "أ"])
check("الأكثر مش بيعتمد على ترتيب الحروف",
      safe(getattr(مقلوب, "الأكثر", None)) == ("ب", 2),
      safe(getattr(مقلوب, "الأكثر", None)))
تعادل = safe(عدّاد, ["ب", "أ"])
check("التعادل بيترتب أبجديًا",
      safe(getattr(تعادل, "الأكثر", None), 2) == [("أ", 1), ("ب", 1)],
      safe(getattr(تعادل, "الأكثر", None), 2))

عد = safe(عدّ_عناصر, ["أ", "ب", "أ"])
check("عدّ_عناصر بيرجّع قاموس عادي", type(عد) is dict, type(عد))
check("عدّ_عناصر بيعدّ صح", عد == {"أ": 2, "ب": 1}, عد)
check("عدّ_عناصر على نص فاضي", safe(عدّ_عناصر, "") == {}, safe(عدّ_عناصر, ""))

code, out, err = run('د = قاموس_بافتراضي(0)\n'
                     'د["أ"] = د["أ"] + 1\n'
                     'اطبع(د["أ"])\n'
                     'اطبع(د["مش موجود"])\n')
check("برنامج APL: قاموس افتراضي", out.split() == ["1", "0"], out + err)
code, out, err = run('ع = عدّاد(["أ", "ب", "أ"])\n'
                     'اطبع(ع["أ"])\n'
                     'اطبع(ع.الأكثر())\n')
check("برنامج APL: عدّاد والأكثر",
      [line.strip() for line in out.strip().splitlines()] == ["2", "('أ', 2)"], out + err)
code, out, err = run('اطبع(عدّ_عناصر("أبأ"))\n')
check("برنامج APL: عدّ_عناصر", "'أ': 2" in out and "'ب': 1" in out, out + err)

print()
print("كل اختبارات القواميس والعدّادات نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)
