"""APL Update: what version you have, what is new, and library updates.

Run it with `apl update-app` (or `عمار تحديثات`). It reads the latest APL
releases from GitHub and shows what changed. APL itself is updated by the
installer from the release page (opened with a button). The libraries you have
installed can be updated here: each one is downloaded again from its repo.
"""
import json

RELEASES = "https://api.github.com/repos/AmmarBasha2011/APL/releases?per_page=8"
PAGE = "https://github.com/AmmarBasha2011/APL/releases"


def current_version():
    from core.runner.main import __version__
    return __version__


def current_tag():
    """The release this build came from (v1.0.0-alpha.12), or '' for a source checkout
    or a build that predates release numbers."""
    try:
        from core import release_tag
    except ImportError:
        return ""
    return (release_tag.TAG or "").strip()


#: ترتيب ما قبل الإصدار النهائي: alpha قبل beta قبل rc قبل النهائي.
PRE_RANK = {"a": 0, "alpha": 0, "pre": 1, "b": 1, "beta": 1, "rc": 2, "c": 2}
FINAL_RANK = 9


def version_key(tag):
    """مفتاح ترتيب للوسم: v1.0.0-alpha.12 -> (1, 0, 0, 0, 12).

    بيتبع semver في اللي بيهم المستخدم فعلاً:
    - الأرقام بتتقارن كأرقام: alpha.9 قبل alpha.10 (مش نص).
    - alpha قبل beta قبل rc قبل الإصدار النهائي، فـ1.0.0 بعد 1.0.0-rc.1
      (قبل كده كان 1.0.0-alpha.20 يعتبر أحدث من 1.0.0، فاللي على النسخة
      النهائية كان هيتقاله إن فيه أحدث وياخد نصيحة ينزل نسخة أقدم).
    - الوسم اللي مش semver (زي 1.13 بتاع نسخة الكود) بيتعامل كإصدار نهائي
      بأرقامه، زي ما كان.
    """
    import re
    text = (tag or "").strip()
    match = re.search(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:[-._]?([A-Za-z]+)[._-]?(\d+)?)?", text)
    if not match:
        return (0, 0, 0, FINAL_RANK, 0)
    major = int(match.group(1) or 0)
    minor = int(match.group(2) or 0)
    patch = int(match.group(3) or 0)
    name = (match.group(4) or "").lower()
    number = int(match.group(5) or 0)
    rank = FINAL_RANK if not name else PRE_RANK.get(name, 1)
    return (major, minor, patch, rank, number)


def status_of(tag, releases):
    """('latest' | 'older' | 'unknown', newest tag or ''): is this build the newest release?"""
    newest = max((r[0] for r in releases), key=version_key, default="")
    if not newest:
        return "unknown", ""
    if not tag:
        return "unknown", newest
    return ("latest" if version_key(tag) >= version_key(newest) else "older"), newest


def short_notes(body, limit=6):
    """The change lines of a release note (the '- ' bullets), cut to `limit`, links removed."""
    import re
    lines = []
    for raw in (body or "").splitlines():
        raw = raw.strip()
        if raw.startswith("- "):
            line = re.sub(r"\s*\(\[#\d+\]\([^)]*\)\)", "", raw[2:]).strip()
            if line:
                lines.append(line)
    extra = len(lines) - limit
    lines = lines[:limit]
    if extra > 0:
        lines.append("... و%d تغيير تاني" % extra)
    return lines


def release_page(tag):
    return "https://github.com/AmmarBasha2011/APL/releases/tag/%s" % tag if tag else PAGE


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
        print("APL Update محتاج نافذة. APL v%s %s" % (current_version(), current_tag()))
        return 1
    return run_gui(argv)


EXPLAIN = ("الشاشة دي بتقولك: نسخة APL اللي عندك قديمة ولا لأ.\n"
           "• «نزّل آخر إصدار»: بيفتح صفحة آخر إصدار، نزّل منها المثبّت بتاع جهازك وشغّله فوق القديم.\n"
           "• «حدّث مكتباتي»: بينزّل تاني كل مكتبة مثبتة عندك بآخر نسخة.")


def run_gui(argv):
    from core.apps import gui, store
    root = gui.open_root("APL Update", size=(960, 760))
    if root is None:
        print("APL Update محتاج شاشة.")
        return 1
    import tkinter as tk
    import webbrowser
    P = gui.PAL
    shell = gui.Shell(root, "تحديثات APL", "هل نسختك آخر نسخة؟ وإيه الجديد", "APL")
    state = {"libs": [], "newest": ""}
    tag = current_tag()
    head = gui.Label(shell.body, "نسختك: %s" % (tag or "غير معروفة (نسخة قديمة أو من الكود)"), 16, "bold", anchor="e")
    verdict = gui.Label(shell.body, "بيشوف آخر الإصدارات...", 14, "bold", color=P["muted"], anchor="e")
    explain = gui.Label(shell.body, EXPLAIN, 10, color=P["muted"], anchor="e", wraplength=860, justify="right")
    out = gui.Output(shell.body, height=18)
    bar = tk.Frame(shell.body, bg=P["bg"])

    def check():
        update_btn.set_enabled(False)
        verdict.set("بيشوف آخر الإصدارات...")

        def work():
            try:
                return fetch_releases(), store.installed()
            except (OSError, ValueError) as error:
                return error, store.installed()

        def finished(result, error):
            if error:
                verdict.set("خطأ: %s" % error)
                update_btn.set_enabled(True)
                return
            releases, have = result
            state["libs"] = sorted(have)
            libs_btn.set_enabled(bool(have))
            if isinstance(releases, Exception):
                verdict.set("مفيش اتصال بالنت، مش قادر أعرف")
                out.set("تعذر قراءة الإصدارات: %s\nمكتباتك: %s" % (releases, "، ".join(state["libs"]) or "مفيش"), "err")
                update_btn.set_text("افتح صفحة الإصدارات")
                update_btn.set_enabled(True)
                return
            kind, newest = status_of(tag, releases)
            state["newest"] = newest
            if kind == "latest":
                verdict.set("✓ إنت على آخر إصدار (%s)" % newest)
                update_btn.set_text("افتح صفحة الإصدار")
            elif kind == "older":
                verdict.set("فيه إصدار أحدث: %s" % newest)
                update_btn.set_text("نزّل آخر إصدار")
            else:
                verdict.set("آخر إصدار: %s (مش عارف نسختك بالظبط)" % newest)
                update_btn.set_text("نزّل آخر إصدار")
            update_btn.set_enabled(True)
            blocks = []
            for rtag, name, body, pre in releases[:5]:
                notes = short_notes(body) or [name]
                blocks.append("%s%s\n%s" % (rtag, " (تجريبي)" if pre else "", "\n".join("  • " + n for n in notes)))
            out.set("\n\n".join(blocks) or "مفيش إصدارات منشورة.", None, ltr=True)
        shell.background(work, finished)

    def open_release():
        webbrowser.open(release_page(state["newest"]))

    def refresh_libs():
        libs_btn.set_enabled(False)
        out.set("بيحدّث المكتبات...", "dim")
        names = list(state["libs"])

        def finished(result, error):
            libs_btn.set_enabled(True)
            if error:
                out.set("خطأ: %s" % error, "err")
                return
            out.set("\n".join("%s %s" % ("تم" if ok else "فشل", n) for n, ok in result) or "مفيش مكتبات", None, ltr=True)
        shell.background(lambda: update_libraries(names), finished)

    update_btn = gui.Btn(bar, "نزّل آخر إصدار", open_release, "accent", 12, padx=22)
    libs_btn = gui.Btn(bar, "حدّث مكتباتي", refresh_libs)
    libs_btn.set_enabled(False)
    again_btn = gui.Btn(bar, "افحص تاني", check)
    for b in (update_btn, libs_btn, again_btn):
        b.pack(side="right", padx=(8, 0))
    head.pack(fill="x", padx=24, pady=(18, 4))
    verdict.pack(fill="x", padx=24, pady=(0, 6))
    explain.pack(fill="x", padx=24, pady=(0, 8))
    bar.pack(fill="x", padx=24, pady=(0, 10))
    out.pack(fill="both", expand=True, padx=24, pady=(0, 16))
    shell.register(head, verdict, explain, update_btn, libs_btn, again_btn)
    root.after(200, check)
    shell.say("جاهز")
    return shell.run("--selftest" in argv)
