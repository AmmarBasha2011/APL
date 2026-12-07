"""The window toolkit the companion apps share (tkinter, standard library only).

Premium dark style, right-to-left layout, and Arabic that draws correctly: the
text is shaped and put in visual order by core.console_bidi before it reaches
Tk, which does neither itself on Windows and Linux. If Arabic looks wrong on
a machine, APL_BIDI=0 switches to Tk's own layout (the default on Windows and macOS, which draw Arabic themselves).
APL_GUI=0 turns the windows off, and the apps fall back to the browser/CLI.
"""
import os
import queue
import sys
import threading
import time
import unicodedata
import webbrowser

try:
    import tkinter as tk
    import tkinter.font as tkfont
except Exception:  # no Tk in this Python
    tk = None
    tkfont = None

from core import console_bidi

PAL = {
    "bg": "#06110c", "panel": "#0a1a13", "card": "#0f2a1f", "card2": "#14392a",
    "line": "#1d3d30", "ink": "#eaf6f0", "muted": "#8fb0a2", "accent": "#3ddc97",
    "accent_dark": "#0f5a3d", "warn": "#f5b942", "bad": "#ff6b6b", "code": "#050d0a",
    "blue": "#6cb6ff", "purple": "#c792ea",
}

#: Visual (pre-shaped) Arabic. macOS draws Arabic itself, so it starts off there.
#: Windows and macOS shape and reorder Arabic themselves (Windows GDI does it on
#: logical text; pre-shaping there reversed mixed Arabic/number lines twice).
STATE = {"visual": not sys.platform.startswith(("win", "darwin"))}
if os.environ.get("APL_BIDI") in ("0", "1"):
    STATE["visual"] = os.environ["APL_BIDI"] == "1"


def has_arabic(text):
    return any("\u0600" <= c <= "\u06ff" or "\u0750" <= c <= "\u077f" or "\ufb50" <= c <= "\ufeff" for c in text)


_AR_CACHE = {}


def ar(text):
    """Text ready for a Tk widget (cached: the same strings are drawn again and again)."""
    text = "" if text is None else str(text)
    key = (text, STATE["visual"])
    hit = _AR_CACHE.get(key)
    if hit is None:
        if len(_AR_CACHE) > 20000:
            _AR_CACHE.clear()
        hit = _AR_CACHE[key] = _ar(text)
    return hit


def _ar(text):
    if not has_arabic(text):
        return text
    if not STATE["visual"]:
        # The OS lays the line out. A line that opens with Latin letters would get a
        # left-to-right base and scramble the Arabic words after it: a right-to-left
        # mark (zero width) in front fixes the base direction.
        for ch in text:
            kind = unicodedata.bidirectional(ch)
            if kind in ("R", "AL"):
                break
            if kind == "L":
                return "\u200f" + text
        return text
    return "\n".join(console_bidi.visual(line) for line in text.split("\n"))


#: U+200E LEFT-TO-RIGHT MARK. Code keeps its logical order: brackets, commas and quotes stay
#: where they were typed and each Arabic word still reads right to left inside it.
LRM = "\u200e"


def ar_code(text):
    """A line of code for a Tk widget: a left-to-right base, so punctuation is not scrambled.

    Where the text is already reordered by console_bidi (STATE["visual"]) it is unchanged.
    """
    text = "" if text is None else str(text)
    if STATE["visual"] or not has_arabic(text):
        return ar(text)
    return LRM + text


def available():
    """True when a window can be opened here and the user did not turn it off."""
    if tk is None or os.environ.get("APL_GUI") == "0":
        return False
    if os.environ.get("APL_GUI") != "1" and not (sys.stdout.isatty() or sys.stdin.isatty()):
        return False  # piped or run by a script: keep the text/browser mode
    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False
    return True


# ------------------------------------------------------------------ high DPI
# On a 4K screen Windows stretches a program that does not declare itself DPI-aware,
# which looks blurry. The apps declare it, then every pixel size in the code (written
# for a 96 dpi screen) is multiplied by SCALE["s"]. Fonts are in points, so Tk scales
# them by itself. APL_SCALE=2 tries this on any machine.

SCALE = {"s": 1.0}
_SCALED_KEYS = {"padx", "pady", "ipadx", "ipady", "wraplength", "highlightthickness", "bd", "borderwidth",
                "spacing1", "spacing2", "spacing3", "insertwidth"}
_SIZED = {"frame", "canvas", "toplevel", "labelframe"}


def sc(value):
    """A pixel size written for 96 dpi, as pixels on this screen."""
    return int(round(value * SCALE["s"]))


def _scaled(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return max(1, int(round(value * SCALE["s"]))) if value else value
    if isinstance(value, (tuple, list)) and value and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value):
        return tuple(_scaled(v) for v in value)
    return value


def _install_scaling():
    if getattr(tk.Misc, "_apl_scaled", False):
        return
    tk.Misc._apl_scaled = True
    plain_options = tk.Misc._options
    plain_create = tk.Canvas._create
    plain_width, plain_height = tk.Misc.winfo_width, tk.Misc.winfo_height

    def options(self, cnf, kw=None):
        if SCALE["s"] != 1.0:
            merged = dict(tk._cnfmerge((cnf, kw)) if kw else tk._cnfmerge(cnf))
            sized = getattr(self, "widgetName", "") in _SIZED or isinstance(self, tk.Canvas)
            for key in list(merged):
                if key in _SCALED_KEYS or (sized and key in ("width", "height")):
                    merged[key] = _scaled(merged[key])
            cnf, kw = merged, None
        return plain_options(self, cnf, kw)

    def create(self, item_type, args, kw):
        if SCALE["s"] != 1.0:
            flat = tk._flatten(args)
            args = tuple(a * SCALE["s"] if isinstance(a, (int, float)) and not isinstance(a, bool) else a for a in flat)
        return plain_create(self, item_type, args, kw)

    tk.Misc._options = options
    tk.Canvas._create = create
    # Canvas code works in 96 dpi units: its width and height answer in them too.
    tk.Canvas.winfo_width = lambda self: int(plain_width(self) / SCALE["s"])
    tk.Canvas.winfo_height = lambda self: int(plain_height(self) / SCALE["s"])


def _declare_dpi_aware():
    if sys.platform != "win32":
        return
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # system DPI: steady with Tk
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass  # no DPI API here (not Windows): keep the default scaling


def _screen_scale(root):
    """Pixels per 96 dpi unit on this screen (1.0 on a normal screen)."""
    forced = os.environ.get("APL_SCALE")
    if forced:
        try:
            return max(1.0, min(4.0, float(forced)))
        except ValueError:
            pass
    if sys.platform != "win32":
        return 1.0
    dpi = 0
    try:
        import ctypes
        dpi = ctypes.windll.user32.GetDpiForSystem()
    except Exception:
        pass  # no DPI API here (not Windows): keep the default scaling
    if not dpi:
        dpi = root.winfo_fpixels("1i")
    return max(1.0, min(4.0, round(dpi / 96.0, 2)))


def open_root(title, size=(1220, 780)):
    """A themed root window, or None when the display can't be opened."""
    _declare_dpi_aware()
    try:
        root = tk.Tk()
    except Exception:
        return None
    SCALE["s"] = _screen_scale(root)
    if SCALE["s"] != 1.0 or os.environ.get("APL_SCALE"):
        root.tk.call("tk", "scaling", SCALE["s"] * 96.0 / 72.0)
    _install_scaling()
    root.title(title)
    root.configure(bg=PAL["bg"])
    width, height = sc(size[0]), sc(size[1])
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    width, height = min(width, sw - sc(60)), min(height, sh - sc(90))
    root.geometry("%dx%d+%d+%d" % (width, height, max(0, (sw - width) // 2), max(0, (sh - height) // 3)))
    root.minsize(min(sc(900), width), min(sc(600), height))
    _dark_titlebar(root)
    _icon(root)
    _hide_console()
    return root


def _hide_console():
    """The black console behind a window app is not wanted on Windows."""
    if sys.platform != "win32" or os.environ.get("APL_KEEP_CONSOLE"):
        return
    try:
        import ctypes
        window = ctypes.windll.kernel32.GetConsoleWindow()
        if window:
            ctypes.windll.user32.ShowWindow(window, 0)
    except Exception:
        # No console attached (pythonw) or no console API: nothing to hide.
        pass


def _dark_titlebar(root):
    if sys.platform != "win32":
        return
    try:
        import ctypes
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        value = ctypes.c_int(1)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(value), 4)
    except Exception:
        # Older Windows without this DWM attribute: keep the default title bar.
        pass


def _icon(root):
    from pathlib import Path
    bases = [Path(__file__).resolve().parents[2]]
    if getattr(sys, "_MEIPASS", None):
        bases.append(Path(sys._MEIPASS))
    for base in bases:
        icon = base / "assets" / "icons" / "apl" / "256.png"
        if icon.is_file():
            try:
                root._icon = tk.PhotoImage(file=str(icon))
                root.iconphoto(True, root._icon)
            except Exception:
                # A missing or unreadable icon must not stop the window from opening.
                pass
            return


_FONTS = {}


def family(kind):
    """Best installed font for 'ui' or 'mono'."""
    if kind in _FONTS:
        return _FONTS[kind]
    names = set(tkfont.families())
    if kind == "mono":
        wanted = ["Cascadia Mono", "Consolas", "JetBrains Mono", "DejaVu Sans Mono", "Menlo", "Liberation Mono", "Courier New"]
    else:
        wanted = ["Segoe UI", "Noto Sans Arabic UI", "Noto Sans Arabic", "Tahoma", "SF Pro Text", "DejaVu Sans", "Arial"]
    found = next((n for n in wanted if n in names), None) or ("TkFixedFont" if kind == "mono" else "TkDefaultFont")
    _FONTS[kind] = found
    return found


def font(size=11, weight="normal", kind="ui"):
    return (family(kind), size, weight)


_FONTS, _CLIPS = {}, {}


def measurer(fnt):
    """One shared Font object per font (making one per call is slow on Windows)."""
    key = tuple(fnt) if isinstance(fnt, (tuple, list)) else fnt
    f = _FONTS.get(key)
    if f is None:
        f = _FONTS[key] = tkfont.Font(font=fnt)
    return f


def clip(text, fnt, width):
    """Cut `text` (logical order) with an ellipsis so it fits `width` pixels."""
    width = int(width * SCALE["s"])  # callers give 96 dpi units
    key = (text, tuple(fnt) if isinstance(fnt, (tuple, list)) else fnt, width)
    hit = _CLIPS.get(key)
    if hit is not None:
        return hit
    f = measurer(fnt)
    if f.measure(text) <= width:
        out = text
    else:
        low, high = 0, len(text)  # longest prefix that fits with the ellipsis
        while low < high:
            mid = (low + high + 1) // 2
            if f.measure(text[:mid] + "…") <= width:
                low = mid
            else:
                high = mid - 1
        out = text[:low].rstrip() + "…"
    if len(_CLIPS) > 20000:
        _CLIPS.clear()
    _CLIPS[key] = out
    return out


_WORDS, _WRAPS = {}, {}


def wrap(text, fnt, width):
    """Split logical text into lines that fit `width` pixels, by words.
    Each word is measured once (cached), so long pages wrap in milliseconds."""
    fkey = tuple(fnt) if isinstance(fnt, (tuple, list)) else fnt
    key = (text, fkey, int(width))
    hit = _WRAPS.get(key)
    if hit is not None:
        return list(hit)
    f = measurer(fnt)
    sizes = _WORDS.setdefault(fkey, {})
    if len(sizes) > 50000:
        sizes.clear()

    def size(word):
        w = sizes.get(word)
        if w is None:
            w = sizes[word] = f.measure(word)
        return w
    space = size(" ")
    lines = []
    for raw in text.split("\n"):
        current, used = "", 0
        for word in raw.split(" "):
            w = size(word)
            if current and used + space + w > width:
                lines.append(current)
                current, used = word, w
            else:
                current, used = (word, w) if not current else (current + " " + word, used + space + w)
        lines.append(current)
    if len(_WRAPS) > 5000:
        _WRAPS.clear()
    _WRAPS[key] = tuple(lines)
    return lines


# ---------------------------------------------------------------- widgets

class Btn(tk.Label if tk else object):
    """A flat button with hover. kind: accent, ghost, chip."""

    def __init__(self, parent, text, command=None, kind="ghost", size=11, width=None, padx=16, pady=7):
        self.kind, self.command, self.enabled = kind, command, True
        self.raw = text
        super().__init__(parent, text=ar(text), font=font(size, "bold" if kind == "accent" else "normal"),
                         cursor="hand2", padx=padx, pady=pady, width=width or 0, bd=0)
        self._paint(False)
        self.bind("<Enter>", lambda e: self._paint(True))
        self.bind("<Leave>", lambda e: self._paint(False))
        self.bind("<Button-1>", self._click)

    def _paint(self, hover):
        if not self.enabled:
            self.configure(bg=PAL["card"], fg=PAL["muted"], cursor="arrow")
            return
        if self.kind == "accent":
            self.configure(bg="#6af0b8" if hover else PAL["accent"], fg="#04150e", cursor="hand2")
        elif self.kind == "chip":
            self.configure(bg=PAL["card2"] if hover else PAL["card"], fg=PAL["ink"], cursor="hand2")
        else:
            self.configure(bg=PAL["card2"] if hover else PAL["card"], fg=PAL["ink"], cursor="hand2")

    def _click(self, _event):
        if self.enabled and self.command:
            self.command()

    def set_text(self, text):
        self.raw = text
        self.configure(text=ar(text))

    def set_enabled(self, enabled):
        self.enabled = enabled
        self._paint(False)

    def retext(self):
        self.configure(text=ar(self.raw))


class Label(tk.Label if tk else object):
    """A label that shapes Arabic. Keeps its logical text so it can be redrawn."""

    def __init__(self, parent, text="", size=11, weight="normal", color=None, bg=None, kind="ui",
                 anchor="e", justify="right", **kw):
        self.raw = text
        super().__init__(parent, text=ar(text), font=font(size, weight, kind), fg=color or PAL["ink"],
                         bg=bg or parent.cget("bg"), anchor=anchor, justify=justify, **kw)

    def set(self, text):
        self.raw = text
        self.configure(text=ar(text))

    def retext(self):
        self.configure(text=ar(self.raw))


def card(parent, **kw):
    return tk.Frame(parent, bg=PAL["card"], highlightthickness=1, highlightbackground=PAL["line"],
                    highlightcolor=PAL["line"], **kw)


class ThinScroll(tk.Canvas if tk else object):
    """A slim dark scrollbar that speaks Tk's yview protocol."""

    def __init__(self, parent, command):
        super().__init__(parent, width=10, bg=PAL["bg"], highlightthickness=0, bd=0)
        self.command, self.lo, self.hi = command, 0.0, 1.0
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._press)

    def set(self, lo, hi):
        self.lo, self.hi = float(lo), float(hi)
        self._draw()

    def _draw(self):
        self.delete("all")
        height = self.winfo_height()
        if self.hi - self.lo >= 0.999:
            return
        top, bottom = self.lo * height, max(self.hi * height, self.lo * height + 28)
        self.create_rectangle(2, top, 8, bottom, fill=PAL["line"], outline="")

    def _press(self, event):
        height = max(1, tk.Misc.winfo_height(self))  # event.y is in real pixels
        span = self.hi - self.lo
        self.command("moveto", max(0.0, min(1.0 - span, event.y / height - span / 2)))


_WHEEL = {"installed": False}


def wheel_notches(event):
    """Mouse wheel / touchpad movement in notches (+ is down). Handles Windows (delta in
    multiples of 120, smaller for precision touchpads), macOS (small ints) and X11 buttons."""
    num = getattr(event, "num", 0)
    if num == 4:
        return -1.0
    if num == 5:
        return 1.0
    delta = getattr(event, "delta", 0) or 0
    if sys.platform == "darwin":
        return -delta / 3.0
    return -delta / 120.0


def _wheel_dispatch(event):
    """Tk on Windows sends the wheel to the focused widget, not the one under the pointer,
    so one handler for the whole app finds the widget under the pointer instead."""
    try:
        widget = event.widget.winfo_containing(event.x_root, event.y_root)
    except (KeyError, tk.TclError, AttributeError):
        widget = None
    while widget is not None:
        handler = getattr(widget, "wheel_handler", None)
        if handler:
            handler(wheel_notches(event))
            return "break"
        widget = getattr(widget, "master", None)
    return None


def _install_wheel(widget):
    if _WHEEL["installed"]:
        return
    _WHEEL["installed"] = True
    for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        widget.bind_all(seq, _wheel_dispatch)


def set_wheel(widget, handler):
    """Make the wheel over `widget` (and its children) call handler(notches)."""
    widget.wheel_handler = handler
    _install_wheel(widget)


def bind_wheel(widget, target, lines=3):
    """Mouse wheel scrolls `target` (anything with yview_scroll) when over `widget`."""
    pending = {"n": 0.0}

    def handler(notches):
        pending["n"] += notches * lines
        whole = int(pending["n"])
        if whole:
            pending["n"] -= whole
            target.yview_scroll(whole, "units")
    set_wheel(widget, handler)


class SearchBox(tk.Frame if tk else object):
    """A search field that shows Arabic correctly while you type.

    Tk's own entry draws Arabic letters apart and reversed, so keystrokes go
    into a buffer here and a label draws that buffer properly.
    """

    def __init__(self, parent, placeholder, on_change):
        super().__init__(parent, bg=PAL["card"], highlightthickness=1, highlightbackground=PAL["line"],
                         highlightcolor=PAL["accent"], takefocus=1)
        self.placeholder, self.on_change, self.buffer, self.caret = placeholder, on_change, "", True
        self.icon = tk.Label(self, text="⌕", bg=PAL["card"], fg=PAL["muted"], font=font(14))
        self.icon.pack(side="right", padx=(10, 4))
        self.view = tk.Label(self, bg=PAL["card"], fg=PAL["ink"], font=font(12), anchor="e", justify="right", pady=8)
        self.view.pack(side="right", fill="x", expand=True, padx=(8, 0))
        self.clear_btn = tk.Label(self, text="✕", bg=PAL["card"], fg=PAL["muted"], font=font(11), cursor="hand2")
        self.clear_btn.pack(side="left", padx=8)
        self.clear_btn.bind("<Button-1>", lambda e: self.set(""))
        for w in (self, self.view, self.icon):
            w.bind("<Button-1>", lambda e: self.focus_set())
        self.bind("<Key>", self._key)
        self.bind("<FocusIn>", lambda e: self._focus(True))
        self.bind("<FocusOut>", lambda e: self._focus(False))
        self.bind("<Control-v>", self._paste)
        self.bind("<Command-v>", self._paste)
        self._draw()
        self._blink()

    def _focus(self, on):
        self.configure(highlightbackground=PAL["accent"] if on else PAL["line"])
        self._draw()

    def _changed(self):
        """Search after a short pause in typing, not on every key."""
        if getattr(self, "_debounce", None):
            self.after_cancel(self._debounce)
        self._debounce = self.after(90, lambda: self.on_change(self.buffer))

    def _blink(self):
        self.caret = not self.caret
        if self.focus_get() is self:
            self._draw()
        self.after(530, self._blink)

    def _draw(self):
        focused = self.focus_get() is self
        if self.buffer:
            self.view.configure(text=ar(self.buffer) + (" ▏" if focused and self.caret else ""), fg=PAL["ink"])
        else:
            self.view.configure(text=ar(self.placeholder), fg=PAL["muted"])
        self.clear_btn.configure(fg=PAL["muted"] if self.buffer else PAL["card"])

    def _key(self, event):
        if event.keysym == "BackSpace":
            self.buffer = self.buffer[:-1]
        elif event.keysym == "Escape":
            self.buffer = ""
        elif event.char and event.char.isprintable() and not (event.state & 0x4):
            self.buffer += event.char
        else:
            return
        self._draw()
        self._changed()

    def _paste(self, _event=None):
        try:
            self.buffer += self.clipboard_get().replace("\n", " ")
        except tk.TclError:
            return None
        self._draw()
        self._changed()
        return "break"

    def set(self, text):
        self.buffer = text
        self._draw()
        self.on_change(text)

    def retext(self):
        self._draw()


class VirtualList(tk.Frame if tk else object):
    """A long list drawn on a canvas: only the rows you can see exist."""

    ROW = 64

    def __init__(self, parent, on_select, draw_row):
        super().__init__(parent, bg=PAL["bg"])
        self.items, self.on_select, self.draw_row, self.selected = [], on_select, draw_row, -1
        self.top = 0.0  # first visible row, fractional
        self.canvas = tk.Canvas(self, bg=PAL["bg"], highlightthickness=0, bd=0)
        self.bar = ThinScroll(self, self._scroll_cmd)
        self.bar.pack(side="left", fill="y")
        self.canvas.pack(side="right", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.redraw())
        self.canvas.bind("<Button-1>", self._click)
        self._idle = None
        set_wheel(self, lambda n: self.scroll_by(n * 1.5))
        for seq, step in (("<Up>", -1), ("<Down>", 1)):
            self.canvas.bind(seq, lambda e, d=step: self.move(d))
        self.canvas.bind("<Prior>", lambda e: self.scroll_by(-self._visible()))
        self.canvas.bind("<Next>", lambda e: self.scroll_by(self._visible()))
        self.canvas.bind("<Home>", lambda e: self.scroll_to(0))
        self.canvas.bind("<End>", lambda e: self.scroll_to(len(self.items)))
        self.canvas.bind("<Enter>", lambda e: self.canvas.focus_set())

    def set_items(self, items, keep=False):
        self.items = items
        if not keep:
            self.top, self.selected = 0.0, -1
        self.redraw()

    def _visible(self):
        return max(1, self.canvas.winfo_height() // self.ROW)

    def scroll_by(self, rows):
        self.scroll_to(self.top + rows)

    def scroll_to(self, top):
        top = max(0.0, min(float(max(0, len(self.items) - self._visible())), top))
        if top != self.top:
            self.top = top
            self.redraw_soon()

    def redraw_soon(self):
        """Draw once per idle moment however many wheel events arrived."""
        if self._idle is None:
            self._idle = self.after_idle(self._idle_draw)

    def _idle_draw(self):
        self._idle = None
        self.redraw()

    def _scroll_cmd(self, kind, *args):
        if kind == "moveto":
            self.scroll_to(float(args[0]) * len(self.items))
        elif kind == "scroll":
            amount = int(args[0]) * (self._visible() if args[1] == "pages" else 1)
            self.scroll_by(amount)

    def _click(self, event):
        self.canvas.focus_set()
        index = int(self.top + event.y / (self.ROW * SCALE["s"]))
        if 0 <= index < len(self.items):
            self.select(index)

    def select(self, index):
        self.selected = index
        self.redraw()
        self.on_select(self.items[index])

    def move(self, delta):
        if not self.items:
            return
        index = max(0, min(len(self.items) - 1, (self.selected if self.selected >= 0 else -1) + delta))
        first = int(self.top)
        if index < first:
            self.top = float(index)
        elif index >= first + self._visible():
            self.top = float(index - self._visible() + 1)
        self.select(index)

    def redraw(self):
        if self._idle is not None:
            self.after_cancel(self._idle)
            self._idle = None
        c = self.canvas
        c.delete("all")
        width, height = c.winfo_width(), c.winfo_height()
        total = len(self.items)
        first = int(self.top)
        offset = -(self.top - first) * self.ROW
        for i in range(first, min(total, first + height // self.ROW + 2)):
            y = offset + (i - first) * self.ROW
            self.draw_row(c, self.items[i], y, width, self.ROW, i == self.selected)
        if total:
            visible = height / self.ROW
            self.bar.set(self.top / total, min(1.0, (self.top + visible) / total))
        else:
            self.bar.set(0, 1)


class RTLText(tk.Frame if tk else object):
    """A read-only rich text view with proper Arabic wrapping.

    Blocks are kept in logical order and laid out again whenever the window
    changes size, because Arabic has to be wrapped before it is reordered.
    """

    def __init__(self, parent, bg=None, pad=26):
        bg = bg or PAL["bg"]
        super().__init__(parent, bg=bg)
        self.bg, self.pad, self.blocks, self._job = bg, pad, [], None
        self.text = tk.Text(self, bg=bg, fg=PAL["ink"], bd=0, highlightthickness=0, wrap="none",
                            padx=pad, pady=18, cursor="arrow", insertwidth=0, spacing1=0, spacing3=0,
                            selectbackground=PAL["accent_dark"], inactiveselectbackground=PAL["accent_dark"])
        self.bar = ThinScroll(self, self.text.yview)
        self.text.configure(yscrollcommand=self.bar.set)
        self.bar.pack(side="left", fill="y")
        self.text.pack(side="right", fill="both", expand=True)
        self.text.bind("<Configure>", self._configure)
        bind_wheel(self.text, self.text)
        self.text.bind("<Key>", self._block_keys)
        self.text.bind("<Button-1>", lambda e: self.text.focus_set())
        self._tags()

    def _block_keys(self, event):
        if event.state & 0x4 and event.keysym.lower() in ("c", "a"):
            return None
        return "break"

    def _tags(self):
        t = self.text
        t.tag_configure("h1", font=font(24, "bold"), foreground=PAL["accent"], spacing1=14, spacing3=10)
        t.tag_configure("h2", font=font(18, "bold"), foreground=PAL["ink"], spacing1=16, spacing3=6)
        t.tag_configure("h3", font=font(14, "bold"), foreground=PAL["blue"], spacing1=10, spacing3=4)
        t.tag_configure("p", font=font(13), foreground=PAL["ink"], spacing3=3)
        t.tag_configure("muted", font=font(11), foreground=PAL["muted"], spacing1=8)
        t.tag_configure("code", font=font(12, kind="mono"), foreground="#cde9dc", background=PAL["code"],
                        lmargin1=14, lmargin2=14, spacing1=0, spacing3=0)
        t.tag_configure("codepad", font=font(5), background=PAL["code"])
        t.tag_configure("arcode", font=font(12))
        t.tag_configure("table", font=font(12), foreground=PAL["ink"], background=PAL["card"], spacing1=3, spacing3=3)
        t.tag_configure("tablehead", font=font(12, "bold"), foreground=PAL["accent"], background=PAL["card2"], spacing1=3, spacing3=3)
        t.tag_configure("rtl", justify="right")
        t.tag_configure("ltr", justify="left")

    def set_blocks(self, blocks):
        self.blocks = blocks
        self.layout()
        self.text.yview_moveto(0)

    def _configure(self, event):
        if getattr(self, "_laid_width", None) == event.width and self.blocks:
            return  # only the height changed: the wrapping is still right
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(160, self.layout)

    def layout(self):
        self._job = None
        t = self.text
        self._laid_width = t.winfo_width()
        width = max(260, t.winfo_width() - 2 * self.pad - 4)
        t.configure(state="normal")
        t.delete("1.0", "end")
        for kind, body in self.blocks:
            if kind in ("h1", "h2", "h3", "p", "muted", "li", "quote"):
                tag = {"li": "p", "quote": "muted"}.get(kind, kind)
                fnt = t.tag_cget(tag, "font")
                text = ("•  " + body) if kind == "li" else body
                for line in wrap(text, fnt, width - (30 if kind == "li" else 0)):
                    side = "rtl" if has_arabic(body) else "ltr"
                    t.insert("end", ar(line) + "\n", (tag, side))
            elif kind == "code":
                t.insert("end", "\n", ("codepad",))
                for line in body.split("\n"):
                    stripped = line.lstrip(" ")
                    indent = len(line) - len(stripped)
                    side = "rtl" if has_arabic(stripped) else "ltr"
                    name = "ind%d%s" % (indent, side)
                    if name not in t.tag_names():
                        char = tkfont.Font(font=font(12, kind="mono")).measure("0")
                        if side == "rtl":
                            t.tag_configure(name, rmargin=14 + indent * char, justify="right")
                        else:
                            t.tag_configure(name, lmargin1=14 + indent * char, lmargin2=14 + indent * char)
                    t.insert("end", ar(stripped) + "\n", ("code", name) + (("arcode",) if side == "rtl" else ()))
                t.insert("end", "\n", ("codepad",))
            elif kind == "table":
                for n, row in enumerate(body):
                    line = "   │   ".join(row)
                    side = "rtl" if has_arabic(line) else "ltr"
                    t.insert("end", ar(line) + "\n", ("tablehead" if n == 0 else "table", side))
            elif kind == "gap":
                t.insert("end", "\n", ("codepad",))
        t.configure(state="disabled")

    def retext(self):
        self.layout()


def parse_markdown(source):
    """Markdown into blocks for RTLText: headings, paragraphs, lists, code, tables."""
    import re
    lines = source.replace("\r\n", "\n").split("\n")
    blocks, i = [], 0

    def plain(s):
        s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
        return re.sub(r"`([^`]+)`", r"\1", s).strip()

    para = []

    def flush():
        if para:
            blocks.append(("p", plain(" ".join(para))))
            para.clear()

    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            flush()
            i += 1
            code = []
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            blocks.append(("code", "\n".join(code)))
        elif re.match(r"^#{1,6} ", line):
            flush()
            n = min(3, len(line) - len(line.lstrip("#")))
            blocks.append(("h%d" % n, plain(line.lstrip("#"))))
        elif line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|?\s*$", lines[i + 1]):
            flush()
            rows = [line]
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(lines[i])
                i += 1
            i -= 1
            blocks.append(("table", [[plain(c) for c in r.strip().strip("|").split("|")] for r in rows]))
            blocks.append(("gap", ""))
        elif re.match(r"^\s*[-*] ", line):
            flush()
            blocks.append(("li", plain(re.sub(r"^\s*[-*] ", "", line))))
        elif line.startswith(">"):
            flush()
            blocks.append(("quote", plain(line.lstrip("> "))))
        elif not line.strip():
            flush()
        else:
            para.append(line.strip())
        i += 1
    flush()
    return blocks


APL_WORDS = {"المتغير", "دالة", "ارجع", "لو", "وإلا", "والا", "طالما", "لكل", "في", "اطبع", "صنف", "دالة_إنشاء",
             "استورد", "حاول", "امسك", "مثل", "أخيراً", "حالة", "قيمة", "افتراضي", "مع", "كـ", "صح", "خطأ", "لا_شيء",
             "ذات", "global", "break", "continue", "if", "else", "elif", "for", "while", "def", "class", "return",
             "import", "print", "in", "True", "False", "None", "with", "as", "try", "except", "finally"}


class CodeView(tk.Frame if tk else object):
    """A code box with APL colours and Arabic that reads right to left."""

    def __init__(self, parent, height=12):
        super().__init__(parent, bg=PAL["code"], highlightthickness=1, highlightbackground=PAL["line"])
        self.source = ""
        self.text = tk.Text(self, bg=PAL["code"], fg="#cde9dc", bd=0, highlightthickness=0, wrap="none",
                            font=font(13, kind="mono"), height=height, padx=16, pady=12, insertwidth=0,
                            cursor="arrow", selectbackground=PAL["accent_dark"], spacing1=2, spacing3=2)
        self.bar = ThinScroll(self, self.text.yview)
        self.text.configure(yscrollcommand=self.bar.set)
        self.bar.pack(side="left", fill="y")
        self.text.pack(side="right", fill="both", expand=True)
        bind_wheel(self.text, self.text)
        self.text.bind("<Key>", lambda e: None if (e.state & 0x4 and e.keysym.lower() in ("c", "a")) else "break")
        self.text.bind("<Button-1>", lambda e: self.text.focus_set())
        t = self.text
        t.tag_configure("kw", foreground=PAL["accent"])
        t.tag_configure("str", foreground=PAL["warn"])
        t.tag_configure("num", foreground=PAL["blue"])
        t.tag_configure("com", foreground=PAL["muted"])
        t.tag_configure("rtl", justify="right")
        t.tag_configure("arfont", font=font(13))

    def set_code(self, source):
        import re
        self.source = source
        t = self.text
        t.configure(state="normal")
        t.delete("1.0", "end")
        char = tkfont.Font(font=font(13, kind="mono")).measure("0")
        block_rtl = has_arabic(source)
        for line in source.split("\n"):
            stripped = line.lstrip(" ")
            indent = len(line) - len(stripped)
            arabic = block_rtl
            name = "i%d%s" % (indent, arabic)
            if name not in t.tag_names():
                if arabic:
                    t.tag_configure(name, justify="right", rmargin=indent * char)
                else:
                    t.tag_configure(name, lmargin1=indent * char, lmargin2=indent * char)
            if has_arabic(stripped) and STATE["visual"]:
                start = t.index("end-1c")
                shown = ar(stripped)
                t.insert("end", shown + "\n", (name, "arfont"))
                self._colour_visual(start, shown, stripped)
                continue
            start = t.index("end-1c")
            shown_line = ar_code(stripped)
            lead = len(shown_line) - len(stripped)
            t.insert("end", shown_line + "\n", (name,))
            for m in re.finditer(r"#.*$|\"[^\"\n]*\"|'[^'\n]*'|\d+(?:\.\d+)?|[\w\u0600-\u06ff]+", stripped):
                word = m.group(0)
                tag = None
                if word.startswith("#"):
                    tag = "com"
                elif word[0] in "\"'":
                    tag = "str"
                elif word[0].isdigit():
                    tag = "num"
                elif word in APL_WORDS:
                    tag = "kw"
                if tag:
                    t.tag_add(tag, "%s+%dc" % (start, m.start() + lead), "%s+%dc" % (start, m.end() + lead))
        t.configure(state="disabled")

    def _colour_visual(self, start, shown, logical):
        """Colour keywords, strings and comments in a line that was reordered."""
        import re
        t = self.text
        taken = [False] * len(shown)
        for m in re.finditer(r"#.*$|\"[^\"\n]*\"|'[^'\n]*'|[\w\u0600-\u06ff]+", logical):
            word = m.group(0)
            if word.startswith("#"):
                tag = "com"
            elif word[0] in "\"'":
                tag = "str"
            elif word in APL_WORDS:
                tag = "kw"
            else:
                continue
            target = console_bidi.visual(word)
            at = shown.find(target)
            while at >= 0:
                end = at + len(target)
                free = not any(taken[at:end])
                edge = (at == 0 or not shown[at - 1].isalnum()) and (end >= len(shown) or not shown[end].isalnum())
                if free and (edge or tag != "kw"):
                    for k in range(at, end):
                        taken[k] = True
                    t.tag_add(tag, "%s+%dc" % (start, at), "%s+%dc" % (start, end))
                    break
                at = shown.find(target, at + 1)

    def set_code_visual(self, source):
        """Visual order (for pre-shaped Arabic): colour whole lines only."""
        self.set_code(source)


class Output(tk.Frame if tk else object):
    """A console-style output box."""

    def __init__(self, parent, height=8):
        super().__init__(parent, bg=PAL["code"], highlightthickness=1, highlightbackground=PAL["line"])
        self.text = tk.Text(self, bg=PAL["code"], fg="#cde9dc", bd=0, highlightthickness=0, wrap="word",
                            font=font(12, kind="mono"), height=height, padx=14, pady=10, insertwidth=0,
                            cursor="arrow", selectbackground=PAL["accent_dark"])
        self.bar = ThinScroll(self, self.text.yview)
        self.text.configure(yscrollcommand=self.bar.set)
        self.bar.pack(side="left", fill="y")
        self.text.pack(side="right", fill="both", expand=True)
        bind_wheel(self.text, self.text)
        self.text.bind("<Key>", lambda e: None if (e.state & 0x4 and e.keysym.lower() in ("c", "a")) else "break")
        self.text.tag_configure("ok", foreground=PAL["accent"])
        self.text.tag_configure("err", foreground=PAL["bad"])
        self.text.tag_configure("dim", foreground=PAL["muted"])
        self.text.tag_configure("rtl", justify="right", font=font(12))

    def set(self, body, tag=None, ltr=False):
        """ltr=True: lines that mix Arabic and Latin (release notes, code) keep their
        logical order from the left, so brackets and punctuation stay in place."""
        t = self.text
        t.configure(state="normal")
        t.delete("1.0", "end")
        for line in body.split("\n"):
            if ltr:
                t.insert("end", ar_code(line) + "\n", (tag,) if tag else ())
                continue
            tags = ([tag] if tag else []) + (["rtl"] if has_arabic(line) else [])
            t.insert("end", ar(line) + "\n", tuple(tags))
        t.configure(state="disabled")

    def append(self, body, tag=None):
        t = self.text
        t.configure(state="normal")
        for line in body.split("\n"):
            tags = ([tag] if tag else []) + (["rtl"] if has_arabic(line) else [])
            t.insert("end", ar(line) + "\n", tuple(tags))
        t.see("end")
        t.configure(state="disabled")


# ------------------------------------------------------------------ shell

class Shell:
    """The window frame: header with the title, a body, and a status bar."""

    def __init__(self, root, title, subtitle, accent_text="APL"):
        self.root = root
        self.retexts = []
        header = tk.Frame(root, bg=PAL["panel"], height=64)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Frame(root, bg=PAL["line"], height=1).pack(fill="x")
        logo = tk.Label(header, text=accent_text, bg=PAL["accent"], fg="#04150e", font=font(13, "bold", "mono"),
                        padx=10, pady=4)
        logo.pack(side="right", padx=(0, 18), pady=14)
        names = tk.Frame(header, bg=PAL["panel"])
        names.pack(side="right", padx=14)
        self.title = Label(names, title, 15, "bold", bg=PAL["panel"], anchor="e")
        self.title.pack(fill="x", pady=(10, 0))
        self.sub = Label(names, subtitle, 10, color=PAL["muted"], bg=PAL["panel"], anchor="e")
        self.sub.pack(fill="x")
        self.tools = tk.Frame(header, bg=PAL["panel"])
        self.tools.pack(side="left", padx=18)
        self.status = Label(root, "", 10, color=PAL["muted"], bg=PAL["panel"], anchor="e", padx=16, pady=5)
        self.status.pack(side="bottom", fill="x")
        tk.Frame(root, bg=PAL["line"], height=1).pack(side="bottom", fill="x")
        self.body = tk.Frame(root, bg=PAL["bg"])
        self.body.pack(fill="both", expand=True)
        self.retexts += [self.title, self.sub, self.status]
        self._queue = queue.Queue()
        self._workers = []
        self._pump()

    def register(self, *widgets):
        self.retexts += list(widgets)

    def toggle_arabic(self):
        STATE["visual"] = not STATE["visual"]
        self.refresh()

    def refresh(self):
        for widget in self.retexts:
            try:
                widget.retext()
            except tk.TclError:
                # The widget was destroyed before its turn to re-text came.
                pass

    def say(self, text):
        self.status.set(text)

    def background(self, work, done=None):
        """Run work() in a thread; done(result, error) runs on the window thread."""
        def go():
            try:
                self._queue.put((done, work(), None))
            except Exception as error:  # reported to the window
                self._queue.put((done, None, error))
        thread = threading.Thread(target=go, daemon=True)
        self._workers = [t for t in self._workers if t.is_alive()]
        self._workers.append(thread)
        thread.start()

    def wait_workers(self, timeout=1.0):
        """استنى شغل الخلفية شوية، وبيرجع عدد المهام اللي لسه شغالة.

        النداء من النت ممكن ياخد ثواني، والنافذة بتتقفل قبل ما يخلص، فالبرنامج
        كان بيموت من غير أي كلام. بنستنى وقت قصير (ثانية واحدة افتراضيًا) عشان
        المستخدم ما يستناش على الشبكة، وبعدها بنقول كام مهمة كانت لسه شغالة.
        """
        deadline = time.monotonic() + timeout
        for thread in list(self._workers):
            left = deadline - time.monotonic()
            if left <= 0:
                break
            thread.join(left)
        return len([t for t in self._workers if t.is_alive()])

    def post(self, fn):
        """Run fn() on the window thread, from any thread."""
        self._queue.put((lambda r, e: fn(), None, None))

    def _pump(self):
        try:
            while True:
                done, result, error = self._queue.get_nowait()
                if done:
                    done(result, error)
        except queue.Empty:
            pass
        try:
            self.root.after(60, self._pump)
        except tk.TclError:
            # The window closed while the next pump tick was being scheduled.
            pass

    def run(self, selftest=False):
        if selftest:
            self.root.update()
            self.root.after(1500, self.root.destroy)
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            # Ctrl+C in the console is a normal way to close the window.
            pass
        # النافذة اتقفلت وفي مهمة في الخلفية لسه بتجيب حاجة من النت: بنستناها
        # وقت قصير، ولو لسه شغالة بنقول كده. الخروج بالسكوت وقتها كان بيموّت
        # البرنامج على ماك من غير أي رسالة.
        running = self.wait_workers(1.0)
        if running:
            print('في %d مهمة في الخلفية كانت لسه شغالة وقت ما النافذة اتقفلت، '
                  'وقفلنا قبل ما تخلص.' % running, flush=True)
            os._exit(0)
        return 0


def open_url(url):
    try:
        webbrowser.open(url)
    except Exception:
        # No browser registered: the URL is still printed in the window.
        pass


def copy_text(root, text):
    root.clipboard_clear()
    root.clipboard_append(text)
    root.update()
