"""`عمار شرح-خطأ` explains common errors, and APL_LANG picks the error language.

Usage:  python tests/test_explain.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
work = Path(tempfile.mkdtemp(prefix="aplexplain"))
env = dict(os.environ, APL_HOME=str(work / "home"))
failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + detail[:400]))
    failures += 0 if ok else 1


def run(args, extra_env=None):
    return subprocess.run([sys.executable, str(ROOT / "apl.py")] + args, capture_output=True, text=True,
                          encoding="utf-8", env=dict(env, **(extra_env or {})), timeout=60)


def run_source(source, extra_env=None):
    # في مجلد مؤقت خاص: بعض الأمثلة بتكتب ملفات، ومش عايزينها تتنقل للريبو.
    folder = Path(tempfile.mkdtemp(prefix="aplexplain-case-"))
    path = folder / "case.apl"
    path.write_text(source, encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(path)], capture_output=True,
                          text=True, encoding="utf-8", cwd=str(folder),
                          env=dict(env, **(extra_env or {})), timeout=60)
    return done


from core import explain  # noqa: E402

# 1. Every "good" example really runs, so no topic teaches broken code.
for key in explain.keys():
    topic = explain.TOPICS[key]
    for field in ("name", "what", "causes", "fix", "fix_en", "example", "good"):
        check(f"{key} has {field}", bool(topic.get(field)))
    result = run_source(topic["good"] + "\n")
    check(f"{key}: good example runs", result.returncode == 0, result.stdout + result.stderr)
    check(f"{key}: bad example fails", run_source(topic["example"] + "\n").returncode != 0)

# 2. The command: list, by name, by message, by Arabic name, unknown.
listed = run(["شرح-خطأ"])
check("lists the topics", listed.returncode == 0 and "ZeroDivisionError" in listed.stdout, listed.stderr)

one = run(["شرح-خطأ", "ZeroDivisionError"])
check("explains by type name", "القسمة على صفر" in one.stdout and "مثال صح" in one.stdout, one.stdout)

by_message = run(["شرح-خطأ", "list index out of range"])
check("explains by message", "الفهرس خارج حدود القائمة" in by_message.stdout, by_message.stdout)

by_arabic = run(["شرح-خطأ", "المفتاح مش موجود في القاموس"])
check("explains by Arabic name", "KeyError" in by_arabic.stdout, by_arabic.stdout)

unknown = run(["شرح-خطأ", "كلام-مش-خطأ"])
check("unknown topic errors", unknown.returncode != 0 and "شرح-خطأ" in unknown.stdout + unknown.stderr,
      unknown.stdout + unknown.stderr)

# 3. APL_LANG: ar is the default, en is English only, both carries both.
source = "المتغير س = 1\nاطبع س / 0\n"
default = run_source(source)
check("default is Arabic", "قسمة على صفر" in default.stdout + default.stderr, default.stderr)
check("default has the fix hint", "الحل:" in default.stdout + default.stderr, default.stderr)

english = run_source(source, {"APL_LANG": "en"})
out = english.stdout + english.stderr
check("APL_LANG=en is English", "division by zero" in out and "قسمة" not in out, out)
check("APL_LANG=en hint is English", "Fix:" in out, out)

both = run_source(source, {"APL_LANG": "both"})
out = both.stdout + both.stderr
check("APL_LANG=both has both", "division by zero" in out and "قسمة على صفر" in out, out)

bogus = run_source(source, {"APL_LANG": "klingon"})
check("unknown APL_LANG falls back to Arabic", "قسمة على صفر" in bogus.stdout + bogus.stderr, bogus.stderr)

# 4. The REPL prints the hint too.
repl = subprocess.run([sys.executable, str(ROOT / "apl.py"), "طرفية"], input="اطبع 1 / 0\n",
                      capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
check("REPL shows the hint", "الحل:" in repl.stdout + repl.stderr, repl.stdout + repl.stderr)

# 5. A pasted full APL message explains itself, with the place and the line.
BIDI = "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f"


def plain(text):
    for mark in BIDI:
        text = text.replace(mark, "")
    return text


crash = run_source('المتغير س = 0\nاطبع(10 / س)\n')
message = plain(crash.stderr)
check("رسالة الخطأ فيها اسم الخطأ والمكان",
      "APL-ZeroDivisionError" in message
      and bool(__import__("re").search(r"case\.apl:2:\d+", message)), message[:300])

pasted = run(["شرح-خطأ", message])
by_name = run(["شرح-خطأ", "ZeroDivisionError"])
check("الرسالة الكاملة بتدي نفس شرح الاسم",
      plain(by_name.stdout).strip() and plain(by_name.stdout).strip() in plain(pasted.stdout),
      plain(pasted.stdout)[:400])
check("الشرح بيقول المكان", "المكان:" in plain(pasted.stdout)
      and bool(__import__("re").search(r"case\.apl:2:\d+", plain(pasted.stdout))),
      plain(pasted.stdout)[-300:])
check("الشرح بيقول السطر اللي وقع فيه", "السطر: اطبع(10 / س)" in plain(pasted.stdout), plain(pasted.stdout)[-300:])

trace_file = work / "رسالة-الخطأ.txt"
trace_file.write_text(message, encoding="utf-8")
from_file = run(["شرح-خطأ", "--ملف", str(trace_file)])
check("--ملف بيقرا الرسالة من ملف",
      plain(from_file.stdout).strip() == plain(pasted.stdout).strip() and "المكان:" in plain(from_file.stdout),
      plain(from_file.stdout)[:300])

unknown = ' APL-RuntimeError: برنامج.apl:3:7\nخطأ: حاجة غريبة\nالحل: مفيش\nاطبع(1)\n^'
other = run(["شرح-خطأ", unknown])
check("خطأ مش في الجدول بيقول المكان من غير ما يفشل",
      other.returncode == 0 and "برنامج.apl:3:7" in plain(other.stdout), plain(other.stdout) + plain(other.stderr))

# 6. The help line mentions the command.
help_out = run(["مساعدة"])
check("help lists شرح-خطأ", "شرح-خطأ" in help_out.stdout, help_out.stdout[:300])

sys.exit(1 if failures else 0)
