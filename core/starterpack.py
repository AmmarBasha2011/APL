"""حزمة البداية: `عمار حزمة-بداية [مجلد]`.

مجلد واحد فيه عشرة أمثلة شغالة (من الدروس العشرة اللي في اللغة نفسها، فهي
متجرّبة) وREADME بأمر التشغيل لكل مثال. مفيش حاجة بتتنزّل: الأمثلة جاية مع
اللغة، فالتثبيت الواحد هو تثبيت APL.
"""
from __future__ import annotations

import sys
from pathlib import Path


def examples():
    """[(رقم، عنوان، كود)] من الدروس."""
    from core.runner import lessons
    return [(i, lesson["title"], lesson["code"]) for i, lesson in enumerate(lessons.LESSONS, 1)]


def write(target):
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    rows = []
    for number, title, code in examples():
        name = f"{number:02d}.apl"
        (target / name).write_text(code if code.endswith("\n") else code + "\n", encoding="utf-8")
        rows.append((name, title))
    lines = ["# حزمة البداية", "",
             "عشرة أمثلة شغالة، من الأبسط للأصعب. شغّل أي واحد بـ `عمار شغل <الملف>`.", "",
             "| الملف | الموضوع |", "|---|---|"]
    lines += [f"| `{n}` | {t} |" for n, t in rows]
    lines += ["", "بعدها: `عمار درس` للشرح، `عمار تمارين` للتدريب، `عمار مثال قائمة` لـ2000 مثال تانيين.", ""]
    (target / "README.md").write_text("\n".join(lines), encoding="utf-8")
    return [n for n, _t in rows]


def main(argv):
    folder = next((a for a in argv if not a.startswith("-")), "حزمة-بداية")
    names = write(folder)
    print(f"اتعمل {len(names)} مثال في {folder}")
    print(f"جرّب: عمار شغل {folder}/01.apl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
