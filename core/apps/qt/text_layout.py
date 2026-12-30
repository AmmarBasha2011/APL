"""تقطيع السطر لمقاطع حسب الكتابة، ورسمها بترتيب منطقي من الشمال لليمين.

المشكلة اللي الملف ده بيحلها: Qt بيحدد اتجاه الفقرة من أول حرف قوي، وبيتعامل مع
الأقواس كـ«محايدة» جنب العربي فبيعكسها. في الكود ده غلط: `لو جمع(1, 2) == 3:`
لازم تطلع بالقوس زي ما اتكتب، والسطر كله يتقري من الشمال لليمين.

الحل: مفيش bidi على مستوى السطر خالص. السطر بيتقسم لمقاطع:
  * مقطع عربي (حروف عربية/تشكيل) → QTextLayout باتجاه RTL، فالحروف بتتصل
    والتشكيل بيقعد في مكانه.
  * مقطع تاني (لاتيني، أرقام، أقواس، مسافات، رموز) → QTextLayout باتجاه LTR.
والمقاطع بتترص من الشمال لليمين بترتيبها المنطقي. يعني الترتيب المنطقي = الترتيب
البصري، وكل مقطع بيتعامل مع نفسه لوحده.

`line_layout()` بترجّع مواضع كل حرف (x) عشان المحرر يستخدمها في المؤشر والتحديد،
والاختبارات بتقيسها.
"""
from dataclasses import dataclass, field

from PySide6.QtCore import Qt  # pyrefly: ignore[missing-import]
from PySide6.QtGui import QTextLayout, QTextOption  # pyrefly: ignore[missing-import]

ARABIC_RANGES = (
    (0x0600, 0x06FF),  # عربي
    (0x0750, 0x077F),  # عربي تكميلي
    (0x08A0, 0x08FF),  # عربي ممتد-أ
    (0xFB50, 0xFDFF),  # presentation forms-A
    (0xFE70, 0xFEFF),  # presentation forms-B
)
TASHKEEL = set(range(0x064B, 0x0660)) | {0x0670} | set(range(0x06D6, 0x06ED))


def is_arabic(ch: str) -> bool:
    code = ord(ch)
    return any(lo <= code <= hi for lo, hi in ARABIC_RANGES)


def is_tashkeel(ch: str) -> bool:
    return ord(ch) in TASHKEEL


@dataclass
class Run:
    text: str
    start: int          # فهرس أول حرف في السطر المنطقي
    rtl: bool
    x: float = 0.0      # مكان المقطع على السطر
    width: float = 0.0
    layout: QTextLayout | None = None
    char_x: list[float] = field(default_factory=list)  # x لكل حرف داخل المقطع


def split_runs(line: str) -> list[Run]:
    """السطر → مقاطع (نص، بداية، rtl). العربي والتشكيل في مقطع واحد."""
    runs = []
    if not line:
        return runs
    current = []
    current_rtl = is_arabic(line[0]) or is_tashkeel(line[0])
    start = 0
    for i, ch in enumerate(line):
        # المسافة بتفضل جوه المقطع اللي قبلها: «ده سطر عربي» جملة واحدة بتتقري
        # من اليمين، مش تلات كلمات كل واحدة لوحدها.
        if ch in " \t":
            if current:
                current.append(ch)
                continue
        rtl = is_arabic(ch) or is_tashkeel(ch)
        if rtl != current_rtl and current:
            runs.append(Run("".join(current), start, current_rtl))
            current = []
            start = i
            current_rtl = rtl
        current.append(ch)
    if current:
        runs.append(Run("".join(current).rstrip() if runs else "".join(current), start, current_rtl))
    return [r for r in runs if r.text]


def line_layout(line: str, font) -> list[Run]:
    """مقاطع السطر بمواضعها وحروفها — الترتيب المنطقي من الشمال لليمين."""
    runs = split_runs(line)
    x = 0.0
    for run in runs:
        layout = QTextLayout(run.text, font)
        option = QTextOption()
        option.setTextDirection(Qt.RightToLeft if run.rtl else Qt.LeftToRight)
        option.setAlignment(Qt.AlignLeft)
        layout.setTextOption(option)
        layout.beginLayout()
        text_line = layout.createLine()
        text_line.setLineWidth(100000)
        layout.endLayout()
        run.layout = layout
        run.x = x
        run.width = text_line.naturalTextWidth()
        # مكان كل حرف داخل المقطع (cursorToX بيرجّع الموضع بين الحروف)
        run.char_x = [text_line.cursorToX(i)[0] for i in range(len(run.text) + 1)]
        x += run.width
    return runs


def x_of(runs: list[Run], index: int) -> float:
    """x لأي فهرس منطقي في السطر (للمؤشر والتحديد)."""
    for run in runs:
        # الفهرس على حدود مقطعين بيتبع المقطع اللي بيبدأ عنده، إلا آخر السطر.
        last = index == run.start + len(run.text) and run is runs[-1]
        if run.start <= index < run.start + len(run.text) or last:
            local = index - run.start
            if local >= len(run.char_x):
                local = len(run.char_x) - 1
            return run.x + run.char_x[local]
    if runs:
        last = runs[-1]
        return last.x + last.width
    return 0.0


def line_width(runs: list[Run]) -> float:
    return runs[-1].x + runs[-1].width if runs else 0.0


def draw_line(painter, runs: list[Run], y: float) -> None:
    """رسم السطر: كل مقطع في مكانه، من الشمال لليمين."""
    from PySide6.QtCore import QPointF  # pyrefly: ignore[missing-import]
    for run in runs:
        if run.layout is None:
            continue
        run.layout.draw(painter, QPointF(run.x, y))
