#!/usr/bin/env python3
"""Checks for a batch of new libraries added to the catalog.

Usage:  python tests/test_new_libraries_batch.py
Reads data/new-libraries-batch1.json (the batch rows) and
data/new-libraries-batch1-dupcheck.jsonl (the duplication proof) and checks them
against data/libraries.json: every row present, no duplicate names, repo shape,
batch size, and one proof line per accepted row.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BATCH = ROOT / "data" / "new-libraries-batch1.json"
PROOF = ROOT / "data" / "new-libraries-batch1-dupcheck.jsonl"
CATALOG = ROOT / "data" / "libraries.json"
failures = []


def check(ok, message):
    print(("PASS " if ok else "FAIL ") + message)
    if not ok:
        failures.append(message)


def norm(name):
    return re.sub(r"[-_.]+", "_", name.lower())


def main():
    rows = json.loads(BATCH.read_text(encoding="utf-8"))
    proof = [json.loads(line) for line in PROOF.read_text(encoding="utf-8").splitlines() if line.strip()]
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    names = [r["name"] for r in rows]
    catalog_by_name = {norm(x["name"]): x for x in catalog}

    check(len(rows) == 100, "batch holds exactly 100 rows (found %d)" % len(rows))
    check(len(set(names)) == len(names), "no duplicate name inside the batch")
    for row in rows:
        check(bool(re.fullmatch(r"AmmarBasha2011/apl-[a-z0-9_]+", row["repo"])),
              "%s: repo shape is AmmarBasha2011/apl-<name>" % row["name"])
        check(row["repo"] == "AmmarBasha2011/apl-" + row["name"],
              "%s: repo name matches the library name" % row["name"])
        entry = catalog_by_name.get(norm(row["name"]))
        check(entry is not None, "%s: row is in data/libraries.json" % row["name"])
        if entry:
            check(entry["repo"] == row["repo"], "%s: catalog repo matches the batch row" % row["name"])
            check(entry["title"].strip() != "", "%s: catalog title is not empty" % row["name"])
        check(not entry["title"].startswith("مكتبة %s — " % row["name"]),
              "%s: title is not the doubled shape" % row["name"])

    accepted = {p["name"] for p in proof if p.get("verdict") == "new"}
    check(accepted == set(names), "the proof file accepts exactly the batch names")
    for p in proof:
        check(p.get("verdict") in ("new", "dup"), "%s: proof verdict is new or dup" % p.get("name"))
        if p.get("verdict") == "dup":
            check(bool(p.get("matching_library")), "%s: duplicate names the matching library" % p.get("name"))
            check(p.get("name") not in names, "%s: a duplicate never lands in the batch" % p.get("name"))

    print()
    if failures:
        print("%d failing checks" % len(failures))
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
