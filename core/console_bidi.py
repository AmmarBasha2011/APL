"""Arabic in consoles that can't do it: shaping and right-to-left order.

The Windows console (conhost and Windows Terminal) draws text left to right,
one code point at a time. Arabic comes out reversed and with every letter in
its isolated form. This module does the two jobs a console won't:

* shaping: pick the initial, medial, final or isolated form of each letter (and
  the lam-alef ligature), using the presentation forms Unicode already lists;
* ordering: lay each line out in visual order, so that a plain left-to-right
  console shows it the right way round. Latin words and numbers inside Arabic
  text keep their own order.

It is applied only to a Windows console. Files, pipes, the browser Terminal app
and other platforms get the normal logical text untouched. APL_BIDI=0 turns it
off, APL_BIDI=1 forces it on (for testing).
"""
import os
import re
import sys
import unicodedata

_FORMS = {}  # base letter -> {'isolated','initial','medial','final'}


def _build():
    for code in range(0xFE70, 0xFF00):
        decomposition = unicodedata.decomposition(chr(code))
        match = re.match(r"<(isolated|initial|medial|final)> ([0-9A-F]{4})$", decomposition)
        if match:
            base = chr(int(match.group(2), 16))
            _FORMS.setdefault(base, {})[match.group(1)] = chr(code)


_build()
_LAM = "\u0644"
_ALEFS = {"\u0622": "\uFEF5", "\u0623": "\uFEF7", "\u0625": "\uFEF9", "\u0627": "\uFEFB"}
_ALEF_FINAL = {"\uFEF5": "\uFEF6", "\uFEF7": "\uFEF8", "\uFEF9": "\uFEFA", "\uFEFB": "\uFEFC"}
_MIRROR = str.maketrans("()[]{}<>", ")(][}{><")
_CONTROLS = re.compile("[\u202A-\u202E\u2066-\u2069\u200E\u200F\u061C]")
_ANSI = re.compile(r"(\x1b\[[0-9;?]*[A-Za-z])")


def _is_mark(ch):
    return unicodedata.category(ch) == "Mn"


def shape(text):
    """Replace Arabic letters by their joined forms. Order stays logical."""
    chars = list(text)
    out = []
    n = len(chars)

    def prev_letter(i):
        i -= 1
        while i >= 0 and _is_mark(chars[i]):
            i -= 1
        return chars[i] if i >= 0 else ""

    def next_letter(i):
        i += 1
        while i < n and _is_mark(chars[i]):
            i += 1
        return i if i < n else -1

    i = 0
    while i < n:
        ch = chars[i]
        forms = _FORMS.get(ch)
        if forms is None and ch != _LAM:
            out.append(ch)
            i += 1
            continue
        prev = prev_letter(i)
        pf = _FORMS.get(prev)
        prev_joins = bool(pf and ("initial" in pf or "medial" in pf))
        j = next_letter(i)
        if ch == _LAM and j != -1 and chars[j] in _ALEFS:
            ligature = _ALEFS[chars[j]]
            out.append(_ALEF_FINAL[ligature] if prev_joins else ligature)
            out.extend(c for c in chars[i + 1:j] if _is_mark(c))
            i = j + 1
            continue
        if forms is None:
            out.append(ch)
            i += 1
            continue
        nf = _FORMS.get(chars[j]) if j != -1 else None
        next_joins = nf is not None and "isolated" in nf and ("final" in nf)
        dual = "initial" in forms
        if prev_joins and next_joins and dual and "medial" in forms:
            form = "medial"
        elif prev_joins and "final" in forms:
            form = "final"
        elif next_joins and dual:
            form = "initial"
        else:
            form = "isolated"
        out.append(forms.get(form) or forms.get("isolated") or ch)
        i += 1
    return "".join(out)


def _kind(ch):
    cls = unicodedata.bidirectional(ch)
    if cls in ("R", "AL"):
        return "R"
    if cls == "L":
        return "L"
    if cls in ("EN", "AN"):
        return "N"
    return "X"  # neutral, mark or anything else


def visual(line):
    """One line in visual order, for a console that only draws left to right."""
    line = _CONTROLS.sub("", line)
    if not any(_kind(c) == "R" for c in line):
        return line
    shaped = shape(line)
    # Clusters: a base character stays with the marks that follow it.
    clusters = []
    for ch in shaped:
        if _is_mark(ch) and clusters:
            clusters[-1] += ch
        else:
            clusters.append(ch)
    kinds = [_kind(c[0]) for c in clusters]
    # The first strong letter sets the paragraph direction.
    base = 0
    for k in kinds:
        if k == "R":
            base = 1
            break
        if k == "L":
            break
    level = []
    for k in kinds:
        if k == "R":
            level.append(1)
        elif k == "L":
            level.append(2 if base else 0)
        elif k == "N":
            level.append(2 if base else 0)
        else:
            level.append(None)
    # A neutral between two runs of the same level takes it; otherwise the base.
    count = len(level)
    for i in range(count):
        if level[i] is None:
            a = i - 1
            while a >= 0 and level[a] is None:
                a -= 1
            b = i + 1
            while b < count and level[b] is None:
                b += 1
            left = level[a] if a >= 0 else base
            right = level[b] if b < count else base
            level[i] = left if left == right else base
    top = max(level)
    low_odd = 1 if any(v % 2 for v in level) else None
    if low_odd is not None:
        for target in range(top, low_odd - 1, -1):
            i = 0
            while i < count:
                if level[i] >= target:
                    j = i
                    while j < count and level[j] >= target:
                        j += 1
                    clusters[i:j] = clusters[i:j][::-1]
                    level[i:j] = level[i:j][::-1]
                    i = j
                else:
                    i += 1
    # Brackets flip when they sit in a right-to-left run.
    result = []
    for cluster, lv in zip(clusters, level):
        result.append(cluster.translate(_MIRROR) if lv % 2 else cluster)
    return "".join(result)


def convert(text):
    """Visual text for a whole write: line by line, ANSI colour codes kept."""
    pieces = []
    for line in text.split("\n"):
        parts = _ANSI.split(line)
        if len(parts) == 1:
            pieces.append(visual(line))
        else:
            pieces.append("".join(p if _ANSI.fullmatch(p) else visual(p) for p in parts))
    return "\n".join(pieces)


class Stream:
    """Wraps a text stream: buffers up to the line end, then writes visual text."""

    def __init__(self, inner):
        self._inner = inner
        self._pending = ""

    def write(self, text):
        self._pending += text
        if "\n" in self._pending:
            head, _, tail = self._pending.rpartition("\n")
            self._inner.write(convert(head) + "\n")
            self._pending = tail
        return len(text)

    def flush(self):
        if self._pending:
            self._inner.write(convert(self._pending))
            self._pending = ""
        self._inner.flush()

    def __getattr__(self, name):
        return getattr(self._inner, name)


def _width(text):
    """Columns a drawn string takes: combining marks take none."""
    return sum(0 if _is_mark(c) else 1 for c in text)


def read_line(prompt="", getch=None, out=None):
    """Read one line and echo it in visual order.

    A Windows console draws what you type one code point at a time, left to
    right, so typed Arabic shows reversed and unjoined (`عمار` appears as
    `رامع`), whatever we do to the output. This keeps the typed text in
    logical order and redraws the line, shaped and reordered, after every key.
    Supports typing, Backspace, Enter, Up/Down history of this session,
    Ctrl+C (KeyboardInterrupt) and Ctrl+D / Ctrl+Z on an empty line (EOFError).
    Left/Right/Home/End/Delete are ignored: edits happen at the end of the line.
    """
    if getch is None:
        import msvcrt
        getch = msvcrt.getwch
    if out is None:
        out = sys.stdout
        out = getattr(out, "_inner", out)
    buffer = []
    drawn = 0
    head = visual(prompt) if prompt else ""
    history = _HISTORY
    position = len(history)

    def draw():
        nonlocal drawn
        text = visual("".join(buffer))
        width = _width(text)
        pad = max(0, drawn - width)
        out.write("\r" + head + text + " " * pad + "\b" * pad)
        out.flush()
        drawn = width

    out.write(head)
    out.flush()
    while True:
        key = getch()
        if key in ("\r", "\n"):
            out.write("\n")
            out.flush()
            line = "".join(buffer)
            if line.strip() and (not history or history[-1] != line):
                history.append(line)
            return line
        if key == "\x03":
            out.write("\n")
            out.flush()
            raise KeyboardInterrupt
        if key in ("\x04", "\x1a"):
            if not buffer:
                out.write("\n")
                out.flush()
                raise EOFError
            continue
        if key in ("\x08", "\x7f"):
            if buffer:
                buffer.pop()
                draw()
            continue
        if key in ("\x00", "\xe0"):
            code = getch()
            if code in ("H", "P") and history:
                position = max(0, position - 1) if code == "H" else min(len(history), position + 1)
                buffer[:] = list(history[position]) if position < len(history) else []
                draw()
            continue
        if key == "\t":
            if COMPLETER is not None:
                options = COMPLETER("".join(buffer))
                if options:
                    best = _common_prefix(options)
                    if len(best) > len(buffer):
                        buffer[:] = list(best)
                        draw()
                    elif len(options) > 1:
                        out.write("\n" + visual("  ".join(o.rsplit(" ", 1)[-1] for o in options)) + "\n")
                        drawn = 0
                        out.write(head)
                        draw()
            continue
        if key == "\x1b":
            buffer.clear()
            draw()
            continue
        if key >= " ":
            buffer.append(key)
            draw()


_HISTORY = []
COMPLETER = None  # optional: COMPLETER(text) -> list of full-line candidates (Tab)


def _common_prefix(items):
    first, last = min(items), max(items)
    n = 0
    while n < len(first) and n < len(last) and first[n] == last[n]:
        n += 1
    return first[:n]


def _input(prompt=""):
    """Replacement for input() on a Windows console."""
    try:
        return read_line(str(prompt))
    except (ImportError, OSError):
        return _real_input(prompt)


_real_input = input


def wanted(stream):
    setting = os.environ.get("APL_BIDI", "")
    if setting == "0":
        return False
    if setting == "1":
        return True
    try:
        return sys.platform == "win32" and stream.isatty()
    except (AttributeError, ValueError):
        return False


def install():
    """Wrap stdout and stderr when they are a Windows console."""
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name)
        if isinstance(stream, Stream) or not wanted(stream):
            continue
        setattr(sys, name, Stream(stream))
    _install_input()


def _install_input():
    """Typed Arabic needs the same care as printed Arabic (see read_line)."""
    import builtins
    if builtins.input is _input or os.environ.get("APL_BIDI_INPUT") == "0":
        return
    try:
        tty = sys.stdin.isatty()
        import msvcrt  # noqa: F401  (Windows only)
    except (ImportError, AttributeError, ValueError, OSError):
        return
    if tty and wanted(sys.stdout):
        builtins.input = _input


# --- الأرقام الهندية في الخرج -------------------------------------------------
# الكود بيتكتب بأرقام هندية (٢+٢)، والخرج بيرجع لاتيني. APL_DIGITS=ar بيخلي
# الخرج هو كمان بالأرقام الهندية. الافتراضي ما بيتغيرش، والأخطاء (stderr)
# بتفضل لاتينية عشان رقم السطر يفضل زي ما هو في أي أداة أو بحث.

_DIGIT_TABLE = str.maketrans("0123456789", "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")
_DIGITS_ON = {"ar", "arabic", "عربي", "عربية", "هندي", "هندية", "1", "on", "true", "yes"}


def digits_requested():
    """هل المستخدم طلب أرقام هندية في الخرج؟"""
    return os.environ.get("APL_DIGITS", "").strip().lower() in _DIGITS_ON


def to_arabic_digits(text):
    """بيحوّل 0-9 لـ ٠-٩، وأي حاجة تانية زي ما هي."""
    return text.translate(_DIGIT_TABLE)


class _DigitsWriter:
    """غلاف على stdout بيحوّل الأرقام وقت الكتابة نفسها."""

    def __init__(self, stream):
        self._stream = stream

    def write(self, text):
        return self._stream.write(to_arabic_digits(text))

    def writelines(self, lines):
        for line in lines:
            self.write(line)

    def __getattr__(self, name):
        return getattr(self._stream, name)


def install_digits():
    """لو APL_DIGITS=ar، خرج البرنامج بيتكتب بأرقام هندية. بيرجع True لو اتظبط."""
    if not digits_requested():
        return False
    if not isinstance(sys.stdout, _DigitsWriter):
        sys.stdout = _DigitsWriter(sys.stdout)
    return True
