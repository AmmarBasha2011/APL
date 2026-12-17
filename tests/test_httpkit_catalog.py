"""httpkit is in the catalogue, and its words point at it when it is not installed.

Usage:  python tests/test_httpkit_catalog.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.library_words import library_for  # noqa: E402

failures = 0


def check(name, ok):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name)
    failures += 0 if ok else 1


catalog = {i["name"]: i for i in json.loads((ROOT / "data" / "libraries.json").read_text(encoding="utf-8"))}
check("httpkit is in the catalogue", catalog.get("httpkit", {}).get("repo") == "AmmarBasha2011/apl-httpkit")
for word in ("خادم_ويب", "طلب_نص", "طلب_json", "ارسل_json", "نزّل_ملف", "قالب_نص"):
    check("word %s maps to httpkit" % word, library_for(word) == "httpkit")
check("hijridate is in the catalogue", catalog.get("hijridate", {}).get("repo") == "AmmarBasha2011/apl-hijridate")
for word in ("هجري_اليوم", "هجري_من_ميلادي", "ميلادي_من_هجري", "نسّق_هجري", "مدى_ام_القرى",
             "اسم_شهر_هجري", "عدد_ايام_شهر_هجري"):
    check("word %s maps to hijridate" % word, library_for(word) == "hijridate")
check("draw is in the catalogue", catalog.get("draw", {}).get("repo") == "AmmarBasha2011/apl-draw")
check("word لوحة_رسم maps to draw", library_for("لوحة_رسم") == "draw")
check("charts is in the catalogue", catalog.get("charts", {}).get("repo") == "AmmarBasha2011/apl-charts")
for word in ("رسم_أعمدة", "رسم_خطوط", "رسم_دائري"):
    check("word %s maps to charts" % word, library_for(word) == "charts")
sys.exit(1 if failures else 0)
