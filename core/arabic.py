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


#: علامات الترقيم اللي المستخدم بيكتبها بلوحة المفاتيح العربية، والبديل اللي
#: المترجم بيفهمه. الاتنين حرف واحد، فالأعمدة في رسايل الخطأ مابتتحركش.
_SEPARATORS = str.maketrans({
    '\u060c': ',',   # ، الفاصلة العربية
    '\u061b': ';',   # ؛ الفاصلة المنقوطة
})


def ascii_separators(text):
    """الفاصلة العربية والمنقوطة بيبقوا زي الإنجليزي، من غير ما نلمس النصوص.

    اللي بيكتب عمار بيكتب بالعربي، فالفاصلة اللي على الكيبورد عنده هي «،». اللي
    جوه علامات تنصيص بيتساب زي ما هو، لأن ده محتوى برنامج المستخدم مش كود.
    """
    if not text:
        return text
    out = []
    quote = None
    escaped = False
    for char in str(text):
        if escaped:
            out.append(char)
            escaped = False
            continue
        if char == '\\':
            out.append(char)
            escaped = True
            continue
        if quote:
            out.append(char)
            if char == quote:
                quote = None
            continue
        if char in ('"', "'"):
            quote = char
            out.append(char)
            continue
        out.append(char.translate(_SEPARATORS))
    return ''.join(out)
