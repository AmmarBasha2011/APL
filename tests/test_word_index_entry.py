"""فهرس الكلمات بيقرا ملف المكتبة من المانيفست، مش من اسم الكتالوج.

٣٠ مكتبة في الكتالوج اسمها مش اسم ملفها: المكتبة بتعلن في apl-library.json إن
ملف الكلمات اسمه حاجة تانية (`agent_control_plane` ->
`agent_governance_toolkit_core_funcs.py`)، والتحميل بياخد الاسم من المانيفست.
الفهرس كان بيفترض `<الاسم>_funcs.py`، فالمكتبات دي مااتقريتش و`--strict` وقّف
بناء الإصدار (alpha.28).

الفحص ده مش بيتكلم على النت: بيحط `urlopen` مزيّف وبيتأكد من الترتيب والنتيجة.

Usage:  python tests/test_word_index_entry.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:600]))
    failures += 0 if ok else 1


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


index = load(ROOT / "tools" / "build_word_index.py", "word_index_under_test")


class Response:
    def __init__(self, text):
        self.text = text

    def read(self):
        return self.text.encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeNet:
    """شبكة مزيّفة: {لاحقة الرابط: نص}، وأي حاجة تانية = 404."""

    def __init__(self, files):
        self.files = files
        self.calls = []

    def __call__(self, request, timeout=None):
        url = request.full_url if hasattr(request, "full_url") else str(request)
        self.calls.append(url)
        for suffix, text in self.files.items():
            if url.endswith(suffix):
                if text is None:
                    raise OSError("404")
                return Response(text)
        raise OSError("404")


FUNCS = 'FUNCS = {"قراءة_ملف": "x", "فتح": "y"}\n'
real_open = index.urllib.request.urlopen

# 1. المكتبة المتعارف عليها: طلب واحد، من غير ما يقرا المانيفست.
net = FakeNet({"plainlib_funcs.py": FUNCS})
index.urllib.request.urlopen = net
try:
    name, words = index.load_words({"name": "plainlib", "repo": "o/apl-plainlib"}, None, False)
finally:
    index.urllib.request.urlopen = real_open
check("a conventional library reads its funcs file", words == ["قراءة_ملف", "فتح"], words)
check("a conventional library makes one request, no manifest", len(net.calls) == 1, net.calls)

# 2. المكتبة اللي اسمها مختلف عن ملفها: المانيفست هو اللي بيقول الاسم.
net = FakeNet({"apl-library.json": json.dumps({"name": "agent_control_plane",
                                              "entry": "agent_governance_toolkit_core_funcs.py"}),
               "agent_governance_toolkit_core_funcs.py": FUNCS})
index.urllib.request.urlopen = net
try:
    name, words = index.load_words({"name": "agent_control_plane",
                                    "repo": "o/apl-agent_governance_toolkit_core"}, None, False)
finally:
    index.urllib.request.urlopen = real_open
check("a library whose file name differs still reads its words", words == ["قراءة_ملف", "فتح"], words)
check("the manifest was consulted after the convention failed",
      any(url.endswith("apl-library.json") for url in net.calls), net.calls)

# 3. مانيفست بيعلن مسار بدل اسم ملف: مرفوض، والاسم المتعارف عليه هو اللي بيتجرب.
net = FakeNet({"apl-library.json": json.dumps({"name": "x", "entry": "../evil_funcs.py"}),
               "evil_funcs.py": FUNCS})
index.urllib.request.urlopen = net
try:
    name, words = index.load_words({"name": "x", "repo": "o/apl-x"}, None, False)
finally:
    index.urllib.request.urlopen = real_open
check("an entry that is a path is refused", words is None, words)
check("a path entry is never fetched", not any("evil" in url for url in net.calls), net.calls)

# 4. مكتبة مش موجودة أصلاً: None، مش استثناء.
net = FakeNet({})
index.urllib.request.urlopen = net
try:
    name, words = index.load_words({"name": "ghost", "repo": "o/apl-ghost"}, None, False)
finally:
    index.urllib.request.urlopen = real_open
check("an unreadable library stays unreadable, not fatal", words is None, words)

# 5. الكاش بيمنع أي طلب.
from tempfile import mkdtemp  # noqa: E402
cache = Path(mkdtemp(prefix="wordcache-test"))
(cache / "plainlib.txt").write_text("قراءة_ملف\nفتح", encoding="utf-8")
net = FakeNet({})
index.urllib.request.urlopen = net
try:
    name, words = index.load_words({"name": "plainlib", "repo": "o/apl-plainlib"}, cache, False)
finally:
    index.urllib.request.urlopen = real_open
check("the cache answers without a request", words == ["قراءة_ملف", "فتح"] and net.calls == [], net.calls)

print()
if failures:
    print(f"{failures} فشل")
    sys.exit(1)
print("فهرس الكلمات بيقرا المانيفست صح")
