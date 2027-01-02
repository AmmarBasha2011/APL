#!/usr/bin/env python3
"""Language server for APL (لغة عمار).

Standard library only: it speaks LSP over stdin/stdout with Content-Length
framing, so any editor that can start a language server can use it (Neovim,
Emacs/eglot, VS Code, Kate, ...). It gives you:

  * diagnostics from the real compiler, not a lookalike: every save runs the
    same transpile+compile step as `عمار فحص`, so what the server reports is
    what the interpreter would say;
  * the cheap lint notes `عمار فحص` prints (tabs, trailing spaces, `=` inside a
    condition, leftover TODOs) as warnings;
  * completion for language words, built-in function names, library names and
    the functions/classes defined in the file you are editing, plus the words
    of the installed libraries (with their Python target) and the segments of
    the search index, filtered by what you already typed;
  * hover text for every word in that catalog, and for a library word the
    library, the Python target and the signature when it is known;
  * a document outline of the functions and classes in the file.

The server never executes a program. Compilation only.

Run it from the repository root:

    python editors/lsp/apl_lsp.py

or point APL_HOME at the checkout:

    APL_HOME=/path/to/APL python /path/to/APL/editors/lsp/apl_lsp.py
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

# --------------------------------------------------------------------------
# Protocol plumbing
# --------------------------------------------------------------------------

# The interpreter's import chain reconfigures sys.stdout and the libraries may
# print while loading. Our protocol writer keeps its own handle on the original
# byte stream so nothing can slip into the middle of a message.
_OUT = sys.stdout.buffer


def _read_message(stream):
    """Read one LSP message; None on end of input."""
    length = None
    while True:
        line = stream.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":", 1)[1].strip())
    if length is None:
        return None
    body = stream.read(length)
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


def _write(payload: dict) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    _OUT.write(b"Content-Length: " + str(len(body)).encode("ascii") + b"\r\n\r\n")
    _OUT.write(body)
    _OUT.flush()


def _result(request_id, value) -> None:
    _write({"jsonrpc": "2.0", "id": request_id, "result": value})


def _notify(method: str, params: dict) -> None:
    _write({"jsonrpc": "2.0", "method": method, "params": params})


# --------------------------------------------------------------------------
# Repository access (the compiler lives in the checkout this file ships in)
# --------------------------------------------------------------------------

ROOT = Path(os.environ.get("APL_HOME") or Path(__file__).resolve().parents[2])
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

def _quiet():
    """Silence anything the interpreter prints while we import or compile."""

    class _Sink:
        def write(self, *_args, **_kwargs):
            return 0

        def flush(self):
            pass

        def isatty(self):
            return False

        def reconfigure(self, *_args, **_kwargs):
            pass

        encoding = "utf-8"

    class _Ctx:
        def __enter__(self):
            self._saved = sys.stdout
            sys.stdout = _Sink()
            return self

        def __exit__(self, *_exc):
            sys.stdout = self._saved
            return False

    return _Ctx()


def _compiler():
    from core.runner.execution import Compilation  # noqa: F401  (import probe)

    return Compilation


def _error_text(error) -> str:
    """The Arabic explanation the interpreter itself would print."""
    try:
        from core.runner.main import _get_error_ar

        return _get_error_ar(error)
    except Exception:
        return str(error)


# --------------------------------------------------------------------------
# Diagnostics: compile, then the cheap lint pass
# --------------------------------------------------------------------------

_LINT_TODO = re.compile(r"TODO", re.IGNORECASE)


def lint_notes(text: str):
    """Same checks as `عمار فحص`, as (line_index, message) with 0-based lines."""
    return [(line, message) for line, message, _fix in lint_fixes(text)]


def lint_fixes(text: str):
    """The lint notes that come with a fix, as (line, message, (word, suggestion)).

    The third item is what turns «يمكن تقصد» into a button in the editor: the
    text to replace and what to replace it with. It is None for a note that
    only needs a human to look at it.
    """
    notes = []
    for number, line in enumerate(text.split("\n")):
        if "\t" in line:
            notes.append((number, "فيه تاب، استخدم مسافات", None))
        if line.rstrip() != line:
            notes.append((number, "مسافات زيادة في آخر السطر", None))
        stripped = line.strip()
        if stripped.startswith("لو ") and re.search(r"(?<![=!<>])=(?!=)", stripped):
            notes.append((number, '"=" جوه شرط، يمكن تقصد "=="', ("=", "==")))
        if stripped.startswith("#") and _LINT_TODO.search(stripped):
            notes.append((number, "TODO لسه موجود", None))
    return notes


def _did_you_mean(text: str, error):
    """The word a compiler error looks like a misspelling of: (word, suggestion).

    Only a word in the place a keyword belongs, so a real name is never
    "corrected" into a keyword.
    """
    lines = text.split("\n")
    line = max(0, (getattr(error, "lineno", 1) or 1) - 1)
    if line >= len(lines):
        return None
    found = re.match(r"\s*([^\W\d]\w*)", lines[line])
    if not found:
        return None
    word = found.group(1)
    if word in KEYWORDS:
        return None
    names = (set(KEYWORDS) | set(re.findall(r"[^\W\d]\w*", text))) - {word}
    import difflib
    close = difflib.get_close_matches(word, names, n=1, cutoff=0.75)
    return (word, close[0]) if close else None


def diagnose(text: str, path: str):
    """Return LSP diagnostics for one document."""
    diagnostics = []
    line_count = max(1, len(text.split("\n")))

    for line, message, fix in lint_fixes(text):
        start, end = 0, 0
        if fix:
            where = text.split("\n")[line].find(fix[0])
            if where >= 0:
                start, end = where, where + len(fix[0])
        entry = {
            "range": {
                "start": {"line": line, "character": start},
                "end": {"line": line, "character": end},
            },
            "severity": 2,  # Warning
            "source": "عمار",
            "message": message,
        }
        if fix:
            entry["data"] = {"word": fix[0], "suggest": fix[1]}
        diagnostics.append(entry)

    with _quiet():
        try:
            Compilation = _compiler()
            Compilation(text, path)
        except SyntaxError as error:
            line = max(0, (error.lineno or 1) - 1)
            column = max(0, (error.offset or 1) - 1)
            message = _error_text(error)
            entry = {
                "range": {
                    "start": {"line": line, "character": column},
                    "end": {"line": line, "character": column + 1},
                },
                "severity": 1,  # Error
                "source": "عمار",
                "message": message,
            }
            guessed = _did_you_mean(text, error)
            if guessed:
                word, suggestion = guessed
                # The fix replaces the word itself, so the range covers it.
                start = text.split("\n")[line].find(word)
                if start >= 0:
                    entry["range"] = {
                        "start": {"line": line, "character": start},
                        "end": {"line": line, "character": start + len(word)},
                    }
                entry["message"] = message + "\nهل تقصد: %s؟" % suggestion
                entry["data"] = {"word": word, "suggest": suggestion}
            diagnostics.append(entry)
        except Exception as error:  # the transpiler itself blew up
            diagnostics.append({
                "range": {
                    "start": {"line": 0, "character": 0},
                    "end": {"line": line_count - 1, "character": 0},
                },
                "severity": 1,
                "source": "عمار",
                "message": f"{type(error).__name__}: {_error_text(error)}",
            })
    return diagnostics


# --------------------------------------------------------------------------
# Catalog: language words, built-ins and library names
# --------------------------------------------------------------------------

KEYWORDS = {
    "اطبع": "يطبع على الشاشة",
    "اطبع_بدون": "يطبع بدون سطر جديد",
    "لو": "شرط: لو الشرط صح ينفّذ اللي بعده",
    "إذا": "شرط (نفس لو)",
    "والا": "الفرع البديل للشرط",
    "والا_لو": "شرط تاني بعد والا",
    "الا": "الفرع البديل للشرط",
    "الا_لو": "شرط تاني بعد الا",
    "لكل": "حلقة على عناصر: لكل ع في القائمة",
    "طالما": "حلقة بتتكرر طالما الشرط صح",
    "ارجع": "إرجاع قيمة من الدالة",
    "توقف": "الخروج من الحلقة",
    "اكمل": "تخطي الدورة الحالية",
    "دالة": "تعريف دالة",
    "دالة_غير_متزامنة": "تعريف دالة غير متزامنة (async def)",
    "ترقب": "انتظار نتيجة دالة غير متزامنة (await)",
    "صنف": "تعريف صنف",
    "دالة_إنشاء": "دالة إنشاء الكائن (constructor)",
    "ذات": "الكائن نفسه (self)",
    "استورد": "استيراد ملف أو مكتبة",
    "من": "استيراد جزء محدد: من X استورد Y",
    "حاول": "بداية معالجة الأخطاء",
    "امسك": "التقاط الخطأ: امسك مثل خطأ",
    "أخيراً": "كود بيتنفّذ في كل الحالات",
    "في": "داخل الحلقة أو البحث",
    "و": "و المنطقية",
    "أو": "أو المنطقية",
    "ليس": "نفي منطقي",
    "صواب": "True",
    "خطأ": "False",
    "لا_شيء": "None",
    "قيمة": "مطابقة قيمة (match)",
    "اقرأ": "قراءة ملف",
    "اكتب": "كتابة ملف",
    "ادخل": "قراءة إدخال من المستخدم",
    "طول": "عدد عناصر شيء",
    "نص": "تحويل إلى نص",
    "عشري": "تحويل إلى عدد عشري",
    "قائمة": "تحويل إلى قائمة",
}
# Words like جذر, مجموع and مدى come from libraries (math, ...), not from the
# language, so they are not in this catalog: a word only belongs here when the
# interpreter knows it with no library installed.

LIBRARY_NAMES_CACHE = None


def library_names():
    """The published library names, from the index shipped in the repo."""
    global LIBRARY_NAMES_CACHE
    if LIBRARY_NAMES_CACHE is None:
        LIBRARY_NAMES_CACHE = []
        index = ROOT / "data" / "libraries.json"
        try:
            data = json.loads(index.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = []
        if isinstance(data, dict):
            data = data.get("libraries", [])
        for entry in data:
            if isinstance(entry, dict) and entry.get("name"):
                LIBRARY_NAMES_CACHE.append((entry["name"], entry.get("title", "")))
    return LIBRARY_NAMES_CACHE


_DEF_FUNC = re.compile(r"^\s*دالة\s+([^\s(:]+)\s*\(")
_DEF_FUNC_PY = re.compile(r"^\s*(?:async\s+)?def\s+([^\s(:]+)\s*\(")
_DEF_CLASS = re.compile(r"^\s*صنف\s+([^\s(:]+)")
_DEF_CLASS_PY = re.compile(r"^\s*class\s+([^\s(:]+)")


def local_symbols(text: str):
    """Functions and classes defined in this document."""
    found = []
    for number, line in enumerate(text.split("\n")):
        for pattern, kind in ((_DEF_FUNC, 12), (_DEF_FUNC_PY, 12),
                              (_DEF_CLASS, 5), (_DEF_CLASS_PY, 5)):
            match = pattern.match(line)
            if match:
                name = match.group(1)
                if name in ("__init__",) or name.startswith("_"):
                    continue
                found.append((name, kind, number, line))
                break
    return found


_ASSIGN = re.compile(r"^\s*([^\W\d]\w*)\s*=(?!=)")


def local_variables(text: str):
    """Names assigned in this document: (name, line)."""
    found = []
    for number, line in enumerate(text.split("\n")):
        match = _ASSIGN.match(line)
        if match and match.group(1) not in ("_",):
            found.append((match.group(1), number))
    return found


def _prefix_at(text: str, line: int, character: int) -> str:
    """الحروف اللي اتكتبت قبل المؤشر في نفس الكلمة (بادئة الاقتراح)."""
    lines = text.split("\n")
    if not 0 <= line < len(lines):
        return ""
    current = lines[line]
    end = min(character, len(current))
    start = end
    while start > 0 and (current[start - 1].isalnum() or current[start - 1] == "_"):
        start -= 1
    return current[start:end]


def _word_at(text: str, line: int, character: int):
    lines = text.split("\n")
    if not 0 <= line < len(lines):
        return ""
    current = lines[line]
    start = min(character, len(current))
    while start > 0 and (current[start - 1].isalnum() or current[start - 1] == "_"):
        start -= 1
    end = min(character, len(current))
    while end < len(current) and (current[end].isalnum() or current[end] == "_"):
        end += 1
    return current[start:end]


# --------------------------------------------------------------------------
# مكتبات: الكلمة وهدفها (للـhover)، وكلماتها (للاقتراحات)
# --------------------------------------------------------------------------
# كل حاجة هنا قراءة بس: بنقرا جداول المكتبات المسطبة وخريطة المكتبات المنشورة
# وفهرس البحث لو موجود. مفيش أي شبكة ومفيش أي تسطيب، وكل نتيجة متكاشة على وقت
# تعديل الملف اللي جت منه عشان تعديل مكتبة يبان على طول.

_TABLES = {}          # اسم المكتبة -> (وقت التعديل, {كلمة: هدف})
_TABLES_STAMP = ()    # بصمة المكتبات المسطبة
_ALL_WORDS = None     # [(كلمة مطبّعة, كلمة, مكتبة, هدف)]
_ALL_WORDS_STAMP = ()
_PUBLISHED = None     # [(كلمة مطبّعة, كلمة, مكتبة)]
_SEGMENTS = {}        # حرف -> {مقطع: [أسماء مكتبات]}
_INDEX = None         # {"libs": [...], "shards": {...}, "folder": Path}


def _registry_entry(library):
    """بيان المكتبة في السجل، أو None."""
    from core.libraries import registry
    for entry in getattr(registry, "ENTRIES", ()):
        if entry.get("name") == library or entry.get("module") == library:
            return entry
    return None


def installed_tables():
    """{المكتبة: {كلمة: الهدف}} للمكتبات المسطبة، بكاش على وقت تعديل كل ملف."""
    from core import wordhelp
    from core.libraries import registry
    global _TABLES_STAMP
    stamp, out = [], {}
    with _quiet():
        for entry in getattr(registry, "ENTRIES", ()):
            name = entry.get("name") or entry.get("module") or ""
            try:
                mtime = registry.library_path(entry).stat().st_mtime
            except Exception:  # noqa: BLE001 - مكتبة مش مقروءة: بنسيبها
                continue  # nosec B112 - مكتبة مش مقروءة بتتخطى، وجداولها ماتتبنيش
            stamp.append((name, mtime))
            cached = _TABLES.get(name)
            if cached and cached[0] == mtime:
                out[name] = cached[1]
                continue
            pairs = {}
            try:
                for table in wordhelp.rows(entry).values():
                    pairs.update(table)
            except Exception:  # noqa: BLE001 - ملف مكسور: بنسيب المكتبة
                pairs = {}
            _TABLES[name] = (mtime, pairs)
            out[name] = pairs
    _TABLES_STAMP = tuple(stamp)
    return out


def all_words():
    """[(كلمة مطبّعة, كلمة, مكتبة, هدف)] من كل الجداول المسطبة."""
    global _ALL_WORDS, _ALL_WORDS_STAMP
    tables = installed_tables()
    if _ALL_WORDS is not None and _ALL_WORDS_STAMP == _TABLES_STAMP:
        return _ALL_WORDS
    from core.arabic import normalize
    rows = []
    for library, pairs in tables.items():
        for word, target in pairs.items():
            rows.append((normalize(word), word, library, target))
    _ALL_WORDS, _ALL_WORDS_STAMP = rows, _TABLES_STAMP
    return rows


def published_words():
    """[(كلمة مطبّعة, كلمة, مكتبة)] من خريطة المكتبات المنشورة (كلمة -> مكتبة)."""
    global _PUBLISHED
    if _PUBLISHED is None:
        from core import library_words
        from core.arabic import normalize
        try:
            table = library_words.table()
        except Exception:  # noqa: BLE001
            table = {}
        _PUBLISHED = [(normalize(word), word, library) for word, library in table.items()]
    return _PUBLISHED


def index_meta():
    """{"libs": [...], "shards": {...}, "folder": Path} من فهرس البحث، أو {}."""
    global _INDEX
    if _INDEX is None:
        _INDEX = {}
        try:
            from core import wordsearch
            folder = wordsearch.index_dir()
            meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
            _INDEX = {"libs": meta.get("libs") or [], "shards": meta.get("shards") or {},
                      "folder": folder}
        except Exception:  # noqa: BLE001 - مفيش فهرس: بنكمل من غيره
            _INDEX = {}
    return _INDEX


def index_segments(letter):
    """{مقطع: [أسماء مكتبات]} من شارد الحرف ده، أو {}."""
    if letter in _SEGMENTS:
        return _SEGMENTS[letter]
    table = {}
    meta = index_meta()
    name = (meta.get("shards") or {}).get(letter)
    if name:
        try:
            raw = json.loads((meta["folder"] / name).read_text(encoding="utf-8"))
            libs = meta.get("libs") or []
            for segment, ids in raw.items():
                table[segment] = [libs[i]["n"] for i in ids if 0 <= i < len(libs)]
        except Exception:  # noqa: BLE001 - شارد مكسور: بنسيب الحرف
            table = {}
    _SEGMENTS[letter] = table
    return table


def word_info(word):
    """مين بيعرّف الكلمة: المكتبات المسطبة، أو مكتبة منشورة، أو None."""
    word = (word or "").strip()
    if not word:
        return None
    tables = installed_tables()
    hits = [{"library": library, "target": pairs[word]}
            for library, pairs in tables.items() if word in pairs]
    if hits:
        signature = None
        try:
            from core import wordhelp
            entry = _registry_entry(hits[0]["library"])
            if entry is not None:
                with _quiet():
                    signature = wordhelp.signature_of(entry, hits[0]["target"])
        except Exception:  # noqa: BLE001 - التوقيع زيادة، مش شرط
            signature = None
        return {"word": word, "installed": True, "hits": hits, "signature": signature}
    try:
        from core import library_words
        library = library_words.library_for(word)
    except Exception:  # noqa: BLE001
        library = None
    if library:
        return {"word": word, "installed": False, "library": library, "hits": [],
                "signature": None}
    return None


def word_hover(info):
    """نص الـhover لكلمة مكتبة، markdown."""
    if not info:
        return ""
    lines = []
    if info["installed"]:
        first = info["hits"][0]
        lines.append(f"مكتبة **{first['library']}** · الهدف `{first['target']}`")
        if info.get("signature"):
            lines.append("")
            lines.append(f"التوقيع `{info['word']}{info['signature']}`")
        others = info["hits"][1:]
        if others:
            lines.append("")
            lines.append("كمان في: " + "، ".join(
                f"**{item['library']}** (`{item['target']}`)" for item in others))
    else:
        lines.append(f"من مكتبة **{info['library']}**، وهي مش مسطبة.")
        lines.append("")
        lines.append(f"`عمار مكتبة تحميل {info['library']}`")
    lines.append("")
    lines.append(f"`عمار كلمة {info['word']}`")
    return "\n".join(lines)


def word_completions(prefix, limit=200):
    """كلمات المكتبات اللي بتبدأ بالبادئة دي: المسطبة الأول، وبعدها المنشورة، وبعدها الفهرس."""
    prefix = (prefix or "").strip()
    if len(prefix) < 2:
        return []
    from core.arabic import normalize
    want = normalize(prefix)
    items, seen = [], set()

    def add(normalized, word, library, target):
        if len(items) >= limit or word in seen or not normalized.startswith(want):
            return
        seen.add(word)
        if target:
            detail = f"{library} · {target}"
            value = f"`{target}`\n\nمن مكتبة {library}\n\n`عمار كلمة {word}`"
            sort = "0"
        else:
            detail = f"{library} (من الفهرس)"
            value = f"من مكتبة {library}\n\n`عمار كلمة {word}`"
            sort = "1"
        items.append({
            "label": word,
            "kind": 3,  # Function
            "detail": detail,
            "documentation": {"kind": "markdown", "value": value},
            "sortText": sort + word,
        })

    with _quiet():
        for normalized, word, library, target in all_words():
            add(normalized, word, library, target)
        for normalized, word, library in published_words():
            add(normalized, word, library, None)
        if len(items) < limit:
            for segment, libraries in index_segments(want[0]).items():
                add(normalize(segment), segment, libraries[0] if libraries else "", None)
    return items


# --------------------------------------------------------------------------
# Server state
# --------------------------------------------------------------------------


class Server:
    def __init__(self):
        self.documents = {}  # uri -> text
        self.published = {}  # uri -> last diagnostics sent, so a fix can find its word
        self.root_uri = None
        self.shutdown = False

    # -- diagnostics -------------------------------------------------------
    def publish(self, uri: str) -> None:
        text = self.documents.get(uri)
        if text is None:
            return
        path = uri[len("file://"):] if uri.startswith("file://") else uri
        path = path.replace("%20", " ")
        found = diagnose(text, path)
        self.published[uri] = found
        _notify("textDocument/publishDiagnostics", {
            "uri": uri,
            "diagnostics": found,
        })

    # -- requests ----------------------------------------------------------
    def initialize(self, params):
        self.root_uri = params.get("rootUri")
        return {
            "capabilities": {
                "textDocumentSync": 1,  # full text on every change
                "completionProvider": {"resolveProvider": False,
                                       "triggerCharacters": [" ", ".", "م"]},
                "hoverProvider": True,
                "documentSymbolProvider": True,
                "documentFormattingProvider": True,
                "definitionProvider": True,
                "referencesProvider": True,
                "renameProvider": {"prepareProvider": True},
                "codeActionProvider": {"codeActionKinds": ["quickfix"]},
            },
            "serverInfo": {"name": "apl-lsp", "version": "1.0"},
        }

    def code_action(self, params):
        """Quick fixes for the «هل تقصد» diagnostics: one click rewrites the word."""
        uri = params["textDocument"]["uri"]
        asked = (params.get("context") or {}).get("diagnostics")
        wanted = asked if asked else self.published.get(uri, [])
        actions = []
        for diagnostic in wanted:
            data = diagnostic.get("data") or {}
            word, suggestion = data.get("word"), data.get("suggest")
            if not word or not suggestion:
                continue
            actions.append({
                "title": 'بدّل "%s" بـ"%s"' % (word, suggestion),
                "kind": "quickfix",
                "diagnostics": [diagnostic],
                "isPreferred": True,
                "edit": {"changes": {uri: [{
                    "range": diagnostic["range"],
                    "newText": suggestion,
                }]}},
            })
        return actions

    def formatting(self, params):
        """Same reindent as `عمار تنسيق`, so format-on-save works in any LSP editor."""
        uri = params["textDocument"]["uri"]
        text = self.documents.get(uri, "")
        from core.cli import _format_text
        formatted = _format_text(text)
        if formatted == text:
            return []
        lines = text.split("\n")
        return [{
            "range": {"start": {"line": 0, "character": 0},
                      "end": {"line": len(lines) - 1, "character": len(lines[-1])}},
            "newText": formatted,
        }]

    def completion(self, params):
        uri = params["textDocument"]["uri"]
        text = self.documents.get(uri, "")
        items = []
        for name, doc in KEYWORDS.items():
            items.append({
                "label": name,
                "kind": 14,  # Keyword
                "detail": "كلمة في اللغة",
                "documentation": doc,
            })
        for name, kind, _line, source in local_symbols(text):
            items.append({
                "label": name,
                "kind": kind,  # Function / Class
                "detail": "معرّف في الملف",
                "documentation": source.strip(),
            })
        for name, title in library_names():
            items.append({
                "label": name,
                "kind": 9,  # Module
                "detail": "مكتبة",
                "documentation": (title or name) + f"\nعمار مكتبة تحميل {name}",
            })
        items.extend(word_completions(_prefix_at(text, params["position"]["line"],
                                                 params["position"]["character"])))
        return {"isIncomplete": False, "items": items}

    def hover(self, params):
        uri = params["textDocument"]["uri"]
        position = params["position"]
        text = self.documents.get(uri, "")
        word = _word_at(text, position["line"], position["character"])
        if not word:
            return None
        if word in KEYWORDS:
            body = KEYWORDS[word]
        else:
            body = ""
            for name, _kind, _line, source in local_symbols(text):
                if name == word:
                    body = "معرّف في الملف\n\n    " + source.strip()
                    break
            if not body:
                # مش كلمة في اللغة ولا معرّف في الملف: يمكن تكون كلمة مكتبة.
                body = word_hover(word_info(word))
        if not body:
            return None
        return {
            "contents": {"kind": "markdown", "value": f"**{word}**\n\n{body}"},
            "range": {
                "start": {"line": position["line"], "character": position["character"]},
                "end": {"line": position["line"], "character": position["character"] + len(word)},
            },
        }

    def symbols(self, params):
        uri = params["textDocument"]["uri"]
        text = self.documents.get(uri, "")
        out = []
        for name, kind, line, _source in local_symbols(text):
            out.append({
                "name": name,
                "kind": kind,
                "location": {
                    "uri": uri,
                    "range": {
                        "start": {"line": line, "character": 0},
                        "end": {"line": line, "character": 0},
                    },
                },
            })
        return out

    # -- definition / references / rename ---------------------------------
    def _position_word(self, params):
        uri = params["textDocument"]["uri"]
        text = self.documents.get(uri, "")
        position = params.get("position") or {}
        word = _word_at(text, position.get("line", 0), position.get("character", 0))
        return uri, text, word, position

    def _declared(self, text, word):
        """(line, kind) لو الاسم ده معرّف في الملف، وإلا None."""
        for name, kind, line, _source in local_symbols(text):
            if name == word:
                return line, kind
        for name, line in local_variables(text):
            if name == word:
                return line, 13  # Variable
        return None

    def _occurrences(self, text, word):
        pattern = re.compile(r"(?<![\w\u0600-\u06FF])" + re.escape(word)
                             + r"(?![\w\u0600-\u06FF])")
        found = []
        for number, line in enumerate(text.split("\n")):
            for match in pattern.finditer(line):
                found.append((number, match.start(), match.end()))
        return found

    def definition(self, params):
        uri, text, word, _position = self._position_word(params)
        if not word:
            return None
        declared = self._declared(text, word)
        if declared is not None:
            line = declared[0]
            return {"uri": uri,
                    "range": {"start": {"line": line, "character": 0},
                              "end": {"line": line, "character": 0}}}
        info = word_info(word)
        if info:
            library = (info.get("hits") or [{}])[0].get("library") or info.get("library")
            entry = _registry_entry(library) if library else None
            if entry:
                folder = entry.get("folder")
                entry_file = entry.get("entry") or ""
                if folder and entry_file:
                    path = Path(folder) / entry_file
                    if path.is_file():
                        return {"uri": path.resolve().as_uri(),
                                "range": {"start": {"line": 0, "character": 0},
                                          "end": {"line": 0, "character": 0}}}
        return None

    def references(self, params):
        uri, text, word, _position = self._position_word(params)
        if not word:
            return []
        return [{"uri": uri,
                 "range": {"start": {"line": line, "character": start},
                           "end": {"line": line, "character": end}}}
                for line, start, end in self._occurrences(text, word)]

    def prepare_rename(self, params):
        uri, text, word, position = self._position_word(params)
        if not word or self._declared(text, word) is None:
            # كلمة مكتبة أو اسم مش معرّف هنا: مفيش إعادة تسمية.
            return None
        line = position.get("line", 0)
        start = position.get("character", 0)
        current = text.split("\n")[line] if 0 <= line < len(text.split("\n")) else ""
        while start > 0 and (current[start - 1].isalnum() or current[start - 1] == "_"):
            start -= 1
        return {"range": {"start": {"line": line, "character": start},
                          "end": {"line": line, "character": start + len(word)}},
                "placeholder": word}

    def rename(self, params):
        uri, text, word, _position = self._position_word(params)
        new_name = str(params.get("newName") or "").strip()
        if not word or self._declared(text, word) is None:
            return None
        if not re.fullmatch(r"[^\W\d]\w*", new_name):
            return None
        edits = [{"range": {"start": {"line": line, "character": start},
                            "end": {"line": line, "character": end}},
                  "newText": new_name}
                 for line, start, end in self._occurrences(text, word)]
        return {"changes": {uri: edits}} if edits else None

    # -- dispatch ----------------------------------------------------------
    def handle(self, message) -> bool:
        """Handle one message; False means 'exit'."""
        method = message.get("method")
        request_id = message.get("id")
        params = message.get("params") or {}

        if method == "initialize":
            _result(request_id, self.initialize(params))
        elif method == "initialized":
            pass
        elif method == "shutdown":
            self.shutdown = True
            _result(request_id, None)
        elif method == "exit":
            return False
        elif method == "textDocument/didOpen":
            doc = params["textDocument"]
            self.documents[doc["uri"]] = doc["text"]
            self.publish(doc["uri"])
        elif method == "textDocument/didChange":
            uri = params["textDocument"]["uri"]
            changes = params.get("contentChanges") or []
            if changes:
                self.documents[uri] = changes[-1]["text"]
            self.publish(uri)
        elif method == "textDocument/definition":
            _result(request_id, self.definition(params))
        elif method == "textDocument/references":
            _result(request_id, self.references(params))
        elif method == "textDocument/prepareRename":
            _result(request_id, self.prepare_rename(params))
        elif method == "textDocument/rename":
            _result(request_id, self.rename(params))
        elif method == "textDocument/didSave":
            self.publish(params["textDocument"]["uri"])
        elif method == "textDocument/didClose":
            uri = params["textDocument"]["uri"]
            self.documents.pop(uri, None)
            self.published.pop(uri, None)
            _notify("textDocument/publishDiagnostics", {"uri": uri, "diagnostics": []})
        elif method == "textDocument/completion":
            _result(request_id, self.completion(params))
        elif method == "textDocument/hover":
            _result(request_id, self.hover(params))
        elif method == "textDocument/codeAction":
            _result(request_id, self.code_action(params))
        elif method == "textDocument/formatting":
            _result(request_id, self.formatting(params))
        elif method == "textDocument/documentSymbol":
            _result(request_id, self.symbols(params))
        elif request_id is not None:
            # Unknown request: answer null so the client does not hang.
            _result(request_id, None)
        return True


def main() -> int:
    server = Server()
    stream = sys.stdin.buffer
    while True:
        message = _read_message(stream)
        if message is None:
            return 0
        if not server.handle(message):
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
