"""منطق محرّر الاستوديو: بحث واستبدال، تبويبات، وإكمال كلمات.

الواجهة (tkinter) بتنده الدوال دي، والاختبارات بتفحصها لوحدها من غير شاشة:
البحث والاستبدال والتبويبات والإكمال كله منطق نص، مش رسم.

    من الـstudio: Ctrl+F يفتح البحث، Ctrl+H الاستبدال، Ctrl+Tab يبدّل التبويب،
    وTab جوه المحرّر بيكمّل الكلمة اللي بتكتبها.
"""
from __future__ import annotations

import re

#: أقل حرفين قبل ما نبدأ نقترح، عشان الاقتراح مايبقاش ضوضاء.
MIN_PREFIX = 2


def find_all(text, needle, match_case=False):
    """كل أماكن `needle` في `text`: [(سطر, بداية, نهاية)] بترقيم من صفر."""
    if not needle:
        return []
    flags = 0 if match_case else re.IGNORECASE
    pattern = re.compile(re.escape(needle), flags)
    found = []
    for number, line in enumerate(str(text).split("\n")):
        for match in pattern.finditer(line):
            found.append((number, match.start(), match.end()))
    return found


def replace_all(text, needle, replacement, match_case=False):
    """يستبدل كل `needle` بـ`replacement`. بيرجّع (النص الجديد، عدد الاستبدالات)."""
    if not needle:
        return str(text), 0
    flags = 0 if match_case else re.IGNORECASE
    pattern = re.compile(re.escape(needle), flags)
    new_text, count = pattern.subn(lambda _m: replacement, str(text))
    return new_text, count


def word_at(text, line, column):
    """الكلمة اللي تحت المؤشر (أو اللي قبله مباشرة)."""
    lines = str(text).split("\n")
    if not 0 <= line < len(lines):
        return ""
    current = lines[line]
    start = min(column, len(current))
    while start > 0 and (current[start - 1].isalnum() or current[start - 1] == "_"):
        start -= 1
    end = min(column, len(current))
    while end < len(current) and (current[end].isalnum() or current[end] == "_"):
        end += 1
    return current[start:end]


def complete(prefix, words, limit=20):
    """اقتراحات للكلمة اللي بتتكتب: اللي بتبدأ بيها الأول، وبعدين اللي فيها."""
    prefix = str(prefix or "").strip()
    if len(prefix) < MIN_PREFIX:
        return []
    starts, contains = [], []
    seen = set()
    for word in words:
        word = str(word)
        if not word or word in seen or word == prefix:
            continue
        seen.add(word)
        if word.startswith(prefix):
            starts.append(word)
        elif prefix in word:
            contains.append(word)
    starts.sort(key=lambda item: (len(item), item))
    contains.sort(key=lambda item: (len(item), item))
    return (starts + contains)[:limit]


class Tabs:
    """التبويبات المفتوحة: ملف لكل تبويب، وعلامة تعديل، ومكان المؤشر."""

    def __init__(self, initial_text=""):
        self.buffers = [{"path": None, "text": str(initial_text), "dirty": False}]
        self.current = 0

    # -- قراءة ---------------------------------------------------------
    def __len__(self):
        return len(self.buffers)

    def titles(self):
        """أسماء التبويبات زي ما تتعرض: اسم الملف، و* لو فيه تعديل."""
        out = []
        for buffer in self.buffers:
            name = buffer["path"].rsplit("/", 1)[-1] if buffer["path"] else "ملف جديد"
            out.append(name + (" *" if buffer["dirty"] else ""))
        return out

    def text(self):
        return self.buffers[self.current]["text"]

    def path(self):
        return self.buffers[self.current]["path"]

    def dirty(self):
        return self.buffers[self.current]["dirty"]

    def index_of(self, path):
        for position, buffer in enumerate(self.buffers):
            if buffer["path"] == path:
                return position
        return None

    # -- تعديل ---------------------------------------------------------
    def open(self, path, text):
        """يفتح ملف؛ لو مفتوح قبل كده بيروح له بدل ما يفتح نسخة تانية."""
        existing = self.index_of(path)
        if existing is not None:
            self.current = existing
            return existing
        self.buffers.append({"path": str(path), "text": str(text), "dirty": False})
        self.current = len(self.buffers) - 1
        return self.current

    def update_text(self, text):
        """يحفظ النص من غير ما يعلّم التبويب كمتعدّل (وقت تبديل التبويبات)."""
        self.buffers[self.current]["text"] = str(text)

    def set_dirty(self, dirty=True):
        self.buffers[self.current]["dirty"] = bool(dirty)

    def add(self, text=""):
        """تبويب جديد فاضي، وبيتحدد."""
        self.buffers.append({"path": None, "text": str(text), "dirty": False})
        self.current = len(self.buffers) - 1
        return self.current

    def set_text(self, text):
        self.buffers[self.current]["text"] = str(text)
        self.buffers[self.current]["dirty"] = True

    def mark_saved(self, path=None):
        target = self.buffers[self.current]
        if path is not None:
            target["path"] = str(path)
        target["dirty"] = False

    def select(self, position):
        if 0 <= position < len(self.buffers):
            self.current = position
        return self.current

    def next(self):
        self.current = (self.current + 1) % len(self.buffers)
        return self.current

    def close(self, position=None):
        """يقفل تبويب. بيرجّع False لو التبويب فيه تعديلات مش محفوظة.

        آخر تبويب مايتقفلش: بيفضل ملف جديد فاضي بدل ما المحرّر يبقى من غير
        حاجة يكتب فيها.
        """
        position = self.current if position is None else position
        if not 0 <= position < len(self.buffers):
            return True
        if self.buffers[position]["dirty"]:
            return False
        if len(self.buffers) == 1:
            self.buffers = [{"path": None, "text": "", "dirty": False}]
            self.current = 0
            return True
        del self.buffers[position]
        if self.current >= len(self.buffers):
            self.current = len(self.buffers) - 1
        return True
