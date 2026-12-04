#!/usr/bin/env python3
"""Regenerate the library word map straight from the published libraries.

data/library_words.json says which library provides which word. It is what the
compiler uses to tell a user "«احذف» كلمة من مكتبة requests" when the word is
missing. It is only useful if it matches the libraries that people install, so
this tool rebuilds it from the libraries themselves, and keeps a small evidence
file (data/library_word_sources.json) that the offline checks can verify
against.

    python tools/refresh_library_words.py            # rewrite both files
    python tools/refresh_library_words.py --check    # compare only, exit 1 on drift
    python tools/refresh_library_words.py --local DIR  # read <name>_funcs.py from DIR

The transliteration filter is deliberate: the libraries also carry tens of
thousands of transliterated Python names ("إيبلي_ريست_اوث_اوث"), which say
nothing a user would type. Only plain Arabic words go in.
"""
from __future__ import annotations

import ast
import json
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data" / "libraries.json"
WORDS = ROOT / "data" / "library_words.json"
SOURCES = ROOT / "data" / "library_word_sources.json"
SUFFIXES = ("FUNCS", "CONSTANTS", "CONSTS", "METHODS", "PROPS")
ARABIC_WORD = re.compile(r"^[\u0600-\u06FF][\u0600-\u06FF\s]*$")
HAS_ARABIC = re.compile(r"[\u0600-\u06FF]")
RAW = "https://raw.githubusercontent.com/{repo}/{branch}/{name}_funcs.py"


def core_words() -> set[str]:
    """Words the language itself owns; a library word equal to one of them is a
    collision the compiler resolves in the language's favour, so it never goes
    into the map."""
    sys.path.insert(0, str(ROOT))
    from core.runner import patterns
    from core.runner.interactive import KEYWORDS
    return (set(KEYWORDS) | set(patterns._INLINE_FUNCS)
            | set(patterns._LANGUAGE_LOGIC_WORDS)
            | set(patterns._METHOD_ALIASES) | set(patterns._ATTRIBUTE_ALIASES)
            | {"صحيح", "نص", "عشري", "منطق"})


def table_words(source: str) -> set[str]:
    """Every word a library's word tables define.

    Tables are plain dicts in most libraries, but a few build them with a dict
    comprehension, which a literal-only reader silently skipped and then
    reported the whole library as having no words at all.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set()
    words: set[str] = set()
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id.endswith(SUFFIXES)):
            continue
        if not isinstance(node.value, (ast.Dict, ast.DictComp)):
            continue
        for sub in ast.walk(node.value):
            if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                word = sub.value.strip()
                # Keys are bare words; targets like "_apl_httpkit.طلب_نص" are not.
                if word and HAS_ARABIC.search(word) and "." not in word and len(word) <= 40:
                    words.add(word)
    return words


def fetch(repo: str, name: str) -> set[str]:
    for branch in ("main", "master"):
        url = RAW.format(repo=repo, branch=branch, name=name)
        for attempt in range(3):
            try:
                with urllib.request.urlopen(url, timeout=20) as response:
                    return table_words(response.read().decode("utf-8", "replace"))
            except urllib.error.HTTPError as error:
                if error.code in (403, 429):
                    import time
                    time.sleep(2 * (attempt + 1))
                    continue
                break
            except (urllib.error.URLError, TimeoutError, OSError):
                break
    return set()


def collect(folders=None) -> dict[str, set[str]]:
    """library name -> the words it really defines."""
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    found: dict[str, set[str]] = {}
    if folders:
        for folder in folders:
            for path in sorted(Path(folder).glob("*_funcs.py")):
                found[path.stem[: -len("_funcs")]] = table_words(
                    path.read_text(encoding="utf-8"))
        return found
    def work(entry):
        return entry["name"], fetch(entry["repo"], entry["name"])
    with ThreadPoolExecutor(max_workers=12) as pool:
        for name, words in pool.map(work, catalog):
            found[name] = words
    return found


def build(provided: dict[str, set[str]], catalog: dict[str, str]):
    """The word map and its evidence file."""
    reserved = core_words()
    words: dict[str, str] = {}
    sources: dict[str, str] = {}
    for library, table in provided.items():
        for word in sorted(table):
            if not (1 < len(word) <= 20) or word in reserved:
                continue
            plain = bool(ARABIC_WORD.match(word))
            # Retention: a word the catalog already carries stays as long as the
            # library really provides it, even when it would not be added today
            # (older entries include Arabic words with underscores, like
            # «طلب_نص» and «رسم_أعمدة», which users do type). The filter only
            # decides what gets ADDED, never what gets taken away.
            if plain or word in catalog:
                words.setdefault(word, library)
            if plain or word in catalog:
                sources.setdefault(word, library)
    return words, sources


def dump(path: Path, table: dict[str, str]) -> None:
    path.write_text(json.dumps(table, ensure_ascii=False, indent=0, sort_keys=True) + "\n",
                    encoding="utf-8")


def main(argv: list[str]) -> int:
    check = "--check" in argv
    folders = []
    if "--local" in argv:
        folders = argv[argv.index("--local") + 1:]
    catalog = json.loads(WORDS.read_text(encoding="utf-8"))
    provided = collect(folders or None)
    words, sources = build(provided, catalog)
    old_sources = json.loads(SOURCES.read_text(encoding="utf-8")) if SOURCES.is_file() else {}

    removed = sorted(set(catalog) - set(words))
    added = sorted(set(words) - set(catalog))
    changed = sorted(w for w in set(catalog) & set(words) if catalog[w] != words[w])
    empty = sorted(name for name, table in provided.items() if not table)
    print(f"libraries read: {len(provided)} ({len(empty)} with no words)")
    print(f"word map: {len(catalog)} -> {len(words)} words")
    print(f"  removed {len(removed)}, added {len(added)}, changed library {len(changed)}")
    if removed:
        print("  removed:", ", ".join(removed[:20]) + (" ..." if len(removed) > 20 else ""))
    if added:
        print("  added:", ", ".join(added[:20]) + (" ..." if len(added) > 20 else ""))
    if empty:
        print("  libraries with no words:", ", ".join(empty[:10]))

    if check:
        drift = bool(removed or added or changed or sources != old_sources)
        if drift:
            print("\nDRIFT: the word map no longer matches the published libraries.")
            print("Run python tools/refresh_library_words.py and review the diff.")
            return 1
        print("\nno drift: the word map matches the published libraries.")
        return 0

    dump(WORDS, words)
    dump(SOURCES, sources)
    print(f"wrote {WORDS.relative_to(ROOT)} and {SOURCES.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
