"""مكتبة معطوبة ما بتتحسبش غلطة في برنامج المستخدم.

مكتبة مسطّبة وملفها فيه غلطة صياغة في بايثون (أو بيرمي وهو بيتحمّل) كانت
بتوقع الاستيراد بتاع المحوّل، فالمستخدم بيشوف:

    APL-SyntaxError: /path/p.apl:1:12
    [APL-E026] خطأ في الصياغة ...
    اطبع "برنامج المستخدم"
               ^

برنامج سليم، ومؤشّر غلط على سطره الأول. البطاقة دي بتقول: العيب في المكتبة،
فلازم يبان إنه عيب في المكتبة، والبرنامج يكمل من غيرها.

Usage:  python tests/test_broken_library.py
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


def library(home, folder, name, word, body):
    """مكتبة مسطّبة: مجلد باسم المكتبة، ومانيفست، وملف كلمات بمحتوى معطوب."""
    target = home / folder
    target.mkdir(parents=True)
    (target / "apl-library.json").write_text(json.dumps({
        "name": name, "version": "1.0.0", "entry": f"{name}_funcs.py",
        "title": f"مكتبة {name}", "words": {word: "print"},
    }, ensure_ascii=False), encoding="utf-8")
    (target / f"{name}_funcs.py").write_text(body, encoding="utf-8")
    return target


def good(home, folder="goodlib", name="goodlib", word="اتكلم"):
    target = home / folder
    target.mkdir(parents=True)
    (target / "apl-library.json").write_text(json.dumps({
        "name": name, "version": "1.0.0", "entry": f"{name}_funcs.py",
        "title": f"مكتبة {name}", "words": {word: "print"},
    }, ensure_ascii=False), encoding="utf-8")
    upper = name.upper()
    (target / f"{name}_funcs.py").write_text(
        f'{upper}_FUNCS = {{"{word}": "print"}}\n'
        f'{upper}_PATTERN = r"(?<!\\w){word}\\s*\\("\n', encoding="utf-8")
    return target


base = Path(tempfile.mkdtemp(prefix="apl-brokenlib-"))


def run(libs, program):
    env = dict(os.environ, APL_LIBRARIES=str(libs), APL_HOME=str(base / "home"),
               PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PATH="/usr/bin:/bin")
    result = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(program)],
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace", env=env, timeout=180)
    return result.returncode, result.stdout, result.stderr


program = base / "p.apl"
program.write_text('اطبع "برنامج المستخدم"\n', encoding="utf-8")

# 1. غلطة صياغة في بايثون جوه ملف المكتبة: البرنامج السليم بيكمل، والتحذير
#    بيقول اسم المكتبة، ومفيش خطأ منسوب لسطر المستخدم.
syntax = base / "syntax"
syntax.mkdir()
good(syntax)
library(syntax, "brokenlib", "brokenlib", "اكتبملف", "def broken(:\n    pass\n")
code, out, err = run(syntax, program)
check("برنامج سليم بيكمل رغم مكتبة ملفها فيه غلطة صياغة", code == 0, (out + err)[-500:])
check("البرنامج طبع ناتجه", "برنامج المستخدم" in out, out[-300:])
check("التحذير بيسمّي المكتبة المعطوبة", "brokenlib" in err, err[-400:])
check("التحذير بيقول إنه مش خطأ في البرنامج", "مش خطأ في برنامجك" in err, err[-400:])
check("مفيش APL-SyntaxError على سطر المستخدم",
      "APL-SyntaxError" not in out + err and "APL-E026" not in out + err, (out + err)[-500:])
check("مفيش مؤشّر على ملف المستخدم", "p.apl:1" not in out + err, (out + err)[-500:])

# 2. المكتبة السليمة اللي جنبها بتفضل شغالة بكلمتها.
mixed = base / "mixed"
mixed.mkdir()
good(mixed)
library(mixed, "boomlib", "boomlib", "احسبلي", 'raise RuntimeError("جدول ناقص")\n')
uses = base / "uses.apl"
uses.write_text('اتكلم("تمام")\n', encoding="utf-8")
code, out, err = run(mixed, uses)
check("المكتبة السليمة شغالة جنب مكتبة بتقع وهي بتتحمّل", code == 0 and "تمام" in out, out[-400:])
check("التحذير بيقول سبب الوقوع", "RuntimeError" in err and "boomlib" in err, err[-400:])

# 3. التحذير مرة واحدة لكل مكتبة، مهما اتحمّلت من أكتر من طريق (تمريرة
#    المفردات وخريطة المكتبات بيحاولوا الاتنين). برنامج جديد، لأن البرنامج
#    اللي اتشغل قبل كده بيتقرا من الكاش ومابيعديش على تمريرة المكتبات.
fresh = base / "p2.apl"
fresh.write_text('اطبع "برنامج تاني"\n', encoding="utf-8")
code, out, err = run(syntax, fresh)
check("التحذير بيتطبع مرة واحدة", err.count("مش قادرة تتحمّل") == 1, err[-500:])

# 4. مكتبة ملفها مش موجود: نفس المعاملة — تتخطى، وتتحذّر، والبرنامج يكمل.
#    (قبل كده كانت بتتخطى في صمت، والمستخدم ما كانش يعرف إن مكتبة عنده مكسورة.)
missing = base / "missing"
missing.mkdir()
good(missing)
folder = missing / "lostlib"
folder.mkdir()
(folder / "apl-library.json").write_text(json.dumps({
    "name": "lostlib", "version": "1.0.0", "entry": "gone_funcs.py",
    "title": "مكتبة ضايعة", "words": {"ضايع": "print"},
}, ensure_ascii=False), encoding="utf-8")
code, out, err = run(missing, program)
check("مكتبة ملفها مش موجود ما بتوقفش البرنامج", code == 0 and "برنامج المستخدم" in out,
      (out + err)[-400:])
check("مكتبة ملفها مش موجود بيتحذّر منها", "lostlib" in err, err[-400:])

# 5. مكتبة حزمتها مش مسطّبة لسه بتاخد رسالتها المفصّلة، مش التحذير العام:
#    ده اللي tests/test_import_errors.py بيحرسه، والفحص ده بيثبت إن الاستثناء
#    ده ما اتغطّاش بالتحذير الجديد.
deps = base / "deps"
deps.mkdir()
folder = deps / "brokendep"
folder.mkdir()
(folder / "apl-library.json").write_text(json.dumps({
    "name": "brokendep", "version": "1.0.0", "entry": "brokendep_funcs.py",
    "title": "مكتبة بلا حزمة", "words": {"بوست_نظيف": "x.y"},
}, ensure_ascii=False), encoding="utf-8")
(folder / "brokendep_funcs.py").write_text(
    'import nosuchmodule_xyz\nBROKENDEP_FUNCS = {"بوست_نظيف": "x.y"}\n', encoding="utf-8")
code, out, err = run(deps, program)
check("مكتبة حزمتها ناقصة لسه بتوقف بـModuleNotFoundError",
      code != 0 and "nosuchmodule_xyz" in out + err, (out + err)[-500:])

if failures:
    print("\n%d فشل" % failures)
    raise SystemExit(1)
print("\nكله نجح")
