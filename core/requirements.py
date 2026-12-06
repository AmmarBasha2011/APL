"""`عمار متطلبات <ملف.apl>`: المكتبات اللي البرنامج محتاجها.

لما تاخد برنامج APL من حد أو تنقله لجهاز تاني، أول حاجة تفشل هي مكتبة مش مسطبة.
الأمر ده بيقرا البرنامج، يشوف كلماته وأسطر `استورد`، ويطلع قايمة المكتبات مع أمر
تسطيب كل واحدة، وعارف مين متسطب أصلًا.

مابيشغّلش البرنامج ومابيسطّبش حاجة.
"""
from __future__ import annotations

import re
from pathlib import Path

from core import library_words

WORD = re.compile(r"[\u0600-\u06FF][\u0600-\u06FF_]*")


def strip_noise(source):
    """شيل النصوص والتعليقات: كلمة عربية جوه نص مش استخدام للمكتبة."""
    out = []
    for line in source.splitlines():
        cut = line.find('#')
        if cut >= 0:
            line = line[:cut]
        line = re.sub(r'"[^"]*"|\'[^\']*\'', ' ', line)
        out.append(line)
    return '\n'.join(out)


def imports(source):
    """أسماء المكتبات/الوحدات اللي في أسطر استورد."""
    names = []
    for line in strip_noise(source).splitlines():
        stripped = line.strip()
        if stripped.startswith('استورد'):
            names.append(stripped[len('استورد'):].strip().split()[0] if stripped[len('استورد'):].strip() else '')
        elif stripped.startswith('من ') and 'استورد' in stripped:
            before = stripped.split('استورد', 1)[0][3:].strip()
            if before:
                names.append(before.split()[0])
        elif stripped.startswith('import '):
            names.append(stripped[len('import '):].strip().split(',')[0].split()[0])
    return [name for name in names if name]


def libraries(source):
    """{اسم المكتبة: [الكلمات اللي جابتها]} من كلمات البرنامج."""
    table = library_words.table()
    found = {}
    for word in WORD.findall(strip_noise(source)):
        library = table.get(word)
        if library:
            found.setdefault(library, [])
            if word not in found[library]:
                found[library].append(word)
    return found


def report(path, out=print):
    """يطبع المتطلبات. 0 دايمًا لو الملف موجود، 2 لو مش موجود."""
    path = Path(path)
    if not path.is_file():
        out(f'مفيش ملف اسمه {path}')
        return 2
    source = path.read_text(encoding='utf-8', errors='replace')
    needed = libraries(source)
    named = [name for name in imports(source) if name]
    if not needed and not named:
        out(f'{path.name}: مفيش مكتبات مطلوبة. البرنامج بيستخدم اللغة لوحدها.')
        return 0
    out(f'{path.name}: محتاج {len(needed)} مكتبة APL' + (f' و{len(named)} استيراد' if named else ''))
    missing = []
    for library in sorted(needed):
        words = needed[library]
        state = 'متسطبة' if library_words.installed(library) else 'مش مسطبة'
        shown = '، '.join(words[:4]) + ('، و%d كمان' % (len(words) - 4) if len(words) > 4 else '')
        out(f'  {library} ({state}) — كلمات: {shown}')
        if state != 'متسطبة':
            missing.append(library)
    if named:
        out('  استيرادات في البرنامج: ' + '، '.join(named))
    if missing:
        out('')
        out('سطّبها بـ:')
        for library in missing:
            out(f'  عمار مكتبة تحميل {library}')
        out('أو مرة واحدة: عمار مكتبة تحميل ' + ' '.join(missing))
    else:
        out('')
        out('كل المكتبات المطلوبة مسطبة.')
    return 0


def main(argv):
    files = [item for item in argv if not item.startswith('-')]
    if not files:
        print('الاستخدام: عمار متطلبات <ملف.apl>')
        return 2
    return report(files[0])
