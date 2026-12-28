#!/usr/bin/env python3
"""Build the three static pages for GitHub Pages in one go.

    python tools/build_pages_site.py --out site [--catalog data/libraries.json] [--status status.json]
    python tools/build_pages_site.py --out site --offline --cache DIR     (word files already in DIR)

Writes under --out:
  search/   the word search page (index + words, loaded on demand)
  word/     one page per language word plus an index that filters in the browser
  lib/      one page per library plus an index
  health/   the catalog health page (index.html)

It reads each library's <name>_funcs.py once (read only; nothing is written to the
library repos) and derives the word counts from that same read.
"""
import json, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))


def health_html(markdown_text):
    try:
        import markdown
        body = markdown.markdown(markdown_text, extensions=["tables"])
    except ImportError:
        import html
        body = "<pre>" + html.escape(markdown_text) + "</pre>"
    return ("<!doctype html><html lang='ar' dir='rtl'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'><title>صحة كتالوج APL</title>"
            "<style>body{margin:0;background:#06110c;color:#e6f5ee;font:16px/1.8 system-ui,Tahoma,sans-serif}"
            "main{max-width:980px;margin:0 auto;padding:24px 18px 80px}a{color:#3ddc97}"
            "table{border-collapse:collapse;width:100%}td,th{border:1px solid #12301f;padding:4px 8px}"
            "</style></head><body><main><p><a href='../search/'>بحث</a> · <a href='../lib/'>المكتبات</a> · <a href='../word/'>الكلمات</a></p>"
            + body + "</main></body></html>")


def build(out, catalog, status=None, cache=None, offline=False, say=print):
    import build_word_index as ix, build_search_page as sp, build_library_pages as lp, build_health as bh
    import build_word_pages as wp
    out = Path(out)
    work = Path(tempfile.mkdtemp(prefix="aplpages-"))
    index_dir = work / "index"
    words = Path(cache) if cache else index_dir / "words"
    cat = json.loads(Path(catalog).read_text(encoding="utf-8"))
    libs, index, bad, no_words = ix.build(cat, words, offline=offline)
    ix.write(index_dir, libs, index, bad, no_words)
    if Path(words).resolve() != (index_dir / "words").resolve():
        (index_dir / "words").symlink_to(Path(words).resolve(), target_is_directory=True)
    counts = {lib["n"]: lib["w"] for lib in libs}
    nightly = None
    if status and Path(status).is_file():
        try:
            nightly = json.loads(Path(status).read_text(encoding="utf-8"))
        except ValueError:
            nightly = None
    table = bh.rows(cat, counts, {})
    health = {"summary": bh.summary(table), "nightly": nightly, "libraries": table}
    (out / "health").mkdir(parents=True, exist_ok=True)
    (out / "health" / "index.html").write_text(health_html(bh.as_markdown(table, nightly)), encoding="utf-8")
    sp.build(index_dir, out / "search")
    health_by_name = {row["name"]: row for row in table} if table and "name" in table[0] else {}
    pages = lp.build(cat, words, out / "lib", health_by_name)
    word_pages = wp.pages(out / "word", say=say)
    say(f"search: {len(libs)} مكتبة، lib: {pages} صفحة، word: {word_pages} كلمة، "
        f"health: {health['summary']['thin']} مكتبة رفيعة، {len(bad)} مش مقروءة، "
        f"{len(no_words)} بلا كلمات عربية")
    return {"libs": len(libs), "pages": pages, "words": word_pages,
            "unreadable": bad, "no_words": no_words}


def main(argv):
    def opt(flag):
        return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else None
    if not opt("--out"):
        print("--out مطلوب", file=sys.stderr)
        return 2
    build(opt("--out"), opt("--catalog") or ROOT / "data" / "libraries.json", opt("--status"), opt("--cache"), "--offline" in argv)
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"): s.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main(sys.argv[1:]))
