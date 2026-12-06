"""كلمات المكتبة اللي اللغة نفسها واخداها.

مكتبة APL عبارة عن جدول كلمات عربية بترجم لكود بايثون. لو كلمة في الجدول هي نفسها
كلمة من كلمات اللغة (زي «ادخل» في requests)، اللغة بتكسب دايمًا وكلمة المكتبة
مابتتنفّذش أبدًا: المستخدم بيكتب `ادخل(رابط)` فبياخد input() بدل requests.post.
الأداة دي بتقرا جدول المكتبة بعد التسطيب وتقول له الكلمات دي بالاسم، بدل ما يكتشفها
بالغلط بعد ساعة.

نفس القواعد اللي في tools/check_libraries.py (الفحص اللي بيشتغل على الريبو)، لكن
هنا بتشتغل على مكتبة مسطّبة، من غير نت.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

BARE_TABLES = ("FUNCS", "CONSTANTS", "CONSTS")
DOT_TABLES = ("METHODS", "PROPS")

_LANGUAGE = None


def language_words():
    """(bare, dot): كلمات اللغة زي ما المترجم شايفها."""
    global _LANGUAGE
    if _LANGUAGE is not None:
        return _LANGUAGE
    from core.runner import patterns
    from core.runner.interactive import KEYWORDS
    dot = set(getattr(patterns, "_METHOD_ALIASES", {}) or {}) | set(
        getattr(patterns, "_ATTRIBUTE_ALIASES", {}) or {})
    bare = set(KEYWORDS) | set(getattr(patterns, "_INLINE_FUNCS", {}) or {})
    for table in ("_BUILTINS", "_TYPE_WORDS", "_GLOBAL_FUNCS"):
        bare |= set(getattr(patterns, table, {}) or {})
    bare |= set(getattr(patterns, "_LANGUAGE_LOGIC_WORDS", ()) or {})
    for table in ("TYPE_ALIASES", "_CONSTANTS", "_IO_ALIASES", "_TYPE_NAMES"):
        bare |= set(getattr(patterns, table, {}) or {})
    bare |= {"صحيح", "نص", "عشري", "منطق", "طول", "نطاق"}
    bare -= dot
    source = Path(__file__).resolve().parent / "runner" / "transpiler.py"
    try:
        text = source.read_text(encoding="utf-8")
    except OSError:
        text = ""
    word = r"([\u0600-\u06FF][\u0600-\u06FF_]*[\u0600-\u06FF])"
    for pattern in (r'_kw\(stripped, "' + word + r'"\)', r'startswith\("' + word + r'"\)',
                    r'stripped == "' + word + r'"'):
        bare |= set(re.findall(pattern, text))
    _LANGUAGE = (bare, dot)
    return _LANGUAGE


def table_words(source):
    """كلمات جداول المكتبة من نص ملفها، أو None لو مش بيتقرا."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.endswith(BARE_TABLES + DOT_TABLES):
                    out[target.id] = [k.value for k in node.value.keys
                                      if isinstance(k, ast.Constant) and isinstance(k.value, str)]
    return out


def collisions(source, words=None):
    """(ميتة، تحذير): كلمات المكتبة اللي اللغة واخداها.

    ميتة: كلمة بتتكتب لوحدها وليها نفس الكلمة في اللغة، يعني مش هتشتغل خالص.
    تحذير: كلمة بعد النقطة وليها نفس الاسم في اللغة (ممكن تتعارض وقت التشغيل).
    """
    bare, dot = words or language_words()
    rows = table_words(source)
    if rows is None:
        return [], []
    dead, warn = set(), set()
    for table, keys in rows.items():
        if table.endswith(BARE_TABLES):
            dead |= {key for key in keys if key in bare}
        else:
            warn |= {key for key in keys if key in dot}
    return sorted(dead), sorted(warn)


def report(name, source):
    """يطبع سطرين لو فيه تعارض، ويرجّع الكلمات الميتة."""
    dead, warn = collisions(source)
    if dead:
        shown = "، ".join(dead[:8]) + ("، و%d كمان" % (len(dead) - 8) if len(dead) > 8 else "")
        print(f"  تنبيه: {len(dead)} كلمة في {name} مش هتشتغل، لأن اللغة نفسها فيها نفس الكلمة: {shown}")
        print("  اللغة بتكسب دايمًا، فالنداء بيروح لكلمة اللغة. لو محتاجها: نادي الحزمة "
              "باسمها الإنجليزي بعد ما تستوردها، أو استخدم كلمة تانية من المكتبة.")
    if warn:
        shown = "، ".join(warn[:5]) + ("، و%d كمان" % (len(warn) - 5) if len(warn) > 5 else "")
        print(f"  ملاحظة: {len(warn)} اسم بعد النقطة في {name} ليه نفس الاسم في اللغة: {shown}")
    return dead
