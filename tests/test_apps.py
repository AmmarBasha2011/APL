"""Companion apps: markdown, docs sync, examples safety, terminal, token check."""
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
ROOT = Path(__file__).resolve().parent.parent
os.environ["APL_HOME"] = tempfile.mkdtemp(prefix="aplhome")

from core.apps import docs, examples, terminal, web  # noqa: E402

failures = []


def check(name, ok, detail=""):
    if not ok:
        failures.append(name)
        print("FAIL", name, detail)


# git blob hash matches what git itself computes for "hello\n".
check("git sha", docs.git_sha(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a")

# Markdown: heading, code, table, link, list, escaping.
html = web.markdown("# عنوان\n\n```\n<x>\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n- بند\n\n[رابط](https://x.y) و `كود` <script>")
check("md heading", "<h1>عنوان</h1>" in html)
check("md code escaped", "&lt;x&gt;" in html)
check("md table", "<th>a</th>" in html and "<td>2</td>" in html)
check("md list", "<li>بند</li>" in html)
check("md link", '<a href="https://x.y">رابط</a>' in html)
check("md no raw script", "<script>" not in html)

# Docs sync with no network: reports offline, keeps the local copy.
docs.CACHE.mkdir(parents=True, exist_ok=True)
(docs.CACHE / "README.md").write_bytes("# تجربة\n".encode("utf-8"))


def offline(*args, **kwargs):
    raise urllib.error.URLError("offline")


docs._get = offline
result = docs.sync()
check("sync offline", result["online"] is False)
check("copy kept offline", (docs.CACHE / "README.md").is_file())

# Docs sync with a fake repository: only the changed file is fetched.
import json  # noqa: E402
fetched = []
remote = {"README.md": "# تجربة\n".encode("utf-8"), "docs/a.md": b"# a\n"}


def fake(url, timeout=8):
    if "git/trees" in url:
        return json.dumps({"tree": [
            {"path": p, "type": "blob", "sha": docs.git_sha(d)} for p, d in remote.items()
        ] + [{"path": "../evil.md", "type": "blob", "sha": "0" * 40}]}).encode()
    fetched.append(url)
    name = url.split("/main/")[1]
    from urllib.parse import unquote
    return remote[unquote(name)]


docs._get = fake
first = docs.sync()
check("sync fetches only the changed file", first["updated"] == ["docs/a.md"], first)
check("sync ignores escaping path", not (docs.CACHE.parent / "evil.md").exists())
second = docs.sync()
check("second sync fetches nothing", second["updated"] == [] and second["same"] == 2, second)
remote.pop("docs/a.md")
third = docs.sync()
check("sync removes deleted file", third["removed"] == ["docs/a.md"], third)

# A Windows checkout stores LF as CRLF. That must not look like a change, or the
# whole docs tree is downloaded again on the first run (this is what hung the
# Windows build: 3,000 files, one request each).
remote["docs/b.md"] = b"# b\n"
(docs.CACHE / "docs").mkdir(parents=True, exist_ok=True)
(docs.CACHE / "docs" / "b.md").write_bytes(b"# b\r\n")
fetched.clear()
crlf = docs.sync()
check("crlf copy counts as unchanged", crlf["updated"] == [] and not fetched, crlf)
check("crlf copy left alone", (docs.CACHE / "docs" / "b.md").read_bytes() == b"# b\r\n")
check("render rejects path escape", docs.render("../x.md") is None)

# Examples: file names are validated.
for bad in ("../x.apl", "a/b.apl", "x.py", "..\\x.apl"):
    check("example name " + bad, examples.code_of(bad) is None)
items = [{"number": "01", "name": "calculator", "file": "01-c.apl", "summary": "آلة حاسبة"}]
check("example search", examples.search(items, "حاسبة") == items and examples.search(items, "zzz") == [])

# Terminal: a command-line program (no window, no web page).
session = terminal.Session()
sub = tempfile.mkdtemp()
check("terminal cd", session.cd(sub) == "" and os.path.realpath(session.cwd) == os.path.realpath(sub), session.cwd)
check("terminal cd missing", "مش موجود" in session.cd(os.path.join(sub, "nope")))
Path(os.path.join(sub, "hello_file.txt")).touch()
check("terminal tab completes files", terminal.complete("cat hel", sub) == ["cat hello_file.txt"], terminal.complete("cat hel", sub))
check("terminal tab completes builtins", "history" in terminal.complete("hist", sub))
Path(os.path.join(sub, "p.apl")).write_text('اطبع "من ملف"\n', encoding="utf-8")
script = "echo مرحبا\n= اطبع 1 + 2\np.apl\ncd %s\npwd\nhistory\nexit\n" % sub
done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "terminal"], input=script.encode("utf-8"), cwd=sub,
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60,
                      env=dict(os.environ, PYTHONUTF8="1", APL_HOME=tempfile.mkdtemp(), APL_BIDI="0"))
text = done.stdout.decode("utf-8", "replace")
check("terminal runs a system command", "مرحبا" in text, text)
check("terminal runs inline APL", "\n3\n" in text.replace("\r", ""), text)
check("terminal runs an .apl file", "من ملف" in text, text)
check("terminal pwd and history", os.path.realpath(sub) in text and "echo مرحبا" in text, text)

# The web server demands its token.
server, url = web.serve(lambda h, m, p, q, b: (200, "text/plain", b"ok"), "t", block=False, quiet=True)
base = url.split("?")[0]
try:
    urllib.request.urlopen(base)
    check("token required", False)
except urllib.error.HTTPError as error:
    check("token required", error.code == 403)
check("token accepted", urllib.request.urlopen(url).status == 200)
server.shutdown()

sys.exit(1 if failures else 0)
