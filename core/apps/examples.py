"""APL Examples: browse, copy and run the examples from APL-Examples.

The list comes from the repository's index.json (cached for a day, and used as
it is when offline). An example's code is fetched when you open it and kept in
~/.apl/examples, so the ones you've looked at work offline.
"""
import json
import os
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from core.apps import common, web

REPO = os.environ.get("APL_EXAMPLES_REPO", "AmmarBasha2011/APL-Examples")
BRANCH = "main"
HOME = Path(os.environ.get("APL_HOME", str(Path.home() / ".apl")))
CACHE = HOME / "examples"
SAFE_NAME = re.compile(r"^[\w.\- ]+\.apl$", re.UNICODE)


def _get(url, timeout=60):
    request = urllib.request.Request(url, headers={"User-Agent": "APL-examples", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read()
        if response.headers.get("Content-Encoding") == "gzip":
            import gzip
            raw = gzip.decompress(raw)
        return raw


def index():
    """The example list: fresh when a day old or less, else refetched."""
    cache = HOME / "examples-index.json"
    fresh = cache.is_file() and time.time() - cache.stat().st_mtime < 3600
    if not fresh:
        try:
            data = _get("https://raw.githubusercontent.com/%s/%s/index.json" % (REPO, BRANCH))
            HOME.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(data)
        except (urllib.error.URLError, OSError):
            # Offline or GitHub unreachable: fall back to the cached copy below.
            pass
    if cache.is_file():
        return json.loads(cache.read_text(encoding="utf-8"))
    return []


def code_of(file_name):
    """An example's source, from the cache or the repository."""
    if not SAFE_NAME.match(file_name) or ".." in file_name:
        return None
    target = CACHE / file_name
    if target.is_file():
        return target.read_text(encoding="utf-8")
    try:
        data = _get("https://raw.githubusercontent.com/%s/%s/examples/%s"
                    % (REPO, BRANCH, urllib.parse.quote(file_name)))
    except (urllib.error.URLError, OSError):
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return data.decode("utf-8")


def search(items, word):
    needle = (word or "").strip().lower()
    if not needle:
        return items
    return [i for i in items if needle in " ".join(
        str(i.get(k) or "") for k in ("number", "name", "file", "summary")).lower()]


SCRIPT = """<script>
const q=document.getElementById('q'),list=document.getElementById('list');
async function load(){const r=await fetch('/api/list?q='+encodeURIComponent(q.value));const d=await r.json();
list.innerHTML=d.items.map(i=>`<div class="row" data-f="${i.file}"><b>${i.number}</b> ${i.summary||i.name}</div>`).join('')+(d.more?`<p class="muted">فيه ${d.more} نتيجة كمان، اكتب بحث أدق.</p>`:'');
document.getElementById('count').textContent=d.total+' مثال';}
q.oninput=()=>{clearTimeout(window.t);window.t=setTimeout(load,200)};
list.onclick=async e=>{const row=e.target.closest('.row');if(!row)return;const f=row.dataset.f;
const r=await fetch('/api/code?f='+encodeURIComponent(f));const t=await r.text();
document.getElementById('name').textContent=f;document.getElementById('code').textContent=t;
document.getElementById('out').textContent='';window.cur=f;document.getElementById('view').hidden=false;};
document.getElementById('copy').onclick=async()=>{await navigator.clipboard.writeText(document.getElementById('code').textContent);
document.getElementById('copy').textContent='اتنسخ ✓';setTimeout(()=>document.getElementById('copy').textContent='نسخ',1500)};
document.getElementById('run').onclick=async()=>{const o=document.getElementById('out');o.textContent='بيشتغل...';
const r=await fetch('/api/run?f='+encodeURIComponent(window.cur),{method:'POST'});o.textContent=await r.text();};
load();</script>"""

BODY = """<style>.row{padding:8px 12px;border:1px solid var(--line);border-radius:10px;margin:6px 0;cursor:pointer}
.row:hover{border-color:var(--g)}#q{width:100%;margin-bottom:10px}.bar{display:flex;gap:10px;align-items:center;margin:10px 0}</style>
<input id="q" placeholder="ابحث في الأمثلة: رقم أو اسم أو وصف"><p class="muted" id="count"></p>
<div id="list"></div>
<div id="view" hidden><hr><div class="bar"><b id="name"></b><button id="copy">نسخ</button><button id="run">شغّل</button></div>
<pre><code id="code"></code></pre><b>الناتج</b><pre><code id="out"></code></pre></div>"""


def run(argv):
    from core.apps import gui
    if "--web" not in argv and gui.available():
        code = run_gui(argv)
        if code is not None:
            return code
    return run_web(argv)


def run_web(argv):
    items = index()
    if not items:
        print("مفيش قائمة أمثلة محفوظة ومفيش اتصال بالإنترنت.")
        return 1

    def routes(handler, method, path, query, body):
        if path == "/":
            return 200, "text/html; charset=utf-8", web.page("APL Examples", BODY, "", SCRIPT).encode("utf-8")
        if path == "/api/list":
            found = search(items, (query.get("q") or [""])[0])
            shown = found[:200]
            return 200, "application/json", web.json_bytes(
                {"total": len(found), "more": len(found) - len(shown), "items": shown})
        if path == "/api/code":
            text = code_of((query.get("f") or [""])[0])
            if text is None:
                return 404, "text/plain; charset=utf-8", "تعذر جلب المثال".encode("utf-8")
            return 200, "text/plain; charset=utf-8", text.encode("utf-8")
        if path == "/api/run" and method == "POST":
            name = (query.get("f") or [""])[0]
            text = code_of(name)
            if text is None:
                return 404, "text/plain; charset=utf-8", "تعذر جلب المثال".encode("utf-8")
            with tempfile.TemporaryDirectory() as folder:
                program = Path(folder) / "example.apl"
                program.write_text(text, encoding="utf-8")
                code, output = common.run_apl(["شغل", str(program)], timeout=20, cwd=folder)
            tail = "\n[خلص بعد 20 ثانية: اتوقف]" if code is None else ("" if code == 0 else "\n[كود الخروج %s]" % code)
            return 200, "text/plain; charset=utf-8", (output + tail).encode("utf-8")
        return 404, "text/plain; charset=utf-8", b"not found"

    _, url = web.serve(routes, "APL Examples", block=False)
    web.open_browser(url)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    return 0


def run_gui(argv):
    """The desktop window. Returns None when no window can be opened."""
    from core.apps import gui
    root = gui.open_root("APL Examples")
    if root is None:
        return None
    import tkinter as tk
    from tkinter import filedialog
    P = gui.PAL
    shell = gui.Shell(root, "أمثلة APL", "تصفح أمثلة لغة عمار وانسخها وشغّلها", "APL")
    state = {"items": [], "all": [], "current": None, "text": ""}

    # right: the list. left: the example.
    listing = tk.Frame(shell.body, bg=P["bg"], width=430)
    listing.pack(side="right", fill="y")
    listing.pack_propagate(False)
    tk.Frame(shell.body, bg=P["line"], width=1).pack(side="right", fill="y")
    detail = tk.Frame(shell.body, bg=P["bg"])
    detail.pack(side="left", fill="both", expand=True)

    count = gui.Label(listing, "", 10, color=P["muted"], anchor="e")

    def draw_row(c, item, y, w, h, selected):
        fill = P["card2"] if selected else P["card"]
        c.create_rectangle(10, y + 5, w - 10, y + h - 5, fill=fill, outline=P["accent"] if selected else P["line"])
        c.create_text(w - 24, y + h / 2, text=str(item.get("number", "")), fill=P["accent"], anchor="e",
                      font=gui.font(12, "bold", "mono"))
        title = item.get("summary") or item.get("name") or item.get("file", "")
        c.create_text(w - 84, y + h / 2 - 9, text=gui.ar(gui.clip(title, gui.font(12, "bold"), w - 160)),
                      fill=P["ink"], anchor="e", font=gui.font(12, "bold"))
        c.create_text(w - 84, y + h / 2 + 12, text=gui.ar(gui.clip(item.get("file", ""), gui.font(9), w - 160)),
                      fill=P["muted"], anchor="e", font=gui.font(9))

    def select(item):
        state["current"] = item
        title.set(item.get("summary") or item.get("name") or item.get("file"))
        fname.set("%s   ·   %s" % (item.get("number", ""), item.get("file", "")))
        code.set_code("جاري التحميل...")
        out.set("")
        shell.say("جاري جلب المثال...")
        name = item["file"]
        shell.background(lambda: code_of(name), lambda text, err: loaded(name, text))

    def loaded(name, text):
        if not state["current"] or state["current"]["file"] != name:
            return
        if text is None:
            code.set_code("تعذر جلب المثال. اتأكد من الاتصال بالإنترنت.")
            shell.say("تعذر جلب المثال")
            return
        state["text"] = text
        code.set_code(text)
        shell.say("%d سطر" % (text.count("\n") + 1))

    vlist = gui.VirtualList(listing, select, draw_row)

    def refilter(word):
        found = search(state["all"], word)
        state["items"] = found
        vlist.set_items(found)
        count.set("%d مثال" % len(found) if word else "%d مثال في المكتبة" % len(found))

    box = gui.SearchBox(listing, "ابحث: رقم أو اسم أو وصف", refilter)
    box.pack(fill="x", padx=12, pady=(14, 6))
    count.pack(fill="x", padx=16)
    vlist.pack(fill="both", expand=True, pady=(6, 8))
    shell.register(box, count)

    top = tk.Frame(detail, bg=P["bg"])
    top.pack(fill="x", padx=24, pady=(20, 8))
    title = gui.Label(top, "اختار مثال من القائمة", 17, "bold", anchor="e")
    title.pack(fill="x")
    fname = gui.Label(top, "", 10, color=P["muted"], anchor="e", kind="mono")
    fname.pack(fill="x")
    bar = tk.Frame(detail, bg=P["bg"])
    bar.pack(fill="x", padx=24, pady=(4, 10))

    def run_current():
        if not state["text"]:
            return
        run_btn.set_enabled(False)
        run_btn.set_text("بيشتغل...")
        out.set("بيشتغل...", "dim")
        text = state["text"]

        def work():
            started = time.time()
            with tempfile.TemporaryDirectory() as folder:
                program = Path(folder) / "example.apl"
                program.write_text(text, encoding="utf-8")
                result = common.run_apl(["شغل", str(program)], timeout=30, cwd=folder)
            return result, time.time() - started

        def done(result, error):
            run_btn.set_enabled(True)
            run_btn.set_text("شغّل  (F5)")
            if error:
                out.set("خطأ: %s" % error, "err")
                return
            (exit_code, output), took = result
            if exit_code is None:
                out.set(output + "\n[اتوقف بعد 30 ثانية]", "err")
            elif exit_code == 0:
                out.set((output.strip() or "(خلص من غير ناتج)") + "\n\n✓ خلص في %.2f ثانية" % took, "ok")
            else:
                out.set(output + "\n[كود الخروج %s]" % exit_code, "err")
            shell.say("خلص التشغيل في %.2f ثانية" % took)
        shell.background(work, done)

    def copy_current():
        if state["text"]:
            gui.copy_text(root, state["text"])
            copy_btn.set_text("✓  اتنسخ")
            root.after(1400, lambda: copy_btn.set_text("نسخ"))

    def save_current():
        if not state["text"] or not state["current"]:
            return
        path = filedialog.asksaveasfilename(defaultextension=".apl", initialfile=state["current"]["file"],
                                            filetypes=[("APL", "*.apl")])
        if path:
            Path(path).write_text(state["text"], encoding="utf-8")
            shell.say("اتحفظ في " + path)

    run_btn = gui.Btn(bar, "شغّل  (F5)", run_current, "accent", 12, padx=22)
    run_btn.pack(side="right")
    copy_btn = gui.Btn(bar, "نسخ", copy_current)
    copy_btn.pack(side="right", padx=8)
    save_btn = gui.Btn(bar, "حفظ باسم", save_current)
    save_btn.pack(side="right")
    shell.register(title, fname, run_btn, copy_btn, save_btn)
    code = gui.CodeView(detail, height=14)
    code.pack(fill="both", expand=True, padx=24)
    outlabel = gui.Label(detail, "الناتج", 11, "bold", color=P["muted"], anchor="e")
    outlabel.pack(fill="x", padx=26, pady=(12, 4))
    out = gui.Output(detail, height=7)
    out.pack(fill="x", padx=24, pady=(0, 18))
    shell.register(outlabel)
    root.bind("<Control-Return>", lambda e: run_current())
    root.bind("<F5>", lambda e: run_current())

    def loaded_index(items, err):
        state["all"] = items or []
        if not state["all"]:
            count.set("مفيش قائمة أمثلة ومفيش اتصال بالإنترنت")
            shell.say("مفيش اتصال")
            return
        refilter(box.buffer)
        shell.say("جاهز: %d مثال. Ctrl+Enter للتشغيل" % len(state["all"]))
        if "--selftest" in argv or os.environ.get("APL_DEMO"):
            vlist.select(0)
    shell.say("جاري تحميل القائمة...")
    shell.background(index, loaded_index)
    return shell.run("--selftest" in argv)
