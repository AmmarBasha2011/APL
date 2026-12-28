"""tools/build_word_index.py: segments, sharding and lookup, offline.

Usage:  python tests/test_word_index.py
"""
import json, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools")); sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
import build_word_index as ix
from core.arabic import normalize
F = []
def check(n, ok, d=""):
    print(("PASS  " if ok else "FAIL  ") + n + ("" if ok else "\n" + str(d)[:400]))
    if not ok: F.append(n)
check("words come from word tables only", ix.words_of('A_FUNCS={"قراءة":1}\nB={"x":2}\nA_METHODS={"كتابة":3}') == ["قراءة", "كتابة"])
check("a broken file is None", ix.words_of("def (") is None)
check("a dict-comprehension word table is read", ix.words_of('A_FUNCS={n: "_x." + n for n in ("طلب_نص", "قالب_نص")}') == ["طلب_نص", "قالب_نص"])
check("a word splits into normalised segments", ix.segments("قراءة_ملف_إكسل") == [normalize("قراءة"), normalize("ملف"), normalize("إكسل")], ix.segments("قراءة_ملف_إكسل"))
check("latin and digit segments are skipped", ix.segments("طلب_json_2") == [normalize("طلب")], ix.segments("طلب_json_2"))
cache = Path(tempfile.mkdtemp())
(cache / "a.txt").write_text("قراءة_ملف\nكتابة_ملف", encoding="utf-8")
(cache / "b.txt").write_text("قراءة_صورة", encoding="utf-8")
cat = [{"name": "a", "repo": "o/apl-a", "title": "مكتبة a"}, {"name": "b", "repo": "o/apl-b", "title": "مكتبة b"}, {"name": "c", "repo": "o/apl-c", "title": "c"}]
libs, index, bad, no_words = ix.build(cat, cache, offline=True)
check("segment maps to the libraries that have it", sorted(index[normalize("قراءة")]) == [0, 1] and sorted(index[normalize("ملف")]) == [0], dict(index))
check("an unreadable library is reported and counted as 0 words", bad == ["c"] and libs[2]["w"] == 0, (bad, libs))
out = Path(tempfile.mkdtemp()); meta = ix.write(out, libs, index, bad)
seg = normalize("قراءة"); shard = json.loads((out / meta["shards"][seg[0]]).read_text(encoding="utf-8"))
check("the shard for the first letter holds the segment", shard[seg] == [0, 1], shard)
check("meta lists libraries and counts", json.loads((out / "meta.json").read_text(encoding="utf-8"))["libs"][0] == {"n": "a", "t": "مكتبة a", "w": 2})
# --strict: الفهرس الناقص مايتشحنش. البناء العادي بيكمّل وبيسجّل، والبناء اللي
# بيشحن لازم يفشل، عشان المستخدم مايلاقيش بحث بيجاوب بناقص من غير ما ياخد باله.
#
# سببان مختلفان (28 Dec): مكتبة مااتقريتش (فشل جلب) مش حكم على الصف، فبتتقال
# كتحذير ومابتوقفش --strict. مكتبة اتقرت وطلعت فاضية دي حقيقة عن الصف، ودي اللي
# --strict بيفشل عليها. قبل كده الاتنين كانوا في قايمة واحدة، فبناء الإصدار وقف
# على 144 مكتبة "مفيش لها كلمات" وهي في الحقيقة فشل جلب.
cat_file = Path(tempfile.mkdtemp()) / "cat.json"
cat_file.write_text(json.dumps(cat), encoding="utf-8")
loose_out = Path(tempfile.mkdtemp()) / "out"
strict_out = Path(tempfile.mkdtemp()) / "out"
loose = ix.main(["--out", str(loose_out), "--cache", str(Path(tempfile.mkdtemp())), "--catalog", str(cat_file), "--offline"])
strict = ix.main(["--out", str(strict_out), "--cache", str(Path(tempfile.mkdtemp())), "--catalog", str(cat_file), "--offline", "--strict"])
check("a build with an unreadable library still writes an index", loose == 0, loose)
check("--strict passes when the only problem is a fetch that failed", strict == 0, strict)

# صف اتقرا وطلع فاضي: ده اللي --strict بيمسكه.
empty_cat = Path(tempfile.mkdtemp()) / "cat.json"
empty_cat.write_text(json.dumps(cat[:2] + [{"name": "e", "repo": "o/apl-e", "title": "e"}]), encoding="utf-8")
empty_cache = Path(tempfile.mkdtemp())
(empty_cache / "a.txt").write_text("قراءة_ملف", encoding="utf-8")
(empty_cache / "b.txt").write_text("قراءة_صورة", encoding="utf-8")
(empty_cache / "e.txt").write_text("", encoding="utf-8")
empty_out = Path(tempfile.mkdtemp()) / "out"
empty_strict = ix.main(["--out", str(empty_out), "--cache", str(empty_cache), "--catalog", str(empty_cat), "--offline", "--strict"])
empty_meta = json.loads((empty_out / "meta.json").read_text(encoding="utf-8"))
check("--strict fails on a library that was read and holds no Arabic words", empty_strict == 1, empty_strict)
check("the empty library is named in meta as having no words, not as unreadable",
      empty_meta.get("no_words") == ["e"] and empty_meta.get("unreadable") == [],
      (empty_meta.get("no_words"), empty_meta.get("unreadable")))
# كونسول ويندوز cp1252: الملخص العربي مايفشّلش البناء بعد ما الفهرس اتبنى.
env = dict(os.environ, PYTHONIOENCODING="cp1252")
cli_out = Path(tempfile.mkdtemp()) / "cli"
run = subprocess.run([sys.executable, str(ROOT / "tools" / "build_word_index.py"),
                      "--out", str(cli_out), "--cache", str(Path(tempfile.mkdtemp())),
                      "--catalog", str(cat_file), "--offline"],
                     capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
check("an Arabic summary on a cp1252 console does not fail the build",
      run.returncode == 0, (run.returncode, run.stdout[-300:], run.stderr[-500:]))
check("the build still writes the index on a cp1252 console",
      (cli_out / "meta.json").is_file(), str(cli_out))
print()
if F: print(f"{len(F)} فشل: " + ", ".join(F)); sys.exit(1)
print("كل فحوص الفهرس نجحت")
