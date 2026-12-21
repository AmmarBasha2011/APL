"""الدروس المكتوبة بتتجرّب: كل مثال بيتشغّل وناتجه بيتقارن.

الفحص بيغطي التلات حاجات اللي بتخلي الأداة مفيدة:
1. إنها بتقرا الأمثلة صح (كل بلوك apl ومعاه الناتج اللي بعده).
2. إنها بتقول أي مثال وأي سطر وقع، مش نجاح أو فشل للملف كله.
3. إنها مابتكتبش في ملف الدرس — الدرس اللي محتاج تصليح بيتصلح بإيد.

Usage:  python tests/test_tutorial_runner.py
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core import tutorials  # noqa: E402

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:700]))
    failures += 0 if ok else 1


SAMPLE = """# درس تجريبي

```apl
اطبع "أهلاً"
```

الناتج:

```text
أهلاً
```

```apl
اطبع 2 + 3
```

```text
5
```
"""

# 1. القراءة: مثالين، والتاني معاه ناتجه المتوقع.
examples = tutorials.parse(SAMPLE)
check("بيقرا الأمثلة كلها", len(examples) == 2, len(examples))
check("الكود جوه المثال الأول", examples[0].code == 'اطبع "أهلاً"', examples[0].code)
check("الناتج المتوقع جوه الأول", examples[0].expected == "أهلاً", examples[0].expected)
check("الناتج المتوقع جوه التاني", examples[1].expected == "5", examples[1].expected)

# 2. المقارنة: عدّى، وأول سطر مختلف، وسطر زيادة.
check("نفس الناتج بيعدّي", tutorials.compare("5\n2.5", "5\n2.5\n")[0])
ok, line_no, want, got = tutorials.compare("5\n2.5", "5\n3")
check("أول سطر مختلف بيتقال", not ok and line_no == 2 and want == "2.5" and got == "3",
      (ok, line_no, want, got))
ok, line_no, _, _ = tutorials.compare("5", "5\n6")
check("سطر زيادة بيتقال", not ok and line_no == 2, (ok, line_no))

# 3. علامات الاتجاه: APL بيحط RLE وPDF ومسافة جوه الحواف، والقارئ مابيشوفهمش.
wrapped = "\u202b أهلاً \u202c\n"
check("علامات الاتجاه مش بتعمل فرق", tutorials.compare("أهلاً", wrapped)[0], wrapped)

# 4. تشغيل حقيقي: الدرس الأول فيه مثالين، والاتنين لازم يعدّوا.
paths = dict(tutorials.lesson_paths())
check("الدروس المكتوبة موجودة", bool(paths), paths)
if paths:
    first = min(paths)
    before = hashlib.sha256(paths[first].read_bytes()).hexdigest()
    results = tutorials.check_lesson(first)
    after = hashlib.sha256(paths[first].read_bytes()).hexdigest()
    check("الدرس الأول فيه أمثلة", len(results) >= 1, len(results))
    check("أمثلة الدرس الأول كلها عدّت", all(result.ok for result in results),
          [result.describe(1) for result in results if not result.ok])
    check("الملف ماتغيّرش بعد التشغيل", before == after)

# 5. من الطرفية: الأمر بيقول الأرقام، وبيقارن فعلًا.
done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "درس", "شغّل", "1"],
                      capture_output=True, text=True, encoding="utf-8",
                      errors="replace", timeout=180)
out = done.stdout + done.stderr
check("الأمر بيرجع 0 لما كله عدّى", done.returncode == 0, out[-400:])
check("الأمر بيعدّ الأمثلة", "من 2 مثال" in out, out[-400:])
check("الأمر بيسمّي المثال", "المثال 1" in out, out[-400:])

# 6. درس مش موجود: رسالة واضحة، مش تتبع بايثون.
done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "درس", "شغّل", "99"],
                      capture_output=True, text=True, encoding="utf-8",
                      errors="replace", timeout=180)
check("درس مش موجود بيقول كده", done.returncode != 0 and "مش موجود" in done.stdout + done.stderr,
      (done.returncode, (done.stdout + done.stderr)[-300:]))

if failures != 0:
    print("\n%d فشل" % failures)
    raise SystemExit(1)
print("\nكله نجح")
