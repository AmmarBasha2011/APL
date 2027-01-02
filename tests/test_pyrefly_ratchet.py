"""بوابة Pyrefly: سقف محفوظ، وأي زيادة بتفشل.

الفحص ده بيختبر أداة البوابة نفسها، مش الكود: بيقرا خرج Pyrefly الحقيقي وسطر
الملخص اللي فيه، وبيتأكد إن المقارنة بالسقف بتشتغل في الاتجاهين — الزيادة تفشل،
والنقص والنفس يعدّوا. والطفرة اللي بتمسح المقارنة لازم تفشل.

Usage:  python tests/test_pyrefly_ratchet.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

import pyrefly_ratchet as ratchet  # noqa: E402

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:700]))
    failures += 0 if ok else 1


baseline = ratchet.load_baseline()

# 1. سطر الملخص اللي Pyrefly بيطبعه هو اللي بنقراه — مش عدّ إحنا بنعمله.
check("بيقرا سطر الملخص", ratchet.counts_from("x\n INFO 491 errors (73 warnings)\n") == (491, 73),
      ratchet.counts_from(" INFO 491 errors (73 warnings)"))
check("بيقرا المفرد", ratchet.counts_from(" INFO 1 error (1 warning)") == (1, 1),
      ratchet.counts_from(" INFO 1 error (1 warning)"))
check("بياخد آخر سطر ملخص لو فيه أكتر من واحد",
      ratchet.counts_from("INFO 5 errors (0 warnings)\nINFO 7 errors (2 warnings)") == (7, 2))
check("مفيش سطر ملخص = None", ratchet.counts_from("كلام عادي") is None)
# 1ب. الصيغة اللي فيها قمع: Pyrefly بيزوّد «, N suppressed» جوه القوسين. من غير
#     ما الصيغة تعرفه، الأداة نفسها بتفشل (exit 2) والقمع بيكسر البوابة.
with_suppressed = " INFO 502 errors (67 warnings, 17 suppressed)"
check("بيقرا سطر فيه قمع", ratchet.counts_from(with_suppressed) == (502, 67),
      ratchet.counts_from(with_suppressed))
check("بيقرا عدد المقموع", ratchet.suppressed_from(with_suppressed) == 17,
      ratchet.suppressed_from(with_suppressed))
check("مفيش قمع = صفر", ratchet.suppressed_from("INFO 491 errors (73 warnings)") == 0)

# 2. المقارنة: نفس السقف بيعدّي، والنقص بيعدّي، والزيادة بتفشل.
check("نفس السقف بيعدّي", ratchet.compare(baseline["errors"], baseline["warnings"], baseline) == [])
check("نقص بيعدّي",
      ratchet.compare(baseline["errors"] - 1, baseline["warnings"] - 1, baseline) == [])
grown_errors = ratchet.compare(baseline["errors"] + 1, baseline["warnings"], baseline)
check("خطأ زيادة بيفشل", len(grown_errors) == 1 and "زادت" in grown_errors[0], grown_errors)
grown_warnings = ratchet.compare(baseline["errors"], baseline["warnings"] + 1, baseline)
check("تحذير زيادة بيفشل", len(grown_warnings) == 1 and "التحذيرات" in grown_warnings[0],
      grown_warnings)
# 2ب. المقموع ليه سقف كمان: قمع من غير سقف = بوابة بلا معنى (تقمع خطأ جديد
#     والرقم يفضل ثابت). ولازم السقف يكون مسجّل في البايزلاين.
check("سقف المقموع مسجّل", "suppressed" in baseline, list(baseline))
grown_suppressed = ratchet.compare(baseline["errors"], baseline["warnings"], baseline,
                                   baseline.get("suppressed", 0) + 1)
check("مقموع زيادة بيفشل",
      len(grown_suppressed) == 1 and "المقموع" in grown_suppressed[0], grown_suppressed)
check("مقموع عند السقف بيعدّي",
      ratchet.compare(baseline["errors"], baseline["warnings"], baseline,
                      baseline.get("suppressed", 0)) == [])

# 2ج. القمع مسموح على سطر استيراد PySide6 بس. أي سطر تاني = خطأ في البوابة،
#     وإلا القمع يبقى باب خلفي يقمع أي حاجة.
check("القمع الحالي كله على سطور PySide6", ratchet.bad_ignores() == [], ratchet.bad_ignores())
check("سطر مش استيراد PySide6 بيتفشل",
      ratchet.IGNORE_ALLOWED.match("    x = 1  # pyrefly: ignore[bad-index]") is None)
check("سطر استيراد PySide6 بيعدّي",
      bool(ratchet.IGNORE_ALLOWED.match(
          "from PySide6.QtCore import Qt  # pyrefly: ignore[missing-import]")))
check("قمع PySide6 بنوع تاني مش مسموح",
      ratchet.IGNORE_ALLOWED.match(
          "from PySide6.QtCore import Qt  # pyrefly: ignore[bad-index]") is None)
check("قمع مش استيراد بيتحسب مشكلة في المقارنة",
      any("مش استيراد PySide6" in p for p in
          ratchet.compare(baseline["errors"], baseline["warnings"], baseline,
                          baseline.get("suppressed", 0), ["x.py:3"])))

# 3. السقف مربوط بالأداة المثبّتة: لو الإصدار اتغيّر في requirements والسقف لأ،
#    الأرقام مش قابلة للمقارنة، والفحص لازم يقول كده.
check("السقف مسجّل بنفس إصدار الأداة المثبّت",
      baseline.get("tool_version") == ratchet.pinned_version(),
      (baseline.get("tool_version"), ratchet.pinned_version()))
check("إصدار Pyrefly مثبّت ببصمة في requirements",
      bool(re.search(r"pyrefly==\d+\.\d+\.\d+\s*\\\n\s*--hash=sha256:[0-9a-f]{64}",
                     ratchet.REQUIREMENTS.read_text(encoding="utf-8"))))

# 4. الإقفال حصل فعلًا: الوركفلو القديم مش في .github/workflows، ونسخته المحفوظة
#    موجودة، والملفات التانية متحفوظة — يعني الرجوع كوميت واحد ومفيش حاجة ضاعت.
check("Pyre مش شغال كوركفلو", not (ROOT / ".github" / "workflows" / "pyre.yml").exists())
check("نسخة الوركفلو محفوظة", (ROOT / "frozen" / "pyre" / "pyre.yml").is_file())
check("إعداد Pyre محفوظ", (ROOT / "frozen" / "pyre" / ".pyre_configuration").is_file())
check("سقف Pyre القديم محفوظ", (ROOT / "frozen" / "pyre" / "pyre-baseline.json").is_file())
check("فيه README بيقول ليه ولإيه", "Pyre" in (ROOT / "frozen" / "pyre" / "README.md")
      .read_text(encoding="utf-8"))

# 4ب. السقف مربوط بالبيئة كمان، والملاحظة لازم تقول كده: تحديث صورة الرانر بيحرّك
#     الرقم من غير سطر كود، واللي بيشوف زيادة صغيرة لازم يشك في البيئة الأول.
check("السقف مسجّل فين اتقاس", bool(baseline.get("measured_where")),
      baseline.get("measured_where"))
check("الملاحظة بتقول إن السقف مربوط بالبيئة",
      "البيئة" in baseline.get("note", "") and "الرانر" in baseline.get("note", ""))

# 5. أرقام Pyre المحفوظة هي آخر قياس معروف، مش صفر ولا تخمين.
old = json.loads((ROOT / "frozen" / "pyre" / "pyre-baseline.json").read_text(encoding="utf-8"))
check("آخر قياس Pyre محفوظ في السقف الجديد",
      baseline.get("retired", {}).get("last_measurement", {}).get("errors") == old.get("errors"),
      (baseline.get("retired"), old.get("errors")))
check("31 ملف مش مقروء مسجّلة", old.get("foreign", {}).get("unparsed_files") == 31,
      old.get("foreign"))

if failures != 0:
    print("\n%d فشل" % failures)
    raise SystemExit(1)
print("\nكله نجح")
