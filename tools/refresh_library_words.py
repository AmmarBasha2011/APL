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

Exit 2 means the map could not be rebuilt honestly: some library could not be
read, the number of libraries that read with no words jumped (a file that was
found but yielded nothing is not a library without words), or the result would
delete a large slice of the map. Nothing is written in
that case, so a caller that runs this before committing stops instead of
shipping a map with words missing.

The transliteration filter is deliberate: the libraries also carry tens of
thousands of transliterated Python names ("إيبلي_ريست_اوث_اوث"), which say
nothing a user would type. Only plain Arabic words go in.
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data" / "libraries.json"
WORDS = ROOT / "data" / "library_words.json"
SOURCES = ROOT / "data" / "library_word_sources.json"
SCAN = ROOT / "data" / "library_word_scan.json"
# Table names that carry library words. KWARGS is here because some libraries put
# named-argument words in their own table (apl-logging's LOGGING_KWARGS holds
# «صيغة»), and a reader that skipped those tables dropped a word the library
# still provides.
SUFFIXES = ("FUNCS", "CONSTANTS", "CONSTS", "METHODS", "PROPS", "KWARGS")
ARABIC_WORD = re.compile(r"^[\u0600-\u06FF][\u0600-\u06FF\s]*$")
# الكلمات اللي اتعملت عشان تحل تعارض مع كلمة لغة، وبتفضل في الخريطة رغم الـ_:
# التسمية بتحل التعارض في المكتبة، ولازم تتحل في خريطة اللغة كمان وإلا الكلمة
# البديلة تبقى غير معروفة للمحرر. المصدر: بيانات صفوف المكتبات بعد تصليح
# 28 ديسمبر (todo-01MAYQ8WP3YZPCMM9QZHQCG2JQ).
#   28 Dec: fastapi  استثناء -> استثناء_ويب، حالة -> حالة_صحة
#            sqlite3  تأكد -> تأكيد_قاعدة
#            datafiles مصفوفة -> مصفوفة_أرقام
# ليه مش قاعدة عامة: أي كلمة فيها _ في المكتبات عددها 98,588، وده اللي الفلتر
# موجود عشانه؛ والقاعدة اللي بتقبل <كلمة لغة>_<مقطع> بتقبل 830 كلمة، مش الأربعة.
RENAMED_WORDS = frozenset({
    "استثناء_ويب", "حالة_صحة", "تأكيد_قاعدة", "مصفوفة_أرقام",
})
HAS_ARABIC = re.compile(r"[\u0600-\u06FF]")
RAW = "https://raw.githubusercontent.com/{repo}/{branch}/{name}_funcs.py"
# A run fetches a funcs file for every library in the catalog, which is minutes of network
# work: too long for one bounded call, and a run that could not finish used to start over
# from nothing. The checkpoint holds what this catalog has already read, so a run that stops
# picks up where it stopped. It is deleted the moment the run writes its map, so the next
# full run reads everything fresh and a stale entry cannot outlive a single run.
# Both the path and the worker count are env-overridable so a caller can point the checkpoint
# elsewhere or raise the workers deliberately. The default stays at 12 (main, 24 Dec: 48
# workers is how a run meets a rate limit or gets throttled halfway through a merge).
PROGRESS = Path(os.environ.get("RLW_PROGRESS")
                or (Path.home() / ".cache" / "apl" / "library_word_progress.json"))
WORKERS = int(os.environ.get("RLW_WORKERS") or "12")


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


def _funcs_names(repo: str, name: str) -> list[str]:
    """The funcs file names to try for one library.

    The catalog is keyed by MODULE name while the repo and its funcs file are
    named after the DISTRIBUTION: catalog name `rpds` lives in repo
    `apl-rpds_py` as `rpds_py_funcs.py`, and `quicksect` lives in
    `apl-quicksectx` as `quicksectx_funcs.py`. Looking only for
    `<module>_funcs.py` read 30 libraries as having no words at all.
    """
    tail = repo.rstrip("/").split("/")[-1]
    if tail.startswith("apl-"):
        tail = tail[len("apl-"):]
    names = [name + "_funcs.py"]
    if tail and tail != name:
        names.append(tail + "_funcs.py")
    return names


def fetch(repo: str, name: str) -> tuple[str, set[str]]:
    """("ok", words), ("missing", set()) or ("error", set()) for one library.

    The three cases must stay apart. "missing" is a file that is not there on
    main or master: that library really has no words we can read, and a job that
    refused on it would stay red forever. "error" is a fetch that failed for any
    other reason (network, timeout, server error): it says nothing about the
    library, and treating it as empty is how a bad minute quietly deletes words
    from the map, so the caller refuses to write on it.
    """
    missing = False
    for filename in _funcs_names(repo, name):
        for branch in ("main", "master"):
            url = RAW.format(repo=repo, branch=branch, name=filename[: -len("_funcs.py")])
            for attempt in range(5):
                try:
                    with urllib.request.urlopen(url, timeout=20) as response:
                        return "ok", table_words(response.read().decode("utf-8", "replace"))
                except urllib.error.HTTPError as error:
                    if error.code == 404:
                        missing = True
                        break
                    if error.code in (403, 429) or error.code >= 500:
                        import time
                        time.sleep(2 * (attempt + 1))
                        continue
                    return "error", set()
                except (urllib.error.URLError, TimeoutError, OSError):
                    import time
                    time.sleep(2 * (attempt + 1))
                    continue
    return ("missing" if missing else "error"), set()


def collect(folders=None) -> tuple[dict[str, set[str]], list[str], list[str]]:
    """(library name -> words it defines, names with no readable file, names that failed)."""
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    found: dict[str, set[str]] = {}
    missing: list[str] = []
    failed: list[str] = []
    if folders:
        for folder in folders:
            for path in sorted(Path(folder).glob("*_funcs.py")):
                found[path.stem[: -len("_funcs")]] = table_words(
                    path.read_text(encoding="utf-8"))
        return found, missing, failed
    # Resume from the checkpoint: only the libraries this catalog has not read yet are fetched.
    done: dict[str, dict] = {}
    if PROGRESS.is_file():
        try:
            state = json.loads(PROGRESS.read_text(encoding="utf-8"))
            if state.get("catalog_size") == len(catalog):
                done = {k: v for k, v in (state.get("results") or {}).items()}
        except (ValueError, OSError):
            done = {}
    todo = [entry for entry in catalog if entry["name"] not in done]
    print(f"checkpoint: {len(done)} of {len(catalog)} libraries already read, "
          f"{len(todo)} to fetch ({WORKERS} workers)")
    results: dict[str, dict] = dict(done)
    lock = threading.Lock()

    def save() -> None:
        PROGRESS.parent.mkdir(parents=True, exist_ok=True)
        tmp = PROGRESS.with_name(PROGRESS.name + ".tmp")
        tmp.write_text(json.dumps({"catalog_size": len(catalog), "results": results},
                                  ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, PROGRESS)

    def work(entry):
        name, (status, words) = entry["name"], fetch(entry["repo"], entry["name"])
        with lock:
            results[name] = {"status": status, "words": sorted(words)}
            if len(results) % 200 == 0:
                save()
        return name, (status, words)

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for _ in pool.map(work, todo):
            pass
    # A single bad fetch used to fail the whole read, which is how the merge gate went red on
    # 25 Dec for a map that had not drifted (PR #844: exit 2, "could not read", a re-run green).
    # Retry the failures once here, inside the same run, before anything is called unreadable.
    # The checkpoint already holds the successes, so this second pass touches only what failed,
    # and a fetch that still fails is reported as unreadable rather than retried forever.
    retry = [e for e in catalog if (results.get(e["name"]) or {}).get("status") == "error"]
    if retry:
        print("retrying %d failed fetch(es) before calling them unreadable: %s"
              % (len(retry), ", ".join(e["name"] for e in retry[:10])))
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for _ in pool.map(work, retry):
                pass
    # Rebuild the three result lists in CATALOG order, never in the order the checkpoint and
    # the fetches happened to finish. build() gives a contested word to the first library that
    # provides it, so an order that depends on what was resumed would move words between
    # libraries: the proof run after a resume reported "changed library 4" against a
    # single-pass run of the same catalog.
    found, missing, failed = {}, [], []
    for entry in catalog:
        rec = results.get(entry["name"])
        if not rec:
            continue
        if rec.get("status") == "ok":
            found[entry["name"]] = set(rec.get("words") or [])
        elif rec.get("status") == "missing":
            missing.append(entry["name"])
        else:
            failed.append(entry["name"])
    # A run that could not read everything keeps its checkpoint so the next one resumes;
    # a run that read everything drops it, so nothing stale survives into the next run.
    if todo:
        save()
    if failed:
        print(f"kept the checkpoint at {PROGRESS} so the next run resumes from it")
    return found, missing, failed


def build(provided: dict[str, set[str]], catalog: dict[str, str]):
    """The word map and its evidence file."""
    reserved = core_words()
    words: dict[str, str] = {}
    sources: dict[str, str] = {}
    for library, table in provided.items():
        for word in sorted(table):
            if not (1 < len(word) <= 20) or word in reserved:
                continue
            plain = bool(ARABIC_WORD.match(word)) or word in RENAMED_WORDS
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
    previous = {}
    if SCAN.is_file():
        try:
            previous = json.loads(SCAN.read_text(encoding="utf-8"))
        except ValueError:
            previous = {}
    provided, missing, failed = collect(folders or None)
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

    if missing:
        print(f"  catalog rows whose repo has no <name>_funcs.py: {len(missing)} ("
              + ", ".join(missing[:10]) + (" ..." if len(missing) > 10 else "") + ")")
    if failed:
        print(f"\nCOULD NOT READ {len(failed)} librar{'y' if len(failed) == 1 else 'ies'}: "
              + ", ".join(failed[:20]) + (" ..." if len(failed) > 20 else ""))
        print("The map cannot be rebuilt from an incomplete read: a failed fetch looks exactly")
        print("like a library with no words, so writing now would delete words that still exist.")
        return 2

    # A jump in libraries that read as having no words is the signature of files that were
    # found but not understood (a stub, a renamed table, a placeholder header). The word map
    # can stay identical while that happens, because a library with no words adds none.
    was_no_words = previous.get("libraries_with_no_words")
    no_words_limit = None
    if isinstance(was_no_words, int):
        no_words_limit = was_no_words + max(10, was_no_words // 10)
        if len(empty) > no_words_limit and "--force" not in argv:
            print(f"\nREFUSING: {len(empty)} libraries read as having no words, and the last run "
                  f"recorded {was_no_words} (line {no_words_limit}).")
            print("A file that was found but yielded nothing is not a library without words.")
            print("Re-run with --force only after checking why the reads came back empty.")
            return 2

    if check:
        drift = bool(removed or added or changed or sources != old_sources)
        if drift:
            print("\nDRIFT: the word map no longer matches the published libraries.")
            print("Run python tools/refresh_library_words.py and review the diff.")
            return 1
        print("\nno drift: the word map matches the published libraries.")
        return 0

    # How many libraries the previous run could read. A big drop between runs is
    # the signature of a fetch problem pretending to be a smaller map, and it is
    # not visible in the word diff when the libraries it lost had few words.
    was = previous.get("libraries_read")
    if isinstance(was, int) and "force" not in " ".join(argv):
        if len(provided) < was - 10:
            print(f"\nREFUSING TO WRITE: only {len(provided)} libraries could be read, "
                  f"and the last run read {was}.")
            print("A drop of more than a handful is a fetch problem, not a smaller catalog.")
            print("Re-run with --force only after checking why the reads failed.")
            return 2

    # A partial read can only lose words, so a large drop means something broke
    # rather than that the libraries changed. Refuse and make a person look.
    if "--force" not in argv and len(removed) > max(50, len(catalog) // 10):
        print(f"\nREFUSING TO WRITE: {len(removed)} of {len(catalog)} words would disappear.")
        print("That is a broken read, not drift. Re-run with --force after reviewing the list.")
        return 2

    dump(WORDS, words)
    dump(SOURCES, sources)
    from datetime import datetime, timezone
    # libraries_with_no_words is recorded, not just printed. "0 without a file" says every
    # library's funcs file was found; it says nothing about whether the file held a word.
    # A file that is found but reads as empty would otherwise move "we could not read this
    # library" into "this library has no words" and then into nothing at all, so the count
    # is kept here and a jump in it refuses to write.
    SCAN.write_text(json.dumps({"libraries_read": len(provided),
                                "libraries_without_file": len(missing),
                                "without_file": sorted(missing),
                                "libraries_with_no_words": len(empty),
                                "no_words": empty[:500],
                                "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
                               ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {WORDS.relative_to(ROOT)} and {SOURCES.relative_to(ROOT)}")
    # The map is written, so the checkpoint has done its job. Keeping it would let a library
    # whose funcs file changed later still be read from an old copy.
    try:
        if PROGRESS.is_file():
            PROGRESS.unlink()
            print(f"cleared the checkpoint {PROGRESS}")
    except OSError:
        # The map is already written, so the checkpoint has done its job. Failing here
        # would throw away a finished run over a file that is only an optimisation.
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
