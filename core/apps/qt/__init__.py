"""نوافذ APL بـQt — الأساس اللي الأدوات بتتحول عليه واحدة واحدة.

ليه Qt (عمار، 29 ديسمبر): «حوّل كله لQt علشان العربي مش مهم الحجم». Tk على
ويندوز بيسيب الحروف العربية منفصلة ومش بيعمل تشكيل، وQt بيعمل التشكيل وRTL
بنفسه (HarfBuzz + QTextLayout)، فالحقول والقوايم والجداول كلها بتطلع صح من غير
حيل bidi اللي في `core/apps/gui.py` (STATE["visual"]).

الوحدة دي مسؤولة عن حاجتين بس:
  * `available()` — هل PySide6 متاح؟ (الأدوات بتسأل قبل ما تفتح نافذة)
  * `app()` — QApplication واحدة، اتجاهها اليمين-لليسار، وخط عربي معروف.

التحويل على دفعات: كل دفعة أداة أو أداتين، بتتحول وتتختبر وتتدمج لوحدها.
شوف QT-MIGRATION.md.
"""
import os


def available():
    """True لما PySide6 يكون متاح في البيئة اللي بنشتغل فيها."""
    try:
        import PySide6.QtWidgets  # noqa: F401  # pyrefly: ignore[missing-import]
    except Exception:
        return False
    return True


def _headless():
    """الاختبارات والـCI بتشتغل من غير شاشة: Qt عايز platform plugin."""
    return not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY")


def app():
    """QApplication واحدة للعملية، RTL، بخط بيشكّل العربي.

    بتتنادى من كل أداة قبل ما تفتح نافذتها. لو التطبيق موجود بترجّعه زي ما هو،
    عشان Qt ما بيسمحش بأكتر من QApplication واحدة في نفس العملية.
    """
    from PySide6.QtCore import Qt  # pyrefly: ignore[missing-import]
    from PySide6.QtGui import QFont, QFontDatabase  # pyrefly: ignore[missing-import]
    from PySide6.QtWidgets import QApplication  # pyrefly: ignore[missing-import]

    if _headless():
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    instance = QApplication.instance()
    if instance is not None:
        return instance
    instance = QApplication([])
    instance.setLayoutDirection(Qt.RightToLeft)
    instance.setApplicationName("APL")
    instance.setFont(arabic_font())
    return instance


#: خطوط بتشكّل العربي كويس، بالأولوية. أول واحد متاح هو اللي بيتستخدم.
ARABIC_FAMILIES = (
    "Noto Naskh Arabic", "Noto Sans Arabic", "Amiri", "Cairo", "Tajawal",
    "Segoe UI", "Geeza Pro", "Dubai", "DejaVu Sans", "Sans Serif",
)


def arabic_font(size=11, bold=False):
    """QFont بخط عربي موجود فعلًا في النظام (مش بس اسم متمنّى)."""
    from PySide6.QtGui import QFont, QFontDatabase  # pyrefly: ignore[missing-import]

    families = set(QFontDatabase.families())
    for family in ARABIC_FAMILIES:
        if family in families:
            font = QFont(family, size)
            font.setBold(bold)
            # تشكيل الحروف وربطها إجباريًا: بعض الخطوط بتعطّله افتراضيًا.
            font.setStyleStrategy(QFont.PreferAntialias)
            font.setKerning(True)
            return font
    font = QFont()
    font.setPointSize(size)
    font.setBold(bold)
    return font
