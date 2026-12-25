"""مسارات آمنة لخط الأنابيب: عضو من ملفات حزمة مابيخرجش بره الجذر.

`md.distribution(dist).files` بترجّع أسماء الملفات زي ما الحزمة كتبتها، وده
مدخل من بره: حزمة بتكتب `../../.ssh/id_rsa` في قايمتها بتخلّي `join` يطلع بره
مجلد التسطيب. الحل مش تنضيف الاسم — الحل إن المسار النهائي يتأكد إنه جوه
الجذر، ولو لأ مابيتقراش خالص.
"""
from __future__ import annotations

import re
from pathlib import Path

IDENTIFIER = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]*$')


def under(root, member):
    """(المسار، '') لو جوه الجذر، أو (None، السبب) لو طلع بره."""
    base = Path(root).resolve()
    try:
        target = (base / str(member)).resolve()
    except (OSError, ValueError) as error:
        return None, f'مسار مش مفهوم: {error}'
    try:
        target.relative_to(base)
    except ValueError:
        return None, f'المسار بيخرج بره {base}: {member}'
    return target, ''


def identifier(name):
    """اسم يصلح يبقى اسم ملف: حروف وأرقام ونقطة وشحطة، ومش نقط."""
    value = str(name or '')
    if value in ('', '.', '..'):
        return False
    return bool(IDENTIFIER.match(value))
