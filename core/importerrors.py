"""ليه مكتبة مش بتستورد: سبب بلغة مفهومة، ونسخة بايثون المطلوبة واللي عندك.

لما حزمة Python مش بتستورد، رسالة بايثون بتطلع زي `cannot import name 'Self' from
'typing'`، والمستخدم مش عارف إن السبب إن الحزمة عايزة بايثون أحدث. الوحدة دي بتقرا
مسار الخطأ، تعرف المكتبة المسؤولة، وتقول نسخة بايثون اللي المكتبة بتعلن إنها محتاجاها
ونسخة اللي شغال بيها البرنامج دلوقتي.
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from pathlib import Path


def _home():
    try:
        from core.libraries.registry import library_home
        return library_home()
    except Exception:  # noqa: BLE001
        return None


def library_from_traceback(error):
    """اسم المكتبة من مسار الملف اللي وقع فيه الخطأ، أو None."""
    home = _home()
    for frame in traceback.extract_tb(error.__traceback__):
        filename = frame.filename or ''
        if not filename:
            continue
        name = _library_of(filename, home)
        if name:
            return name
    return None


def _real(path):
    """المسار الحقيقي: ماك بيحوّل /var لـ /private/var، وويندوز بيفرّق في حالة الحروف."""
    try:
        return os.path.realpath(str(path))
    except (OSError, ValueError):
        return str(path)


def _same(first, second):
    try:
        return os.path.normcase(_real(first)) == os.path.normcase(_real(second))
    except (OSError, ValueError):
        return False


def _library_of(filename, home):
    """المكتبة اللي فيها الملف ده، من غير ما نعتمد على شكل المسار نفسه."""
    folder = Path(filename).parent
    # المكتبة المسطبة فيها apl-library.json، فالفولدر اللي فيه الملف بيقول اسمه.
    try:
        if (folder / 'apl-library.json').is_file():
            return folder.name or None
    except OSError:
        # An unreadable folder says nothing about which library this file belongs to,
        # so fall through to the path check below instead of failing the error report.
        pass
    if home is None:
        return None
    return _under(filename, home)


def _under(filename, home):
    """أول فولدر تحت مجلد المكتبات فيه الملف، باسمه الحقيقي، أو None."""
    folder = Path(filename).parent
    for _ in range(4):
        if _same(folder, home):
            return None  # الملف نفسه جوه مجلد المكتبات، مش جوه مكتبة
        if _same(folder.parent, home):
            return folder.name or None
        folder = folder.parent
    return None


def declared_python(library):
    """نسخة بايثون اللي المكتبة بتعلنها في apl-library.json، أو None."""
    home = _home()
    if home is None or not library:
        return None
    for folder in (home / library, home / (library + '_funcs')):
        try:
            meta = json.loads((folder / 'apl-library.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        value = meta.get('python')
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def running_python():
    return '%d.%d' % (sys.version_info[0], sys.version_info[1])


def explain(error):
    """سطرين عربيّين عن سبب فشل الاستيراد، أو '' لو مالوش علاقة بمكتبة مسطبة."""
    if not isinstance(error, (ImportError, ModuleNotFoundError)):
        return ''
    library = library_from_traceback(error)
    if not library:
        return ''
    required = declared_python(library)
    current = running_python()
    lines = [f'المكتبة {library} مش عارفة تستورد الحزمة اللي بتلفها.']
    if required:
        lines.append(f'المكتبة بتعلن إنها محتاجة بايثون {required}، واللي شغال دلوقتي {current}.')
    else:
        lines.append(f'بايثون اللي شغال دلوقتي {current}، والمكتبة مش معلنة نسخة معيّنة، '
                     'فالسبب غالبًا نسخة الحزمة نفسها.')
    lines.append('جرّب بايثون أحدث، أو استخدم مكتبة تانية: عمار بحث-كلمة <كلمة>.')
    return '\n'.join(lines)
