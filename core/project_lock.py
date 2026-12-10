"""قفل لكل مشروع: `apl.lock` في جذر المشروع، وأمر استعادة يثبّت نفس النسخ.

قفل الجهاز (`عمار مكتبة قفل`) بيحكي عن المكتبات اللي على الجهاز ده. القفل ده
بيحكي عن مشروع واحد: بيتكتب في جذر المشروع باسم `apl.lock` عشان يتكمّت مع
الكود ويسافر معاه، لأن مجلد البيئة `.apl/` مكتوب في `.gitignore`.

الشكل هو نفس شكل قفل الجهاز: `{اسم المكتبة: {version, source, requires}}`،
فالاستعادة بتمشي في نفس مسار التسطيب ونفس تجميع حزم Python، ومفيش صيغة تانية
يتعلمها المستخدم.

الملف بيتكتب مرتّب المفاتيح عشان الفرق بين نسختين يبان في git سطر بسطر.
"""
from __future__ import annotations

import json
from pathlib import Path

#: اسم ملف القفل في جذر المشروع.
LOCK_NAME = "apl.lock"

#: المفاتيح اللي بتتنقل من قفل الجهاز لقفل المشروع: النسخة والمصدر والاعتمادات.
KEEP = ("version", "source", "requires", "libraries")


def lock_path(root):
    """مسار `apl.lock` جوه جذر المشروع."""
    return Path(root) / LOCK_NAME


def read(path):
    """قفل المشروع كـ dict، أو {} لو مش موجود أو مش مقروء."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write(path, data):
    """يكتب القفل مرتّب، ويرجّع المسار. بيرفع OSError لو المجلد مش قابل للكتابة."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = {name: entry for name, entry in sorted((data or {}).items())
             if isinstance(entry, dict)}
    path.write_text(json.dumps(clean, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")
    return path


def entry(source_entry):
    """الجزء اللي بيتكتب في القفل من سطر مكتبة (سطر القفل أو سطر السجل)."""
    entry = {}
    for key in KEEP:
        value = source_entry.get(key)
        if value:
            entry[key] = value
    return entry


def pin(entries):
    """قفل من مجموعة سطور مكتبات: بيسيب اللي له نسخة أو مصدر ومعاه بيانات."""
    data = {}
    for name, source_entry in (entries or {}).items():
        if not isinstance(source_entry, dict):
            continue
        trimmed = entry(source_entry)
        if trimmed:
            data[name] = trimmed
    return data


def describe(data):
    """سطر لكل مكتبة: الاسم والنسخة والمصدر، للعرض في الطرفية."""
    lines = []
    for name in sorted(data):
        item = data[name] or {}
        version = item.get("version") or "أحدث نسخة"
        line = f"  {name} {version}"
        source = item.get("source")
        if source:
            line += f" — {source}"
        lines.append(line)
    return lines
