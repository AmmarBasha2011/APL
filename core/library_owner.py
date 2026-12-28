"""مين صاحب الخطأ: المكتبة اللي وقع جواها، ولا سطر المستخدم.

المستخدم بيقرا رسالة خطأ فيها سطره هو، ومش عارف إن اللي وقع جوه مكتبة. الوحدة دي
بتقول مين صاحب الخطأ من غير ما تغيّر رسالة الخطأ نفسها:

1. لو الإطار اللي وقع فيه الخطأ جوه مجلد مكتبة مسطّبة، فالمكتبة دي هي صاحبة
   الخطأ (زي مكتبة فيها كود بايثون بيتنادى من برنامجك).
2. لو الإطار جوه حزمة بايثون جت مع مكتبة (`requests`، `numpy`)، فالمكتبة اللي
   بتلف الحزمة دي هي المسؤولة من ناحية المستخدم.
3. غير كده الخطأ في سطر المستخدم، ومفيش حاجة تتقال.

كل حاجة بتتقرا من الواقع: المكتبات من قراءة مجلد المكتبات، والحزم من بيان كل
مكتبة (CLAIMS.md: مفيش مسار بيتركّب من اسم جاي من بره).
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path


def _frames(error):
    """مسارات الملفات اللي ظهرت في تتبّع الخطأ."""
    try:
        return [frame.filename for frame in traceback.extract_tb(error.__traceback__)
                if frame.filename]
    except Exception:  # noqa: BLE001 - تتبّع مش مقروء مش سبب لسقوط الرسالة
        return []


def installed_packages():
    """{اسم الحزمة أو الموديول: اسم المكتبة} لكل مكتبة مسطّبة.

    الحزمة بتتقرا من بيان المكتبة (`requires`)، واسم الموديول اللي بيتستورد
    بيتحوّل من اسم الحزمة على pip.
    """
    from core.libraries.registry import read_config
    from core.pipnames import IMPORT_TO_PIP, pip_requirements
    back = {package.lower(): module for module, package in IMPORT_TO_PIP.items()}
    found = {}
    try:
        from core.libraries import registry
        registry.refresh()
        folders = registry.installed_folders()
    except Exception:  # noqa: BLE001
        return {}
    for folder in folders:
        meta = read_config(folder)
        name = str(meta.get('name') or Path(folder).name)
        for requirement in pip_requirements(meta.get('requires') or []):
            package = requirement.split('[')[0].split('=')[0].split('>')[0].split('<')[0].strip()
            if not package:
                continue
            found.setdefault(package.lower().replace('-', '_'), name)
            module = back.get(package.lower())
            if module:
                found.setdefault(module.lower(), name)
    return found


def _parts(filename):
    """أجزاء مسار الملف كنص — من غير بناء مسار من قيمة جوه رسالة خطأ."""
    if not isinstance(filename, str):
        return ()
    return tuple(part for part in filename.replace('\\', '/').split('/') if part)


def owner(error):
    """(اسم المكتبة، نوع الملكية) أو (None، '')."""
    from core import importerrors
    try:
        name = importerrors.library_from_traceback(error)
    except Exception:  # noqa: BLE001
        name = None
    if name:
        return name, 'folder'
    packages = installed_packages()
    if not packages:
        return None, ''
    for filename in _frames(error):
        for part in _parts(filename):
            key = part.lower().replace('-', '_')
            if key.endswith('.py'):
                key = key[:-3]
            if key in packages:
                return packages[key], 'package'
    return None, ''


def _version_hint():
    """تحذير لما تكون شغال على بايثون غير اللي الحزم اتسطّبت له.

    حزم Python بتتسطّب لنسخة APL المدمجة. الحزم اللي فيها كود مِترجم
    (numpy، pydantic، shapely...) مش بتتحمّل على نسخة بايثون تانية، والخطأ
    بيطلع كأنه عيب في المكتبة. قبل كده المستخدم كان بيدوّر في المكان الغلط.
    """
    try:
        from core import pyenv
        host = '%d.%d' % sys.version_info[:2]
        if pyenv._frozen() or host == pyenv.DEFAULT_PYTHON or not pyenv.site_dir().is_dir():
            return ''
        return (f'\n  ملاحظة: إنت شغال على بايثون {host}، وحزم المكتبات بتتسطّب '
                f'لبايثون {pyenv.DEFAULT_PYTHON}. الحزم اللي فيها كود مِترجم مش '
                f'بتتحمّل على نسخة تانية. جرّب: {pyenv.home()}/python/bin/python3 '
                f'{Path(__file__).resolve().parents[1] / "apl.py"} شغل <ملفك>')
    except Exception:  # noqa: BLE001 - التلميح مش أهم من رسالة الخطأ نفسها
        return ''


def note(error):
    """السطر اللي بيتحط فوق رسالة الخطأ، أو '' لو الخطأ في سطر المستخدم."""
    name, _kind = owner(error)
    if not name:
        # الاستيراد ممكن يفشل من غير ما يعدّي على سطر مكتبة (استورد في برنامجك)،
        # وساعتها التلميح ده هو اللي بيوجّه المستخدم للمكان الصح.
        return _version_hint() if isinstance(error, ImportError) else ''
    text = (f'الخطأ جوه مكتبة {name}، مش في سطرك. '
            f'لو المكتبة مش شغالة صح: عمار مكتبة تحقق {name} — '
            f'ولو المحتوى اتغيّر عندك: عمار مكتبة صلّح {name}')
    if isinstance(error, ImportError):
        text += _version_hint()
    return text
