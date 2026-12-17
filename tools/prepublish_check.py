#!/usr/bin/env python3
"""Pre-publish check for one library folder, before its repo is created.

    python tools/prepublish_check.py path/to/apl-<name>
    python tools/prepublish_check.py path --json

Checks: apl-library.json fields, name rules (same as check_libraries), the entry
file exists and parses, it has at least one word table, no word equals a language
word, README and LICENSE exist. Reads only; never writes to the folder.
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
SUFFIXES = ("FUNCS", "CONSTANTS", "CONSTS", "METHODS", "PROPS")
REQUIRED = ("name", "version", "title", "entry", "license")


def table_words(source):
    tree = ast.parse(source)
    words = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id.endswith(SUFFIXES):
                    words += [k.value for k in node.value.keys
                              if isinstance(k, ast.Constant) and isinstance(k.value, str)]
    return words


def check(folder):
    import check_libraries as cl
    folder = Path(folder)
    errors, warnings, facts = [], [], []
    cfg_path = folder / "apl-library.json"
    if not cfg_path.is_file():
        return ["مفيش apl-library.json"], warnings, facts
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except ValueError as e:
        return [f"apl-library.json مش JSON سليم: {e}"], warnings, facts
    for key in REQUIRED:
        if not cfg.get(key):
            errors.append(f"الحقل «{key}» ناقص في apl-library.json")
    name = cfg.get("name") or ""
    for problem in cl.name_problems(name):
        errors.append(f"الاسم «{name}»: {problem}")
    if cfg.get("title") and not cl.HAS_ARABIC.search(cfg["title"]):
        warnings.append("العنوان مش عربي")
    entry = folder / str(cfg.get("entry") or "")
    if cfg.get("entry") and not entry.is_file():
        errors.append(f"ملف الكود {cfg['entry']} مش موجود")
    elif cfg.get("entry"):
        try:
            words = table_words(entry.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError) as e:
            errors.append(f"{cfg['entry']} مش بيترجم: {e}")
        else:
            if not words:
                errors.append("مفيش ولا جدول كلمات (FUNCS/CONSTS/METHODS/PROPS) في ملف الكود")
            hard, soft = cl.row_clashes(entry.read_text(encoding="utf-8"))
            if hard:
                errors.append("كلمات في الجداول بتطابق كلمات اللغة (كلمة اللغة بتكسب، فكلمة المكتبة مش هتتنفذ): "
                              + "، ".join(hard[:10]))
            if soft:
                warnings.append("دوال بعد النقطة بتطابق اسم في اللغة (راجعها): " + "، ".join(soft[:10]))
            dup = len(words) - len(set(words))
            if dup:
                warnings.append(f"{dup} كلمة مكررة في الجداول")
            facts.append(f"{len(words)} كلمة")
    for f in ("README.md", "LICENSE"):
        if not (folder / f).is_file():
            errors.append(f"{f} مش موجود")
    return errors, warnings, facts


def main(argv):
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أي طباعة عربي
    # ويوقف الأداة (بناء alpha.27 وقف كده). نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    paths = [a for a in argv if not a.startswith("--")]
    if not paths:
        print("الاستخدام: python tools/prepublish_check.py <مجلد المكتبة> [--json]")
        return 2
    errors, warnings, facts = check(paths[0])
    if "--json" in argv:
        print(json.dumps({"errors": errors, "warnings": warnings, "facts": facts}, ensure_ascii=False, indent=2))
    else:
        for x in facts: print("  " + x)
        for x in warnings: print("تحذير: " + x)
        for x in errors: print("خطأ: " + x)
        print("جاهزة للنشر" if not errors else f"{len(errors)} خطأ. مش جاهزة.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
