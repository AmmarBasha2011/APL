"""بحث الكلمات: `عمار بحث-كلمة <كلمة أو جملة>`.

بيدوّر في فهرس كل جداول الكلمات (tools/build_word_index.py بيبنيه). مفيش نموذج
لغوي هنا: قواعد كلمات مفتاحية بس. الجملة بتتقسم لكلمات، كل كلمة بتتوسّع
(تطبيع الحروف، «ال» التعريف، مرادفات قليلة مكتوبة بإيد، واسم مكتبة معروف للمفهوم)،
والمكتبات بتترتب بندرة الكلمات اللي طابقتها. الجملة اللي مالهاش مرادف ولا كلمة في
الجداول مابتلاقيش حاجة، وبتقول كده.

الفهرس نفسه: مجلد فيه meta.json وملفات shard-*.json. بيتدوّر عليه في APL_INDEX
وبعدين ~/.apl/index.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import urllib.request
from pathlib import Path

from core.arabic import normalize

RAW = "https://raw.githubusercontent.com/{repo}/main/{name}_funcs.py"
SUFFIXES = ("FUNCS", "CONSTANTS", "CONSTS", "METHODS", "PROPS")

#: مرادفات: كل مجموعة كلمات معناها واحد (قبل التطبيع). مكتوبة بإيد وقليلة عن قصد.
SYNONYMS = [
    ("اقرأ", "قراءة", "قراء", "افتح", "حمل", "تحميل", "read", "load"),
    ("اكتب", "كتابة", "احفظ", "حفظ", "خزن", "write", "save", "dump"),
    ("ملف", "ملفات", "file", "files"),
    ("ارسل", "إرسال", "ابعت", "send", "post"),
    ("احذف", "حذف", "امسح", "مسح", "ازل", "delete", "remove"),
    ("ابحث", "بحث", "دور", "search", "find"),
    ("رتب", "ترتيب", "فرز", "sort"),
    ("حول", "تحويل", "convert", "transform"),
    ("اتصل", "اتصال", "ربط", "connect", "connection"),
    ("صورة", "صور", "image", "images"),
    ("نص", "نصوص", "text", "string"),
    ("تاريخ", "وقت", "date", "time", "datetime"),
    ("ضغط", "اضغط", "zip", "compress"),
    ("شفر", "تشفير", "encrypt", "crypto"),
    ("قاعدة", "بيانات", "database", "sql"),
    ("جدول", "جداول", "table", "dataframe"),
    ("رسم", "ارسم", "مخطط", "chart", "plot", "graph"),
    ("صوت", "audio", "sound"),
    ("فيديو", "video"),
    ("موقع", "ويب", "web", "http", "طلب", "request"),
]
#: مفهوم → مكتبات معروفة بيه. الأسماء بتتأكد من وجودها في الكتالوج وقت الاختبار.
DOMAIN = {
    "اكسل": ["openpyxl", "xlrd", "xlsxwriter", "xlwt"],
    "excel": ["openpyxl", "xlrd", "xlsxwriter", "xlwt"],
    "xlsx": ["openpyxl", "xlsxwriter"],
    "قاعده": ["sqlite3"],
    "database": ["sqlite3"],
    "sql": ["sqlite3"],
    "json": ["json"],
    "csv": ["csv"],
    "pdf": ["pypdf", "reportlab", "fpdf"],
    "http": ["requests", "httpx", "aiohttp"],
    "انترنت": ["requests", "httpx"],
    "regex": ["re"],
    "تعبير": ["re"],
    "عشوائي": ["random"],
    "random": ["random"],
}
_SYN = {}
for _group in SYNONYMS:
    _norm = [normalize(w) for w in _group]
    for _w in _norm:
        _SYN.setdefault(_w, set()).update(_norm)


def bundled_dirs():
    """الفهرس اللي بيتشحن مع البناء: جوه الحزمة، وبعدين جنب نسخة المصدر."""
    found = []
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        found.append(Path(bundle) / "data" / "word_index")
    found.append(Path(__file__).resolve().parent.parent / "data" / "word_index")
    return found


def index_dir():
    """مكان الفهرس: APL_INDEX، وبعده ~/.apl/index، وبعده اللي بيتشحن مع البناء.

    اللي نزّل APL وخلاص مش عنده نسخة مصدر يبني منها فهرس، فالفهرس لازم يبقى
    جوه الملف التنفيذي نفسه. الترتيب ده بيخلّي فهرسك اللي بنيته بنفسك يغلب
    المشحون، من غير ما تحتاج تحدد مسار.
    """
    given = os.environ.get("APL_INDEX")
    if given:
        return Path(given)
    home = Path.home() / ".apl" / "index"
    if (home / "meta.json").is_file():
        return home
    for candidate in bundled_dirs():
        if (candidate / "meta.json").is_file():
            return candidate
    return home


class Index:
    def __init__(self, folder):
        self.folder = Path(folder)
        meta = json.loads((self.folder / "meta.json").read_text(encoding="utf-8"))
        self.libs = meta["libs"]
        self.shards = meta["shards"]
        self._loaded = {}
        self.by_name = {lib["n"]: i for i, lib in enumerate(self.libs)}

    def shard(self, letter):
        if letter not in self._loaded:
            fn = self.shards.get(letter)
            self._loaded[letter] = (json.loads((self.folder / fn).read_text(encoding="utf-8"))
                                    if fn else {})
        return self._loaded[letter]

    def libs_for(self, segment, prefix=False):
        """Library ids for a segment; with prefix=True also for longer segments starting with it."""
        table = self.shard(segment[0])
        out = set(table.get(segment, ()))
        if prefix and len(segment) >= 3:
            for key, ids in table.items():
                if key.startswith(segment):
                    out.update(ids)
        return out


def variants(token):
    """Normalised forms a typed word can stand for."""
    base = normalize(token)
    forms = {base}
    if base.startswith("ال") and len(base) > 4:
        forms.add(base[2:])
    for f in list(forms):
        forms |= _SYN.get(f, set())
    return {f for f in forms if f}


#: علامات الترقيم العربية جوه نطاق الحروف العربي (الفاصلة ، والفاصلة المنقوطة ؛ وعلامة الاستفهام ؟ ...)
_ARABIC_PUNCT = "\u060c\u060d\u061b\u061e\u061f\u066a\u066b\u066c\u066d\u06d4"


def tokens_of(query):
    text = str(query)
    for mark in _ARABIC_PUNCT:
        text = text.replace(mark, " ")
    return [t for t in re.split(r"[^\w\u0600-\u06FF]+", text) if t]


def search(index, query, limit=10, cache=None):
    """Rank libraries for a query. Returns [(score, library dict, matched tokens)].

    Weight of a token = rarity (log of libraries / libraries that matched it), times
    3 when a known-library concept matched, 2 when the title matched, 1 for a word
    segment. Big libraries match everything, so the score is divided by a slow size
    penalty. If the word cache is there, the 40 best are re-ranked by the most
    typed tokens that a single word covers.
    """
    toks = tokens_of(query)
    n = max(len(index.libs), 1)
    scores, why = {}, {}
    titles = [normalize(lib["t"]) for lib in index.libs]
    for tok in toks:
        forms = variants(tok)
        seg, dom, ttl = set(), set(), set()
        for form in forms:
            if not re.search(r"[\u0600-\u06FF]", form):
                if len(form) >= 3:
                    seg |= {i for i, lib in enumerate(index.libs) if form in lib["n"].lower()}
                continue
            seg |= index.libs_for(form, prefix=True)
        for form in forms | {tok.lower()}:
            for name in DOMAIN.get(form, ()):
                if name in index.by_name:
                    dom.add(index.by_name[name])
        for i, title in enumerate(titles):
            if any(f in title for f in forms if len(f) >= 3):
                ttl.add(i)
        hit = seg | dom | ttl
        if not hit:
            continue
        rarity = math.log(1 + n / len(hit))
        for i in hit:
            scores[i] = scores.get(i, 0) + rarity * (3 if i in dom else 2 if i in ttl else 1)
            why.setdefault(i, []).append(tok)
    for i in scores:
        scores[i] /= math.sqrt(math.log(3 + index.libs[i]["w"]))
    ranked = sorted(scores, key=lambda i: (-scores[i], index.libs[i]["n"]))
    if cache is not None and Path(cache).is_dir():
        pool = []
        for i in ranked[:40]:
            words = library_words(index.libs[i], Path(cache))
            cover = max((sum(1 for g in [variants(t) for t in toks]
                             if g & {normalize(x) for x in re.split(r"[_\s]+", w)})
                         for w in words), default=0)
            pool.append((scores[i] + 2 * cover, i))
        pool.sort(key=lambda x: (-x[0], index.libs[x[1]]["n"]))
        ranked = [i for _s, i in pool] + ranked[40:]
        for s_, i in pool:
            scores[i] = s_
    return [(round(scores[i], 2), index.libs[i], why[i]) for i in ranked[:limit]]


def library_words(lib, cache, fetch=None):
    """Word keys of a library, from the cache or (when allowed) its funcs file."""
    f = cache / f"{lib['n']}.txt"
    if f.is_file():
        return f.read_text(encoding="utf-8").split("\n") if f.stat().st_size else []
    if fetch is None:
        return []
    words = fetch(lib)
    if words is not None:
        cache.mkdir(parents=True, exist_ok=True)
        f.write_text("\n".join(words), encoding="utf-8")
    return words or []


def best_words(words, toks, limit=5):
    """Words of one library that cover the most typed tokens (by segment)."""
    groups = [variants(t) for t in toks]
    scored = []
    for w in words:
        segs = {normalize(s) for s in re.split(r"[_\s]+", w)}
        hit = sum(1 for g in groups if g & segs or any(s.startswith(x) for s in segs for x in g if len(x) >= 3))
        if hit:
            scored.append((-hit, len(w), w))
    scored.sort()
    return [w for _h, _l, w in scored[:limit]]


def fetch_source(lib, repo_owner="AmmarBasha2011"):
    """نص ملف المكتبة (`<name>_funcs.py`) من GitHub، أو None لو مش متاح."""
    url = RAW.format(repo=f"{repo_owner}/apl-{lib['n']}", name=lib["n"])
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "apl-search"}), timeout=30) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:  # noqa: BLE001 - library not reachable: no word list
        return None


def parse_table(source):
    """{الكلمة: الهدف البايثون} من نص ملف مكتبة، من غير أي شبكة.

    نفس التحليل اللي `fetch_table` بيعمله، بس على نص جاهز، عشان اللي عنده
    الملف أصلاً (الصفحة في المتصفح) يفكّه بنفس الكود بدل ما يفتح الشبكة.
    """
    import ast
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return {}
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id.endswith(SUFFIXES):
                    for key, value in zip(node.value.keys, node.value.values):
                        if isinstance(key, ast.Constant) and isinstance(key.value, str) \
                                and isinstance(value, ast.Constant) and isinstance(value.value, str):
                            out.setdefault(key.value, value.value)
    return out


def fetch_table(lib, repo_owner="AmmarBasha2011"):
    """{الكلمة: الهدف البايثون} من ملف المكتبة على GitHub، أو None لو مش متاح."""
    source = fetch_source(lib, repo_owner)
    return None if source is None else parse_table(source)


def fetch_words(lib, repo_owner="AmmarBasha2011"):
    """كلمات المكتبة بس، من نفس الملف اللي بيقرا منه fetch_table."""
    table = fetch_table(lib, repo_owner)
    return list(table) if table is not None else None


def installed_targets(library):
    """{الكلمة: الهدف} من المكتبة المسطبة على الجهاز، أو {} لو مش مسطبة."""
    from core.libraries import registry
    from core import wordhelp
    entry = None
    for candidate in getattr(registry, "ENTRIES", ()):
        if candidate.get("name") == library or candidate.get("module") == library:
            entry = candidate
            break
    if entry is None:
        return {}
    out = {}
    for pairs in wordhelp.rows(entry).values():
        out.update(pairs)
    return out


def find(query, limit=8, folder=None, online=False):
    """بحث من بايثون: نتيجة لكل مكتبة، كقواميس جاهزة (من غير ما تبني فهرس بإيدك).

    كل نتيجة: {"library"، "words" (عدد كلمات المكتبة)، "score"، "matched"
    (الكلمات اللي طابقت اللي انت كتبتها)، "best" [{"word"، "target"}]}.
    الهدف البايثون بيجي من المكتبة المسطبة، أو من ملفها على GitHub لو online=True.
    لو مفيش فهرس في المجلد، بيرجع قائمة فاضية.
    """
    folder = Path(folder) if folder else index_dir()
    if not (folder / "meta.json").is_file():
        return []
    cache = folder / "words"
    index = Index(folder)
    toks = tokens_of(query)
    out = []
    for score, lib, matched in search(index, query, limit, cache):
        words = library_words(lib, cache, fetch_words if online else None)
        best = best_words(words, toks, 3)
        targets = installed_targets(lib["n"])
        if not targets and online:
            targets = fetch_table(lib) or {}
        out.append({
            "library": lib["n"],
            "words": lib["w"],
            "score": score,
            "matched": matched,
            "best": [{"word": w, "target": targets.get(w)} for w in best],
        })
    return out


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    limit = 8
    if "--عدد" in argv:
        i = argv.index("--عدد")
        if i + 1 < len(argv) and argv[i + 1].isdigit():
            limit = int(argv[i + 1])
            args = [a for a in args if a != argv[i + 1]]
    if not args:
        print("الاستخدام: عمار بحث-كلمة <كلمة أو جملة> [--عدد 8] [--بدون-نت] [--json]")
        print("مثال: عمار بحث-كلمة اقرأ ملف اكسل")
        return 2
    folder = index_dir()
    if not (folder / "meta.json").is_file():
        print(f"مفيش فهرس كلمات في {folder}.")
        print("ابنيه من نسخة المصدر: python tools/build_word_index.py --out <مجلد> --cache <مجلد>")
        print("وبعدين: APL_INDEX=<المجلد> عمار بحث-كلمة ...")
        return 1
    query = " ".join(args)
    found = find(query, limit, folder, online=("--بدون-نت" not in argv))
    if "--json" in argv:
        print(json.dumps(found, ensure_ascii=False, indent=2))
        return 0 if found else 1
    if not found:
        print(f"مفيش نتيجة لـ «{query}». جرّب كلمة أبسط أو مرادف.")
        return 1
    for item in found:
        print(f"{item['library']}  ({item['words']} كلمة)  طابق: {'، '.join(item['matched'])}")
        for best in item["best"]:
            if best["target"]:
                print(f"    {best['word']} ← {best['target']}")
            else:
                print(f"    {best['word']}")
    print(f"\nثبّت واحدة: عمار ثبت <اسم المكتبة>")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
