#!/usr/bin/env python3
"""Build tools/finder_libraries.json: the Arabic words of the standard-library wrappers.

APL ships no vocabulary of its own; the words for Python's own modules live in
one published library per module (`apl-math`, `apl-json`, ...). APL Finders
answers "what is `sqrt` in Arabic", and for that it needs the word tables of
those libraries. Fetching them at query time would mean a network call (and a
network warning) on every run, so this tool fetches them once and writes the
map next to the finder.

Which libraries: the catalog names that are also modules of the Python running
this tool (`sys.stdlib_module_names`), so the list comes from Python, not from a
hand-written table. The tables inside each library are read with `ast`; nothing
is guessed, and a word that a library does not define is not in the file.

Usage:
    python tools/build_finder_libraries.py            # fetch and write
    python tools/build_finder_libraries.py --check    # fail if stale
"""
from __future__ import annotations

import ast
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "tools" / "finder_libraries.json"
RAW = "https://raw.githubusercontent.com/{repo}/main/{name}_funcs.py"
TABLES = ("FUNCS", "CONSTANTS", "CONSTS", "METHODS", "PROPS")


def utf8_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def wrappers() -> list[dict]:
    """Catalog libraries whose name is a module of this Python."""
    catalog = json.loads((ROOT / "data" / "libraries.json").read_text(encoding="utf-8"))
    std = set(sys.stdlib_module_names)
    return sorted((item for item in catalog if item["name"] in std), key=lambda x: x["name"])


def tables(source: str) -> dict:
    """{Arabic word: python target} from one library's word tables."""
    found = {}
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return found
    for node in tree.body:
        if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Dict):
            continue
        if not any(isinstance(t, ast.Name) and t.id.endswith(TABLES) for t in node.targets):
            continue
        try:
            table = ast.literal_eval(node.value)
        except ValueError:
            continue
        if not isinstance(table, dict):
            continue
        for word, target in table.items():
            if isinstance(word, str) and isinstance(target, str) and word not in found:
                found[word] = target
    return found


def fetch(entry: dict) -> dict:
    url = RAW.format(repo=entry["repo"], name=entry["name"])
    with urllib.request.urlopen(url, timeout=20) as response:
        return tables(response.read().decode("utf-8"))


def build() -> dict:
    words, failed = {}, {}
    for entry in wrappers():
        try:
            table = fetch(entry)
        except (urllib.error.URLError, OSError, ValueError) as error:
            failed[entry["name"]] = str(error)[:120]
            continue
        for word, target in table.items():
            if word not in words:
                words[word] = {"target": target, "library": entry["name"]}
    return {
        "version": 1,
        "about": "كلمات المكتبات اللي بتلف وحدات بايثون القياسية. "
                 "بيتولّد بـ tools/build_finder_libraries.py من جداول المكتبات نفسها.",
        "libraries": len(wrappers()) - len(failed),
        "words": dict(sorted(words.items())),
        "failed": failed,
    }


def main(argv: list[str]) -> int:
    utf8_streams()
    if "--check" in argv:
        data = json.loads(TARGET.read_text(encoding="utf-8")) if TARGET.is_file() else {}
        expected = {item["name"] for item in wrappers()}
        missing = sorted(name for name in expected
                         if not any(info["library"] == name for info in data.get("words", {}).values()))
        if missing:
            print("tools/finder_libraries.json ناقص مكتبات: " + "، ".join(missing))
            print("شغّل: python tools/build_finder_libraries.py")
            return 1
        print(f"كلمات المكتبات: {len(data.get('words', {}))} كلمة من {data.get('libraries', 0)} مكتبة")
        return 0
    built = build()
    TARGET.write_text(json.dumps(built, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"اتكتب {TARGET.name}: {len(built['words'])} كلمة من {built['libraries']} مكتبة")
    if built["failed"]:
        print("فشل التحميل: " + "، ".join(built["failed"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
