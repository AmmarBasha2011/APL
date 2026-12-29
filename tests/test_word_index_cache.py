"""كاش فهرس الكلمات مايحفظش نتيجة فاضية.

٢٩ ديسمبر ٢٠٢٦: pycaw كانت من غير كلمات في كاش بناء alpha.29، وبعد ما بقى ليها
كلمات من ast fallback، بناء alpha.30 استخدم النتيجة الفاضية من الكاش و`--strict`
وقّف الإصدار (٣ منصات). الكاش بيحفظ اللي اتقرا فعلاً؛ مكتبة اتقرت وطلعت فاضية
بتتعاد قراءتها كل بناء.

الفحص ده مش بيتكلم على النت: بيحط `urlopen` مزيّف ومجلد كاش مؤقت.

Usage:  python tests/test_word_index_cache.py
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

failures: int = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:600]))
    failures += 0 if ok else 1


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, f"مش قادر أحمل {path}"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


index = load(ROOT / "tools" / "build_word_index.py", "word_index_cache_under_test")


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
    """شبكة مزيّفة: {لاحقة الرابط: نص}. None = 404."""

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


ITEM = {"name": "emptylib", "repo": "o/apl-emptylib"}
FUNCS = 'FUNCS = {"قراءة": "x"}\n'
real_open = index.urllib.request.urlopen

with tempfile.TemporaryDirectory() as tmp:
    cache = Path(tmp)

    # 1. مكتبة بتتقرا وبتطلّع كلمات: بتتخزن في الكاش.
    net = FakeNet({"emptylib_funcs.py": FUNCS})
    index.urllib.request.urlopen = net
    try:
        name, words = index.load_words(ITEM, cache, False)
    finally:
        index.urllib.request.urlopen = real_open
    check("a readable library returns its words", words == ["قراءة"], words)
    check("a readable library is cached", (cache / "emptylib.txt").is_file())

    # 2. نفس المكتبة من الكاش: مفيش طلب شبكة.
    net = FakeNet({})
    index.urllib.request.urlopen = net
    try:
        name, words = index.load_words(ITEM, cache, False)
    finally:
        index.urllib.request.urlopen = real_open
    check("a cached library comes back from the cache", words == ["قراءة"], words)
    check("a cached library makes no request", net.calls == [], net.calls)

    # 3. مكتبة بتتقرا وبتطلّع فاضية: مفيش ملف كاش، والقراءة اللي بعدها بتحاول تاني.
    (cache / "emptylib.txt").unlink()
    empty_item = {"name": "wordless", "repo": "o/apl-wordless"}
    net = FakeNet({"wordless_funcs.py": "FUNCS = {}\n"})
    index.urllib.request.urlopen = net
    try:
        name, words = index.load_words(empty_item, cache, False)
    finally:
        index.urllib.request.urlopen = real_open
    check("a library with no Arabic words reads as empty", words == [], words)
    check("an empty result is NOT cached", not (cache / "wordless.txt").is_file())

    net = FakeNet({"wordless_funcs.py": 'FUNCS = {"قراءة": "y"}\n'})
    index.urllib.request.urlopen = net
    try:
        name, words = index.load_words(empty_item, cache, False)
    finally:
        index.urllib.request.urlopen = real_open
    check("the next build reads it again and sees the new words", words == ["قراءة"], words)
    check("that read is a fresh request", len(net.calls) == 1, net.calls)

    # 4. ملف كاش فاضي قديم (من v1) بيتعامل كأنه مش موجود، مش كحقيقة.
    (cache / "legacy.txt").write_text("", encoding="utf-8")
    net = FakeNet({"legacy_funcs.py": FUNCS})
    index.urllib.request.urlopen = net
    try:
        name, words = index.load_words({"name": "legacy", "repo": "o/apl-legacy"}, cache, False)
    finally:
        index.urllib.request.urlopen = real_open
    check("an old empty cache file is a miss, not a fact", words == ["قراءة"], words)

    # 5. --offline: ملف كاش فاضي يفضل فاضي، ومفيش شبكة.
    (cache / "legacy.txt").write_text("", encoding="utf-8")
    net = FakeNet({})
    index.urllib.request.urlopen = net
    try:
        name, words = index.load_words({"name": "legacy", "repo": "o/apl-legacy"}, cache, True)
    finally:
        index.urllib.request.urlopen = real_open
    check("offline keeps an empty cache file empty", words == [], words)
    check("offline makes no request", net.calls == [], net.calls)

print()
print("فشل: %d" % failures if failures else "كله سليم")
raise SystemExit(1 if failures else 0)
