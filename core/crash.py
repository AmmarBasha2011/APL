"""Crash reports: remember the last failure and turn it into a GitHub issue.

Nothing leaves the machine by itself. `عمار بلاغ` shows the exact text, asks, and
only then opens the browser with the issue form filled in. The program source is
never included, only the error text and the environment. Home folder paths are
replaced by ~.
"""
import ast
import json
import os
import platform
import sys
import traceback
import types
import urllib.parse
from pathlib import Path
from core.homedir import home as _user_home

REPO_ISSUES = "https://github.com/AmmarBasha2011/APL/issues/new"
MAX_BODY = 3500
MAX_VARS = 40
MAX_VALUE = 300


def home():
    return Path(os.environ.get("APL_HOME") or (_user_home() / ".apl"))


def path_file():
    # جوه مجلد APL مش مجلد البيت مباشرة، عشان APL_HOME يعزل السجل
    # (الاختبارات والتركيبات المنفصلة مابقتش تشوف عطل من جهاز تاني).
    return home() / "last-crash.json"


def scrub(text):
    """Hide the user's home folder and name in a text."""
    text = str(text or "")
    for value in {str(Path.home()), os.path.expanduser("~")}:
        if value and value not in ("/", "~"):
            text = text.replace(value, "~")
    return text


def environment():
    try:
        from core.apps.updater import current_tag
        tag = current_tag()
    except Exception:  # noqa: BLE001 - the tag is optional
        tag = ""
    try:
        from core.runner.main import __version__
    except Exception:  # noqa: BLE001
        __version__ = "?"
    return {"apl": __version__, "release": tag or "source", "python": platform.python_version(),
            "os": platform.platform(), "frozen": bool(getattr(sys, "frozen", False))}


def snapshot(namespace):
    """The program's own variables as text: name, type and a short repr.

    Values cannot go into JSON, and a repr can be long or hold a path, so each
    one is scrubbed and cut. Only the program's names are kept, never the
    runtime's modules and helpers.
    """
    skip = (types.ModuleType, types.FunctionType, types.BuiltinFunctionType,
            types.MethodType, types.CodeType, types.FrameType, type)
    rows = []
    for name, value in list(namespace.items()):
        # The runtime's own names start with an underscore (its modules, its
        # lookup tables); APL variables are Arabic, so this keeps only the
        # program's own names.
        if name.startswith('_') or isinstance(value, skip):
            continue
        if type(value).__name__.endswith('LazyMod'):
            continue
        try:
            text = repr(value)
        except Exception:  # noqa: BLE001 - a repr that raises must not hide the crash
            text = '<القيمة مش بتتطبع>'
        if len(text) > MAX_VALUE:
            text = text[:MAX_VALUE - 3] + '...'
        rows.append({'name': name, 'type': type(value).__name__, 'text': scrub(text)})
        if len(rows) >= MAX_VARS:
            break
    return rows


def restore(data):
    """(values, shown): the variables whose text is a literal come back as values."""
    values, shown = {}, []
    for row in data.get('vars') or []:
        name, text = row.get('name'), row.get('text') or ''
        if not name:
            continue
        try:
            values[name] = ast.literal_eval(text)
        except (ValueError, SyntaxError, MemoryError, RecursionError):
            shown.append(row)
    return values, shown


def state_text(data):
    """The last variables, one per line, for `عمار افحص-العطل`."""
    rows = data.get('vars') or []
    if not rows:
        return 'مفيش متغيرات محفوظة من العطل ده.'
    width = max(len(str(row.get('name', ''))) for row in rows)
    out = ['آخر المتغيرات وقت العطل:', '']
    for row in rows:
        out.append('  %s = %s' % (str(row.get('name', '')).ljust(width), row.get('text', '')))
    return '\n'.join(out)


def record(error, tb_text=None, state=None):
    """Save the last failure (best effort, never raises)."""
    if os.environ.get("APL_SANDBOX"):
        # جوه الرمل مفيش بلاغات: المكان مقفول، والبرنامج مش موثوق أصلًا.
        return
    try:
        if tb_text is None:
            tb_text = "".join(traceback.format_exception(type(error), error, error.__traceback__))
        data = {"type": type(error).__name__, "message": scrub(str(error))[:800],
                "trace": scrub(tb_text)[-2500:], "env": environment(),
                "vars": list(state or [])[:MAX_VARS]}
        path_file().parent.mkdir(parents=True, exist_ok=True)
        path_file().write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except Exception:  # noqa: BLE001 - recording a crash must not cause one
        pass


def load():
    try:
        return json.loads(path_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def report_text(data):
    env = data.get("env", {})
    lines = ["## ما حصل", "", "(اكتب هنا إيه اللي كنت بتعمله)", "",
             "## الخطأ", "", "%s: %s" % (data.get("type", "?"), data.get("message", "")), "",
             "## تفاصيل", "", "```", data.get("trace", "").strip(), "```", "",
             "## البيئة", "",
             "- APL: %s (%s)" % (env.get("apl"), env.get("release")),
             "- Python: %s" % env.get("python"), "- النظام: %s" % env.get("os")]
    return "\n".join(lines)[:MAX_BODY]


def issue_url(data):
    title = "عطل: %s" % (data.get("message", "") or data.get("type", ""))[:80].replace("\n", " ")
    return REPO_ISSUES + "?" + urllib.parse.urlencode({"title": title, "body": report_text(data)})


def run(argv, ask=input, opener=None, say=print):
    """`عمار بلاغ`. Returns an exit code."""
    data = load()
    if not data:
        say("مفيش عطل متسجّل. البلاغ بيتعمل لآخر برنامج وقع.")
        return 1
    say("ده اللي هيتبعت في البلاغ (كود برنامجك مش فيه):\n")
    say(report_text(data))
    say("\nمحتاج ينفتح المتصفح على GitHub بالنص ده. مش هيتبعت حاجة غير لما تضغط إرسال هناك.")
    if "--بدون-سؤال" not in argv and "--yes" not in argv:
        try:
            answer = ask("افتح المتصفح؟ (ن/لا) ").strip().lower()
        except EOFError:
            answer = ""
        if answer not in ("ن", "نعم", "y", "yes"):
            say("تمام، مفيش حاجة اتفتحت.")
            return 0
    url = issue_url(data)
    if opener is None:
        import webbrowser
        opener = webbrowser.open
    opener(url)
    say("اتفتح المتصفح.")
    return 0
