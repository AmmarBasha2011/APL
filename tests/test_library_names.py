"""أسماء المكتبات بالعربي: `عمار ثبت <اسم عربي>`.

بيتأكد إن العنوان العربي («مكتبة aiofiles: ملفات غير متزامنة») والكلمة اللي
المكتبة بتوفّرها («أثر») بيوصلوا لنفس المكتبة اللي الاسم الإنجليزي بيوصلها.

Usage:  python tests/test_library_names.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core import arabic, cli  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:600]))
    if not condition:
        FAILURES.append(name)


# 1. التطبيع بيوحّد أشكال الحرف الواحد.
check("alef forms are unified", arabic.normalize("أحمد") == arabic.normalize("احمد"),
      arabic.normalize("أحمد"))
check("ta marbuta matches ha", arabic.normalize("مكتبة") == arabic.normalize("مكتبه"),
      arabic.normalize("مكتبة"))
check("diacritics are dropped", arabic.normalize("مُتـزامِنة") == "متزامنه",
      arabic.normalize("مُتـزامِنة"))
check("latin case is folded", arabic.normalize("AioFiles") == "aiofiles", arabic.normalize("AioFiles"))
check("tokens split on punctuation", arabic.tokens("اقرأ ملف، إكسل") == ["اقرا", "ملف", "اكسل"],
      arabic.tokens("اقرأ ملف، إكسل"))

# 2. عنوان المكتبة بيرجّع الاسم اللي جواه، في الشكلين.
check("wrapper title gives the name",
      "aiofiles" in cli._title_forms("مكتبة aiofiles للغة APL"),
      cli._title_forms("مكتبة aiofiles للغة APL"))
check("description title gives the name and the description",
      "aiofiles" in cli._title_forms("مكتبة aiofiles: ملفات غير متزامنة")
      and "ملفات غير متزامنة" in cli._title_forms("مكتبة aiofiles: ملفات غير متزامنة"),
      cli._title_forms("مكتبة aiofiles: ملفات غير متزامنة"))

# 3. المطابقة على كتالوج ثابت، من غير شبكة.
INDEX = [
    {"name": "aiofiles", "repo": "AmmarBasha2011/apl-aiofiles",
     "title": "مكتبة aiofiles: ملفات غير متزامنة"},
    {"name": "numpy", "repo": "AmmarBasha2011/apl-numpy", "title": "مكتبة numpy للغة APL"},
    {"name": "requests", "repo": "AmmarBasha2011/apl-requests", "title": "مكتبة requests للغة APL"},
]
saved_index = cli._library_index
cli._library_index = lambda: INDEX
try:
    cases = {
        "requests": "requests",
        "مكتبة requests للغة APL": "requests",
        "مكتبة aiofiles": "aiofiles",
        "aiofiles: ملفات غير متزامنة": "aiofiles",
        "ملفات غير متزامنة": "aiofiles",
        "مكتبة numpy": "numpy",
        "مكتبه numpy": "numpy",
    }
    for typed, expected in cases.items():
        found = cli._index_match(typed)
        check(f"«{typed}» -> {expected}", (found or {}).get("name") == expected, found)

    check("an unknown name matches nothing", cli._index_match("حاجة مش موجودة") is None,
          cli._index_match("حاجة مش موجودة"))
    check("an empty name matches nothing", cli._index_match("") is None, cli._index_match(""))
finally:
    cli._library_index = saved_index

# 4. كلمة من كلمات المكتبة بتوصل لمكتبتها، لما المكتبة تكون في الكتالوج.
from core import library_words  # noqa: E402

word, library = next(iter(sorted(library_words.table().items())))
stub = [{"name": library, "repo": f"AmmarBasha2011/apl-{library}", "title": f"مكتبة {library} للغة APL"}]
cli._library_index = lambda: stub
try:
    found = cli._index_match(word)
    check(f"the word «{word}» finds its library {library}", (found or {}).get("name") == library, found)
finally:
    cli._library_index = saved_index

print()
if FAILURES:
    print(f"{len(FAILURES)} فشل: " + ", ".join(FAILURES))
    sys.exit(1)
print("كل فحوص أسماء المكتبات نجحت")
