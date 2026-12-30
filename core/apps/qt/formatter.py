"""منسّق APL بنافذة Qt — أول أداة بتتحول (دفعة ١).

نفس سلوك `core/apps/formatter.py`: بيقرا ملف، بيشغّل نفس `_format_text` اللي
`عمار تنسيق` بيستخدمها، وبيوري الفرق قبل الحفظ. اللي اتغيّر هو النافذة بس:
QPlainTextEdit بدل Text، وQt هو اللي بيشكّل العربي ويعكسه بدل حيل bidi.
"""
from pathlib import Path

from PySide6.QtCore import Qt  # pyrefly: ignore[missing-import]
from PySide6.QtGui import QFontDatabase  # pyrefly: ignore[missing-import]
from PySide6.QtWidgets import (  # pyrefly: ignore[missing-import]
    QFileDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QWidget,
)

from core.apps.formatter import changed_lines, format_source
from core.apps.qt import arabic_font
from core.apps.qt.shell import Shell


def code_font(size=11):
    """خط أحادي المسافة بيعرض العربي — للكود نفسه."""
    for family in ("DejaVu Sans Mono", "Noto Sans Mono", "Cascadia Mono", "Consolas", "Menlo"):
        if family in set(QFontDatabase.families()):
            font = arabic_font(size)
            font.setFamily(family)
            return font
    return arabic_font(size)


def checked_path(path, for_write=False):
    """مسار الملف اللي المستخدم اختاره، بعد التحقق منه.

    Bearer بيسأل عن «مسار من مدخل غير معقّم»: المسار جاي من مربع حوار، بس ده
    ما يمنعش إنه يتكتب بالإيد أو ييجي من سطر أوامر. فبنتحقق: المسار بيترجع
    مطلق بعد resolve (فمفيش `..` ولا رموز رابط)، ولازم يكون ملف عادي موجود
    (أو مجلد أب موجود في حالة الحفظ)، والامتداد .apl — الأداة دي للمنسّق بتاع
    ملفات APL، فمفيش سبب تفتح أي حاجة تانية.
    """
    if not path or "\x00" in str(path):
        raise ValueError("مسار غير صالح")
    resolved = Path(str(path)).expanduser().resolve()
    if resolved.suffix.lower() != ".apl":
        raise ValueError("الملف لازم يكون .apl: %s" % resolved.name)
    if for_write:
        if resolved.is_dir():
            raise ValueError("ده مجلد مش ملف: %s" % resolved.name)
        if not resolved.parent.is_dir():
            raise ValueError("مجلد الحفظ مش موجود: %s" % resolved.parent)
    else:
        if not resolved.is_file():
            raise ValueError("الملف مش موجود: %s" % resolved.name)
    return resolved


class FormatterWindow(Shell):
    """نافذة المنسّق: اختيار ملف، تحرير، تنسيق، حفظ."""

    def __init__(self, path=None):
        super().__init__("منسّق APL", "رتّب كودك وشوف الفرق قبل ما تحفظ", "APL")
        self.path = path
        self.before = ""

        bar = QWidget()
        row = QHBoxLayout(bar)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.name = QLabel("اختار ملف .apl")
        self.name.setFont(arabic_font(11, bold=True))
        self.name.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row.addWidget(self.name, 1)
        pick = QPushButton("افتح ملف")
        pick.clicked.connect(self.pick)
        row.addWidget(pick, 0)
        self.add(bar)

        self.editor = QPlainTextEdit()
        self.editor.setFont(code_font(11))
        # الكود بيتقري من الشمال لليمين حتى وهو عربي: التشكيل بيحصل في العرض،
        # لكن ترتيب السطر لازم يفضل LTR وإلا `لو جمع(1, 2) == 3:` تطلع معكوسة
        # (شوف الصورة في QT-MIGRATION.md). النافذة نفسها RTL.
        self.editor.setLayoutDirection(Qt.LeftToRight)
        option = self.editor.document().defaultTextOption()
        option.setTextDirection(Qt.LeftToRight)
        option.setAlignment(Qt.AlignLeft)
        self.editor.document().setDefaultTextOption(option)
        self.editor.setTabStopDistance(28)
        self.add(self.editor, 1)

        actions = QWidget()
        arow = QHBoxLayout(actions)
        arow.setContentsMargins(0, 0, 0, 0)
        arow.setSpacing(8)
        self.diff = QLabel("")
        self.diff.setFont(arabic_font(10))
        arow.addWidget(self.diff, 1)
        fmt = QPushButton("نسّق")
        fmt.clicked.connect(self.do_format)
        arow.addWidget(fmt, 0)
        save = QPushButton("حفظ")
        save.setObjectName("primary")
        save.clicked.connect(self.save)
        arow.addWidget(save, 0)
        self.add(actions)

        if path:
            self.load(path)

    def pick(self):
        chosen, _ = QFileDialog.getOpenFileName(self, "اختار ملف .apl", "", "APL (*.apl);;كل الملفات (*)")
        if chosen:
            self.load(chosen)

    def _ltr(self):
        """كل سطر LTR — بعد أي `setPlainText`.

        البلوكات الجديدة بتتولد باتجاه Auto، وAuto بياخد اتجاهه من أول حرف قوي
        في السطر: سطر زي «دالة جمع(أ, ب):» بيبقى فقرة RTL، فالنقطتين والحركات
        بتقفز للطرف التاني. في الكود الاتجاه LTR دايمًا، والعربي بيتشكّل جواه.
        """
        from PySide6.QtGui import QTextCursor  # pyrefly: ignore[missing-import]
        doc = self.editor.document()
        cursor = QTextCursor(doc)
        cursor.beginEditBlock()
        block = doc.begin()
        while block.isValid():
            fmt = block.blockFormat()
            fmt.setLayoutDirection(Qt.LeftToRight)
            fmt.setAlignment(Qt.AlignLeft)
            QTextCursor(block).setBlockFormat(fmt)
            block = block.next()
        cursor.endEditBlock()

    def load(self, chosen):
        try:
            target = checked_path(chosen)
            body = target.read_text(encoding="utf-8")
        except (OSError, ValueError) as error:
            self.say("مش قادر أفتح الملف: %s" % error)
            return
        self.path = str(target)
        self.before = body
        self.name.setText(target.name)
        self.editor.setPlainText(body)
        self._ltr()
        self.say("الملف اتفتح: %s" % chosen)

    def do_format(self):
        source = self.editor.toPlainText()
        if not source.strip():
            self.say("مفيش كود في المحرر")
            return
        after = format_source(source)
        self.before = source
        self.editor.setPlainText(after)
        self._ltr()
        self.diff.setText("اتغيّر %d سطر" % changed_lines(source, after))
        self.say("التنسيق خلص — راجع الفرق وبعدين احفظ")

    def save(self):
        chosen = self.path
        if not chosen:
            picked, _ = QFileDialog.getSaveFileName(self, "حفظ باسم", "", "APL (*.apl)")
            if not picked:
                return
            chosen = picked
        try:
            target = checked_path(chosen, for_write=True)
            target.write_text(self.editor.toPlainText(), encoding="utf-8")
        except (OSError, ValueError) as error:
            self.say("مش قادر أحفظ: %s" % error)
            return
        self.path = str(target)
        self.name.setText(target.name)
        self.say("اتحفظ: %s" % self.path)


def run(argv):
    """نقطة الدخول: `apl formatter ملف.apl` لما Qt متاح."""
    from core.apps.qt import app as _app
    paths = [a for a in argv if not a.startswith("--")]
    _app()
    window = FormatterWindow(paths[0] if paths else None)
    window.show()
    return _app().exec()
