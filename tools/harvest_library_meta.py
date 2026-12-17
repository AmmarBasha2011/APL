#!/usr/bin/env python3
"""Fill data/library_meta.json: licence, last update, words, tests, category.

The catalog (`data/libraries.json`) knows only a name, a repo and a title, so
search cannot filter by anything. Every entry is one of the project's own
`apl-<name>` repos, and each of those carries everything the filter needs:

  * `apl-library.json`   licence, wrapped package, keywords
  * `<name>_funcs.py`    the Arabic word tables, so the word count is exact
  * the root listing     whether the repo has a tests directory or CI
  * the repo itself      last push, archived flag, stars
  * PyPI classifiers     the category, for the wrapped package

One GraphQL request answers for 100 repos at once, and the file reads are
plain raw.githubusercontent fetches, which do not spend the API budget, so a
full harvest is about 70 API calls plus one raw read per library.

    python3 tools/harvest_library_meta.py             # fill what is missing
    python3 tools/harvest_library_meta.py --refresh   # re-read, ETag-aware
    python3 tools/harvest_library_meta.py --limit 20  # a smoke run

It is resumable: the output file is written after every page, and a restart
skips what is already in it. It stops on 403 or a secondary limit instead of
retrying into it, and it keeps at or under one API request a second.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data" / "libraries.json"
TARGET = ROOT / "data" / "library_meta.json"
ETAGS = ROOT / ".cache" / "harvest_etags.json"
TOKEN_FILE = Path(os.environ.get(
    "APL_GITHUB_TOKEN_FILE",
    "/home/sandbox/.vault/github-token-ammarbasha2011-3a3e9d/password"))

GRAPHQL = "https://api.github.com/graphql"
RAW = "https://raw.githubusercontent.com/{repo}/HEAD/{path}"
PYPI = "https://pypi.org/pypi/{package}/json"
PAGE = 100

SUFFIXES = ("FUNCS", "CONSTANTS", "CONSTS", "METHODS", "PROPS")
ARABIC_WORD = re.compile(r"^[\u0600-\u06FF][\u0600-\u06FF\s]*$")
HAS_ARABIC = re.compile(r"[\u0600-\u06FF]")

# The twelve categories a student browses by, in the order they should appear.
# Each one owns classifier fragments; the first fragment that matches wins, and
# a library that matches nothing is «غير مصنّف» rather than guessed at.
CATEGORIES = [
    ("علم البيانات", ("data science", "machine learning", "deep learning",
                      "artificial intelligence", "neural", "statistics")),
    ("تحليل بيانات", ("data analysis", "data analytics", "data processing",
                      "dataframe", "dataframe", "scientific")),
    ("ويب", ("web", "http", "wsgi", "asgi", "flask", "django", "url")),
    ("قواعد بيانات", ("database", "sql", "orm", "db-", "postgres", "mysql",
                      "sqlite", "mongo")),
    ("شبكات", ("network", "socket", "networking", "protocol", "ftp", "smtp")),
    ("أمن وتشفير", ("security", "cryptograph", "encryption", "hash", "auth",
                    "certificate")),
    ("وسائط", ("multimedia", "audio", "video", "image", "photo", "music",
               "imaging")),
    ("رسومات", ("graphics", "visualization", "plot", "chart", "drawing")),
    ("علوم", ("science", "math", "engineering", "physics", "chemistry",
              "biology", "geograph", "astronom")),
    ("نصوص ولغات", ("text processing", "natural language", "nlp", "unicode",
                    "internationalization", "localization", "language",
                    "parsing", "template", "markdown", "string")),
    ("نظام وملفات", ("system", "filesystem", "file", "operating system",
                     "command line", "shell", "process", "path", "archive",
                     "compression", "os ") ),
    ("أدوات", ("utilities", "development tools", "build tools", "testing",
               "debugger", "logging", "packaging", "cli", "quality")),
]
UNCATEGORISED = "غير مصنّف"


def category_from(classifiers, keywords=(), title=""):
    """The Arabic category for one library, from its PyPI classifiers.

    Only Topic and Framework classifiers are read. Every package carries
    "Programming Language :: Python :: 3" and "License :: ...", and matching
    those would file the whole catalog under one category.
    """
    haystacks = []
    topics = [str(c).lower() for c in classifiers or ()
              if str(c).startswith(("Topic ::", "Framework ::"))]
    if topics:
        haystacks.append(" ".join(topics))
    if keywords:
        haystacks.append(" ".join(str(k).lower() for k in keywords))
    if title:
        haystacks.append(str(title).lower())
    for haystack in haystacks:
        for name, fragments in CATEGORIES:
            for fragment in fragments:
                if fragment in haystack:
                    return name
    return UNCATEGORISED


def table_words(source: str) -> set[str]:
    """Every Arabic word a library's word tables define.

    No length cap here: the word map drops long transliterated names because
    they say nothing a user would type, but a count of what the library defines
    has to include them, or a whole library reads as empty.
    """
    import ast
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
                if word and HAS_ARABIC.search(word) and "." not in word:
                    words.add(word)
    return words


def count_words(source: str) -> int:
    """How many words the library adds, transliterated names included."""
    return len(table_words(source))


def count_plain_words(source: str) -> int:
    """How many of those a user can actually type: plain Arabic, no underscores."""
    return sum(1 for word in table_words(source) if ARABIC_WORD.match(word))


def has_tests(entries) -> bool:
    """Does the repo carry tests? A tests directory or a CI config counts.

    This says the repo has tests, never that they were run.
    """
    names = [str(entry).strip("/").lower() for entry in entries or []]
    for name in names:
        if name in ("tests", "test", "spec", "specs") or name.startswith(("test_", "tests_", "conftest")):
            return True
        if name.endswith((".yml", ".yaml")) and name in (
                "tox.ini", "noxfile.py", "pytest.ini", "pyproject.toml"):
            return True
    return False


def has_ci(entries) -> bool:
    names = [str(entry).strip("/").lower() for entry in entries or []]
    return any(name in (".github", ".gitlab-ci.yml", ".circleci", "azure-pipelines.yml",
                        "jenkinsfile", ".travis.yml") for name in names)


def _token() -> str:
    try:
        return TOKEN_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return os.environ.get("GITHUB_TOKEN", "").strip()


class Limiter:
    """Keep requests under a rate, measured across every caller."""

    def __init__(self, per_second: float):
        self.gap = 1.0 / per_second if per_second > 0 else 0.0
        self.last = 0.0

    def wait(self):
        if self.gap:
            delay = self.gap - (time.monotonic() - self.last)
            if delay > 0:
                time.sleep(delay)
        self.last = time.monotonic()


class Stopped(Exception):
    """A rate limit or a 403: stop instead of retrying into it."""


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8")
    tmp.replace(path)


def repo_for(entry):
    """ريبو المكتبة زي ما هو في الكتالوج، والا المشتق من اسمها.

    الكتالوج مش كله `AmmarBasha2011/apl-<name>`: فيه صفوف اسم الموديول فيها مش
    زي آخر الريبو (PyBambooHR بحروف كبيرة، myPyllant زي ما هي). اشتقاق الريبو
    من الاسم بيروح لريبو تاني أو لريبو مش موجود، والصف بيسقط من غير ما حد ياخد
    باله — عشان كده بنقرا `repo` من الصف الأول.
    """
    name = entry.get("name") if isinstance(entry, dict) else None
    repo = entry.get("repo") if isinstance(entry, dict) else None
    if isinstance(repo, str) and "/" in repo:
        return repo
    return f"AmmarBasha2011/apl-{name}"


def graphql_page(token, rows, limiter):
    """pushedAt, archived, stars and the root listing for up to PAGE repos."""
    fields = []
    for index, entry in enumerate(rows):
        owner, _, repo_name = repo_for(entry).partition("/")
        fields.append(
            f'r{index}: repository(owner:"{owner}", name:"{repo_name}") '
            "{ pushedAt isArchived stargazerCount licenseInfo { spdxId } "
            'object(expression:"HEAD:") { ... on Tree { entries { name } } } }')
    query = "{ " + " ".join(fields) + " }"
    request = urllib.request.Request(
        GRAPHQL, data=json.dumps({"query": query}).encode("utf-8"),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "apl-harvest"})
    limiter.wait()
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        if error.code in (403, 429):
            raise Stopped(f"GitHub answered {error.code} on the repository query; "
                          "stopping instead of retrying into the limit.") from None
        raise
    if "errors" in payload and not payload.get("data"):
        raise Stopped("GitHub returned errors only: " + json.dumps(payload["errors"])[:300])
    data = payload.get("data") or {}
    out = {}
    for index, row in enumerate(rows):
        entry = data.get(f"r{index}") or {}
        tree = ((entry.get("object") or {}).get("entries") or [])
        out[row["name"]] = {
            "pushed_at": (entry.get("pushedAt") or "")[:10] or None,
            "archived": bool(entry.get("isArchived")),
            "stars": entry.get("stargazerCount"),
            "github_license": ((entry.get("licenseInfo") or {}).get("spdxId")),
            "entries": [item.get("name") for item in tree],
        }
    return out


def raw_text(url, limiter, etags, cache, keep=True):
    """Read a raw file, reusing the cached copy when the ETag still matches.

    `keep=False` drops the body after reading it, for the thousands of PyPI
    documents whose text is only needed once.
    """
    headers = {"User-Agent": "apl-harvest"}
    cached = cache.get(url)
    if cached and etags.get(url):
        headers["If-None-Match"] = etags[url]
    request = urllib.request.Request(url, headers=headers)
    # القراية من غير توكن بتتقابل بالرفض لو الطلبات كترت، فبنستنى شوية ونجرب
    # تاني بدل ما نجرب بسرعة أكتر. المحاولات قليلة عن قصد: لو الرفض مستمر
    # الوقوف أحسن من الزن على الخدمة.
    for attempt in range(3):
        limiter.wait()
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                body = response.read().decode("utf-8", "replace")
                etag = response.headers.get("ETag")
                if etag:
                    etags[url] = etag
                if keep:
                    cache[url] = body
                return body
        except urllib.error.HTTPError as error:
            if error.code == 304 and cached is not None:
                return cached
            if error.code in (403, 429):
                if attempt == 2:
                    raise Stopped(f"{url} answered {error.code} three times; stopping.") from None
                time.sleep(5 * (attempt + 1))
                continue
            return None
        except (urllib.error.URLError, TimeoutError, OSError):
            return None
    return None


def pypi_classifiers(package, limiter, etags, cache):
    if not package:
        return []
    body = raw_text(PYPI.format(package=package), limiter, etags, cache, keep=False)
    if not body:
        return []
    try:
        payload = json.loads(body)
    except ValueError:
        return []
    info = payload.get("info") or {}
    return list(info.get("classifiers") or [])


def harvest_one(row, meta, limiter_raw, etags, cache):
    """The fields that need the library's own files."""
    name = row["name"]
    repo = repo_for(row)
    record = {}
    manifest = raw_text(RAW.format(repo=repo, path="apl-library.json"),
                        limiter_raw, etags, cache)
    manifest_data = {}
    if manifest:
        try:
            manifest_data = json.loads(manifest)
        except ValueError:
            manifest_data = {}
    record["license"] = (manifest_data.get("license")
                         or meta.get("github_license") or None)
    record["package"] = manifest_data.get("package") or None
    record["keywords"] = [str(word) for word in (manifest_data.get("keywords") or [])][:12]
    # The word tables are not always named after the catalog entry: the
    # manifest's `entry` says the file name, and a few repos only differ by
    # case. Try each, in that order, instead of reporting no words.
    candidates = [manifest_data.get("entry"), f"{name}_funcs.py", f"{name.lower()}_funcs.py"]
    source = None
    for path in dict.fromkeys(c for c in candidates if c):
        source = raw_text(RAW.format(repo=repo, path=path), limiter_raw, etags, cache)
        if source:
            break
    record["words"] = count_words(source) if source else None
    record["words_plain"] = count_plain_words(source) if source else None
    classifiers = pypi_classifiers(record["package"], limiter_raw, etags, cache)
    record["category"] = category_from(
        classifiers, manifest_data.get("keywords") or [], manifest_data.get("title") or "")
    record["tests"] = has_tests(meta.get("entries"))
    record["ci"] = has_ci(meta.get("entries"))
    record["pushed_at"] = meta.get("pushed_at")
    record["archived"] = meta.get("archived")
    record["stars"] = meta.get("stars")
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=0, help="harvest only the first N libraries")
    parser.add_argument("--refresh", action="store_true", help="re-read libraries already in the file")
    parser.add_argument("--api-rate", type=float, default=1.0, help="API requests per second")
    parser.add_argument("--raw-rate", type=float, default=8.0, help="file reads per second")
    parser.add_argument("--workers", type=int, default=6, help="libraries read at once")
    parser.add_argument("--out", default=str(TARGET))
    parser.add_argument("--recount", action="store_true",
                        help="re-read only the word tables and update the word counts")
    parser.add_argument("--missing-only", action="store_true",
                        help="re-read only the rows whose word count is still unknown")
    parser.add_argument("--categories-only", action="store_true",
                        help="recompute the category column from PyPI, without re-reading the repos")
    args = parser.parse_args(argv)

    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    if args.limit:
        catalog = catalog[:args.limit]
    target = Path(args.out)
    result = load_json(target, {})
    etags = load_json(ETAGS, {})
    cache = {}
    todo = [entry for entry in catalog if args.refresh or entry["name"] not in result]
    if args.missing_only:
        todo = [entry for entry in catalog
                if not (result.get(entry["name"]) or {}).get("words")]
    print(f"{len(catalog)} in the catalog, {len(todo)} to read, {len(result)} already there")

    if args.categories_only:
        titles = {entry["name"]: entry.get("title") or "" for entry in catalog}
        rows = [entry for entry in catalog if entry["name"] in result]
        limiter = Limiter(args.raw_rate)
        done = 0

        def recategorise(entry):
            row = result[entry["name"]]
            if "keywords" not in row:
                manifest = raw_text(
                    RAW.format(repo=entry["repo"], path="apl-library.json"),
                    limiter, etags, cache, keep=False)
                try:
                    row["keywords"] = [str(w) for w in (json.loads(manifest).get("keywords") or [])][:12]
                except (TypeError, ValueError):
                    row["keywords"] = []
            classifiers = pypi_classifiers(row.get("package"), limiter, etags, cache)
            row["category"] = category_from(classifiers, row.get("keywords") or (),
                                             titles.get(entry["name"], ""))
            return entry["name"]

        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            for _ in pool.map(recategorise, rows):
                done += 1
                if done % 500 == 0:
                    save_json(target, result)
                    print(f"  {done}/{len(rows)}")
        save_json(target, result)
        save_json(ETAGS, etags)
        print(f"rewrote the category of {done} libraries")
        return 0

    if args.recount:
        rows = [entry for entry in catalog if entry["name"] in result]
        limiter = Limiter(args.raw_rate)
        done = 0

        def recount(entry):
            name, repo = entry["name"], entry["repo"]
            row = result[name]
            source = None
            for path in dict.fromkeys([f"{name}_funcs.py", f"{name.lower()}_funcs.py"]):
                source = raw_text(RAW.format(repo=repo, path=path), limiter, etags, cache,
                                  keep=False)
                if source:
                    break
            if source is None:
                manifest = raw_text(RAW.format(repo=repo, path="apl-library.json"),
                                    limiter, etags, cache, keep=False)
                try:
                    entry_name = json.loads(manifest or "{}").get("entry")
                except ValueError:
                    entry_name = None
                if entry_name:
                    source = raw_text(RAW.format(repo=repo, path=entry_name),
                                      limiter, etags, cache, keep=False)
            if source is not None:
                row["words"] = count_words(source)
                row["words_plain"] = count_plain_words(source)
            return name

        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            for _ in pool.map(recount, rows):
                done += 1
                if done % 500 == 0:
                    save_json(target, result)
                    print(f"  {done}/{len(rows)}")
        save_json(target, result)
        save_json(ETAGS, etags)
        print(f"recounted {done} libraries")
        return 0

    token = _token()
    if not token:
        # الريبوهات عامة، والملفات اللي بنقراها (apl-library.json وجدول الكلمات)
        # بتتقرا من raw من غير توكن. اللي بيحتاج توكن هو GraphQL اللي بيجيب
        # النجوم وآخر دفع وقائمة الجذر، فمن غيره الصفوف دي بتتساب فاضية ومكتوب
        # جنبها إنها جت من الطريق العام، بدل ما الأداة تقف خالص.
        print("no GitHub token: reading the public raw files only; "
              "stars, last push and the root listing stay empty", file=sys.stderr)
    limiter_api = Limiter(args.api_rate)
    limiter_raw = Limiter(args.raw_rate)
    done = 0
    try:
        for start in range(0, len(todo), PAGE):
            page = todo[start:start + PAGE]
            try:
                batch = graphql_page(token, page, limiter_api) if token else {}
            except Stopped as stop:
                print(str(stop), file=sys.stderr)
                save_json(target, result)
                print(f"saved {len(result)} libraries; run again to carry on")
                return 3
            def work(entry):
                name = entry["name"]
                record = harvest_one(entry, batch.get(name) or {}, limiter_raw, etags, cache)
                record["repo"] = entry["repo"]
                record["source"] = "github" if token else "raw"
                return name, record

            with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
                for name, record in pool.map(work, page):
                    result[name] = record
                    done += 1
            save_json(target, result)
            save_json(ETAGS, etags)
            print(f"  {done}/{len(todo)}")
    except Stopped as stop:
        print(str(stop), file=sys.stderr)
        save_json(target, result)
        print(f"saved {len(result)} libraries; run again to carry on")
        return 3
    save_json(target, result)
    save_json(ETAGS, etags)
    print(f"wrote {target} with {len(result)} libraries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
