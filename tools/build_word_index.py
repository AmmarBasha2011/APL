#!/usr/bin/env python3
"""Build the word search index over every library's word tables.

Reads <name>_funcs.py of each library in data/libraries.json (read only, nothing
is written to the library repos) and writes a sharded index to --out:

  meta.json            {"libs": [{"n": name, "t": title, "w": word rows}], "shards": {...}}
  shard-<x>.json       {segment: [lib index, ...]} for segments starting with letter x

A word like «قراءة_ملف_إكسل» is split on "_" into segments. A search term is
normalised (core/arabic.py: أ/ا, ة/ه, ى/ي, diacritics) and looked up by segment,
so the index holds one entry per distinct segment, not one per full word. To list
the actual words of a library, read its funcs file (the index gives you which).

    python tools/build_word_index.py --out /tmp/index --cache /tmp/wordcache
    python tools/build_word_index.py --out /tmp/index --cache /tmp/wordcache --offline

`--strict` بيفشل لو فيه مكتبة واحدة مااتقريتش، وده اللي بناء الإصدار بيستخدمه:
فهرس ناقص بيتشحن معناه بحث بيجاوب بناقص من غير ما حد ياخد باله.
"""
from __future__ import annotations

import ast
import gzip
import time
import json
import re
import sys
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.arabic import normalize  # noqa: E402

CATALOG = ROOT / "data" / "libraries.json"
SUFFIXES = ("FUNCS", "CONSTANTS", "CONSTS", "METHODS", "PROPS")
HAS_ARABIC = re.compile(r"[\u0600-\u06FF]")
RAW = "https://raw.githubusercontent.com/{repo}/main/{name}_funcs.py"
#: المكتبة اللي اسمها في الكتالوج مش اسم ملفها: ٣٠ مكتبة بتعلن اسم ملف تاني
#: في apl-library.json (agent_control_plane -> agent_governance_toolkit_core_funcs.py).
#: التحميل بيقرا الاسم من المانيفست، فالفهرس بيقراه كمان بدل ما يفترض.
MANIFEST = "https://raw.githubusercontent.com/{repo}/main/apl-library.json"
RAW_FILE = "https://raw.githubusercontent.com/{repo}/main/{file}"


def table_keys(value):
    """Keys of one word table.

    Most libraries write the table as a plain dict. A few build it with a dict
    comprehension over a literal tuple, ``{n: ... for n in ("طلب_نص", ...)}``,
    and a literal-only reader skipped those silently and then reported the whole
    library as having no words (httpkit was shipped that way, and the release
    build stopped on it). tools/refresh_library_words.py reads both shapes; this
    is the same rule, kept here so the index and the word map agree.
    """
    if isinstance(value, ast.Dict):
        return [k.value for k in value.keys
                if isinstance(k, ast.Constant) and isinstance(k.value, str)]
    keys = []
    for gen in value.generators:
        if isinstance(gen.iter, (ast.Tuple, ast.List, ast.Set)):
            keys += [e.value for e in gen.iter.elts
                     if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    return keys


def words_of(source):
    """Word keys of the word tables in a funcs file, or None when it does not parse."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    out = []
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and isinstance(node.value, (ast.Dict, ast.DictComp))):
            continue
        for t in node.targets:
            if isinstance(t, ast.Name) and t.id.endswith(SUFFIXES):
                out += table_keys(node.value)
    return out


def segments(word):
    """Normalised Arabic segments of a word (split on _ and spaces), no duplicates."""
    seen, out = set(), []
    for part in re.split(r"[_\s]+", word):
        if HAS_ARABIC.search(part):
            s = normalize(part)
            if s and s not in seen:
                seen.add(s)
                out.append(s)
    return out


def get(url):
    """نص الملف من الريبو، أو None لو مااتقريش بعد محاولتين.

    محاولة تانية بـbackoff (28 Dec): الإصدار alpha.29 فشل على 144 مكتبة "مش مقروءة"،
    ولما قسناها محليًا كانت ملفاتها موجودة وبترجع 200 — يعني ده فشل جلب في الـCI، مش
    مكتبات ناقصة. محاولة واحدة إضافية بتفرّق بين عطل شبكة عابر وبين ملف مش موجود.
    """
    for attempt in range(2):
        req = urllib.request.Request(url, headers={"User-Agent": "apl-index"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:  # noqa: BLE001 - reported as unreadable, not fatal
            if attempt == 0:
                time.sleep(2)
                continue
            return None
    return None


def declared_entry(item):
    """اسم ملف الكلمات اللي المكتبة بتعلنه في apl-library.json، أو None.

    نفس اللي التحميل بيعمله (core/cli.py: meta.get('entry') or f'{name}_funcs.py').
    الاسم لازم يبقى ملف .py جوه الريبو نفسه، مش مسار.
    """
    text = get(MANIFEST.format(repo=item["repo"]))
    if not text:
        return None
    try:
        meta = json.loads(text)
    except ValueError:
        return None
    entry = meta.get("entry")
    if (isinstance(entry, str) and entry.endswith(".py")
            and "/" not in entry and "\\" not in entry and ".." not in entry):
        return entry
    return None


def funcs_source(item):
    """نص ملف الكلمات: المتعارف عليه الأول، وبعده اللي المكتبة بتعلنه.

    الترتيب مقصود: ٧٩٢٥ مكتبة من ٧٩٥٥ بتستخدم `<الاسم>_funcs.py`، فطلب
    المانيفست لكل واحدة بيضاعف الطلبات من غير فايدة. المانيفست بيتقرا بس لما
    الأول يفشل.
    """
    text = get(RAW.format(repo=item["repo"], name=item["name"]))
    if text is not None:
        return text
    entry = declared_entry(item)
    if entry and entry != f"{item['name']}_funcs.py":
        return get(RAW_FILE.format(repo=item["repo"], file=entry))
    return None


def load_words(item, cache, offline):
    f = cache / f"{item['name']}.txt" if cache else None
    if f and f.is_file():
        cached = f.read_text(encoding="utf-8").split("\n") if f.stat().st_size else []
        # ملف كاش فاضي = نتيجة قديمة فاضية، مش حقيقة عن الصف: بتتعاد القراءة.
        if cached or offline:
            return item["name"], cached
    if offline:
        return item["name"], None
    source = funcs_source(item)
    if source is None:
        return item["name"], None
    words = words_of(source)
    if words is None:
        return item["name"], None
    # النتيجة الفاضية مش بتتخزن (29 ديسمبر ٢٠٢٦): pycaw كانت فاضية في كاش بناء
    # alpha.29، وبعد ما بقى ليها كلمات من ast fallback (#929/#930) بناء alpha.30
    # استخدم النتيجة الفاضية من الكاش و--strict وقّف الإصدار. الكاش بيحفظ اللي
    # اتقرا فعلاً؛ مكتبة فاضية بتتعاد قراءتها كل بناء، وده أرخص من فهرس ناقص.
    if f and words:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("\n".join(words), encoding="utf-8")
    return item["name"], words


def build(catalog, cache=None, offline=False, workers=24):
    cache = Path(cache) if cache else None
    with ThreadPoolExecutor(workers) as pool:
        loaded = dict(pool.map(lambda i: load_words(i, cache, offline), catalog))
    libs, index, unreadable, no_words = [], defaultdict(set), [], []
    for item in catalog:
        words = loaded.get(item["name"])
        if words is None:
            unreadable.append(item["name"])
            words = []
        elif not words:
            # اتقرت وطلعت فاضية: دي حقيقة عن الصف، مش فشل قراءة. الاتنين كانوا بيتسجلوا
            # تحت اسم واحد "مش مقروءة"، والرسالة كانت بتقول "مافيش لها كلمات" عن فشل جلب.
            no_words.append(item["name"])
        pos = len(libs)
        libs.append({"n": item["name"], "t": item.get("title") or "", "w": len(words)})
        for w in words:
            for s in segments(w):
                index[s].add(pos)
    return libs, index, unreadable, no_words


def write(out, libs, index, unreadable, no_words=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    shards = defaultdict(dict)
    for seg, ids in index.items():
        shards[seg[0]][seg] = sorted(ids)
    names = {}
    for letter, table in shards.items():
        fn = f"shard-{ord(letter):04x}.json"
        (out / fn).write_text(json.dumps(table, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        names[letter] = fn
    meta = {"libs": libs, "shards": names, "segments": len(index),
            "unreadable": unreadable, "no_words": no_words or []}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return meta


def main(argv):
    # الملخص اللي بيتطبع عربي، وكونسول ويندوز بيبقى cp1252 لما الخرج بيتوجّه
    # لملف أو أنبوب، فـprint بيرمي UnicodeEncodeError بعد ما الفهرس اتبني خلاص
    # والبناء كله بيفشل على رسالة. نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    def opt(flag):
        return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else None
    out = opt("--out")
    if not out:
        print("--out مطلوب", file=sys.stderr)
        return 2
    catalog = json.loads(Path(opt("--catalog") or CATALOG).read_text(encoding="utf-8"))
    libs, index, unreadable, no_words = build(catalog, opt("--cache"), "--offline" in argv)
    meta = write(out, libs, index, unreadable, no_words)
    size = sum(f.stat().st_size for f in Path(out).iterdir())
    gz = sum(len(gzip.compress(f.read_bytes())) for f in Path(out).iterdir())
    print(f"{len(libs)} مكتبة، {meta['segments']} مقطع عربي، {len(meta['shards'])} ملف، "
          f"{size / 1e6:.1f} MB ({gz / 1e6:.1f} MB gzip)، {len(unreadable)} مكتبة مش مقروءة")
    # سببان مختلفان، وراي كل واحد إجراء مختلف (28 Dec):
    #   مش مقروءة  = فشل جلب بعد محاولتين. عطل عندنا أو في الشبكة، مش حكم على الصف.
    #   بلا كلمات  = اتقرت وطلعت فاضية. دي حقيقة عن الصف.
    if unreadable:
        print(f"تحذير: {len(unreadable)} مكتبة مااتقريتش بعد محاولتين (فشل جلب، مش حكم على الصف): "
              + "، ".join(sorted(unreadable)[:40])
              + (" ..." if len(unreadable) > 40 else ""), file=sys.stderr)
    if no_words:
        print(f"مكتبات بلا كلمات عربية: {len(no_words)}: "
              + "، ".join(sorted(no_words)[:40])
              + (" ..." if len(no_words) > 40 else ""), file=sys.stderr)
    # الفهرس الناقص أسوأ من مفيش فهرس: المستخدم بيدوّر في جزء من المكتبات ومافيش
    # علامة إن فيه ناقص. البناء اللي بيشحنه لازم يفشل بصوت عالي بدل ما يكمل.
    if "--strict" in argv and no_words:
        print(f"فشل: {len(no_words)} مكتبة اتقرت ومفيهاش كلمة عربية واحدة، والفهرس الناقص مايتشحنش.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
