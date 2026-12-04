"""متجر المكتبات كصفحة ويب: بحث وتقييم، من غير سيرفر ومن غير نت.

    عمار متجر --ويب --خرج store.html        صفحة واحدة فيها الـ1036 مكتبة
    عمار متجر --ويب --نجوم                   نفس الصفحة + نجوم GitHub

الصفحة ملف HTML واحد: خانة بحث بتفلتر وانت بتكتب، ترتيب بالاسم أو بالنجوم،
وكل مكتبة فيها أمر التحميل العربي جاهز للنسخ ورابط الريبو. مفيش سيرفر ولا
تتبّع، وتفتح من الملف على أي جهاز.

التقييم هنا نجوم GitHub الحقيقية، مش تقييمات من عندنا: بتتجاب بـ`--نجوم`
لحد 60 مكتبة في المرة (عشان حدود GitHub) وبتتخزن في `~/.apl/store-stars.json`
وتفضل مستخدمة بعد كده. المكتبة اللي ملهاش نجوم متعرضش رقم مزيّف.
"""
from __future__ import annotations

import html
import json
import os
from pathlib import Path
from core.homedir import home as _user_home

STARS_CAP = 60
STARS_TTL = 7 * 24 * 3600


def home():
    return Path(os.environ.get('APL_HOME') or (_user_home() / '.apl'))


def stars_path():
    return _user_home() / 'store-stars.json'


def load_stars():
    """{repo: stars} من الكاش، أو {} لو مفيش."""
    try:
        data = json.loads(stars_path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def fetch_stars(items, cap=STARS_CAP, timeout=10):
    """يجيب نجوم GitHub لعدد محدود من المكتبات ويخزنها. بيرجع (اتغير؟، العدد)."""
    import urllib.error
    import urllib.request
    known = load_stars()
    wanted = [item for item in items if item.get('repo') and item['repo'] not in known][:cap]
    added = 0
    for item in wanted:
        url = f'https://api.github.com/repos/{item["repo"]}'
        request = urllib.request.Request(url, headers={'User-Agent': 'APL-store',
                                                       'Accept': 'application/vnd.github+json'})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode('utf-8'))
        except (urllib.error.URLError, OSError, ValueError):
            continue
        stars = payload.get('stargazers_count')
        if isinstance(stars, int):
            known[item['repo']] = stars
            added += 1
    if added:
        target = stars_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(known, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return added > 0, added


def _card(item, stars, installed):
    name = html.escape(str(item.get('name') or ''))
    title = html.escape(str(item.get('title') or ''))
    repo = html.escape(str(item.get('repo') or ''))
    requires = html.escape(str(item.get('requires') or '') or 'بايثون بس')
    command = html.escape('عمار مكتبة تحميل ' + str(item.get('name') or ''))
    rating = f'<span class="stars">★ {stars}</span>' if isinstance(stars, int) else ''
    badge = '<span class="on">مثبتة</span>' if installed else ''
    haystack = html.escape((str(item.get('name') or '') + ' ' + str(item.get('title') or '')).lower())
    data_stars = stars if isinstance(stars, int) else -1
    return (f'<article class="card" data-name="{haystack}" data-stars="{data_stars}">'
            f'<h2>{name} {badge}</h2><p class="title">{title}</p>'
            f'<p class="meta">{rating} <span class="dep">{requires}</span></p>'
            f'<code dir="ltr">{command}</code>'
            f'<p class="repo"><a href="https://github.com/{repo}" dir="ltr">{repo}</a></p></article>')


def build(items, installed=(), stars=None, title='متجر مكتبات APL'):
    """صفحة المتجر كاملة كنص HTML."""
    stars = stars or {}
    installed = set(installed)
    cards = '\n'.join(_card(item, stars.get(item.get('repo') or ''), item.get('name') in installed)
                      for item in items)
    rated = sum(1 for item in items if isinstance(stars.get(item.get('repo') or ''), int))
    return f'''<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
body{{font-family:system-ui,sans-serif;margin:0;background:#faf9f7;color:#222}}
header{{padding:1.4rem 1rem;background:#111;color:#fff}}
header h1{{margin:0 0 .3rem;font-size:1.4rem}}
header p{{margin:0;opacity:.75;font-size:.9rem}}
.tools{{display:flex;gap:.6rem;flex-wrap:wrap;padding:1rem;position:sticky;top:0;background:#faf9f7;border-bottom:1px solid #e5e2dc}}
input,select{{font:inherit;padding:.55rem .7rem;border:1px solid #ccc;border-radius:8px;min-width:12rem}}
.grid{{display:grid;gap:.8rem;padding:1rem;grid-template-columns:repeat(auto-fill,minmax(18rem,1fr))}}
.card{{background:#fff;border:1px solid #e5e2dc;border-radius:12px;padding:.9rem}}
.card h2{{margin:0 0 .2rem;font-size:1.05rem}}
.title{{margin:0 0 .4rem;color:#555;font-size:.9rem}}
.meta{{margin:0 0 .5rem;font-size:.85rem;color:#666}}
.stars{{color:#b8860b;font-weight:600}}
.on{{background:#e6f4ea;color:#1b6b34;font-size:.75rem;padding:.1rem .4rem;border-radius:6px;vertical-align:middle}}
code{{display:block;background:#f4f4f4;padding:.45rem;border-radius:6px;font-size:.85rem;margin-bottom:.4rem}}
.repo{{margin:0;font-size:.8rem}}
.repo a{{color:#0b62c4;text-decoration:none}}
footer{{padding:1rem;color:#666;font-size:.85rem}}
</style></head><body>
<header><h1>{html.escape(title)}</h1>
<p>{len(items)} مكتبة، {rated} منها بتقييم نجوم GitHub. الصفحة دي ملف واحد بيشتغل من غير نت.</p></header>
<div class="tools">
<input id="q" type="search" placeholder="ابحث باسم المكتبة أو وصفها" aria-label="بحث">
<select id="sort" aria-label="ترتيب">
<option value="name">ترتيب: الاسم</option>
<option value="stars">ترتيب: النجوم</option>
</select>
</div>
<main class="grid" id="grid">
{cards}
</main>
<footer>التحميل من الطرفية: <code dir="ltr">عمار مكتبة تحميل NAME</code></footer>
<script>
const grid = document.getElementById('grid');
const cards = [...grid.children];
const q = document.getElementById('q');
const sort = document.getElementById('sort');
function apply() {{
  const needle = q.value.trim().toLowerCase();
  cards.forEach(card => {{
    card.hidden = needle && !card.dataset.name.includes(needle);
  }});
  const order = sort.value === 'stars'
    ? [...cards].sort((a, b) => b.dataset.stars - a.dataset.stars)
    : [...cards].sort((a, b) => a.dataset.name.localeCompare(b.dataset.name, 'ar'));
  order.forEach(card => grid.appendChild(card));
}}
q.addEventListener('input', apply);
sort.addEventListener('change', apply);
</script>
</body></html>
'''


def write(items, out, installed=(), stars=None, title='متجر مكتبات APL'):
    """يحفظ الصفحة ويرجع المسار."""
    target = Path(out)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build(items, installed=installed, stars=stars, title=title), encoding='utf-8')
    return target
