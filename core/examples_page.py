"""أمثلة APL كصفحة ويب واحدة: بحث وكود، من غير سيرفر ومن غير نت.

    عمار أمثلة --ويب --خرج examples.html        صفحة فيها كل الأمثلة
    عمار أمثلة --ويب --خرج examples.html --عدد 100   أول 100 مثال بكودها
    عمار أمثلة --ويب --خرج examples.html --الكل       كود كل الأمثلة

الصفحة ملف HTML واحد: خانة بحث بتفلتر بالاسم أو الرقم أو الوصف وانت بتكتب،
وكل مثال فيه كوده جاهز للنسخ ورابط لملفه على GitHub. الأمثلة نفسها بتيجي من
ريبو APL-Examples، والكود بيتنزّل مرة وبيتخزن في ~/.apl/examples.

ليه في حد للعدد: كل مثال بكوده طلب شبكة، و2000 مثال = 2000 طلب. الافتراضي
40، و`--الكل` بياخد وقت وبيمرّ على كل الأمثلة.
"""
from __future__ import annotations

import html
import os
from pathlib import Path

DEFAULT_COUNT = 40


def repo():
    return os.environ.get("APL_EXAMPLES_REPO", "AmmarBasha2011/APL-Examples")


def file_url(name):
    return "https://github.com/%s/blob/main/examples/%s" % (repo(), name)


def _escape(text):
    return html.escape(str(text or ""))


def card(item, code=None):
    """بطاقة مثال واحدة: الرقم والاسم والوصف والكود."""
    number = _escape(item.get("number") or "")
    title = _escape(item.get("name") or item.get("file") or "")
    summary = _escape(item.get("summary") or "")
    file_name = item.get("file") or ""
    parts = ['<article class="card" data-search="%s">' % _escape(
        " ".join(str(item.get(key) or "") for key in ("number", "name", "summary", "file")).lower())]
    parts.append('<header><span class="num">%s</span><h2>%s</h2>'
                 '<a class="src" href="%s">الملف على GitHub</a></header>'
                 % (number, title, _escape(file_url(file_name))))
    if summary:
        parts.append('<p class="summary">%s</p>' % summary)
    if code:
        parts.append('<div class="codewrap"><button class="copy">نسخ</button>'
                     '<pre><code>%s</code></pre></div>' % _escape(code))
    parts.append("</article>")
    return "\n".join(parts)


def build(items, codes=None, title="أمثلة APL"):
    """صفحة HTML كاملة. codes: {file: كود} للمثال اللي عايزين نعرض كوده."""
    codes = codes or {}
    body = "\n".join(card(item, codes.get(item.get("file") or "")) for item in items)
    return """<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<style>
:root { color-scheme: dark }
body { font-family: system-ui, "Segoe UI", Tahoma, sans-serif; background:#0f1115; color:#e8e8e8;
       margin:0; padding:24px; line-height:1.6 }
h1 { margin:0 0 4px }
.sub { color:#9aa0a6; margin-bottom:16px }
input[type=search] { width:100%%; padding:12px 14px; font-size:16px; border-radius:10px;
       border:1px solid #2a2f3a; background:#171a21; color:#e8e8e8 }
.count { color:#9aa0a6; font-size:14px; margin:8px 0 20px }
.card { border:1px solid #232833; border-radius:12px; padding:14px 16px; margin-bottom:14px; background:#141821 }
.card header { display:flex; align-items:baseline; gap:10px; flex-wrap:wrap }
.card h2 { font-size:17px; margin:0 }
.num { background:#1f2530; color:#9aa0a6; border-radius:6px; padding:1px 8px; font-size:13px }
.src { margin-inline-start:auto; color:#7aa2f7; font-size:13px; text-decoration:none }
.summary { color:#b9c0cb; margin:6px 0 0 }
.codewrap { position:relative; margin-top:10px }
pre { background:#0b0d12; border:1px solid #232833; border-radius:10px; padding:12px; overflow:auto; margin:0 }
code { font-family: ui-monospace, "Cairo Mono", Consolas, monospace; font-size:13.5px; direction:rtl; unicode-bidi:plaintext }
.copy { position:absolute; inset-inline-start:10px; top:10px; background:#1f2530; color:#e8e8e8;
        border:1px solid #2a2f3a; border-radius:8px; padding:4px 10px; cursor:pointer; font-size:12px }
.copy.done { background:#1d3a28 }
footer { color:#6b7280; font-size:13px; margin-top:24px }
</style></head><body>
<h1>%(title)s</h1>
<p class="sub">%(count)s مثال من ريبو <a href="https://github.com/%(repo)s">%(repo)s</a>. الصفحة ملف واحد، بتفتح من غير نت.</p>
<input type="search" id="q" placeholder="ابحث بالاسم أو الرقم أو الوصف..." autocomplete="off">
<p class="count" id="count"></p>
<main id="list">
%(body)s
</main>
<footer>مفيش سيرفر ومفيش تتبّع: كل حاجة جوّه الملف ده.</footer>
<script>
const q = document.getElementById('q');
const cards = Array.from(document.querySelectorAll('.card'));
const count = document.getElementById('count');
function apply() {
  const word = q.value.trim().toLowerCase();
  let shown = 0;
  for (const card of cards) {
    const hit = !word || card.dataset.search.includes(word);
    card.style.display = hit ? '' : 'none';
    if (hit) shown++;
  }
  count.textContent = shown + ' من ' + cards.length + ' مثال';
}
q.addEventListener('input', apply);
apply();
for (const button of document.querySelectorAll('.copy')) {
  button.addEventListener('click', async () => {
    const text = button.parentElement.querySelector('code').innerText;
    try { await navigator.clipboard.writeText(text); } catch (e) {}
    button.textContent = 'اتنسخ';
    button.classList.add('done');
    setTimeout(() => { button.textContent = 'نسخ'; button.classList.remove('done'); }, 1500);
  });
}
</script>
</body></html>
""" % {"title": _escape(title), "body": body, "count": len(items), "repo": _escape(repo())}


def write(items, out, codes=None, title="أمثلة APL"):
    """يكتب الصفحة على القرص ويرجع المسار."""
    target = Path(out)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(items, codes, title), encoding="utf-8")
    return target


def gather(items, count=None, everything=False, say=None):
    """{file: كود} للأمثلة المطلوبة، بالكاش اللي في ~/.apl/examples."""
    from core.apps import examples
    chosen = items if everything else items[:count or DEFAULT_COUNT]
    codes = {}
    for item in chosen:
        name = item.get("file") or ""
        code = examples.code_of(name) if name else None
        if code:
            codes[name] = code
        if say and len(codes) % 20 == 0:
            say(f"  نزّل {len(codes)} من {len(chosen)}")
    return codes


HELP = """عمار أمثلة --ويب --خرج examples.html — كل الأمثلة في صفحة واحدة

  --خرج ملف.html     الصفحة تتكتب فين
  --عدد 100          كود أول 100 مثال (الافتراضي 40)
  --الكل             كود كل الأمثلة (2000 مثال = 2000 طلب، بياخد وقت)
  --من-غير-كود       قايمة الأمثلة بس من غير كود (أسرع وأصغر)

الصفحة فيها بحث فوري، كود كل مثال جاهز للنسخ، ورابط لملفه على GitHub.
"""


def main(argv):
    args = list(argv)
    if any(a in ("-h", "--help", "مساعدة") for a in args):
        print(HELP)
        return 0
    out = None
    count = DEFAULT_COUNT
    everything = False
    no_code = False
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ("--خرج", "--out", "-o") and index + 1 < len(args):
            out = args[index + 1]
            index += 2
            continue
        if arg in ("--عدد", "--limit") and index + 1 < len(args):
            try:
                count = max(0, int(args[index + 1]))
            except ValueError:
                print(f"عدد مش رقم: {args[index + 1]}", file=__import__("sys").stderr)
                return 2
            index += 2
            continue
        if arg in ("--الكل", "--all"):
            everything = True
            index += 1
            continue
        if arg in ("--من-غير-كود", "--no-code"):
            no_code = True
            index += 1
            continue
        if arg in ("--ويب", "--web", "--html"):
            index += 1
            continue
        print(f"خيار مش معروف: {arg}\n{HELP}", file=__import__("sys").stderr)
        return 2
    if not out:
        print("حدد مكان الصفحة: --خرج examples.html", file=__import__("sys").stderr)
        return 2
    from core.apps import examples
    items = examples.index()
    if not items:
        print("مفيش أمثلة: محتاج نت أول مرة عشان تنزّل القايمة.", file=__import__("sys").stderr)
        return 1
    codes = {} if no_code else gather(items, count=count, everything=everything, say=print)
    target = write(items, out, codes)
    print(f"الصفحة اتكتبت: {target}")
    print(f"  {len(items)} مثال، {len(codes)} منهم بكودهم")
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv[1:]))
