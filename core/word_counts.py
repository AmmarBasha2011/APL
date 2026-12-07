"""عدّ الكلمات اللي المستخدم بيسأل عنها: محلي بالكامل.

العدّ بيتخزن في `APL_HOME/word-counts.json` على الجهاز نفسه، ومابيتبعتش لأي
مكان: مفيش شبكة هنا خالص. وكل سطر بيطبع العدّ بيقول ده صريح، عشان المستخدم
مايخافش إن استعماله بيتتبع.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from core.homedir import apl_home

#: سقف عدد الكلمات المحفوظة، عشان الملف مايكبرش من غير حدود.
LIMIT = 500

LOCAL_NOTE = 'عدّ محلي على الجهاز ده، مش بيطلع منه'


def path() -> Path:
    return Path(os.environ.get('APL_WORD_COUNTS') or (apl_home() / 'word-counts.json'))


def load() -> dict:
    try:
        data = json.loads(path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(word): int(times) for word, times in data.items()
            if isinstance(times, int) and times > 0}


def save(counts: dict) -> None:
    try:
        target = path()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(counts, ensure_ascii=False, sort_keys=True),
                          encoding='utf-8')
    except OSError:
        # مقصود: عدّ مش مهم للدرجة اللي توقف الأمر.
        pass


def bump(word: str) -> int:
    """يزوّد عدّ الكلمة ويرجّع الجديد. بيحفظ على طول."""
    word = (word or '').strip()
    if not word:
        return 0
    counts = load()
    counts[word] = counts.get(word, 0) + 1
    if len(counts) > LIMIT:
        keep = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:LIMIT]
        counts = dict(keep)
    save(counts)
    return counts[word]


def count(word: str) -> int:
    return load().get((word or '').strip(), 0)


def top(limit: int = 10) -> list:
    """أكتر الكلمات اللي اتسأل عنها: [(الكلمة، العدد)]."""
    counts = load()
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]


def times_ar(times: int) -> str:
    """صيغة عربية سليمة للعدد: مرة واحدة، مرتين، 5 مرات، 11 مرة."""
    if times == 1:
        return 'مرة واحدة'
    if times == 2:
        return 'مرتين'
    if 3 <= times <= 10:
        return f'{times} مرات'
    return f'{times} مرة'


def line(word: str, previous: int | None = None) -> str:
    """السطر اللي بيتطبع مع شرح الكلمة. بيقول إن العدّ محلي.

    `previous` هو العدّ قبل السؤال الحالي: صفر معناه إن دي أول مرة، وغير كده
    السؤال الحالي بيتحسب معاهم.
    """
    if previous is None:
        previous = max(0, count(word) - 1)
    if previous <= 0:
        return f'  أول مرة تسأل عن الكلمة دي على الجهاز ده ({LOCAL_NOTE}).'
    return f'  سألت عن الكلمة دي {times_ar(previous + 1)} على الجهاز ده ({LOCAL_NOTE}).'


def report(out=print, limit: int = 10) -> int:
    """`عمار كلمة --الأكثر`: قايمة الكلمات اللي بتسأل عنها كتير."""
    rows = top(limit)
    if not rows:
        out('مفيش عدّ لسه: أول ما تسأل عن كلمة، العدّ يبدأ.')
        out(f'  ({LOCAL_NOTE}.)')
        return 0
    out(f'أكتر كلمات بتسأل عنها ({LOCAL_NOTE}):')
    for index, (word, times) in enumerate(rows, 1):
        out(f'  {index}. {word} — {times_ar(times)}')
    return 0
