"""ألوان الطرفية: الخطأ أحمر، التحذير أصفر، النجاح أخضر.

اللون بيظهر في الطرفية بس. لما الخرج بيتحوّل لملف أو أنبوب (زي ما بيحصل في
الـCI أو في `عمار شغل برنامج.apl > ملف.txt`) مفيش ألوان خالص، عشان الملف
يفضل نص عادي يتقرا ويتقارن.

الإيقاف والتشغيل:

* `NO_COLOR` موجود (أي قيمة) بيمنع الألوان، زي ما المعتاد في الطرفيات،
  وهو أقوى من أي حاجة تانية.
* `APL_COLOR=0` بيمنعها، و`APL_COLOR=1` بيشغّلها حتى لو الخرج مش طرفية
  (مفيد في الاختبارات وفي الـCI اللي بيعرض لوج ملوّن).
* `TERM=dumb` بيمنعها.

على ويندوز بنشغّل الـVT processing على الكونسول قبل ما نكتب أي كود لون، ولو
مش قادر نرجّع False، فالكلام يطلع عادي بدل ما يطلع رموز غريبة.
"""
import os
import sys

#: أسماء الأنواع اللي بنستخدمها في الكود، وكل واحد له لون.
الأنواع = {
    'خطأ': '\033[31m',
    'تحذير': '\033[33m',
    'نجاح': '\033[32m',
    'معلومة': '\033[36m',
    'عنوان': '\033[1m',
}

إعادة = '\033[0m'


def _فعّل_ويندوز(stream):
    """بيشغّل تفسير أكواد الألوان في كونسول ويندوز. True لو بقى شغال."""
    if sys.platform != 'win32':
        return True
    try:
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = wintypes.DWORD()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        شغّال = mode.value | 0x0004  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
        if not kernel32.SetConsoleMode(handle, شغّال):
            return False
        return True
    except Exception:
        return False


def مدعوم(stream=None):
    """هل نكتب ألوان في الـstream ده دلوقتي؟"""
    stream = sys.stdout if stream is None else stream
    if os.environ.get('NO_COLOR'):
        # NO_COLOR أقوى من أي حاجة: المستخدم قال مفيش ألوان خلاص.
        return False
    اختيار = (os.environ.get('APL_COLOR') or '').strip()
    if اختيار == '0':
        return False
    if اختيار == '1':
        return True
    if (os.environ.get('TERM') or '').strip().lower() == 'dumb':
        return False
    try:
        if not stream.isatty():
            return False
    except Exception:
        return False
    return _فعّل_ويندوز(stream)


def لوّن(نص, نوع='معلومة', stream=None):
    """النص بلونه لو الألوان شغالة، والنص زي ما هو لو لأ."""
    نص = str(نص)
    كود = الأنواع.get(نوع)
    if not كود or not مدعوم(stream):
        return نص
    return كود + نص + إعادة


def نظيف(نص):
    """النص من غير أكواد ألوان، للمقارنة والكتابة في ملف."""
    نص = str(نص)
    for كود in الأنواع.values():
        نص = نص.replace(كود, '')
    return نص.replace(إعادة, '')
