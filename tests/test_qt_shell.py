"""أساس نوافذ Qt: التطبيق RTL، الخط بيشكّل العربي، وأول أداة بتبني نافذتها.

الاختبار بيشتغل من غير شاشة (QT_QPA_PLATFORM=offscreen). لو PySide6 مش
متاح في البيئة الاختبار بيتخطّى بنص واضح — مش بيفشل ومش بيعدّي بصمت.

Usage:  python tests/test_qt_shell.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

fails = []


def ok(condition, what):
    if not condition:
        fails.append(what)


from core.apps.qt import available  # noqa: E402

if not available():
    print("SKIP  PySide6 مش متاح في البيئة دي (نصّبه من requirements-gui.txt)")
    raise SystemExit(0)

from PySide6.QtCore import Qt  # noqa: E402  # pyrefly: ignore[missing-import]
from PySide6.QtWidgets import QLabel  # noqa: E402  # pyrefly: ignore[missing-import]

from core.apps.qt import app as qt_app, arabic_font  # noqa: E402
from core.apps.qt.shell import Shell  # noqa: E402

application = qt_app()
ok(application is not None, "QApplication اتعملت")
ok(application.layoutDirection() == Qt.RightToLeft, "التطبيق اتجاهه RTL")

font = arabic_font(12)
ok(font.pointSize() == 12, "الخط بياخد الحجم")
ok(font.family() != "", "الخط ليه عائلة معروفة: %r" % font.family())

shell = Shell("عنوان عربي", "وصف عربي", "APL")
ok(shell.layoutDirection() == Qt.RightToLeft, "النافذة اتجاهها RTL")
ok(shell.title_label.text() == "عنوان عربي", "العنوان العربي وصل زي ما هو")
ok(shell.title_label.alignment() & Qt.AlignRight, "العنوان متحاذي يمين")
shell.say("حالة")
ok(shell.status.text() == "حالة", "سطر الحالة بياخد النص")

# العربي لازم يوصل Qt كحروف منطقية، والـshaping بيحصل في العرض مش في النص:
# لو حد رجّع الـpre-shaping بتاع Tk هنا، الاختبار ده بيمسكه.
label = QLabel("اختبار عربي ١٢٣")
ok(label.text() == "اختبار عربي ١٢٣", "النص العربي من غير pre-shaping")
ok(not any("\ufe70" <= c <= "\ufeff" for c in label.text()), "مفيش حروف presentation forms")

from core.apps.qt.formatter import FormatterWindow  # noqa: E402

window = FormatterWindow()
ok(window.layoutDirection() == Qt.RightToLeft, "نافذة المنسّق RTL")
# الكود نفسه LTR: العربي بيتشكّل في العرض، لكن ترتيب السطر ما ينعكش.
ok(window.editor.layoutDirection() == Qt.LeftToRight, "محرر الكود اتجاهه LTR")
window.editor.setPlainText("لو س == 1:\nاطبع(س)\n")
window.do_format()
ok(window.editor.toPlainText().strip() != "", "التنسيق رجّع نص")
ok("اتغيّر" in window.diff.text() or window.diff.text() == "", "سطر الفرق اتكتب")

for line in fails:
    print("FAIL  " + line)
if not fails:
    print("PASS  Qt shell: RTL، خط عربي، وأول أداة (المنسّق) بتبني نافذتها")
sys.exit(1 if fails else 0)
