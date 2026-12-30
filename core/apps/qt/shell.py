"""الهيكل المشترك لنوافذ Qt: نفس ألوان `gui.PAL` ونفس شكل الهيدر.

كل أداة بتتحول بتبني `Shell` واحد: هيدر فيه العنوان والوصف وشارة APL، وجسم
بنتحط فيه الأدوات، وسطر حالة في الآخر. الألوان بتتاخد من `core.apps.gui.PAL`
عشان التحويل ما يغيّرش شكل البرنامج، والفرق يبقى في النافذة نفسها مش في اللون.

الفروق المقصودة عن نسخة Tk:
  * مفيش pre-shaping ولا عكس سطور: Qt بيشكّل ويعكس بنفسه، فـ`ar()` و
    `STATE["visual"]` مش مستخدمين هنا خالص.
  * الاتجاه RTL على مستوى التطبيق والنافذة، وبيتأكد في الاختبار.
"""
from PySide6.QtCore import Qt  # pyrefly: ignore[missing-import]
from PySide6.QtGui import QColor, QPalette  # pyrefly: ignore[missing-import]
from PySide6.QtWidgets import (  # pyrefly: ignore[missing-import]
    QFrame, QHBoxLayout, QLabel, QMainWindow, QSizePolicy, QVBoxLayout, QWidget,
)

from core.apps.gui import PAL
from core.apps.qt import arabic_font


def _stylesheet():
    return """
    QMainWindow, QWidget#body { background: %(bg)s; }
    QLabel { color: %(ink)s; }
    QLabel#title { color: %(ink)s; }
    QLabel#subtitle { color: %(muted)s; }
    QLabel#badge { color: #04150e; background: %(accent)s;
                   border-radius: 10px; padding: 3px 12px; }
    QLabel#status { color: %(muted)s; }
    QFrame#card { background: %(card)s; border: 1px solid %(line)s; border-radius: 12px; }
    QPushButton { background: %(card2)s; color: %(ink)s; border: 1px solid %(line)s;
                  border-radius: 8px; padding: 6px 14px; }
    QPushButton:hover { background: %(card)s; border-color: %(accent)s; }
    QPushButton#primary { background: %(accent)s; color: #04150e; border: none; font-weight: bold; }
    QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QListWidget, QTableWidget {
        background: %(code)s; color: %(ink)s; border: 1px solid %(line)s;
        border-radius: 8px; selection-background-color: %(accent_dark)s;
    }
    QMenuBar, QMenu { background: %(panel)s; color: %(ink)s; }
    QMenu::item:selected { background: %(card2)s; }
    QScrollBar:vertical { background: %(panel)s; width: 12px; }
    QScrollBar::handle:vertical { background: %(line)s; border-radius: 6px; }
    """ % PAL


class Shell(QMainWindow):
    """نافذة APL واحدة: هيدر + جسم + سطر حالة."""

    def __init__(self, title, subtitle="", badge="APL", width=980, height=680):
        from core.apps.qt import app as _app
        _app()
        super().__init__()
        self.setWindowTitle(title)
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(width, height)
        self.setStyleSheet(_stylesheet())

        root = QWidget()
        root.setObjectName("body")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(24, 18, 24, 14)
        outer.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(10)
        column = QVBoxLayout()
        column.setSpacing(2)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("title")
        self.title_label.setFont(arabic_font(20, bold=True))
        self.title_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        column.addWidget(self.title_label)
        if subtitle:
            self.subtitle_label = QLabel(subtitle)
            self.subtitle_label.setObjectName("subtitle")
            self.subtitle_label.setFont(arabic_font(11))
            self.subtitle_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.subtitle_label.setWordWrap(True)
            column.addWidget(self.subtitle_label)
        header.addLayout(column, 1)
        mark = QLabel(badge)
        mark.setObjectName("badge")
        mark.setFont(arabic_font(10, bold=True))
        mark.setAlignment(Qt.AlignCenter)
        mark.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        header.addWidget(mark, 0, Qt.AlignTop)
        outer.addLayout(header)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color: %s;" % PAL["line"])
        outer.addWidget(line)

        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 4, 0, 0)
        self.body_layout.setSpacing(8)
        outer.addWidget(self.body, 1)

        self.status = QLabel("")
        self.status.setObjectName("status")
        self.status.setFont(arabic_font(10))
        self.status.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        outer.addWidget(self.status)

    def say(self, text):
        """سطر الحالة اللي تحت — نفس دور `Shell.say` في نسخة Tk."""
        self.status.setText(text)

    def add(self, widget, stretch=0):
        self.body_layout.addWidget(widget, stretch)
        return widget


def card():
    """إطار بحدود زي `gui.card` في نسخة Tk."""
    frame = QFrame()
    frame.setObjectName("card")
    return frame


def palette_for(widget):
    """QPalette من ألوان APL — للعناصر اللي مش بتاخد stylesheet زي القوايم."""
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(PAL["bg"]))
    pal.setColor(QPalette.Base, QColor(PAL["code"]))
    pal.setColor(QPalette.Text, QColor(PAL["ink"]))
    pal.setColor(QPalette.WindowText, QColor(PAL["ink"]))
    pal.setColor(QPalette.Highlight, QColor(PAL["accent"]))
    pal.setColor(QPalette.HighlightedText, QColor("#04150e"))
    widget.setPalette(pal)
    return pal
