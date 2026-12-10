"""رسوم ولوحات جوه الدفاتر: SVG بيتولّد من غير أي مكتبة، وبيتخزن جوه الدفتر.

الشكل بيتعمل في خلية كود عادية، وبيتحفظ في ملف الدفتر نفسه، فتصدير الدفتر
لـ HTML أو Markdown بيطلّعه من غير ما تشغّل الدفتر تاني ومن غير نت.

    اللوحة = لوحة(400, 300)
    اللوحة.خط(10, 10, 380, 280, اللون="أزرق")
    اللوحة.دائرة(200, 140, 50, التعبئة="أحمر")
    اللوحة.تسمية(200, 30, "الشكل الأول")
    اللوحة.اعرض("شكل أول")

    اعرض_صورة("لوجو.png", "اللوجو")

الإحداثيات زي الشاشة: (0، 0) فوق على الشمال، و«ص» بتزيد لتحت. الألوان
بأسماء عربية (أحمر، أزرق، أخضر...) أو أي كود لون زي "#3366cc"، و«بدون»
معناها من غير تعبئة أو من غير إطار.

الرسم بيتحفظ كـ SVG (نص، مش صورة نقطية)، فبيطلع حاد في أي مقاس وبيتشحن
جوه صفحة HTML واحدة من غير ملفات جانبية.
"""
from __future__ import annotations

import base64
import contextlib
import html
from pathlib import Path

# الصورة اللي بتتحفظ جوه الدفتر بتبقى جواه بالبايت، فالسقف هنا بيحمي ملف
# الدفتر من إنه يتضخم لدرجة إنه مايتفتحش.
MAX_IMAGE_BYTES = 2 * 1024 * 1024

_COLORS = {
    'أسود': '#000000', 'ابيض': '#ffffff', 'أبيض': '#ffffff',
    'رمادي': '#757575', 'أحمر': '#d32f2f', 'أخضر': '#2e7d32',
    'أزرق': '#1565c0', 'أصفر': '#f9a825', 'برتقالي': '#ef6c00',
    'بنفسجي': '#6a1b9a', 'بني': '#5d4037', 'وردي': '#d81b60',
    'سماوي': '#00838f', 'ذهبي': '#c8a415', 'تركواز': '#00897b',
}
_NO_FILL = {'بدون', 'مفيش', 'لا', 'none', ''}
_ALIGN = {'وسط': 'middle', 'شمال': 'start', 'يمين': 'end',
          'middle': 'middle', 'start': 'start', 'end': 'end'}

_CAPTURE: list[list[dict]] = []


class FigureError(Exception):
    """خطأ في الرسم أو الصورة نفسها."""


def _escape(value) -> str:
    return html.escape(str(value), quote=True)


def _num(value) -> str:
    number = float(value)
    if number.is_integer():
        return str(int(number))
    return f'{number:.2f}'.rstrip('0').rstrip('.')


def _size(value, name: str) -> int:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise FigureError(f'{name} لازم يكون رقم، مش {value!r}') from None
    if number <= 0:
        raise FigureError(f'{name} لازم يكون أكبر من صفر')
    return int(round(number))


def _color(value, default: str = '#333333') -> str:
    if value is None:
        return default
    text = str(value).strip()
    if text.lower() in _NO_FILL:
        return 'none'
    if text in _COLORS:
        return _COLORS[text]
    if text.startswith('#') or text.startswith('rgb(') or text.startswith('hsl('):
        return _escape(text)
    if text.isascii() and text.replace('-', '').isalpha():
        return _escape(text)
    return default


class _Canvas:
    """لوحة بتتجمع فيها الأشكال، وفي الآخر بتطلع SVG."""

    def __init__(self, العرض=480, الارتفاع=320, الخلفية='#ffffff'):
        self.العرض = _size(العرض, 'العرض')
        self.الارتفاع = _size(الارتفاع, 'الارتفاع')
        self.الخلفية = الخلفية
        self._parts: list[str] = []

    def خط(self, من_س, من_ص, إلى_س, إلى_ص, اللون='#333333', سُمك=2):
        """خط مستقيم بين نقطتين."""
        self._parts.append(
            f'<line x1="{_num(من_س)}" y1="{_num(من_ص)}" x2="{_num(إلى_س)}" y2="{_num(إلى_ص)}"'
            f' stroke="{_color(اللون)}" stroke-width="{_num(سُمك)}" stroke-linecap="round"/>')
        return self

    def مستطيل(self, س, ص, العرض, الارتفاع, اللون='#333333', التعبئة='بدون', سُمك=2):
        """مستطيل من عند (س، ص) بعرض وارتفاع."""
        self._parts.append(
            f'<rect x="{_num(س)}" y="{_num(ص)}" width="{_num(العرض)}" height="{_num(الارتفاع)}"'
            f' fill="{_color(التعبئة, "none")}" stroke="{_color(اللون)}"'
            f' stroke-width="{_num(سُمك)}"/>')
        return self

    def دائرة(self, س, ص, نصف_قطر, اللون='#333333', التعبئة='بدون', سُمك=2):
        """دائرة مركزها (س، ص)."""
        self._parts.append(
            f'<circle cx="{_num(س)}" cy="{_num(ص)}" r="{_num(نصف_قطر)}"'
            f' fill="{_color(التعبئة, "none")}" stroke="{_color(اللون)}"'
            f' stroke-width="{_num(سُمك)}"/>')
        return self

    def نقطة(self, س, ص, اللون='#333333', حجم=4):
        """نقطة مليانة، بتتنفع لرسم محاور أو بيانات."""
        self._parts.append(
            f'<circle cx="{_num(س)}" cy="{_num(ص)}" r="{_num(float(حجم) / 2)}"'
            f' fill="{_color(اللون)}" stroke="none"/>')
        return self

    def تسمية(self, س, ص, النص, الحجم=14, اللون='#222222', المحاذاة='وسط'):
        """كلمة أو رقم مكتوب على اللوحة."""
        anchor = _ALIGN.get(str(المحاذاة).strip(), 'middle')
        self._parts.append(
            f'<text x="{_num(س)}" y="{_num(ص)}" font-size="{_num(الحجم)}"'
            f' font-family="system-ui, sans-serif" fill="{_color(اللون, "#222222")}"'
            f' text-anchor="{anchor}" direction="rtl">{_escape(النص)}</text>')
        return self

    def svg(self) -> str:
        """الشكل كله كنص SVG جاهز."""
        background = _color(self.الخلفية, '#ffffff')
        parts = [f'<rect x="0" y="0" width="{self.العرض}" height="{self.الارتفاع}"'
                 f' fill="{background}"/>', *self._parts]
        return ('<svg xmlns="http://www.w3.org/2000/svg"'
                f' viewBox="0 0 {self.العرض} {self.الارتفاع}"'
                f' width="{self.العرض}" height="{self.الارتفاع}" role="img">'
                + ''.join(parts) + '</svg>')

    def اعرض(self, الاسم='') -> str:
        """يسجّل اللوحة في الخلية الحالية ويرجّع نص SVG."""
        figure = {'نوع': 'svg', 'المحتوى': self.svg(), 'الاسم': str(الاسم or '')}
        _record(figure)
        return figure['المحتوى']

    def __repr__(self) -> str:  # pragma: no cover - للقراءة بس
        return f'لوحة({self.العرض}×{self.الارتفاع}, {len(self._parts)} شكل)'


def لوحة(العرض=480, الارتفاع=320, الخلفية='#ffffff'):
    """لوحة جديدة: `اللوحة = لوحة(400, 300)`."""
    return _Canvas(العرض, الارتفاع, الخلفية)


# «رسم» اسم تاني لنفس الدالة، عشان اللي بيتكلم بالعربي يقول الاتنين.
رسم = لوحة


@contextlib.contextmanager
def capturing():
    """بيجمّع الرسوم اللي بتتعمل جوه الخلية الواحدة."""
    bucket: list[dict] = []
    _CAPTURE.append(bucket)
    try:
        yield bucket
    finally:
        _CAPTURE.pop()


def _record(figure: dict) -> dict:
    if _CAPTURE:
        _CAPTURE[-1].append(figure)
    return figure


_SIGNATURES = (
    (b'\x89PNG\r\n\x1a\n', 'image/png'),
    (b'\xff\xd8\xff', 'image/jpeg'),
    (b'GIF87a', 'image/gif'),
    (b'GIF89a', 'image/gif'),
)


def _mime(data: bytes) -> str | None:
    for magic, mime in _SIGNATURES:
        if data.startswith(magic):
            return mime
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return 'image/webp'
    head = data[:400].lstrip().lower()
    if head.startswith(b'<?xml') or head.startswith(b'<svg'):
        return 'image/svg+xml'
    return None


def اعرض_صورة(مسار, الاسم='') -> dict:
    """يحط صورة من ملف على الجهاز جوه الدفتر (بتتحفظ جواه بالبايت)."""
    text = str(مسار).strip()
    if text.startswith(('http://', 'https://')):
        raise FigureError('الصور من ملف على الجهاز بس: الدفتر بيشتغل من غير نت')
    path = Path(text)
    if not path.is_file():
        raise FigureError(f'مفيش صورة بالمسار ده: {text}')
    data = path.read_bytes()
    if not data:
        raise FigureError(f'الصورة فاضية: {text}')
    if len(data) > MAX_IMAGE_BYTES:
        raise FigureError(f'الصورة أكبر من {MAX_IMAGE_BYTES // (1024 * 1024)} ميجا: {text}')
    mime = _mime(data)
    if mime is None:
        raise FigureError(f'الملف مش صورة معروفة (png/jpeg/gif/webp/svg): {text}')
    payload = base64.b64encode(data).decode('ascii')
    return _record({'نوع': 'صورة', 'المحتوى': f'data:{mime};base64,{payload}',
                    'الاسم': str(الاسم or path.name)})


def normalize(figure) -> dict:
    """يتأكد إن الشكل المحفوظ في الدفتر سليم قبل ما يتعرض."""
    if not isinstance(figure, dict):
        raise FigureError('الرسم المحفوظ لازم يكون قاموس فيه "نوع" و"المحتوى"')
    kind = str(figure.get('نوع') or figure.get('type') or '').strip()
    content = figure.get('المحتوى') or figure.get('content')
    if kind not in ('svg', 'صورة', 'image'):
        raise FigureError(f'نوع رسم مش معروف: {kind or "فاضي"}')
    if not isinstance(content, str) or not content.strip():
        raise FigureError('الرسم المحفوظ من غير محتوى')
    kind = 'svg' if kind == 'svg' else 'صورة'
    if kind == 'صورة' and not content.startswith('data:image/'):
        raise FigureError('الصورة المحفوظة لازم تبدأ بـ data:image/')
    return {'نوع': kind, 'المحتوى': content, 'الاسم': str(figure.get('الاسم') or '')}


def normalize_all(items) -> list[dict]:
    if not isinstance(items, (list, tuple)):
        raise FigureError('"الرسوم" لازم تكون قايمة')
    return [normalize(item) for item in items]


def data_uri(figure) -> str:
    """الشكل كـ data URI ينفع في `<img>` أو في Markdown."""
    figure = normalize(figure)
    if figure['نوع'] == 'صورة':
        return figure['المحتوى']
    payload = base64.b64encode(figure['المحتوى'].encode('utf-8')).decode('ascii')
    return 'data:image/svg+xml;base64,' + payload


def to_html(figure) -> str:
    """الشكل جوه الصفحة كـ `<figure>`."""
    figure = normalize(figure)
    name = str(figure.get('الاسم') or '')
    alt = _escape(name or 'شكل')
    caption = f'<figcaption>{_escape(name)}</figcaption>' if name else ''
    return (f'<figure class="fig"><img alt="{alt}" src="{data_uri(figure)}">'
            f'{caption}</figure>')


def to_markdown(figure) -> str:
    """الشكل في Markdown كصورة مدمجة، بيبان من غير ملفات جانبية."""
    figure = normalize(figure)
    label = str(figure.get('الاسم') or 'شكل').replace('[', '(').replace(']', ')')
    return f'![{label}]({data_uri(figure)})'
