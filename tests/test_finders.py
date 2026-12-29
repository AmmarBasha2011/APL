"""tools/finders/finders.apl: English word in, the Arabic APL word out.

The finder is run the way a person runs it (as a program), so what is tested is
what the user gets. Every word it answers with is read from the language's own
source, so the checks below compare against the language, not against a list
written here.

Usage:  python tests/test_finders.py
"""
import json
import os
import subprocess
import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FINDER = ROOT / "tools" / "finders" / "finders.apl"
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

BIDI = "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f"


def clean(text):
    text = str(text or "")
    for mark in BIDI:
        text = text.replace(mark, "")
    return text


F = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:600]))
    if not ok:
        F.append(name)


#: مكتبات فاضية: النتيجة لازم تبقى هي نفسها سواء المستخدم مسطّب مكتبات أو لأ.
EMPTY_LIBRARIES = tempfile.mkdtemp(prefix="apl-finders-libs-")
FINDER_ENV = dict(os.environ, APL_LIBRARIES=EMPTY_LIBRARIES,
                  APL_HOME=str(Path(EMPTY_LIBRARIES).parent / "apl-finders-home"))


def finder(*args, stdin=None):
    return subprocess.run(
        [sys.executable, str(ROOT / "apl.py"), "شغل", str(FINDER), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=str(ROOT), input=stdin, env=FINDER_ENV,
    )


def batch(words):
    run = finder("--json-قائمة", *words)
    if run.returncode != 0:
        return {}
    try:
        data = json.loads(clean(run.stdout))
    except ValueError:
        return {}
    return {item["query"]: item["hits"] for item in data.get("results", [])}


# عشرين كلمة إنجليزي شائعة: لازم كل واحدة توصل للكلمة العربية الصح من أول نتيجة.
ENGLISH = [
    ("sort", "فرز"), ("len", "طول"), ("max", "أقصى"), ("min", "أدنى"),
    ("range", "نطاق"), ("split", "تقسيم"), ("join", "ضم"), ("replace", "استبدال"),
    ("upper", "علوي"), ("lower", "سفلي"), ("strip", "تقليم"), ("append", "أضف"),
    ("keys", "المفاتيح"), ("values", "القيم"), ("get", "اجلب"), ("open", "فتح"),
    ("read", "اقرأ"), ("write", "اكتب"), ("pi", "ط"), ("print", "اطبع"),
]
hits_en = batch([word for word, _ in ENGLISH])
for word, expected in ENGLISH:
    got = hits_en.get(word) or []
    first = got[0]["word"] if got else ""
    check(f"English «{word}» → «{expected}»", first == expected,
          [item["word"] for item in got[:3]])

# عشرين كلمة عربي: لازم ترجع الاسم الإنجليزي الصح من أول نتيجة.
ARABIC = [
    ("فرز", "sort"), ("طول", "len"), ("أقصى", "max"), ("أدنى", "min"),
    ("نطاق", "range"), ("تقسيم", "split"), ("ضم", "join"), ("استبدال", "replace"),
    ("علوي", "upper"), ("سفلي", "lower"), ("تقليم", "strip"), ("أضف", "append"),
    ("المفاتيح", "keys"), ("القيم", "values"), ("اجلب", "get"), ("فتح", "open"),
    ("اقرأ", "read"), ("اكتب", "write"), ("جذر", "sqrt"), ("تطبيع", ""),
]
hits_ar = batch([word for word, _ in ARABIC])
for word, expected in ARABIC:
    got = hits_ar.get(word) or []
    first = got[0]["english"] if got else ""
    check(f"Arabic «{word}» → «{expected or 'كلمة لغة بلا مقابل واحد'}»", first == expected,
          [(item["word"], item["english"], item["kind"]) for item in got[:3]])

# sqrt مش في اللغة نفسها: الكلمة بتاعة مكتبة math، والنتيجة لازم تقول كده.
sqrt_hits = hits_en.get("sqrt") or batch(["sqrt"]).get("sqrt") or []
check("sqrt comes from the math library, not from the language",
      bool(sqrt_hits) and sqrt_hits[0]["library"] == "math"
      and sqrt_hits[0]["target"] == "math.sqrt",
      sqrt_hits[:1])
sqrt_text = clean(finder("sqrt").stdout)
check("a library word tells you how to install it",
      "عمار مكتبة تحميل math" in sqrt_text, sqrt_text[:300])

# نفس الحاجة بأشكال مختلفة: sqrt و square root و جذر لازم يوصلوا لنفس الكلمة.
square = clean(finder("square root").stdout)
check("«square root» reaches the same word as «sqrt»",
      "جذر" in square.split("\n")[3] if len(square.split("\n")) > 3 else "جذر" in square,
      square[:300])

# كل مثال في الملف لازم يكون كود وناتج، ومفتاحه لازم يكون مدخل موجود فعلًا.
examples_file = ROOT / "tools" / "finder_examples.json"
examples = json.loads(examples_file.read_text(encoding="utf-8")).get("examples", {}) if examples_file.is_file() else {}
check("the verified examples file holds at least 150 examples", len(examples) >= 150, len(examples))
check("every example has code and a printed result",
      all(isinstance(v, dict) and v.get("code") and v.get("out") for v in examples.values()),
      [k for k, v in examples.items() if not (v.get("code") and v.get("out"))][:5])

export = finder("--تصدير")
keys = set()
if export.returncode == 0:
    try:
        data = json.loads(clean(export.stdout))
        keys = {f'{e["word"]}|{e["kind"]}|{e["target"]}' for e in data.get("entries", [])}
    except ValueError:
        keys = set()
check("every saved example still matches an entry the finder derives",
      bool(keys) and set(examples) <= keys, sorted(set(examples) - keys)[:5])

categories = clean(finder("--فئات").stdout)
check("--فئات lists the categories", "نصوص" in categories and "كلمات اللغة" in categories, categories[:300])
check("--فئة نصوص browses one category",
      "تقليم" in clean(finder("--فئة", "نصوص").stdout))

sources = clean(finder("--قاعدة").stdout)
check("--قاعدة names the source files and says there is no hand-written table",
      "core/runner/patterns.py" in sources and "core/runner/runtime.py" in sources
      and "مفيش جدول مكتوب بالإيد" in sources, sources[:400])

missing = clean(finder("نص عشوائي مش موجود").stdout)
check("a query with no answer says «مفيش» and still suggests three things",
      "مفيش" in missing and "أقرب ٣ حاجات" in missing, missing[:400])

interactive = clean(finder(stdin="sort\n:خروج\n").stdout)
check("the interactive mode answers a typed word and exits on :خروج",
      "فرز" in interactive and "سلام" in interactive, interactive[-300:])

# ملف الأمثلة لازم يكون متجدّد مع الكلمات الحالية، مش منسوخ من نسخة قديمة.
fresh = subprocess.run([sys.executable, str(ROOT / "tools" / "build_finder_examples.py"), "--check"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(ROOT))
check("tools/finder_examples.json is up to date with the current words",
      fresh.returncode == 0, clean(fresh.stdout)[-400:])

print()
if F:
    print(f"{len(F)} فشل: " + ", ".join(F))
    sys.exit(1)
print("كل فحوص APL Finders نجحت")
