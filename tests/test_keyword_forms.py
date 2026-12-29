"""أشكال كلمات كانت مكسورة: استثناء، خاصية/محدد، عالمي، الا_لو.

كل حالة هنا بتتشغّل على المترجم الحقيقي، والناتج بيتقارن بالكلام اللي المفروض
يتطبع. الحالات دي كانت بتفشل قبل الإصلاح:

- `استثناء ValueError:` و`خطأ_في KeyError:` كانوا بيطلعوا `except` من غير
  نقطتين، فالكود المترجم بايثون غلط.
- `محدد ع(ذات, قيمة):` كان بيطلع `@ع(ذات, قيمة).setter` و`def ع(ذات, قيمة)(...)`.
- `@خاصية` و`@محدد ع` كانوا بيطلعوا `@_APL_UDF_خاصية` (NameError وقت التشغيل).
- `عالمي` و`غير_محلي` و`الا_لو` كانوا كلمات معلنة ومابتترجمش (SyntaxError).

Usage:  python tests/test_keyword_forms.py
"""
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

MARKS = ("\u202a", "\u202b", "\u202c", "\u200e", "\u200f", "\u2066", "\u2067", "\u2068", "\u2069")
# Annotated on purpose: pyrefly narrows an unannotated `failures = 0` to Literal[0] and never
# sees the `global failures` increments, so `if failures:` reads as "integer literal as condition"
# and the type gate counts one more warning for every test file that uses this shape.
failures: int = 0


def clean(text):
    for mark in MARKS:
        text = text.replace(mark, "")
    return text.strip()


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:500]))
    failures += 0 if ok else 1


def run(source):
    """يشغّل برنامج APL في مجلد مؤقت ويرجّع (كود الخروج، الخرج، الخطأ)."""
    work = Path(tempfile.mkdtemp(prefix="apl-keyword-forms-"))
    program = work / "برنامج.apl"
    program.write_text(source, encoding="utf-8")
    env = dict(os.environ, APL_HOME=str(work / "home"), PYTHONIOENCODING="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شغل", str(program)],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=str(ROOT), env=env)
    return done.returncode, clean(done.stdout), clean(done.stderr)


CASES = [
    ("استثناء بالنوع", '''
حاول:
    ارفع ValueError("عيب")
استثناء ValueError:
    اطبع("ممسوك")
''', "ممسوك"),
    ("خطأ_في بالنوع", '''
حاول:
    ارفع KeyError("مفتاح")
خطأ_في KeyError:
    اطبع("ممسوك")
''', "ممسوك"),
    ("استثناء لوحدها", '''
حاول:
    ارفع ValueError("س")
استثناء:
    اطبع("ممسوك")
''', "ممسوك"),
    ("استثناء مع الربط", '''
حاول:
    ارفع ValueError("عيب")
استثناء ValueError ك خطأ_ما:
    اطبع("ممسوك")
''', "ممسوك"),
    ("خاصية ومحدد ومحدد_حذف من غير @", '''
صنف س:
    دالة_إنشاء(ذات):
        ذات._ع = 1

    خاصية
    دالة ع(ذات):
        ارجع ذات._ع

    محدد ع:
        ذات._ع = قيمة

    محدد_حذف ع:
        ذات._ع = 0

ك = س()
اطبع(ك.ع)
ك.ع = 9
اطبع(ك.ع)
''', "1\n9"),
    ("محدد بالتوقيع مكتوب", '''
صنف س:
    دالة_إنشاء(ذات):
        ذات._ع = 1

    خاصية
    دالة ع(ذات):
        ارجع ذات._ع

    محدد ع(ذات, قيمة):
        ذات._ع = قيمة

ك = س()
ك.ع = 4
اطبع(ك.ع)
''', "4"),
    ("خاصية ومحدد ومحدد_حذف بـ@", '''
صنف ص:
    دالة_إنشاء(ذات):
        ذات._ق = 2

    @خاصية
    دالة ق(ذات):
        ارجع ذات._ق

    @محدد ق
    دالة ق(ذات, قيمة):
        ذات._ق = قيمة

    @محدد_حذف ق
    دالة ق(ذات):
        ذات._ق = 0

ت = ص()
اطبع(ت.ق)
ت.ق = 5
اطبع(ت.ق)
''', "2\n5"),
    ("عالمي", '''
ع = 0

دالة زود():
    عالمي ع
    ع += 3

زود()
اطبع(ع)
''', "3"),
    ("غير_محلي", '''
دالة خارجية():
    ن = 1

    دالة داخلية():
        غير_محلي ن
        ن += 4

    داخلية()
    ارجع ن

اطبع(خارجية())
''', "5"),
    ("الا_لو", '''
لكل ن في نطاق(3):
    لو ن == 0:
        اطبع("صفر")
    الا_لو ن == 1:
        اطبع("واحد")
    والا:
        اطبع("تاني")
''', "صفر\nواحد\nتاني"),
]

def lines(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


for name, source, expected in CASES:
    code, out, err = run(source)
    check(name, code == 0 and lines(out) == lines(expected),
          f"code={code} out={out!r} err={err[-300:]!r}")

# شكل ناقص لازم يشرح نفسه بالعربي، مش يطلع بايثون غلط.
code, out, err = run("صنف س:\n    محدد\n    دالة ف(ذات):\n        فراغ\n")
check("«محدد» من غير اسم بتقول الاسم الناقص", code != 0 and "اسم الخاصية" in err,
      f"code={code} err={err[-300:]!r}")

# كل اسم التلوين بيعدّه builtin لازم يكون كلمة حقيقية في المترجم.
sys.path.insert(0, str(ROOT / "tools"))
import build_grammar  # noqa: E402
from core.runner.compiler import transpile  # noqa: E402

dead = []
for word in build_grammar.BUILTINS:
    probe = f"{word}(1)"
    try:
        translated = transpile(probe)
    except Exception:  # noqa: BLE001
        translated = probe
    if probe in translated:
        dead.append(word)
check("كل اسم في تلوين build_grammar بيترجم فعلًا", not dead, dead)

# الكلمات اللي اتصلحت لازم تكون معلنة كمان، عشان الإكمال والـREPL يعرفوها.
from core.runner.interactive import KEYWORDS  # noqa: E402

missing = [word for word in ("ارفع", "عالمي", "غير_محلي", "الا_لو")
           if word not in KEYWORDS]
check("كلمات الإصلاح معلنة في KEYWORDS", not missing, missing)

print()
if failures:
    print(f"{failures} فشل")
    sys.exit(1)
print("كل أشكال الكلمات نجحت")
