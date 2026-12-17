#!/usr/bin/env python3
"""One static page per library: title, install command, word count, sample words, repo link.

    python tools/build_library_pages.py --catalog data/libraries.json --words /tmp/index/words \
        --out /tmp/site/lib [--health /tmp/site/health.json]

--words is the per-library word cache (one <name>.txt, one word per line) that
tools/build_word_index.py --cache writes. --health is the JSON from tools/build_health.py
and adds the smoke status. Pages are plain HTML, no scripts; index.html lists every library.
Reads only; nothing is written outside --out.
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

SAMPLE = 40
CSS = ("body{margin:0;background:#06110c;color:#e6f5ee;font:16px/1.8 system-ui,'Segoe UI',Tahoma,sans-serif}"
       "main{max-width:820px;margin:0 auto;padding:24px 18px 80px}a{color:#3ddc97}"
       "code,li{font-family:ui-monospace,Consolas,monospace;direction:ltr;unicode-bidi:plaintext}"
       ".dim{color:#8fb3a3}pre{background:#0a1a13;border:1px solid #12301f;border-radius:10px;padding:12px;direction:ltr}")


def page(title, body):
    return (f'<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>'
            f'<style>{CSS}</style></head><body><main>{body}</main></body></html>')


try:
    EXAMPLES = json.loads((Path(__file__).with_name("library_examples.json")).read_text(encoding="utf-8"))
except OSError:
    EXAMPLES = {}


def library_page(item, words, health=None):
    name = item["name"]
    e = html.escape
    sample = [w for w in words if len(w) <= 60]
    sample.sort(key=lambda w: (w.count("_"), len(w), w))
    sample = sample[:SAMPLE]
    smoke = ""
    if health:
        status = health.get("smoke") or "not tested"
        smoke = ("<p class='dim'>الفحص: " + ("لسه مفيش سجل فحص للمكتبة دي (مش معناها إنها فاشلة)." if status == "not tested"
                 else f"{e(status)}" + (f"، آخر فحص ناجح {e(health['last_ok'])}" if health.get("last_ok") else "")) + "</p>")
    thin = "<p class='dim'>مكتبة رفيعة: كلماتها قليلة.</p>" if words and len(words) < 10 else ""
    body = (f"<p><a href='index.html'>كل المكتبات</a></p><h1>{e(item.get('title') or name)}</h1>"
            f"<p>التثبيت:</p><pre>عمار ثبت {e(name)}</pre>"
            f"<p><b>{len(words)}</b> كلمة في الجداول. <a href='https://github.com/{e(item['repo'])}'>الريبو على GitHub</a></p>"
            f"{thin}{smoke}")
    example = EXAMPLES.get(name)
    if example:
        body += ("<h2>مثال شغّال</h2><pre>" + e(example["code"]) + "</pre><p>الناتج:</p><pre>"
                 + e(example["expect"]) + "</pre><p class='dim'>المثال ده اتشغّل فعلاً (tools/check_library_examples.py).</p>")
    if sample:
        body += (f"<h2>أمثلة من الكلمات ({len(sample)} من {len(words)})</h2><ul>"
                 + "".join(f"<li>{e(w)}</li>" for w in sample) + "</ul>")
    elif not words:
        body += "<p class='dim'>مفيش كلمات مقروءة لها وقت بناء الصفحة.</p>"
    return page(f"{name} - APL", body)


def build(catalog, words_dir, out, health=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    words_dir = Path(words_dir) if words_dir else None
    health = health or {}
    for item in catalog:
        f = words_dir / f"{item['name']}.txt" if words_dir else None
        words = f.read_text(encoding="utf-8").split("\n") if f and f.is_file() and f.stat().st_size else []
        (out / f"{item['name']}.html").write_text(library_page(item, words, health.get(item["name"])), encoding="utf-8")
    rows = "".join(f"<li><a href='{html.escape(i['name'])}.html'>{html.escape(i['name'])}</a></li>" for i in catalog)
    (out / "index.html").write_text(page("مكتبات APL", f"<h1>مكتبات APL ({len(catalog)})</h1><ul>{rows}</ul>"), encoding="utf-8")
    return len(catalog)


def main(argv):
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أي طباعة عربي
    # ويوقف الأداة (بناء alpha.27 وقف كده). نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    def opt(flag):
        return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else None
    if not opt("--catalog") or not opt("--out"):
        print("الاستخدام: python tools/build_library_pages.py --catalog <ملف> --words <مجلد> --out <مجلد> [--health ملف]", file=sys.stderr)
        return 2
    catalog = json.loads(Path(opt("--catalog")).read_text(encoding="utf-8"))
    health = {}
    if opt("--health"):
        data = json.loads(Path(opt("--health")).read_text(encoding="utf-8"))
        health = {r["name"]: r for r in data.get("libraries", [])}
    n = build(catalog, opt("--words"), opt("--out"), health)
    print(f"كتبت {n} صفحة في {opt('--out')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
