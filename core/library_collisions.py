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

def language_target(word):
    """الاسم البايثوني اللي كلمة اللغة بتتحوّل ليه، أو '' لو مش كلمة لغة."""
    from core.runner import patterns
    for table in ("_INLINE_FUNCS", "_IO_ALIASES", "_BUILTINS", "_GLOBAL_FUNCS",
                  "_TYPE_WORDS", "TYPE_ALIASES", "_CONSTANTS", "_TYPE_NAMES"):
        values = getattr(patterns, table, None)
        if isinstance(values, dict):
            target = values.get(word)
            if isinstance(target, str) and target:
                return target.lstrip("_")
    return ""


def shadow_hint(statement, lang=None):
    """سطر واحد لما كلمة المكتبة في أول السطر تكون متغطية بكلمة اللغة.

    بيرجّع '' لو السطر مش بادي بكلمة لغة، أو مفيش مكتبة مسطّبة بتعرّف نفس
    الكلمة بشكل مختلف. الهدف إن اللي شاف «input expected at most 1 argument»
    يعرف إن النداء راح لكلمة اللغة مش لكلمة المكتبة.
    """
    from core.runner.errors import pick
    match = re.match(r"\s*([^\W\d]\w*)", statement or "")
    word = match.group(1) if match else ""
    if not word:
        return ""
    bare, _dot = language_words()
    if word not in bare:
        return ""
    lang_target = language_target(word)
    if not lang_target:
        return ""
    try:
        from core.libraries import registry
        symbols = list(registry.symbols())
    except Exception:  # noqa: BLE001 - الاقتراح بس، مش لازم يوقف عرض الخطأ
        return ""
    for symbol in symbols:
        if symbol.get("name") != word:
            continue
        target = symbol.get("target") or ""
        if not target or target == lang_target:
            continue
        library = symbol.get("library") or ""
        alternative = target if "." in target else f"{library}.{target}"
        return pick(
            f"«{word}» هنا كلمة اللغة ({lang_target})؛ مكتبة {library} بتعرّف نفس الكلمة كـ "
            f"{alternative}، فاكتبها بالاسم ده.",
            f"«{word}» here is the language word ({lang_target}); the {library} library defines "
            f"the same word as {alternative}, so write that name instead.",
            lang)
    return ""
