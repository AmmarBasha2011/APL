"""APL Docs and APL Libraries: the official docs, offline, kept in sync.

The docs live in the APL-Docs repository. The app keeps a copy in
~/.apl/docs. When the machine is online it compares each file's git hash with
the repository's and downloads only the files that changed, so a sync after a
small edit moves one file, not the whole set. Offline it just opens the copy it
has. The Windows/Linux package ships a snapshot to start from, so the very
first run works offline too.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from core.apps import web

REPO = os.environ.get("APL_DOCS_REPO", "AmmarBasha2011/APL-Docs")
BRANCH = "main"
HOME = Path(os.environ.get("APL_HOME", str(Path.home() / ".apl")))
CACHE = HOME / "docs"
WANTED = ("docs/", "README.md")


def git_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()  # git blob id, not a security hash


def _wanted(path):
    return path == "README.md" or path.startswith("docs/")


def seed_folder():
    """The snapshot shipped next to the executable (or in a source checkout)."""
    here = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2]
    for name in ("APL-Docs", "docs-snapshot"):
        if (here / name).is_dir():
            return here / name
    return None


def prepare_cache():
    """Copy the shipped snapshot in when there is no local copy yet."""
    CACHE.mkdir(parents=True, exist_ok=True)
    if any(CACHE.rglob("*.md")):
        return
    seed = seed_folder()
    if seed:
        shutil.copytree(seed, CACHE, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns(".git", ".github"))


def local_hashes():
    """The blob id of every cached file, plus the id git would give it with
    LF endings.

    Windows checkouts turn LF into CRLF (git's autocrlf), so a file that is
    byte-identical to the repository still hashes differently there. Without
    the second id every file looks changed and the whole docs tree is
    downloaded again on the first run.
    """
    found = {}
    for path in CACHE.rglob("*"):
        if path.is_file():
            rel = path.relative_to(CACHE).as_posix()
            if _wanted(rel):
                data = path.read_bytes()
                found[rel] = {git_sha(data), git_sha(data.replace(b"\r\n", b"\n"))}
    return found


def _get(url, timeout):
    request = urllib.request.Request(url, headers={"User-Agent": "APL-docs"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def sync(timeout=8):
    """Download only what differs from the repository. Returns a result dict.

    {'online': False} when the repository can't be reached, which is fine: the
    local copy is used as it is.
    """
    api = "https://api.github.com/repos/%s/git/trees/%s?recursive=1" % (REPO, BRANCH)
    try:
        tree = json.loads(_get(api, timeout).decode("utf-8"))["tree"]
    except (urllib.error.URLError, OSError, ValueError, KeyError):
        return {"online": False, "updated": [], "removed": [], "same": 0}
    remote = {t["path"]: t["sha"] for t in tree if t.get("type") == "blob" and _wanted(t["path"])}
    have = local_hashes()
    updated, removed = [], []
    for path, sha in sorted(remote.items()):
        if sha in have.get(path, set()):
            continue
        # Never let a path from the network leave the cache folder.
        target = (CACHE / path).resolve()
        if CACHE.resolve() not in target.parents:
            continue
        try:
            data = _get("https://raw.githubusercontent.com/%s/%s/%s"
                        % (REPO, BRANCH, urllib.parse.quote(path)), timeout)
        except (urllib.error.URLError, OSError):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        updated.append(path)
    for path in sorted(set(have) - set(remote)):
        try:
            (CACHE / path).unlink()
            removed.append(path)
        except OSError:
            # Already gone, which is exactly what removing it wanted.
            pass
    return {"online": True, "updated": updated, "removed": removed,
            "same": len(remote) - len(updated)}


def pages():
    """[(title, relative path)] for every Markdown page, README first."""
    items = []
    for path in sorted(CACHE.rglob("*.md")):
        rel = path.relative_to(CACHE).as_posix()
        if rel == "README.md":
            items.insert(0, ("الرئيسية", rel))
        else:
            items.append((path.stem, rel))
    return items


_LIBS_SECTION = re.compile(r"(## المكتبات الرسمية \()(\d+)(\)[^\n]*\n(?:[^\n]*\n)*?\| المكتبة \| الريبو \|\n\|[^\n]*\n)((?:\|[^\n]*\n?)+)")


def with_live_libraries(text, catalog=None):
    """The docs page lists the official libraries: keep that count and table equal
    to the live catalogue, so a library published today shows up without waiting
    for a docs release."""
    if "المكتبات الرسمية" not in text:
        return text
    items = catalog if catalog is not None else library_catalog(False)
    if not items:
        return text
    items = sorted(items, key=lambda i: i["name"])
    rows = "".join("| %s | [apl-%s](https://github.com/%s) |\n" % (
        i["name"], i["name"], i.get("repo") or "AmmarBasha2011/apl-" + i["name"]) for i in items)
    return _LIBS_SECTION.sub(lambda m: m.group(1) + str(len(items)) + m.group(3) + rows, text, count=1)


def render(rel):
    target = (CACHE / rel).resolve()
    if CACHE.resolve() not in target.parents and target != CACHE.resolve():
        return None
    if not target.is_file() or target.suffix != ".md":
        return None
    text = with_live_libraries(target.read_text(encoding="utf-8"))

    def rewrite(body):
        # Relative links between pages stay inside the app.
        def fix(m):
            href = m.group(1)
            if href.startswith(("http://", "https://", "#", "mailto:")):
                return m.group(0)
            return 'href="/doc/%s"' % urllib.parse.quote(
                (Path(rel).parent / href).as_posix().lstrip("./") if not href.startswith("/") else href)
        return re.sub(r'href="([^"]+)"', fix, body)

    return web.markdown(text, rewrite)


def run(argv, libraries=False):
    from core.apps import gui
    if "--web" not in argv and gui.available():
        code = run_gui(argv, libraries)
        if code is not None:
            return code
    return run_web(argv, libraries)


def run_web(argv, libraries=False):
    prepare_cache()
    status = sync()
    if status["online"]:
        print("متصل: %d ملف اتحدّث، %d اتشال، %d زي ما هو."
              % (len(status["updated"]), len(status["removed"]), status["same"]))
        for path in status["updated"]:
            print("  تحديث:", path)
    else:
        print("مفيش اتصال: هنفتح النسخة الموجودة على الجهاز.")
    if not any(CACHE.rglob("*.md")):
        print("مفيش نسخة محلية من التوثيق ومفيش نت. اتصل بالإنترنت مرة واحدة.")
        return 1

    def routes(handler, method, path, query, body):
        if path in ("/", ""):
            items = pages()
            first = next((r for t, r in items if "مكتب" in t), items[0][1]) if libraries else items[0][1]
            return (200, "text/html; charset=utf-8",
                                      _shell(first, items, status).encode("utf-8"))
        if path.startswith("/doc/"):
            rel = path[len("/doc/"):]
            if render(rel) is None:
                return 404, "text/plain; charset=utf-8", "الصفحة مش موجودة".encode("utf-8")
            return 200, "text/html; charset=utf-8", _shell(rel, pages(), status).encode("utf-8")
        return 404, "text/plain; charset=utf-8", b"not found"

    server, url = web.serve(routes, "APL Libraries" if libraries else "APL Docs", block=False)
    web.open_browser(url)
    try:
        import time
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    return 0


def _shell(rel, items, status):
    nav = "".join('<a href="/doc/%s">%s</a>' % (urllib.parse.quote(r), t) for t, r in items)
    note = ("آخر مزامنة: %d ملف اتحدّث" % len(status["updated"])) if status["online"] \
        else "بدون إنترنت: النسخة المحفوظة على جهازك"
    body = render(rel) + '<p class="muted">%s</p>' % note
    return web.page("APL Docs", body, nav)


def library_catalog(refresh=True):
    """The published libraries: [{name, repo, title}]. Shipped list, saved copy
    and GitHub, newest first (core.library_catalog). refresh=False is offline."""
    from core import library_catalog as catalog
    return catalog.load(refresh)


def installed_names():
    """Names of the libraries installed on this machine."""
    from core.libraries import registry
    home = registry.library_home()
    names = set()
    try:
        for module in registry.installed_modules():
            names.add(module[:-6] if module.endswith("_funcs") else module)
        if home.is_dir():
            names.update(p.name for p in home.iterdir() if p.is_dir())
    except OSError:
        # Home missing or unreadable: report the names found so far.
        pass
    return names


def run_gui(argv, libraries=False):
    """The desktop window for Docs (and Libraries). None when there is no display."""
    from core.apps import gui, common
    root = gui.open_root("APL Libraries" if libraries else "APL Docs")
    if root is None:
        return None
    import tkinter as tk
    P = gui.PAL
    prepare_cache()
    shell = gui.Shell(root, "مكتبات APL" if libraries else "توثيق APL",
                      "المكتبات المعتمدة: تثبيت وحذف وتصفح" if libraries else "التوثيق الرسمي بدون نت، وبيتزامن لما فيه نت",
                      "APL")
    state = {"page": None, "pages": [], "text": {}, "tab": "libs" if libraries else "docs",
             "libs": [], "shown": [], "filter": "all", "cur": None, "word": ""}

    def read_pages():
        state["pages"] = pages()
        state["text"] = {}
        for _, rel in state["pages"]:
            try:
                state["text"][rel] = (CACHE / rel).read_text(encoding="utf-8")
            except OSError:
                state["text"][rel] = ""

    # ------------------------------------------------------------ docs view
    docs_view = tk.Frame(shell.body, bg=P["bg"])
    side = tk.Frame(docs_view, bg=P["panel"], width=300)
    side.pack(side="right", fill="y")
    side.pack_propagate(False)
    tk.Frame(docs_view, bg=P["line"], width=1).pack(side="right", fill="y")
    reader = gui.RTLText(docs_view)
    reader.pack(side="left", fill="both", expand=True)
    navlist = gui.VirtualList(side, lambda item: open_page(item[1]), lambda *a: draw_nav(*a))
    navlist.ROW = 48
    nav_count = gui.Label(side, "", 10, color=P["muted"], anchor="e")

    def draw_nav(c, item, y, w, h, selected):
        title, rel = item
        if selected:
            c.create_rectangle(8, y + 4, w - 8, y + h - 4, fill=P["card2"], outline=P["accent"])
        else:
            c.create_rectangle(8, y + 4, w - 8, y + h - 4, fill=P["panel"], outline=P["panel"])
        c.create_text(w - 22, y + h / 2, text=gui.ar(gui.clip(title, gui.font(12, "bold" if selected else "normal"), w - 60)),
                      fill=P["accent"] if selected else P["ink"], anchor="e",
                      font=gui.font(12, "bold" if selected else "normal"))

    def open_page(rel):
        state["page"] = rel
        reader.set_blocks(gui.parse_markdown(with_live_libraries(state["text"].get(rel, ""), state["libs"] or None)))
        shell.say("جاهز")

    def doc_filter(word):
        state["word"] = word
        needle = word.strip().lower()
        found = [(t, r) for t, r in state["pages"]
                 if not needle or needle in t.lower() or needle in state["text"].get(r, "").lower()]
        navlist.set_items(found)
        nav_count.set("%d صفحة" % len(found))
        if found and (not state["page"] or state["page"] not in [r for _, r in found]):
            navlist.select(0)

    dsearch = gui.SearchBox(side, "ابحث في التوثيق", doc_filter)
    dsearch.pack(fill="x", padx=10, pady=(14, 4))
    nav_count.pack(fill="x", padx=14)
    navlist.pack(fill="both", expand=True, pady=6)
    sync_btn = None

    def do_sync():
        sync_btn.set_enabled(False)
        shell.say("جاري المزامنة...")

        def done(result, error):
            sync_btn.set_enabled(True)
            if error or not result["online"]:
                shell.say("مفيش اتصال: بنعرض النسخة المحفوظة على جهازك")
                return
            read_pages()
            doc_filter(state["word"])
            if state["page"]:
                open_page(state["page"])
            shell.say("متصل: %d ملف اتحدّث، %d زي ما هو" % (len(result["updated"]), result["same"]))
        shell.background(sync, done)

    sync_btn = gui.Btn(shell.tools, "تحديث التوثيق", do_sync, "chip", 10, padx=12, pady=4)
    sync_btn.pack(side="left", padx=4)
    shell.register(dsearch, nav_count, sync_btn)

    # --------------------------------------------------------- libraries view
    libs_view = tk.Frame(shell.body, bg=P["bg"])
    lside = tk.Frame(libs_view, bg=P["bg"], width=440)
    lside.pack(side="right", fill="y")
    lside.pack_propagate(False)
    tk.Frame(libs_view, bg=P["line"], width=1).pack(side="right", fill="y")
    ldetail = tk.Frame(libs_view, bg=P["bg"])
    ldetail.pack(side="left", fill="both", expand=True)

    def draw_lib(c, item, y, w, h, selected):
        c.create_rectangle(10, y + 5, w - 10, y + h - 5, fill=P["card2"] if selected else P["card"],
                           outline=P["accent"] if selected else P["line"])
        on = item["name"] in state["installed"]
        c.create_oval(w - 30, y + h / 2 - 6, w - 18, y + h / 2 + 6, fill=P["accent"] if on else P["line"], outline="")
        c.create_text(w - 44, y + h / 2 - 10, text=item["name"], fill=P["ink"], anchor="e", font=gui.font(13, "bold", "mono"))
        sub = ("مثبتة  ·  " if on else "") + (item.get("title") or "")
        c.create_text(w - 44, y + h / 2 + 13, text=gui.ar(gui.clip(sub, gui.font(10), w - 100)), fill=P["muted"],
                      anchor="e", font=gui.font(10))

    def lib_select(item):
        state["cur"] = item
        ltitle.set(item["name"])
        lsub.set(item.get("title") or "")
        lrepo.set("github.com/" + item.get("repo", ""))
        refresh_lib_buttons()
        lout.set("")
        shell.say(item["name"])

    def refresh_lib_buttons():
        item = state["cur"]
        if not item:
            return
        on = item["name"] in state["installed"]
        install_btn.set_text("إعادة التثبيت" if on else "تثبيت المكتبة")
        remove_btn.set_enabled(on)
        lstatus.set("مثبتة على جهازك" if on else "مش مثبتة")
        lstatus.configure(fg=P["accent"] if on else P["muted"])

    def lib_run(args, label):
        item = state["cur"]
        if not item:
            return
        install_btn.set_enabled(False)
        remove_btn.set_enabled(False)
        lout.set(label + "...", "dim")
        shell.say(label + "...")
        name = item["name"]

        def done(result, error):
            install_btn.set_enabled(True)
            state["installed"] = installed_names()
            llist.redraw()
            refresh_lib_buttons()
            if error:
                lout.set("خطأ: %s" % error, "err")
                return
            code, output = result
            lout.set((output.strip() or "خلص") + ("" if code == 0 else "\n[كود الخروج %s]" % code),
                     "ok" if code == 0 else "err")
            shell.say("خلص: " + name)
        shell.background(lambda: common.run_apl(args + [name], timeout=300), done)

    def lib_filter(word=None):
        if word is not None:
            state["word"] = word
        needle = state["word"].strip().lower()
        found = []
        for item in state["libs"]:
            on = item["name"] in state["installed"]
            if state["filter"] == "on" and not on or state["filter"] == "off" and on:
                continue
            blob = (item["name"] + " " + str(item.get("title")) + " " + str(item.get("repo"))).lower()
            if needle and needle not in blob:
                continue
            found.append(item)
        state["shown"] = found
        llist.set_items(found)
        lcount.set("%d مكتبة" % len(found))

    lsearch = gui.SearchBox(lside, "ابحث في المكتبات", lib_filter)
    lsearch.pack(fill="x", padx=12, pady=(14, 6))
    chips = tk.Frame(lside, bg=P["bg"])
    chips.pack(fill="x", padx=12)
    chip_btns = {}

    def set_filter(kind):
        state["filter"] = kind
        for key, btn in chip_btns.items():
            btn.configure(fg=P["accent"] if key == kind else P["ink"])
        lib_filter()
    for key, text in (("off", "غير مثبتة"), ("on", "مثبتة"), ("all", "الكل")):
        b = gui.Btn(chips, text, lambda k=key: set_filter(k), "chip", 10, padx=12, pady=4)
        b.pack(side="right", padx=3)
        chip_btns[key] = b
    shell.register(*chip_btns.values())
    lcount = gui.Label(lside, "", 10, color=P["muted"], anchor="e")
    lcount.pack(fill="x", padx=16, pady=(8, 0))
    llist = gui.VirtualList(lside, lib_select, draw_lib)
    llist.ROW = 62
    llist.pack(fill="both", expand=True, pady=(6, 8))
    shell.register(lsearch, lcount)

    ltop = tk.Frame(ldetail, bg=P["bg"])
    ltop.pack(fill="x", padx=24, pady=(22, 6))
    ltitle = gui.Label(ltop, "اختار مكتبة", 20, "bold", anchor="e", kind="mono")
    ltitle.pack(fill="x")
    lsub = gui.Label(ltop, "", 12, color=P["muted"], anchor="e")
    lsub.pack(fill="x", pady=(2, 0))
    lrepo = gui.Label(ltop, "", 10, color=P["blue"], anchor="e", kind="mono", cursor="hand2")
    lrepo.pack(fill="x", pady=(4, 0))
    lrepo.bind("<Button-1>", lambda e: state["cur"] and gui.open_url("https://github.com/" + state["cur"].get("repo", "")))
    lstatus = gui.Label(ltop, "", 11, "bold", color=P["muted"], anchor="e")
    lstatus.pack(fill="x", pady=(10, 0))
    lbar = tk.Frame(ldetail, bg=P["bg"])
    lbar.pack(fill="x", padx=24, pady=10)
    install_btn = gui.Btn(lbar, "تثبيت المكتبة", lambda: lib_run(["مكتبة", "تحميل"], "جاري التثبيت"), "accent", 12, padx=22)
    install_btn.pack(side="right")
    remove_btn = gui.Btn(lbar, "حذف", lambda: lib_run(["مكتبة", "حذف"], "جاري الحذف"))
    remove_btn.pack(side="right", padx=8)
    web_btn = gui.Btn(lbar, "فتح على GitHub", lambda: state["cur"] and gui.open_url("https://github.com/" + state["cur"].get("repo", "")))
    web_btn.pack(side="right")
    lout_label = gui.Label(ldetail, "السجل", 11, "bold", color=P["muted"], anchor="e")
    lout_label.pack(fill="x", padx=26, pady=(10, 4))
    lout = gui.Output(ldetail, height=12)
    lout.pack(fill="both", expand=True, padx=24, pady=(0, 18))
    shell.register(ltitle, lsub, lrepo, lstatus, install_btn, remove_btn, web_btn, lout_label)

    # ------------------------------------------------------------------ tabs
    tabs = tk.Frame(shell.tools, bg=P["panel"])
    tabs.pack(side="left", padx=(0, 12))
    tab_btns = {}

    def show(tab):
        state["tab"] = tab
        docs_view.pack_forget()
        libs_view.pack_forget()
        (libs_view if tab == "libs" else docs_view).pack(fill="both", expand=True)
        for key, btn in tab_btns.items():
            btn.configure(fg=P["accent"] if key == tab else P["ink"])
        sync_btn.pack_forget() if tab == "libs" else sync_btn.pack(side="left", padx=4)
        if tab == "docs" and not state["page"] and state["pages"]:
            doc_filter("")
        if tab == "docs":
            shell.say("التوثيق")
    for key, text in (("docs", "التوثيق"), ("libs", "المكتبات")):
        b = gui.Btn(tabs, text, lambda k=key: show(k), "chip", 11, padx=16, pady=5)
        b.pack(side="left", padx=3)
        tab_btns[key] = b
    shell.register(*tab_btns.values())

    # ----------------------------------------------------------------- start
    read_pages()
    state["installed"] = installed_names()
    if not state["pages"]:
        shell.say("مفيش نسخة محلية من التوثيق. بنحاول نزامن...")
    doc_filter("")
    if libraries:
        for _, rel in state["pages"]:
            if "مكتب" in rel:
                open_page(rel)

    def libs_loaded(items, error):
        state["libs"] = sorted(items or [], key=lambda i: i["name"])
        state["installed"] = installed_names()
        lib_filter()
        if state["libs"] and (os.environ.get("APL_DEMO") or "--selftest" in argv):
            llist.select(0)
    libs_loaded(library_catalog(False), None)  # instant: saved copy and shipped list

    def libs_updated(items, error):
        # GitHub has the newest list: new libraries appear without reinstalling.
        if items and {i["name"] for i in items} != {i["name"] for i in state["libs"]}:
            libs_loaded(items, error)
            if state["page"]:
                open_page(state["page"])
            shell.say("قائمة المكتبات اتحدّثت: %d مكتبة" % len(state["libs"]))
    shell.background(library_catalog, libs_updated)
    show("libs" if libraries else "docs")
    root.after(300, do_sync)
    return shell.run("--selftest" in argv)
