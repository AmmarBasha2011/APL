"""`عمار مكتبة جرّب <اسم>`: نداء حقيقي واحد من المكتبة، في مجلد مؤقت.

المستخدم بيسطّب مكتبة وبيبقى عايز يشوفها شغالة قبل ما يكتب برنامج. الأمر ده
بيختار كلمة من جداول المكتبة تنفع تتنادى من غير وسايط، بيبني برنامج APL صغير،
وبيشغّله في مجلد مؤقت وبمجلد مكتبات مقروء بس، فمفيش حاجة على جهاز المستخدم
بتتغير. لو مفيش كلمة تنفع، بيقول كده صريح بدل ما يخمّن.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

TIMEOUT = 60
MAX_LOOKUPS = 12


def _entry(name):
    from core.libraries import registry
    registry.refresh()
    for entry in registry.ENTRIES:
        if entry.get('name') == name or entry.get('module') == name:
            return entry
    return None


def candidates(entry):
    """كلمات المكتبة اللي ينفع تتنادى من غير وسايط، بترتيب الجداول."""
    from core import wordhelp
    tables = wordhelp.rows(entry)
    found, looked = [], 0
    for table, pairs in tables.items():
        for word, target in pairs.items():
            if looked >= MAX_LOOKUPS:
                return found
            looked += 1
            signature = wordhelp.signature_of(entry, target)
            if not signature:
                continue
            if wordhelp.example(word, signature) == word + '()':
                found.append({'word': word, 'target': target, 'table': table,
                              'signature': signature})
    return found


def constant(entry):
    """كلمة ثابتة (مش دالة) لو مفيش دالة تتنادى من غير وسايط."""
    from core import wordhelp
    for table, pairs in wordhelp.rows(entry).items():
        if not table.endswith(('CONSTS', 'CONSTANTS')):
            continue
        for word, target in pairs.items():
            return {'word': word, 'target': target, 'table': table, 'signature': ''}
    return None


def working_call(name):
    """(entry، النداء) لأول كلمة تنفع تتجرّب، أو (None، None).

    بتستخدمها `عمار حزمة-بداية` كمان، عشان البرنامج اللي بيتولّد يبقى نداء
    حقيقي مش مثال متخيّل.
    """
    entry = _entry(name)
    if entry is None:
        return None, None
    for candidate in candidates(entry):
        return entry, candidate
    return entry, constant(entry)


def program(pick):
    """برنامج APL صغير بيسأل عن القيمة بس."""
    if pick.get('signature'):
        return f'اطبع({pick["word"]}())\n'
    return f'اطبع({pick["word"]})\n'


def run(entry, pick, apl_home):
    """يشغّل البرنامج في مجلد مؤقت. بيرجع (الكود، الناتج)."""
    from core.libraries import registry
    work = Path(tempfile.mkdtemp(prefix='apl-try-'))
    script = work / 'try.apl'
    script.write_text(program(pick), encoding='utf-8')
    env = dict(os.environ)
    env.update({'APL_HOME': str(apl_home), 'HOME': str(apl_home),
                'USERPROFILE': str(apl_home), 'PYTHONUTF8': '1',
                'PYTHONIOENCODING': 'utf-8',
                'APL_LIBRARIES': str(registry.library_home())})
    done = subprocess.run([sys.executable, str(Path(__file__).resolve().parent.parent / 'apl.py'),
                           'شغل', str(script)], capture_output=True, text=True,
                          encoding='utf-8', errors='replace', env=env, cwd=str(work),
                          timeout=TIMEOUT)
    return done.returncode, (done.stdout or '') + (done.stderr or '')


def _clean(text):
    for mark in '\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f':
        text = text.replace(mark, '')
    return text


def explain(name, out=print):
    """يجرّب مكتبة واحدة. 0 لو النداء اشتغل، 1 لو لأ، 2 لو الاسم ناقص."""
    name = (name or '').strip()
    if not name:
        out('اكتب اسم مكتبة. مثال: عمار مكتبة جرّب tabulate')
        return 2
    entry, pick = working_call(name)
    if entry is None:
        out(f'المكتبة {name} مش مسطبة. سطّبها بـ: عمار مكتبة تحميل {name}')
        return 1
    if pick is None:
        out(f'مفيش كلمة في مكتبة {name} تنفع تتجرّب لوحدها: كل الدوال محتاجة وسايط.')
        out(f'  شوف كلمة بعينها: عمار كلمة <كلمة>، أو كود المكتبة: '
            f'https://github.com/AmmarBasha2011/apl-{name}')
        return 1
    call = pick['word'] + '()' if pick.get('signature') else pick['word']
    out(f'جرّبنا مكتبة {name}: «{pick["word"]}» بتنادي {pick["target"]}.')
    out(f'  البرنامج اللي اتشغّل: {program(pick).strip()}')
    home = Path(tempfile.mkdtemp(prefix='apl-try-home-'))
    code, text = run(entry, pick, home)
    text = _clean(text).strip()
    if text:
        out('  الناتج:')
        for line in text.splitlines()[:12]:
            out('    ' + line)
    if code == 0:
        out('تمام: النداء اشتغل من غير أخطاء، ومفيش حاجة اتغيرت على جهازك.')
        return 0
    out('النداء فشل. غالبًا المكتبة محتاجة حزمة Python مش مسطبة، أو الوسايط اللي '
        'بنخمّنها مش مناسبة. شوف: عمار مكتبة تحميل ' + name)
    return 1


def main(args):
    names = [item for item in args if not item.startswith('-')]
    return explain(names[0] if names else '')
