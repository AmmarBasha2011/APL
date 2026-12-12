"""ملفات JSON وCSV بكلمات عربية.

Usage:  python tests/test_json_csv.py
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.runner.runtime import _RUNTIME  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apljson"))
env = dict(os.environ, APL_HOME=str(work / "home"), PYTHONIOENCODING="utf-8",
           PYTHONUTF8="1")
failures = 0


def clean(text):
    for mark in ("\u202a", "\u202b", "\u202c", "\u200e", "\u200f", "\u061c"):
        text = text.replace(mark, "")
    return text


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:300]))
    failures += 0 if ok else 1


def attempt(name, thunk):
    """شغّل فحص واحد؛ أي استثناء جواه بيتحسب فشل للفحص ده لوحده."""
    try:
        ok, detail = thunk()
    except Exception as exc:
        ok, detail = False, "%s: %s" % (type(exc).__name__, exc)
    check(name, ok, detail)


def run(src):
    path = work / "case.apl"
    path.write_text(src, encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(path)],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=120)
    return done.returncode, clean(done.stdout), clean(done.stderr)


namespace = {}
exec(compile(_RUNTIME, "<runtime>", "exec"), namespace)
f = {name: namespace.get(name) for name in
     ("إلى_json", "من_json", "اقرأ_json", "اكتب_json", "اقرأ_csv", "اكتب_csv", "إلى_csv")}

MISSING = [k for k, v in f.items() if v is None]


def call(name, *args, **kwargs):
    fn = f.get(name)
    if fn is None:
        raise RuntimeError("الدالة %s مش موجودة" % name)
    return fn(*args, **kwargs)


check("الدوال السبعة موجودة", not MISSING, MISSING)

مسار = work / "بيانات.json"
csv_path = work / "درجات.csv"


# --- JSON ----------------------------------------------------------------
def c_json_arabic():
    نص = call("إلى_json", {"اسم": "علي", "درجات": [9, 8]})
    return ("علي" in نص and "\\u" not in نص, نص)


def c_json_lines():
    نص = call("إلى_json", {"اسم": "علي", "درجات": [9, 8]})
    return ("\n" in نص, نص)


def c_json_roundtrip():
    نص = call("إلى_json", {"اسم": "علي", "درجات": [9, 8]})
    عاد = call("من_json", نص)
    return (عاد == {"اسم": "علي", "درجات": [9, 8]}, عاد)


def c_json_bad():
    try:
        call("من_json", "مش json")
    except ValueError as خطأ:
        return ("JSON" in str(خطأ), str(خطأ))
    return (False, "مفيش خطأ")


def c_json_write():
    call("اكتب_json", str(مسار), {"اسم": "سارة", "سن": 20})
    return (مسار.exists(), مسار)


def c_json_read():
    مقروء = call("اقرأ_json", str(مسار))
    return (مقروء == {"اسم": "سارة", "سن": 20}, مقروء)


def c_json_disk():
    محتوى = مسار.read_text(encoding="utf-8")
    return ("سارة" in محتوى, محتوى)


def c_json_missing():
    try:
        call("اقرأ_json", str(work / "مش-موجود.json"))
    except ValueError as خطأ:
        return ("مش موجود" in str(خطأ), str(خطأ))
    return (False, "مفيش خطأ")


attempt("إلى_json: العربي مش مهرّب", c_json_arabic)
attempt("إلى_json: بيفصل بسطرين", c_json_lines)
attempt("من_json: بيرجّع نفس القاموس", c_json_roundtrip)
attempt("من_json: نص غلط بيرمي ValueError عربي", c_json_bad)
attempt("اكتب_json: الملف اتكتب", c_json_write)
attempt("اقرأ_json: بيرجّع العربي صح", c_json_read)
attempt("الملف على القرص فيه العربي مش مهرّب", c_json_disk)
attempt("اقرأ_json: ملف مش موجود برسالة عربية", c_json_missing)


# --- CSV -----------------------------------------------------------------
def c_csv_write_read():
    call("اكتب_csv", str(csv_path), [{"الاسم": "علي", "الدرجة": 9},
                                     {"الاسم": "سارة", "الدرجة": 10}])
    صفوف = call("اقرأ_csv", str(csv_path))
    return (len(صفوف) == 2, صفوف)


def c_csv_columns():
    صفوف = call("اقرأ_csv", str(csv_path))
    return (bool(صفوف) and list(صفوف[0].keys()) == ["الاسم", "الدرجة"], صفوف)


def c_csv_values():
    صفوف = call("اقرأ_csv", str(csv_path))
    return (len(صفوف) == 2 and صفوف[0].get("الاسم") == "علي"
            and صفوف[1].get("الدرجة") == "10", صفوف)


def c_csv_bom():
    return (csv_path.read_bytes().startswith(b"\xef\xbb\xbf"), csv_path.read_bytes()[:5])


def c_csv_text():
    نص_csv = call("إلى_csv", [{"أ": 1, "ب": 2}])
    return ("أ,ب" in نص_csv and "1,2" in نص_csv, نص_csv)


def c_csv_empty():
    try:
        call("اكتب_csv", str(work / "فاضي.csv"), [])
    except ValueError as خطأ:
        return ("صفوف" in str(خطأ), str(خطأ))
    return (False, "مفيش خطأ")


attempt("اكتب_csv واقرأ_csv: صفين", c_csv_write_read)
attempt("اقرأ_csv: أسماء الأعمدة عربية", c_csv_columns)
attempt("اقرأ_csv: القيم صح", c_csv_values)
attempt("اكتب_csv: BOM للاكسل", c_csv_bom)
attempt("إلى_csv: بيرجّع نص", c_csv_text)
attempt("اكتب_csv: مفيش صفوف برسالة عربية", c_csv_empty)


# --- من APL ---------------------------------------------------------------
def c_apl_json():
    code, out, err = run('اكتب_json("%s", {"اسم": "علي"})\n'
                         'د = اقرأ_json("%s")\n'
                         'اطبع(د["اسم"])\n' % (work / "apl.json", work / "apl.json"))
    return (code == 0 and "علي" in out, (code, out, err))


def c_apl_csv():
    code, out, err = run('اكتب_csv("%s", [{"الاسم": "علي", "الدرجة": 9}])\n'
                         'صفوف = اقرأ_csv("%s")\n'
                         'اطبع(صفوف[0]["الاسم"], صفوف[0]["الدرجة"])\n'
                         % (work / "apl.csv", work / "apl.csv"))
    return (code == 0 and "علي" in out and "9" in out, (code, out, err))


def c_apl_compact():
    code, out, err = run('اطبع(إلى_json({"أ": 1}, 0))\n')
    return (code == 0 and '{"أ": 1}' in out, (code, out, err))


attempt("APL: اكتب واقرأ JSON", c_apl_json)
attempt("APL: اكتب واقرأ CSV", c_apl_csv)
attempt("APL: إلى_json من غير مسافات", c_apl_compact)

print()
print("كل اختبارات JSON وCSV نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)
