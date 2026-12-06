"""تطبيع النص العربي: بيستخدمه البحث ومطابقة أسماء المكتبات.

الحرف الواحد بيتكتب بأشكال مختلفة: «أ إ آ ا»، و«ة» بتتكتب «ه»، و«ى» بتتكتب «ي»،
والتشكيل بيتغيّر. التطبيع بيوحّدهم كلهم شكل واحد، عشان البحث يلاقي اللي المستخدم
قصده مهما كتبه، من غير ما يغيّر النص اللي بيتعرض للمستخدم.
"""
from __future__ import annotations

import re
import unicodedata

#: التشكيل والعلامات اللي بتتغيّر من كاتب للتاني.
_DIACRITICS = re.compile('[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]')
_TATWEEL = '\u0640'
#: الحروف اللي ليها أكتر من شكل وبتتكتب على مزاج الكاتب.
_FORMS = str.maketrans({
    'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا',
    'ى': 'ي', 'ئ': 'ي', 'ؤ': 'و', 'ة': 'ه',
})
#: الفاصل: أي حاجة مش حرف ولا رقم، والشرطة السفلية كمان، عشان «طلب_json» تبقى كلمتين.
_WORD = re.compile(r'[\W_]+')


def normalize(text) -> str:
    """النص بشكل واحد للمقارنة: من غير تشكيل، وحروف موحّدة، وحروف صغيرة."""
    if not text:
        return ''
    text = unicodedata.normalize('NFKC', str(text))
    text = _DIACRITICS.sub('', text).replace(_TATWEEL, '')
    text = text.translate(_FORMS)
    text = re.sub(r'\s+', ' ', text).strip()
    return text.casefold()


def tokens(text) -> list[str]:
    """كلمات النص بعد التطبيع، من غير علامات الترقيم."""
    return [word for word in _WORD.split(normalize(text)) if word]
