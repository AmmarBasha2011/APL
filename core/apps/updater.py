"""APL Update: what version you have, what is new, and library updates.

Run it with `apl update-app` (or `عمار تحديثات`). It reads the latest APL
releases from GitHub and shows what changed. APL itself is updated by the
installer from the release page (opened with a button). The libraries you have
installed can be updated here: each one is downloaded again from its repo.
"""
import json
import os

RELEASES = "https://api.github.com/repos/AmmarBasha2011/APL/releases?per_page=5"
PAGE = "https://github.com/AmmarBasha2011/APL/releases"


def current_version():
    from core.runner.main import __version__
    return __version__


def parse_releases(data):
    """Releases from the GitHub API as [(tag, name, body, prerelease)], newest first."""
    rows = []
    for item in data if isinstance(data, list) else []:
        if isinstance(item, dict) and item.get("tag_name") and not item.get("draft"):
            rows.append((item["tag_name"], item.get("name") or item["tag_name"],
                         (item.get("body") or "").strip(), bool(item.get("prerelease"))))
    return rows


def fetch_releases(timeout=10):
    """Latest releases, or raises OSError/ValueError when offline."""
    import urllib.request
    request = urllib.request.Request(RELEASES, headers={"User-Agent": "APL-update", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return parse_releases(json.loads(response.read().decode("utf-8")))


def update_libraries(names, say=None):
    """Re-download each library. Returns [(name, ok)]."""
    from core.apps import store
    results = []
    for name in names:
        ok, _text = store.library_action("تحميل", name)
        results.append((name, ok))
        if say:
            say("%s %s" % ("تم" if ok else "فشل", name))
    return results


def run(argv):
    from core.apps import gui
    if "--web" in argv or not gui.available():
        print("APL Update محتاج نافذة. APL v%s" % current_version())
        return 1
    return run_gui(argv)


def run_gui(argv):
    from core.apps import gui, store
    root = gui.open_root("APL Update", size=(960, 720))
    if root is None:
        print("APL Update محتاج شاشة.")
        return 1
    import tkinter as tk
    import webbrowser
    P = gui.PAL
    shell = gui.Shell(root, "تحديثات APL", "إيه الجديد، وحدّث مكتباتك", "APL")
    state = {"libs": []}
    head = gui.Label(shell.body, "نسختك: APL v%s" % current_version(), 17, "bold", anchor="e")
    status = gui.Label(shell.body, "بيشوف آخر الإصدارات...", 12, color=P["muted"], anchor="e")
    out = gui.Output(shell.body, height=20)
    bar = tk.Frame(shell.body, bg=P["bg"])

    def check():
        check_btn.set_enabled(False)
        status.set("بيشوف آخر الإصدارات...")

        def work():
            try:
                return fetch_releases(), store.installed()
            except (OSError, ValueError) as error:
                return error, store.installed()

        def finished(result, error):
            check_btn.set_enabled(True)
            if error:
                status.set("خطأ: %s" % error)
                return
            releases, have = result
            state["libs"] = sorted(have)
            libs_btn.set_enabled(bool(have))
            if isinstance(releases, Exception):
                status.set("مفيش اتصال بـ GitHub")
                out.set("تعذر قراءة الإصدارات: %s\nمكتباتك: %s" % (releases, "، ".join(state["libs"]) or "مفيش"), "err")
                return
            status.set("آخر إصدار: %s | مكتبات مثبتة: %d" % (releases[0][0] if releases else "?", len(have)))
            text = "\n\n".join("%s%s\n%s" % (tag, " (تجريبي)" if pre else "", body or name) for tag, name, body, pre in releases)
            out.set(text or "مفيش إصدارات منشورة.", None)
        shell.background(work, finished)

    def refresh_libs():
        libs_btn.set_enabled(False)
        out.set("بيحدّث المكتبات...", "dim")
        names = list(state["libs"])

        def finished(result, error):
            libs_btn.set_enabled(True)
            if error:
                out.set("خطأ: %s" % error, "err")
                return
            out.set("\n".join("%s %s" % ("تم" if ok else "فشل", n) for n, ok in result) or "مفيش مكتبات", None)
        shell.background(lambda: update_libraries(names), finished)

    check_btn = gui.Btn(bar, "افحص", check, "accent")
    page_btn = gui.Btn(bar, "صفحة الإصدارات", lambda: webbrowser.open(PAGE))
    libs_btn = gui.Btn(bar, "حدّث مكتباتي", refresh_libs)
    libs_btn.set_enabled(False)
    for b in (check_btn, page_btn, libs_btn):
        b.pack(side="right", padx=(8, 0))
    head.pack(fill="x", padx=24, pady=(18, 4))
    status.pack(fill="x", padx=24, pady=(0, 8))
    bar.pack(fill="x", padx=24, pady=(0, 10))
    out.pack(fill="both", expand=True, padx=24, pady=(0, 16))
    shell.register(head, status, check_btn, page_btn, libs_btn)
    root.after(200, check)
    shell.say("جاهز")
    return shell.run("--selftest" in argv)
