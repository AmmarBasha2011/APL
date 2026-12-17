#!/usr/bin/env python3
"""Catalog health page: per library, the word count and the last successful smoke.

A library with a handful of words is easy to miss in a 4,000-row catalog, so the
page puts word count first and marks thin libraries (under THIN words).

Inputs (all optional, the page is built from whatever exists):
  data/libraries.json              the catalog
  --state FILE                     library_smoke.py state (rows carry status and "at" date)
  --counts FILE                    JSON {name: word rows}; --fetch fills it from the library repos
  --fetch                          read <name>_funcs.py of every library (read only, no writes to them)
  --status FILE                    the nightly status.json, for one aggregate line at the top

    python tools/build_health.py --fetch --counts counts.json --state state.json --out health.md
    python tools/build_health.py --counts counts.json --json
"""
from __future__ import annotations

import ast
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data" / "libraries.json"
SUFFIXES = ("FUNCS", "CONSTANTS", "CONSTS", "METHODS", "PROPS")
THIN = 10
NO_RECORD = "لسه مفيش سجل"
RAW = "https://raw.githubusercontent.com/{repo}/main/{name}_funcs.py"


def count_rows(source):
    """Rows in the word tables of a <name>_funcs.py source, or None if it does not parse."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    total = 0
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.endswith(SUFFIXES):
                    total += len(node.value.keys)
    return total


def fetch_count(item):
    url = RAW.format(repo=item["repo"], name=item["name"])
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "apl-health"}), timeout=30) as r:
            return item["name"], count_rows(r.read().decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001 - unreachable library is reported as unknown
        return item["name"], None


def fetch_counts(catalog, counts, workers=16):
    todo = [i for i in catalog if i.get("name") not in counts or counts[i["name"]] is None]
    with ThreadPoolExecutor(workers) as pool:
        for name, n in pool.map(fetch_count, todo):
            counts[name] = n
    return counts


def rows(catalog, counts, state):
    out = []
    for item in catalog:
        name = item["name"]
        words = counts.get(name)
        smoke = state.get(name) or {}
        status = smoke.get("status") or ("ok" if smoke.get("ok") else ("fail" if smoke else None))
        out.append({"name": name, "words": words,
                    "thin": words is not None and words < THIN,
                    "smoke": status or "not tested",
                    "last_ok": smoke.get("at") if status == "ok" else None,
                    "detail": smoke.get("detail") or ""})
    out.sort(key=lambda r: (r["words"] is None, r["words"] if r["words"] is not None else 0, r["name"]))
    return out


def summary(table):
    known = [r for r in table if r["words"] is not None]
    return {"libraries": len(table), "counted": len(known), "unknown": len(table) - len(known),
            "thin": sum(r["thin"] for r in table), "zero": sum(1 for r in known if r["words"] == 0),
            "smoke_ok": sum(r["smoke"] == "ok" for r in table),
            "smoke_failed": sum(r["smoke"] in ("fail", "timeout") for r in table),
            "not_tested": sum(r["smoke"] == "not tested" for r in table), "thin_limit": THIN}


def as_markdown(table, nightly=None):
    s = summary(table)
    lines = ["# صحة الكتالوج", ""]
    if nightly:
        lines += [f"آخر فحص ليلي: {nightly.get('date') or '؟'} — "
                  f"{nightly.get('libraries_present') or '؟'} مكتبة موجودة، "
                  f"{nightly.get('import_ok') or '؟'} استيراد ناجح، "
                  f"{len(nightly.get('broken') or [])} مكسورة، "
                  f"{len(nightly.get('conflicts') or [])} تعارض حزم.", ""]
    lines += [
             f"**{s['libraries']}** مكتبة. كلمات محسوبة لـ {s['counted']} ({s['unknown']} مش متاحة وقت البناء).",
             f"**{s['thin']}** مكتبة رفيعة (أقل من {THIN} كلمات)، منهم {s['zero']} من غير ولا كلمة.",
             f"الفحص: {s['smoke_ok']} شغالة، {s['smoke_failed']} فاشلة، {s['not_tested']} لسه ما اتفحصتش.", "",
             "العدد = صفوف جداول الكلمات في ملف المكتبة (دوال، ثوابت، دوال بعد النقطة، خصائص).", "",
             ("آخر فحص ناجح: «لسه مفيش سجل» معناها إن فحص المكتبات (library_smoke) ما سجّلش المكتبة دي "
              "لسه. مش معناها إنها فاشلة. التاريخ بيظهر أول ما الفحص يعدّيها."), "",
             "## المكتبات الرفيعة", "", "| المكتبة | الكلمات | آخر فحص ناجح |", "|---|---|---|"]
    for r in table:
        if r["thin"]:
            lines.append(f"| `{r['name']}` | {r['words']} | {r['last_ok'] or NO_RECORD} |")
    lines += ["", "## كل المكتبات", "", "| المكتبة | الكلمات | الفحص | آخر فحص ناجح |", "|---|---|---|---|"]
    for r in table:
        w = "؟" if r["words"] is None else r["words"]
        lines.append(f"| `{r['name']}` | {w} | {r['smoke']} | {r['last_ok'] or NO_RECORD} |")
    return "\n".join(lines) + "\n"


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return default


def main(argv):
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أي طباعة عربي
    # ويوقف الأداة (بناء alpha.27 وقف كده). نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    def opt(flag):
        return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else None
    catalog = load_json(opt("--catalog") or CATALOG, [])
    counts = load_json(opt("--counts"), {}) if opt("--counts") else {}
    state = load_json(opt("--state"), {}) if opt("--state") else {}
    nightly = load_json(opt("--status"), None) if opt("--status") else None
    if "--fetch" in argv:
        fetch_counts(catalog, counts)
        if opt("--counts"):
            Path(opt("--counts")).write_text(json.dumps(counts, ensure_ascii=False), encoding="utf-8")
    table = rows(catalog, counts, state)
    if "--json" in argv:
        print(json.dumps({"summary": summary(table), "nightly": nightly, "libraries": table},
                         ensure_ascii=False, indent=1))
        return 0
    text = as_markdown(table, nightly)
    if opt("--out"):
        Path(opt("--out")).write_text(text, encoding="utf-8")
        print(f"كتبت {opt('--out')} ({summary(table)['thin']} مكتبة رفيعة)")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
