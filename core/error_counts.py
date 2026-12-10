"""عدّ الأخطاء اللي المستخدم بيقابلها: محلي بالكامل.

العدّ بيتخزن في `APL_HOME/error-counts.json` على الجهاز نفسه، ومابيتبعتش لأي
مكان: مفيش شبكة هنا خالص. وكل سطر بيطبع العدّ بيقول ده صريح، عشان المستخدم
مايخافش إن استعماله بيتتبع.

المفتاح هو كود الخطأ الثابت (`APL-E002`)، عشان العدّ يفضل مفهوم حتى لو نص
الرسالة اتغيّر.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from core.homedir import apl_home

#: سقف عدد الأكواد المحفوظة، عشان الملف مايكبرش من غير حدود.
LIMIT = 200

LOCAL_NOTE = 'عدّ محلي على الجهاز ده، مش بيطلع منه'


def path() -> Path:
    return Path(os.environ.get('APL_ERROR_COUNTS') or (apl_home() / 'error-counts.json'))


def load() -> dict:
    try:
        data = json.loads(path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(code).upper(): int(times) for code, times in data.items()
            if isinstance(times, int) and times > 0}


def save(counts: dict) -> None:
    try:
        target = path()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(counts, ensure_ascii=False, sort_keys=True),
                          encoding='utf-8')
    except OSError:
        # مقصود: عدّ مش مهم للدرجة اللي توقف البرنامج اللي وقع أصلاً.
        pass


def bump(code: str) -> int:
    """يزوّد عدّ الكود ويرجّع الجديد. بيحفظ على طول."""
    code = (code or '').strip().upper()
    if not code:
        return 0
    counts = load()
    counts[code] = counts.get(code, 0) + 1
    if len(counts) > LIMIT:
        keep = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:LIMIT]
        counts = dict(keep)
    save(counts)
    return counts[code]


def count(code: str) -> int:
    return load().get((code or '').strip().upper(), 0)


def top(limit: int = 10) -> list:
    """أكتر الأخطاء اللي قابلتك: [(الكود، العدد)]."""
    counts = load()
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]


def name_of(code: str) -> str:
    """اسم الخطأ بالعربي من جدول الشروح، وإلا نوع الخطأ، وإلا الكود نفسه."""
    from core import explain
    from core.runner import errors
    topic = errors.code_topic(code)
    if not topic:
        return code
    title = explain.TOPICS.get(topic, {}).get('name')
    return f'{title} ({topic})' if title else topic


def report(out=print, limit: int = 10) -> int:
    """`عمار شرح-خطأ --الأكثر`: الأخطاء اللي بتقابلك كتير، مرتبة بالعدد."""
    from core.word_counts import times_ar
    rows = top(limit)
    if not rows:
        out('مفيش أخطاء متسجلة لسه: أول ما برنامجك يقع، العدّ يبدأ.')
        out(f'  ({LOCAL_NOTE}.)')
        return 0
    out(f'أكتر أخطاء بتقابلك ({LOCAL_NOTE}):')
    for index, (code, times) in enumerate(rows, 1):
        out(f'  {index}. {code} — {name_of(code)} — {times_ar(times)}')
    out('')
    out(f'الشرح: عمار شرح-خطأ {rows[0][0]}، وكل الأكواد: عمار شرح-خطأ --الأكواد')
    return 0
