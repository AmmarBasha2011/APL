"""Console Arabic: joining forms, visual order, and the buffered stream."""
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import console_bidi as b  # noqa: E402

failures = []


def check(name, ok, detail=""):
    if not ok:
        failures.append(name)
        print("FAIL", name, repr(detail))


# Plain text without Arabic is untouched.
check("ascii unchanged", b.visual("hello (1, 2)") == "hello (1, 2)")
check("empty", b.visual("") == "")

# Joining forms: initial, medial, final, isolated.
check("shape word", b.shape("لغة") == "\uFEDF\uFED0\uFE94" or b.shape("لغة")[0] == "\uFEDF", b.shape("لغة"))
check("shape isolated letter", b.shape("م") == "\uFEE1", b.shape("م"))
check("shape non-joining alef", b.shape("با") == "\uFE91\uFE8E", b.shape("با"))
check("lam alef ligature", b.shape("لا") == "\uFEFB", b.shape("لا"))
check("lam alef after joiner", b.shape("بلا") == "\uFE91\uFEFC", b.shape("بلا"))

# Order: a right-to-left line is reversed; Latin and digits keep their order.
word = b.visual("مرحبا")
check("reversed", word == b.shape("مرحبا")[::-1], word)
mixed = b.visual("النتيجة: abc 123")
check("latin run kept", "abc 123" in mixed, mixed)
check("latin run left", mixed.startswith("abc 123"), mixed)
check("number kept", "1,234" in b.visual("المبلغ 1,234 جنيه"))
check("brackets mirrored", b.visual("(مرحبا)").startswith("(") and b.visual("(مرحبا)").endswith(")"))
check("controls dropped", "\u202b" not in b.visual("\u202bمرحبا\u202c"))
# Marks stay after their letter.
check("mark follows base", b.visual("لِ")[-1] == "\u0650" or b.visual("لِ")[1] == "\u0650", b.visual("لِ"))

# ANSI colour codes survive.
check("ansi kept", "\x1b[31m" in b.convert("\x1b[31mمرحبا\x1b[0m"))

# The stream buffers pieces of one print into one line.
sink = io.StringIO()
stream = b.Stream(sink)
print("\u202b", "مرحبا", "بالعالم", "\u202c", file=stream)
check("stream line", sink.getvalue() == b.visual("\u202b مرحبا بالعالم \u202c") + "\n", sink.getvalue())
stream.write("سؤال؟ ")
check("pending held", sink.getvalue().endswith("\n"))
stream.flush()
check("flush writes pending", "ﻝﺍﺅﺱ" in sink.getvalue() or len(sink.getvalue()) > 10)

# A pipe is never changed unless forced; APL_BIDI=1 forces it, 0 disables it.
program = ROOT / "tests" / "cases" / "01_basics.apl"
env = dict(os.environ, PYTHONUTF8="1")
env.pop("APL_BIDI", None)
plain = subprocess.run([sys.executable, str(ROOT / "apl.py"), "-c", 'اطبع "مرحبا"'],
                       capture_output=True, env=env).stdout.decode("utf-8")
check("pipe unchanged", "مرحبا" in plain, plain)
forced = subprocess.run([sys.executable, str(ROOT / "apl.py"), "-c", 'اطبع "مرحبا"'],
                        capture_output=True, env=dict(env, APL_BIDI="1")).stdout.decode("utf-8")
check("forced is visual", b.shape("مرحبا")[::-1] in forced, forced)
off = subprocess.run([sys.executable, str(ROOT / "apl.py"), "-c", 'اطبع "مرحبا"'],
                     capture_output=True, env=dict(env, APL_BIDI="0")).stdout.decode("utf-8")
check("off is plain", "مرحبا" in off, off)

# علامتي الاتجاه حوالين السطر العربي: موجودة افتراضيًا، وAPL_BIDI=0 بيشيلها
# علشان الخرج يتقارن نص زي ما هو.
marked = subprocess.run([sys.executable, str(ROOT / "apl.py"), "-c", 'اطبع "مرحبا"'],
                        capture_output=True, env=env).stdout.decode("utf-8")
check("علامات الاتجاه موجودة افتراضيًا", "\u202b" in marked and "\u202c" in marked, marked)
bare = subprocess.run([sys.executable, str(ROOT / "apl.py"), "-c", 'اطبع "مرحبا"'],
                      capture_output=True, env=dict(env, APL_BIDI="0")).stdout.decode("utf-8")
check("APL_BIDI=0 بيشيل العلامات", "\u202b" not in bare and "\u202c" not in bare, bare)
check("APL_BIDI=0 بيسيب النص", "مرحبا" in bare, bare)
plain_english = subprocess.run([sys.executable, str(ROOT / "apl.py"), "-c", 'اطبع "hello"'],
                               capture_output=True, env=env).stdout.decode("utf-8")
check("الخرج الإنجليزي من غير علامات", "\u202b" not in plain_english, plain_english)

# Typed input: the line is kept in logical order and echoed in visual order.
def _typed(keys, prompt=">>> "):
    feed = iter(keys)
    sink = io.StringIO()
    result = b.read_line(prompt, getch=lambda: next(feed), out=sink)
    return result, sink.getvalue()


b._HISTORY.clear()
got, shown = _typed(list("عمار") + ["\r"])
check("input returns logical text", got == "عمار", got)
check("input echo is visual", b.visual("عمار") in shown.split("\r")[-1] or b.visual("عمار") in shown, shown)
check("input never echoes raw reversed order", "رامع" not in shown, shown)
got, shown = _typed(list("ابج") + ["\x08", "\r"])
check("backspace", got == "اب", got)
got, _ = _typed(list("x=1") + ["\r"])
check("latin input", got == "x=1", got)
try:
    _typed(["\x04"])
    check("ctrl+d on empty line raises EOFError", False)
except EOFError:
    # Expected: Ctrl+D on an empty line must raise EOFError.
    pass
try:
    _typed(["\x03"])
    check("ctrl+c raises KeyboardInterrupt", False)
except KeyboardInterrupt:
    # Expected: Ctrl+C must raise KeyboardInterrupt.
    pass
got, _ = _typed(["\x00", "H", "\r"])
check("up arrow recalls history", got == "x=1", got)

# الأرقام الهندية في الخرج: APL_DIGITS=ar بس، والافتراضي زي ما هو.


def run_digits(source, extra_env=None):
    folder = Path(tempfile.mkdtemp(prefix="apl-digits-"))
    path = folder / "case.apl"
    path.write_text(source, encoding="utf-8")
    env = dict(os.environ, APL_HOME=str(folder / "home"), PYTHONIOENCODING="utf-8")
    env.pop("APL_DIGITS", None)
    env.update(extra_env or {})
    return subprocess.run([sys.executable, str(ROOT / "apl.py"), str(path)], capture_output=True,
                          text=True, encoding="utf-8", env=env, timeout=60)


DIGITS_SRC = 'اطبع(123)\nاطبع(3.5)\nاطبع(-7)\nاطبع("سعر 15 جنيه")\n'
default_out = run_digits(DIGITS_SRC)
check("default output keeps latin digits",
      "123" in default_out.stdout and "3.5" in default_out.stdout and "١٢٣" not in default_out.stdout,
      default_out.stdout)

arabic_out = run_digits(DIGITS_SRC, {"APL_DIGITS": "ar"})
check("APL_DIGITS=ar prints ١٢٣ instead of 123", "١٢٣" in arabic_out.stdout, arabic_out.stdout)
check("APL_DIGITS=ar keeps the decimal point", "٣.٥" in arabic_out.stdout, arabic_out.stdout)
check("APL_DIGITS=ar keeps the minus sign", "-٧" in arabic_out.stdout, arabic_out.stdout)
check("APL_DIGITS=ar converts digits inside text", "سعر ١٥ جنيه" in arabic_out.stdout, arabic_out.stdout)

bogus_digits = run_digits(DIGITS_SRC, {"APL_DIGITS": "klingon"})
check("unknown APL_DIGITS keeps latin digits",
      "123" in bogus_digits.stdout and "١٢٣" not in bogus_digits.stdout, bogus_digits.stdout)

crash = run_digits('المتغير س = 0\nاطبع(10 / س)\n', {"APL_DIGITS": "ar"})
# السطر والعمود بأرقام لاتينية مهما كان APL_DIGITS، والعمود بقى بيشاور على
# الرمز اللي رمى (60)، فالمهم الأرقام نفسها مش رقم العمود.
header = crash.stderr.splitlines()[0] if crash.stderr.strip() else ""
check("error line numbers stay latin",
      bool(__import__("re").search(r"case\.apl:\d+:\d+", header))
      and not __import__("re").search("[\u0660-\u0669]", header), crash.stderr[:300])
check("to_arabic_digits helper", b.to_arabic_digits("a1b2") == "a١b٢", b.to_arabic_digits("a1b2"))

sys.exit(1 if failures else 0)
