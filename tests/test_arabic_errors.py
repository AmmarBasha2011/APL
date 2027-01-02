"""Beginner mistakes give Arabic messages, and typos give a "هل تقصد" suggestion.

Usage:  python tests/test_arabic_errors.py
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
work = Path(tempfile.mkdtemp(prefix="aplerr"))
env = dict(os.environ, APL_HOME=str(work / "home"))
failures = 0

CASES = [
    ("typo in اطبع", 'اطبعع("مرحبا")\n', ["هل تقصد: اطبع"]),
    ("typo in own name", 'عدد_الطلاب = 3\nاطبع(عدد_الطلب)\n', ["هل تقصد: عدد_الطلاب"]),
    ("misspelled keyword", 'دلة س():\n  ارجع 1\n', ["هل تقصد: دالة"]),
    ("unclosed bracket", 'اطبع("مرحبا"\n', ["القوس '(' اتفتح ومااتقفلش"]),
    ("unclosed string", 'اطبع("مرحبا)\n', ["النص اتفتح بعلامة تنصيص ومااتقفلش"]),
    ("missing colon", 'لو 1 == 1\n  اطبع(1)\n', ["ناقص نقطتين"]),
    ("type names in Arabic", 'اطبع("a" + 1)\n', ["نص مع رقم_صحيح"]),
    ("wrong argument count", 'دالة ف(أ):\n  ارجع أ\nاطبع(ف(1,2))\n', ["بتاخد 1 قيمة بس"]),
    ("typo in a language builtin word", 'اطبع(طولل([1]))\n', ["هل تقصد: طول"]),
    ("typo in a standard module", 'استورد jsn\n', ["هل تقصد: json"]),
    ("ارفع بيطلع نفس خطأ raise", 'ارفع ValueError("س")\n', ["APL-ValueError", "خطأ في القيمة: س"]),
    ("ارفع من غير وسيط بيعيد نفس الخطأ", 'حاول:\n    ارفع ValueError("الأول")\nامسك مثل خطأ_ما:\n    ارفع\n', ["APL-ValueError", "خطأ في القيمة: الأول"]),
    ("typo in a name imported from a module", 'من json استورد dupms\n', ["هل تقصد: dumps"]),
    ("قسمة على صفر ليها كود", 'المتغير س = 0\nاطبع(10 / س)\n', ["APL-E001"]),
    ("فهرس خارج النطاق ليه كود", 'المتغير ل = [1, 2]\nاطبع(ل[5])\n', ["APL-E002"]),
    ("جمع نص مع رقم ليه كود", 'اطبع("أ" + 1)\n', ["APL-E011"]),
    ("أقصى على قائمة فاضية", 'اطبع(أقصى([]))\n', ["APL-E049", "«أقصى» مالقاش حاجة", "فاضية"]),
    ("أدنى على قائمة فاضية", 'اطبع(أدنى([]))\n', ["APL-E050", "«أدنى» مالقاش حاجة", "فاضية"]),
    ("تقسيم بفاصل مش نص", 'اطبع("س".تقسيم(0))\n', ["APL-E051", "لازم نص أو لا_شيء", "رقم_صحيح"]),
    ("خطوة تقطيع صفر", 'ق = [1, 2, 3]\nاطبع(ق[1:2:0])\n', ["APL-E052", "خطوة التقطيع مش ممكن تبقى صفر"]),
    ("إسناد لفهرس بره القائمة", 'ق = [1, 2]\nق[5] = 3\n', ["APL-E053", "مفيش عنصر عند الفهرس ده"]),
    ("استيراد اسم مش موجود", 'من json استورد حمّل\n', ["APL-E054", "مفيش اسم 'حمّل' في الوحدة 'json'"]),
    ("إسناد لعنصر في نص", 'س = "نص"\nس[0] = "ص"\n', ["APL-E055", "مش ممكن نغيّر فيه بالإسناد", "نص"]),
    ("إسناد لعنصر في مجموعة ثابتة", 'م = (1, 2)\nم[0] = 5\n', ["APL-E055", "مجموعة_ثابتة"]),
    ("فهرس نص بحرف", 'س = "نص"\nاطبع(س["أ"])\n', ["APL-E056", "فهرس النص لازم يبقى رقم صحيح"]),
    ("صحيح على قائمة", 'اطبع(صحيح([1]))\n', ["APL-E057", "«صحيح» بياخد نص أو رقم", "قائمة"]),
    ("عشري على قائمة", 'اطبع(عشري([1]))\n', ["APL-E058", "«عشري» بياخد نص أو رقم"]),
    ("ضم على رقم", 'اطبع("،".ضم(1))\n', ["APL-E059", "«ضم» بياخد قائمة"]),
]


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + detail[:300]))
    failures += 0 if ok else 1


for i, (name, src, needles) in enumerate(CASES):
    f = work / f"c{i}.apl"
    f.write_text(src, encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(f)], capture_output=True, text=True,
                       encoding="utf-8", env=env, timeout=60)
    out = r.stdout + r.stderr
    check(name, r.returncode != 0 and all(n in out for n in needles) and "Traceback" not in out, out)
# --- كود الخطأ الثابت (feature 10) ---
from core.runner import errors as aerrors  # noqa: E402
from core import explain as aexplain  # noqa: E402

CODE_RE = re.compile(r"^APL-E\d{3}$")
texts = {}
bad_shape = []
for code, pattern, replacement in aerrors._AR_MESSAGES:
    if not CODE_RE.match(code):
        bad_shape.append((code, pattern))
    texts.setdefault(replacement, set()).add(code)
check("كل نمط في errors.py ليه كود بالشكل APL-Exxx", not bad_shape, str(bad_shape[:5]))
shared = {text: sorted(codes) for text, codes in texts.items() if len(codes) > 1}
check("مفيش كودين لنفس نص الرسالة", not shared, str(shared))
text_codes = {code: text for code, text in aerrors.codes()}
reused = [code for code in text_codes if list(text_codes.values()).count(text_codes[code]) > 1]
check("مفيش كود واحد لتاني نصوص مختلفة", not reused, str(reused))
every_code = list(text_codes)  # errors.codes() بيضم أكواد الأنواع كمان
check("الأكواد نفسها مش متكررة", len(every_code) == len(set(every_code)),
      str([c for c in set(every_code) if every_code.count(c) > 1]))
check("كل كود بيشاور على نوع خطأ معروف",
      all(aerrors.code_topic(code) for code in every_code),
      str([code for code in every_code if not aerrors.code_topic(code)])[:200])
check("شرح-خطأ بيفهم الكود", aexplain.resolve("APL-E001") == aexplain.resolve("ZeroDivisionError"),
      str(aexplain.resolve("APL-E001")))
check("شرح-خطأ بيرفض كود مش موجود", aexplain.resolve("APL-E999") is None)
check("الكود بيظهر في الرسالة الإنجليزية كمان",
      "APL-E001" in aerrors.describe(ZeroDivisionError("division by zero"), "en"),
      aerrors.describe(ZeroDivisionError("division by zero"), "en"))
check("الخطأ اللي مالوش نمط بياخد كود نوعه",
      aerrors.code_for(KeyError("k")) == aerrors._CLASS_CODES["KeyError"],
      aerrors.code_for(KeyError("k")))

codes_run = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شرح-خطأ", "--الأكواد", "APL-E002"],
                           capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
listed = codes_run.stdout + codes_run.stderr
check("عمار شرح-خطأ --الأكواد بيفلتر بالكود",
      "APL-E002" in listed and "APL-E003" not in listed and "Traceback" not in listed, listed[:300])
explained = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شرح-خطأ", "APL-E002"],
                           capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
explained_out = explained.stdout + explained.stderr
check("عمار شرح-خطأ <كود> بيرجّع نفس شرح اسم الخطأ",
      explained.returncode == 0 and "الفهرس خارج حدود القائمة" in explained_out
      and "APL-E002" in explained_out and "Traceback" not in explained_out, explained_out[:300])

done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "مكتبة", "نزلل", "x"], capture_output=True,
                      text=True, encoding="utf-8", env=env, timeout=60)
check("typo in a library subcommand", "هل تقصد: " in done.stdout and "Traceback" not in done.stdout + done.stderr,
      done.stdout + done.stderr)
sys.exit(1 if failures else 0)
