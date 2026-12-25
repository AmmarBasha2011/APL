#!/usr/bin/env python3
"""قاعدة CLAIMS.md كفحص ثابت: مفيش مسار بيتركّب من اسم جاي من بره.

Bearer وقف على نفس الشكل خمس مرات في ثيمة المكتبات: اسم جايب من بيان مكتبة
بيتحوّل لمسار ملف (`folder / entry`، `home / name`). الفحص ده بيمنع الشكل ده
من إنه يرجع في الوحدات اللي القاعدة بتحكمها:

  core/library_repair.py     التسطيب المكسور
  core/library_unreadable.py ليه المكتبة مش مقروءة
  core/library_update.py     التحديث
  core/library_show.py       المكتبة بتضيف إيه
  core/library_owner.py      مين صاحب الخطأ
  core/library_fingerprint.py بصمة ملفات المكتبة

حدود الفحص، واقرأها قبل ما تعتمد على أخضر:

الفحص ده **قايمة أسماء ممنوعة** (name, entry, module, library, lib, item, word,
package, filename)، فهو lint مش برهان. أخضر معناه «مفيش مسار اتبنى من اسم
إحنا عارفين إنه جاي من بره»، مش «مفيش مسار بيتبنى من قيمة خارجية». القيمة
اللي جاية بكرة اسمها frame_path أو p أو raw هتعدّي، زي ما filename عدّى
لحد ما اتضاف. لو عايز برهان، لازم الفحص يتقلب: أي Path(...) أو join(...)
وسيطه مش باراميتر للدالة ولا ثابت على مستوى الوحدة = مخالفة.

الوحدات دي بتتعامل مع أسماء جايه من بيان مكتبة ومن الكتالوج، ففيها المسار
لازم يتجاب من قراءة المجلد (`iterdir`/`glob`/`installed_folders`) والاسم
بيتطابق عليه — مش العكس.

الاستثناء بقرار مقصود ومكتوب في نفس السطر:

    target = home / name  # claims-ok: name اتطابق على قايمة المكتبات فوق

    python tools/check_claims.py             يفحص المستودع
    python tools/check_claims.py --root DIR  يفحص شجرة تانية (للاختبار)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: الوحدات اللي القاعدة بتحكمها. لو واحدة اختفت، الفحص بيفشل بدل ما يعدّي فاضي.
MODULES = (
    'core/library_repair.py',
    'core/library_unreadable.py',
    'core/library_update.py',
    'core/library_show.py',
    'core/library_owner.py',
    'core/library_fingerprint.py',
)

#: الأسماء اللي بتيجي من بره: بيان مكتبة، كتالوج، ملف مستخدم.
EXTERNAL = r'(?:name|entry|module|library|lib|item|word|package|filename)'

PATTERNS = (
    re.compile(r'\b[\w\.\[\]]+\s*/\s*' + EXTERNAL + r'\b'),          # folder / name
    re.compile(r'os\.path\.join\([^)]*' + EXTERNAL + r'\b'),         # join(root, name)
    re.compile(r'\bPath\(' + EXTERNAL + r'\)'),                       # Path(name)
    re.compile(r'\bPath\(\s*' + EXTERNAL + r'\s*\)'),                 # Path( name )
)

MARK = 'claims-ok:'
SKIP_PREFIX = ('#', '"""', "'''")


def modules(root: Path):
    """(اسم، مسار) للوحدات اللي بتتفحص، وبيقول لو واحدة مش موجودة."""
    found, missing = [], []
    for relative in MODULES:
        path = root / relative
        (found if path.is_file() else missing).append((relative, path))
    return found, missing


def scan_text(text: str, label: str):
    """(مسار، سطر، نص) لكل مخالفة في نص ملف."""
    problems = []
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith(SKIP_PREFIX) or MARK in line:
            continue
        for pattern in PATTERNS:
            if pattern.search(line):
                problems.append((label, number, stripped))
                break
    return problems


def scan(root: Path = ROOT):
    """(المخالفات، الوحدات الناقصة)."""
    found, missing = modules(root)
    problems = []
    for label, path in found:
        try:
            text = path.read_text(encoding='utf-8')
        except OSError:
            missing.append((label, path))
            continue
        problems.extend(scan_text(text, label))
    return problems, [label for label, _path in missing]


def main(argv) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    root = ROOT
    if '--root' in argv:
        root = Path(argv[argv.index('--root') + 1])
    problems, missing = scan(root)
    if missing:
        print('وحدات القاعدة مش موجودة: ' + '، '.join(missing))
        print('الوحدات دي في قايمة MODULES في tools/check_claims.py. القاعدة بتحكمها')
        print('لأنها بتاخد اسم مكتبة من بره وبتعمل منه مسار ملف — الشكل اللي اتصلّح')
        print('خمس مرات في ثيمة المكتبات. لو وحدة اتسمّت من جديد، غيّر الاسم هنا؛')
        print('متشيلهاش من القايمة عشان الفحص يعدّي.')
        print('ملحوظة: الفحص ده قايمة أسماء ممنوعة، فهو lint مش برهان — أخضر')
        print('معناه مفيش مسار اتبنى من اسم معروف إنه جاي من بره، ومش معناه')
        print('إن مفيش مسار بيتبنى من قيمة خارجية خالص.')
        print('ولو الوحدة اتشالت فعلًا: شيل سطرها من MODULES في نفس التغيير،')
        print('واكتب في رسالة الكوميت ليه القاعدة مبقتش تنطبق عليها.')
        return 1
    if not problems:
        print('مفيش مسار بيتركّب من اسم جاي من بره في %d وحدة.' % len(MODULES))
        return 0
    print('مسارات بتتركّب من اسم جاي من بره:')
    for label, number, line in problems:
        print(f'  {label}:{number}: {line}')
    print('لو الاسم اتطابق على اللي على الديسك قبل السطر ده، اكتب السبب: '
          'claims-ok: <السبب>')
    return 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
