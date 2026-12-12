"""ألوان الطرفية: الخطأ أحمر والتحذير أصفر، ومفيش ألوان في الملفات.

Usage:  python tests/test_colors.py
"""
from __future__ import annotations

import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

try:
    from core import colors
except Exception as _import_error:  # noqa: BLE001
    colors = None

failures = 0
ESC = "\033"


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:300]))
    failures += 0 if ok else 1


def attempt(name, thunk):
    try:
        ok, detail = thunk()
    except Exception as exc:
        ok, detail = False, "%s: %s" % (type(exc).__name__, exc)
    check(name, ok, detail)


class TTY(io.StringIO):
    def isatty(self):
        return True


def env_with(**changes):
    """بيئة نظيفة من NO_COLOR/APL_COLOR/TERM، وبعدين اللي الفحص عايزه."""
    env = dict(os.environ)
    for key in ("NO_COLOR", "APL_COLOR", "TERM"):
        env.pop(key, None)
    env.update(changes)
    return env


def with_env(changes):
    """تشغيل بلوك بقيم بيئة مؤقتة."""
    class _Ctx:
        def __enter__(self):
            self.saved = {k: os.environ.get(k) for k in ("NO_COLOR", "APL_COLOR", "TERM")}
            for key in ("NO_COLOR", "APL_COLOR", "TERM"):
                os.environ.pop(key, None)
            for key, value in changes.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        def __exit__(self, *_):
            for key, value in self.saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            return False
    return _Ctx()


# --- متى نكتب ألوان ---
def c_not_a_tty():
    with with_env({}):
        return (colors.مدعوم(io.StringIO()) is False, "اتقالت ألوان في أنبوب")


def c_tty():
    """طرفية حقيقية = ألوان. على ويندوز بنشيل خطوة تشغيل الكونسول من الطريق،
    لأن TTY الوهمي في الاختبار مش كونسول ويندوز حقيقي."""
    saved = colors._فعّل_ويندوز
    colors._فعّل_ويندوز = lambda stream: True
    try:
        with with_env({}):
            return (colors.مدعوم(TTY()) is True, "مفيش ألوان في طرفية")
    finally:
        colors._فعّل_ويندوز = saved


def c_windows_helper_never_raises():
    """تشغيل دعم ويندوز بيرجّع True/False، وما بيرميش على stream غريب."""
    نتيجة = colors._فعّل_ويندوز(io.StringIO())
    return (isinstance(نتيجة, bool), نتيجة)


def c_no_color_wins():
    with with_env({"NO_COLOR": "1", "APL_COLOR": "1"}):
        return (colors.مدعوم(io.StringIO()) is False, "NO_COLOR مغلوب")


def c_force_on():
    with with_env({"APL_COLOR": "1"}):
        return (colors.مدعوم(io.StringIO()) is True, "APL_COLOR=1 مش شغال")


def c_force_off():
    with with_env({"APL_COLOR": "0"}):
        return (colors.مدعوم(TTY()) is False, "APL_COLOR=0 مش شغال")


def c_term_dumb():
    with with_env({"TERM": "dumb"}):
        return (colors.مدعوم(TTY()) is False, "TERM=dumb مش شغال")


def c_stream_without_isatty():
    with with_env({}):
        class بلا_تاتي:
            pass
        return (colors.مدعوم(بلا_تاتي()) is False, "كائن من غير isatty عدّى")


# --- التلوين نفسه ---
def c_plain_when_off():
    with with_env({}):
        نص = colors.لوّن("خطأ هنا", "خطأ", io.StringIO())
        return (نص == "خطأ هنا", نص)


def c_red_error():
    with with_env({"APL_COLOR": "1"}):
        نص = colors.لوّن("خطأ هنا", "خطأ")
        return (نص.startswith(ESC + "[31m") and نص.endswith(ESC + "[0m")
                and "خطأ هنا" in نص, نص)


def c_yellow_warning():
    with with_env({"APL_COLOR": "1"}):
        return (colors.لوّن("تحذير", "تحذير").startswith(ESC + "[33m"), "مش أصفر")


def c_green_success():
    with with_env({"APL_COLOR": "1"}):
        return (colors.لوّن("تمام", "نجاح").startswith(ESC + "[32m"), "مش أخضر")


def c_unknown_kind():
    with with_env({"APL_COLOR": "1"}):
        نص = colors.لوّن("كلام", "لون مش موجود")
        return (نص == "كلام", نص)


def c_strip():
    with with_env({"APL_COLOR": "1"}):
        ملون = colors.لوّن("رسالة", "خطأ")
        return (colors.نظيف(ملون) == "رسالة", colors.نظيف(ملون))


attempt("مدعوم: الأنبوب مش طرفية", c_not_a_tty)
attempt("مدعوم: الطرفية بتاخد ألوان", c_tty)
attempt("مدعوم: دعم ويندوز ما بيرميش", c_windows_helper_never_raises)
attempt("مدعوم: NO_COLOR بيغلب APL_COLOR=1", c_no_color_wins)
attempt("مدعوم: APL_COLOR=1 بيشغّل حتى في أنبوب", c_force_on)
attempt("مدعوم: APL_COLOR=0 بيطفي في طرفية", c_force_off)
attempt("مدعوم: TERM=dumb بيطفي", c_term_dumb)
attempt("مدعوم: stream من غير isatty", c_stream_without_isatty)
attempt("لوّن: من غير ألوان النص زي ما هو", c_plain_when_off)
attempt("لوّن: الخطأ أحمر", c_red_error)
attempt("لوّن: التحذير أصفر", c_yellow_warning)
attempt("لوّن: النجاح أخضر", c_green_success)
attempt("لوّن: نوع مش معروف", c_unknown_kind)
attempt("نظيف: بيشيل الأكواد", c_strip)


# --- من الطرفية الحقيقية ---
def cli(*args, **env_changes):
    work = Path(tempfile.mkdtemp(prefix="apl-colors-"))
    env = env_with(**env_changes)
    env.update({"APL_HOME": str(work / "home"), "HOME": str(work / "home"),
                "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, cwd=str(work), timeout=120)
    return done


def c_cli_error_plain():
    done = cli("شغل", "مش-موجود.apl")
    return (done.returncode != 0 and ESC not in done.stderr and "APL-" in done.stderr,
            done.stderr[:200])


def c_cli_error_colored():
    done = cli("شغل", "مش-موجود.apl", APL_COLOR="1")
    return (done.returncode != 0 and ESC + "[31m" in done.stderr, done.stderr[:200])


def c_cli_error_no_color():
    done = cli("شغل", "مش-موجود.apl", APL_COLOR="1", NO_COLOR="1")
    return (ESC not in done.stderr, done.stderr[:200])


def c_cli_lint_green():
    work = Path(tempfile.mkdtemp(prefix="apl-colors-lint-"))
    ملف = work / "نضيف.apl"
    ملف.write_text('اطبع("أهلاً")\n', encoding="utf-8")
    done = cli("فحص-الجودة", str(ملف), APL_COLOR="1")
    return (done.returncode == 0 and ESC + "[32m" in done.stdout, done.stdout[:200])


def c_cli_file_output_plain():
    """الخرج في ملف: مفيش ألوان حتى لو APL_COLOR مش متظبّط."""
    work = Path(tempfile.mkdtemp(prefix="apl-colors-file-"))
    ملف = work / "خطأ.apl"
    ملف.write_text("اطبع(س)\n", encoding="utf-8")
    خرج = work / "خرج.txt"
    env = env_with()
    env.update({"APL_HOME": str(work / "home"), "HOME": str(work / "home"),
                "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
    with open(خرج, "w", encoding="utf-8") as f:
        subprocess.run([sys.executable, str(ROOT / "apl.py"), "شغل", str(ملف)],
                       stdout=f, stderr=subprocess.STDOUT, env=env, cwd=str(work), timeout=120)
    نص = خرج.read_text(encoding="utf-8")
    return (ESC not in نص and "APL-" in نص, نص[:200])


attempt("الطرفية: الخطأ من غير ألوان في أنبوب", c_cli_error_plain)
attempt("الطرفية: الخطأ أحمر مع APL_COLOR=1", c_cli_error_colored)
attempt("الطرفية: NO_COLOR بيمنع حتى مع APL_COLOR=1", c_cli_error_no_color)
attempt("الطرفية: فحص-الجودة النضيف أخضر", c_cli_lint_green)
attempt("الطرفية: الخرج في ملف من غير أكواد", c_cli_file_output_plain)

print()
print("كل اختبارات الألوان نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)
