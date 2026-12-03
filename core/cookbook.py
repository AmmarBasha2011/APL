"""وصفات APL: وصفات صغيرة بتشتغل، لكل حاجة شائعة.

    عمار وصفات                     قايمة الوصفات
    عمار وصفات أخطاء               كود وصفة واحدة
    عمار وصفات --تحقق              يشغّل كل وصفة ويتأكد إنها بتشتغل
    عمار وصفات --خرج cookbook.html صفحة واحدة فيها كل الوصفات

الوصفات محفوظة في data/recipes.json: عنوان وشرح وكود. و`--تحقق` بيشغّل كل
وصفة فعلاً في مجلد مؤقت — يعني الصفحة مش بتوعد بحاجة من غير ما تتجرب.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def data_path():
    paths = [ROOT / "data" / "recipes.json"]
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        paths.append(Path(bundle) / "data" / "recipes.json")
    for path in paths:
        if path.is_file():
            return path
    return paths[0]


def recipes():
    """الوصفات: [{id, title, summary, code}]."""
    try:
        data = json.loads(data_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [item for item in data if isinstance(item, dict) and item.get("id") and item.get("code")]


def find(name):
    for recipe in recipes():
        if recipe["id"] == name or recipe.get("title") == name:
            return recipe
    return None


def run_recipe(recipe, timeout=30):
    """يشغّل وصفة في مجلد مؤقت. بيرجع (نجحت؟, المخرَج أو الخطأ)."""
    folder = Path(tempfile.mkdtemp(prefix="apl-recipe-"))
    path = folder / (recipe["id"].replace("/", "-") + ".apl")
    path.write_text(recipe["code"], encoding="utf-8")
    env = {"PATH": "/usr/bin:/bin", "APL_HOME": str(folder / "home"), "HOME": str(folder / "home"),
           "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    try:
        done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "شغل", str(path)],
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              cwd=str(folder), env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "الوقت خلص"
    output = (done.stdout or "") + (done.stderr or "")
    return done.returncode == 0, output.strip()


def verify(items=None, say=print, timeout=30):
    """يشغّل كل وصفة. بيرجع [(id, نجحت, مخرَج)]."""
    results = []
    for recipe in items if items is not None else recipes():
        ok, output = run_recipe(recipe, timeout=timeout)
        results.append((recipe["id"], ok, output))
        if say:
            say(("  ✓ " if ok else "  ✗ ") + recipe["id"])
    return results


def render_text(items=None):
    items = items if items is not None else recipes()
    lines = []
    for recipe in items:
        lines.append("  %-14s %s" % (recipe["id"], recipe.get("title") or ""))
        summary = recipe.get("summary") or ""
        if summary:
            lines.append("  %-14s %s" % ("", summary))
    return "\n".join(lines)


def build_page(items=None, title="وصفات APL"):
    from html import escape
    items = items if items is not None else recipes()
    cards = []
    for recipe in items:
        cards.append(
            '<article class="card" data-search="%s"><header><h2>%s</h2>'
            '<code class="id">عمار وصفات %s</code></header><p>%s</p>'
            '<div class="codewrap"><button class="copy">نسخ</button><pre><code>%s</code></pre></div></article>'
            % (escape((recipe["id"] + " " + (recipe.get("title") or "") + " " + (recipe.get("summary") or "")).lower()),
               escape(recipe.get("title") or ""), escape(recipe["id"]), escape(recipe.get("summary") or ""),
               escape(recipe["code"])))
    return """<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<style>
:root { color-scheme: dark }
body { font-family: system-ui, "Segoe UI", Tahoma, sans-serif; background:#0f1115; color:#e8e8e8; margin:0; padding:24px; line-height:1.6 }
h1 { margin:0 0 4px } .sub { color:#9aa0a6; margin-bottom:16px }
input[type=search] { width:100%%; padding:12px 14px; font-size:16px; border-radius:10px; border:1px solid #2a2f3a; background:#171a21; color:#e8e8e8 }
.card { border:1px solid #232833; border-radius:12px; padding:14px 16px; margin:14px 0; background:#141821 }
.card header { display:flex; align-items:baseline; gap:10px; flex-wrap:wrap }
.card h2 { font-size:17px; margin:0 }
.id { background:#1f2530; color:#9aa0a6; border-radius:6px; padding:1px 8px; font-size:12.5px }
.codewrap { position:relative; margin-top:10px }
pre { background:#0b0d12; border:1px solid #232833; border-radius:10px; padding:12px; overflow:auto; margin:0 }
code { font-family: ui-monospace, Consolas, monospace; font-size:13.5px; direction:rtl; unicode-bidi:plaintext }
.copy { position:absolute; inset-inline-start:10px; top:10px; background:#1f2530; color:#e8e8e8; border:1px solid #2a2f3a; border-radius:8px; padding:4px 10px; cursor:pointer; font-size:12px }
.copy.done { background:#1d3a28 }
</style></head><body>
<h1>%(title)s</h1>
<p class="sub">%(count)s وصفة صغيرة، كلها متشغّلة ومتجرّبة. الصفحة ملف واحد من غير سيرفر.</p>
<input type="search" id="q" placeholder="ابحث..." autocomplete="off">
<main id="list">
%(cards)s
</main>
<script>
const q = document.getElementById('q');
const cards = Array.from(document.querySelectorAll('.card'));
q.addEventListener('input', () => {
  const word = q.value.trim().toLowerCase();
  for (const card of cards) card.style.display = (!word || card.dataset.search.includes(word)) ? '' : 'none';
});
for (const button of document.querySelectorAll('.copy')) {
  button.addEventListener('click', async () => {
    const text = button.parentElement.querySelector('code').innerText;
    try { await navigator.clipboard.writeText(text); } catch (e) {}
    button.textContent = 'اتنسخ'; button.classList.add('done');
    setTimeout(() => { button.textContent = 'نسخ'; button.classList.remove('done'); }, 1500);
  });
}
</script>
</body></html>
""" % {"title": escape(title), "cards": "\n".join(cards), "count": len(items)}


HELP = """عمار وصفات — وصفات صغيرة بتشتغل

  عمار وصفات                    قايمة الوصفات
  عمار وصفات أخطاء              كود وصفة واحدة
  عمار وصفات --تحقق             يشغّل كل وصفة ويتأكد إنها بتشتغل
  عمار وصفات --خرج cookbook.html  صفحة واحدة فيها كل الوصفات

الوصفات في data/recipes.json، و--تحقق بيشغّل كل واحدة فعلاً في مجلد مؤقت.
"""


def main(argv):
    args = list(argv)
    if any(a in ("-h", "--help", "مساعدة") for a in args):
        print(HELP)
        return 0
    check = any(a in ("--تحقق", "--check") for a in args)
    out = None
    rest = []
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ("--خرج", "--out", "-o") and index + 1 < len(args):
            out = args[index + 1]
            index += 2
            continue
        if arg in ("--تحقق", "--check"):
            index += 1
            continue
        if arg.startswith("-"):
            print(f"خيار مش معروف: {arg}\n{HELP}", file=sys.stderr)
            return 2
        rest.append(arg)
        index += 1
    items = recipes()
    if not items:
        print("مفيش وصفات: data/recipes.json مش موجود أو فاضي.", file=sys.stderr)
        return 2
    if check:
        results = verify(items)
        failed = [name for name, ok, _out in results if not ok]
        print()
        if failed:
            print("وصفات فشلت: " + "، ".join(failed), file=sys.stderr)
            for name, ok, output in results:
                if not ok:
                    print(f"\n== {name}\n{output[:500]}", file=sys.stderr)
            return 1
        print(f"كل الوصفات شغالة ({len(results)} وصفة).")
        return 0
    if rest:
        recipe = find(rest[0])
        if recipe is None:
            print(f"مفيش وصفة اسمها {rest[0]}. شوف: عمار وصفات", file=sys.stderr)
            return 2
        print(f"# {recipe.get('title') or recipe['id']}\n")
        print(recipe["code"])
        return 0
    if out:
        target = Path(out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(build_page(items), encoding="utf-8")
        print(f"الصفحة اتكتبت: {target} ({len(items)} وصفة)")
        return 0
    print(render_text(items))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
