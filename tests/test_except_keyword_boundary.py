"""«استثناء» كلمة، لكن «استثناءات» متغير عادي.

الكلمة `استثناء` كانت بتتقري بـ`startswith`، فأي اسم بيبدأ بيها
(زي `استثناءات` — جمع شائع في الأمثلة والمستخدمين) كان بيتحوّل لسطر
`except` ويرمي APL-E026. الحد اللي بيفرق الكلمة عن اللي مغرّقة فيها
هو `_kw`، ودي نفس القاعدة اللي `لو`/`اطبع` ماشيين عليها.

Usage:  python tests/test_except_keyword_boundary.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.runner.transpiler import transpile_line  # noqa: E402

fails = []


def check(program, want, what):
    got = transpile_line(program)
    if got != want:
        fails.append(f"{what}: got {got!r}, want {want!r}")


# الاسم اللي كسر مثال 2934
check('استثناءات = [("ت1", "عنوان غلط", "اتصل")]',
      'استثناءات = [("ت1", "عنوان غلط", "اتصل")]',
      "a variable that starts with the keyword is a variable")
check("استثناءات = []", "استثناءات = []", "and with an empty list")
check("لو استثناءات:", "if استثناءات:", "and inside a condition")
check("استثناءات.append(1)", "استثناءات.append(1)", "and as a method call")

# الكلمة نفسها لازم تفضل شغالة
check("استثناء:", "except:", "the bare keyword still means except")
check("استثناء ValueError:", "except ValueError:", "the keyword with a type")
check("استثناء مثل خطأ:", "except Exception as _apl_caught:\n    خطأ = _apl_exception(_apl_caught)",
      "the keyword with `مثل`")
check("امسك ValueError:", "except ValueError:", "امسك keeps its meaning")

for line in fails:
    print("FAIL  " + line)
if not fails:
    print("PASS  استثناء is a keyword only as a whole word")
sys.exit(1 if fails else 0)
