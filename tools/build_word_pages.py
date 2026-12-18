#!/usr/bin/env python3
"""صفحة لكل كلمة من كلمات APL، وفهرس بيتفلتر في المتصفح.

    python tools/build_word_pages.py --out site/word
    python tools/build_word_pages.py --json

الصفحات مولّدة من نفس الجداول اللي المترجم بيستخدمها (`tools/build_glossary.py`)،
فلو كلمة اتغيّرت في المترجم الصفحة بتتغيّر معاها، ومفيش صفحة مكتوبة بإيد بتفضل
قديمة. كل صفحة فيها الكلمة، مقابلها في بايثون، المثال اللي بيتشغّل على المترجم
(للكلمات اللي ليها مثال)، القسم اللي الكلمة فيه، وروابط للكلمات اللي جنبها.

الفهرس فيه خانة بحث بتفلتر في المتصفح على الكلمة ومقابلها في بايثون، من غير
سيرفر ولا طلبات شبكة، فبيشتغل على GitHub Pages زي ما هو.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

import build_glossary as glossary  # noqa: E402

STYLE = """
:root{--bg:#06110c;--card:#0a1a13;--ink:#e6f5ee;--dim:#8fb3a3;--acc:#3ddc97}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.8 system-ui,"Segoe UI",Tahoma,sans-serif}
main{max-width:860px;margin:0 auto;padding:24px 18px 80px}
a{color:var(--acc)}h1{font-size:1.8rem;line-height:1.4}h2{font-size:1.15rem;color:var(--dim)}
nav{margin:0 0 18px;color:var(--dim)}
table{border-collapse:collapse;width:100%}
td,th{border:1px solid #12301f;padding:6px 10px;text-align:right;vertical-align:top}
pre{background:var(--card);border:1px solid #12301f;border-radius:10px;padding:12px;overflow:auto;
unicode-bidi:plaintext;text-align:start}
code{font-family:ui-monospace,Consolas,monospace;unicode-bidi:isolate;direction:ltr}
.dim{color:var(--dim)}
input{width:100%;box-sizing:border-box;background:var(--card);border:1px solid #12301f;color:var(--ink);
border-radius:10px;padding:12px 14px;font:inherit;margin:0 0 14px}
.item{background:var(--card);border:1px solid #12301f;border-radius:10px;padding:8px 14px;margin:8px 0}
.item a{text-decoration:none}.item .py{color:var(--dim);font-family:ui-monospace,Consolas,monospace;
unicode-bidi:isolate;direction:ltr}
"""


def slug(word):
    """اسم ملف من الكلمة: حروف عربية وأرقام و_ بس، وأي حاجة تانية بتبقى «-»."""
    cleaned = re.sub(r"[^\w\u0621-\u064A\u0660-\u0669]+", "-", word.strip(), flags=re.UNICODE)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-_")
    return cleaned or "كلمة"


def entries():
    """كل كلمة: القسم والمقابل في بايثون والمثال لو موجود، واسم ملفها."""
    samples = {arabic: (sample, expected) for arabic, _python, sample, expected in glossary.STATEMENTS}
    sections, _problems = glossary.build()
    rows = []
    used = {}
    for title, note, section_rows in sections:
        for arabic, python in section_rows:
            base = slug(arabic)
            count = used.get(base, 0) + 1
            used[base] = count
            name = base if count == 1 else f"{base}-{count}"
            sample, expected = samples.get(arabic, ("", ""))
            rows.append({
                "word": arabic,
                "python": python,
                "section": title,
                "note": note,
                "sample": sample,
                "expected": expected,
                "slug": name,
                "url": name + ".html",
            })
    return rows


def index_html(rows):
    data = [{"w": row["word"], "p": row["python"], "u": row["url"], "s": row["section"]} for row in rows]
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>كلمات APL</title><style>{STYLE}</style></head><body><main>
<nav><a href="../search/">بحث الكلمات</a> · <a href="../lib/">المكتبات</a> · <a href="../health/">صحة الكتالوج</a></nav>
<h1>كلمات APL</h1>
<p class="dim">كل كلمة في اللغة ليها صفحة: مقابلها في بايثون، والمثال اللي بيتشغّل على المترجم، والقسم اللي هي فيه.
عدد الكلمات: {len(rows)}.</p>
<input id="q" placeholder="اكتب كلمة أو مقابلها في بايثون: اطبع، print، دالة" autofocus>
<div id="out"></div>
<script>
const WORDS = {payload};
const FORMS = {{'أ':'ا','إ':'ا','آ':'ا','ٱ':'ا','ى':'ي','ئ':'ي','ؤ':'و','ة':'ه'}};
const DIAC = /[\\u0610-\\u061a\\u064b-\\u065f\\u0670\\u06d6-\\u06ed]/g;
function norm(t) {{
  if (!t) return '';
  t = String(t).normalize('NFKC').replace(DIAC, '').replace(/\\u0640/g, '');
  t = [...t].map(c => FORMS[c] || c).join('');
  return t.replace(/\\s+/g, ' ').trim().toLowerCase();
}}
const NORM = WORDS.map(w => (norm(w.w) + ' ' + norm(w.p) + ' ' + norm(w.s)));
const out = document.getElementById('out');
function esc(t) {{
  return String(t).replace(/[&<>"]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}})[c]);
}}
function render(q) {{
  const needle = norm(q);
  const hits = [];
  for (let i = 0; i < WORDS.length && hits.length < 200; i++) {{
    if (!needle || NORM[i].includes(needle)) hits.push(WORDS[i]);
  }}
  out.innerHTML = hits.map(w =>
    '<div class="item"><a href="' + esc(w.u) + '">' + esc(w.w) + '</a> ' +
    '<span class="py">' + esc(w.p) + '</span><div class="dim">' + esc(w.s) + '</div></div>'
  ).join('') || '<p class="dim">مفيش كلمة بالشكل ده.</p>';
}}
document.getElementById('q').addEventListener('input', e => render(e.target.value));
render('');
</script>
</main></body></html>
"""


def word_html(row, previous, following):
    example = ""
    if row["sample"]:
        example = (
            "<h2>مثال</h2>"
            f"<pre>{html.escape(row['sample'])}</pre>"
            "<p class=\"dim\">بعد الترجمة بيطلع فيه: "
            f"<code>{html.escape(row['expected'])}</code></p>"
        )
    links = []
    if previous:
        links.append(f"<a href=\"{html.escape(previous['url'])}\">→ {html.escape(previous['word'])}</a>")
    if following:
        links.append(f"<a href=\"{html.escape(following['url'])}\">{html.escape(following['word'])} ←</a>")
    return f"""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(row['word'])} — كلمات APL</title><style>{STYLE}</style></head><body><main>
<nav><a href="index.html">كل الكلمات</a> · <a href="../search/">بحث الكلمات</a> · <a href="../lib/">المكتبات</a></nav>
<h1>{html.escape(row['word'])}</h1>
<table><tr><th>الكلمة</th><td>{html.escape(row['word'])}</td></tr>
<tr><th>في بايثون</th><td><code>{html.escape(row['python'])}</code></td></tr>
<tr><th>القسم</th><td>{html.escape(row['section'])}</td></tr></table>
{example}
<p class="dim">{html.escape(row['note'])}</p>
<p>{' · '.join(links)}</p>
</main></body></html>
"""


def pages(out, say=print):
    """بيكتب الفهرس وصفحة لكل كلمة تحت --out. بيرجّع عدد الصفحات."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = entries()
    (out / "index.html").write_text(index_html(rows), encoding="utf-8")
    for position, row in enumerate(rows):
        previous = rows[position - 1] if position > 0 else None
        following = rows[position + 1] if position + 1 < len(rows) else None
        (out / row["url"]).write_text(word_html(row, previous, following), encoding="utf-8")
    say(f"word: {len(rows)} كلمة، {len(rows) + 1} صفحة")
    return len(rows)


def main(argv):
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أي طباعة عربي
    # ويوقف الأداة بعد ما الصفحات اتكتبت خلاص (بناء alpha.27 وقف كده في
    # build_word_index). نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    def value(flag):
        if flag in argv:
            index = argv.index(flag)
            if index + 1 >= len(argv):
                sys.exit(f"{flag} محتاج مسار")
            return argv[index + 1]
        return None

    if "--json" in argv:
        print(json.dumps(entries(), ensure_ascii=False, indent=2))
        return 0
    out = value("--out")
    if not out:
        sys.exit("اكتب --out مجلد، أو --json")
    pages(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
