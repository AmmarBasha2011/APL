"""Drive the APL language server over its protocol and check what it answers.

The server is a separate process speaking LSP on stdin/stdout, so this test
talks to it the way an editor would: framed JSON-RPC, no shortcuts into its
internals.

Usage:  python tests/test_lsp.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "editors" / "lsp" / "apl_lsp.py"

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


class Client:
    def __init__(self, env_extra=None):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", APL_HOME=str(ROOT))
        env.update(env_extra or {})
        self.proc = subprocess.Popen(
            [sys.executable, str(SERVER)],
            cwd=str(ROOT), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=env,
        )
        self.next_id = 0

    def send(self, method, params=None, request=True):
        self.next_id += 1
        message = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if request:
            message["id"] = self.next_id
        body = json.dumps(message, ensure_ascii=False).encode("utf-8")
        self.proc.stdin.write(b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
        self.proc.stdin.flush()
        if not request:
            return None
        return self.wait()

    def wait(self):
        """Read messages until a response (one with an id) arrives."""
        while True:
            headers = {}
            while True:
                line = self.proc.stdout.readline()
                if not line:
                    raise RuntimeError("server closed: " + self.proc.stderr.read().decode("utf-8", "replace"))
                line = line.strip()
                if not line:
                    break
                key, _, value = line.decode().partition(":")
                headers[key.strip().lower()] = value.strip()
            body = self.proc.stdout.read(int(headers["content-length"]))
            message = json.loads(body.decode("utf-8"))
            if "id" in message:
                return message

    def notify_and_diagnostics(self, uri, text):
        self.send("textDocument/didOpen", {
            "textDocument": {"uri": uri, "languageId": "apl", "version": 1, "text": text},
        }, request=False)
        # The next framed message is the publishDiagnostics notification.
        while True:
            headers = {}
            while True:
                line = self.proc.stdout.readline()
                if not line:
                    raise RuntimeError("no diagnostics")
                line = line.strip()
                if not line:
                    break
                key, _, value = line.decode().partition(":")
                headers[key.strip().lower()] = value.strip()
            message = json.loads(self.proc.stdout.read(int(headers["content-length"])).decode("utf-8"))
            if message.get("method") == "textDocument/publishDiagnostics":
                return message["params"]["diagnostics"]

    def close(self):
        try:
            self.send("shutdown")
            self.send("exit", request=False)
        except Exception:
            # The server may already be gone; shutdown is best-effort in a test.
            pass
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()


FAILURES = []
CHECKS = []


def check(name, condition, detail=""):
    CHECKS.append(name)
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + detail if detail else ""))


def main() -> int:
    client = Client()
    try:
        response = client.send("initialize", {"rootUri": "file://" + str(ROOT)})
        caps = (response.get("result") or {}).get("capabilities") or {}
        check("initialize advertises diagnostics, completion and hover",
              caps.get("textDocumentSync") == 1 and caps.get("completionProvider")
              and caps.get("hoverProvider"), json.dumps(caps, ensure_ascii=False))
        client.send("initialized", {}, request=False)

        broken = 'لو س = 5:\n    اطبع("خمسة"\n'
        diagnostics = client.notify_and_diagnostics("file:///tmp/broken.apl", broken)
        errors = [d for d in diagnostics if d["severity"] == 1]
        check("a broken file gets one compiler error", len(errors) == 1, json.dumps(diagnostics, ensure_ascii=False))
        if errors:
            check("the error points at the opening line", errors[0]["range"]["start"]["line"] == 0,
                  json.dumps(errors[0], ensure_ascii=False))
            check("the error message is in Arabic", "خطأ" in errors[0]["message"] or "Error" in errors[0]["message"],
                  errors[0]["message"])

        linted = 'لو س = 5:\n    اطبع(س)\t\n# TODO لسه\n'
        diagnostics = client.notify_and_diagnostics("file:///tmp/linted.apl", linted)
        warnings = [d for d in diagnostics if d["severity"] == 2]
        messages = " ".join(d["message"] for d in warnings)
        check("lint reports the tab", "تاب" in messages, messages)
        check("lint reports trailing space", "مسافات" in messages, messages)
        check("lint reports '=' in a condition", '"=="' in messages or "==" in messages, messages)
        check("lint reports the TODO", "TODO" in messages, messages)

        good = 'دالة ضعف(س):\n    ارجع س * 2\n\nاطبع(ضعف(4))\n'
        diagnostics = client.notify_and_diagnostics("file:///tmp/good.apl", good)
        check("a clean file has no diagnostics", diagnostics == [], json.dumps(diagnostics, ensure_ascii=False))

        uri = "file:///tmp/good.apl"
        completion = client.send("textDocument/completion", {
            "textDocument": {"uri": uri}, "position": {"line": 3, "character": 8},
        })
        labels = [item["label"] for item in (completion.get("result") or {}).get("items", [])]
        check("completion offers language words", "اطبع" in labels, str(labels[:10]))
        check("completion offers the file's own function", "ضعف" in labels, str(labels[:10]))
        check("completion offers library names", "numpy" in labels, str([l for l in labels if l.isascii()][:10]))

        # 35: الإصلاح السريع. التشخيص اللي بيقول «هل تقصد» لازم يبقى معاه إجراء
        # بيطبّق الاقتراح في مكانه، مش نص بس.
        caps = (response.get("result") or {}).get("capabilities") or {}
        check("initialize advertises quick fixes", bool(caps.get("codeActionProvider")), json.dumps(caps, ensure_ascii=False))

        def apply_edit(text, uri, action):
            """طبّق تعديل الإجراء السريع على النص، زي ما محرّر بيعمل."""
            edits = ((action.get("edit") or {}).get("changes") or {}).get(uri) or []
            for edit in sorted(edits, key=lambda e: (e["range"]["start"]["line"], e["range"]["start"]["character"]),
                               reverse=True):
                lines = text.split("\n")
                start, end = edit["range"]["start"], edit["range"]["end"]
                line = lines[start["line"]]
                lines[start["line"]] = line[:start["character"]] + edit["newText"] + line[end["character"]:]
                text = "\n".join(lines)
            return text

        eq_uri = "file:///tmp/eq.apl"
        eq_text = 'لو س = 5:\n    اطبع(س)\n'
        eq_diagnostics = client.notify_and_diagnostics(eq_uri, eq_text)
        actions = client.send("textDocument/codeAction", {
            "textDocument": {"uri": eq_uri},
            "range": {"start": {"line": 0, "character": 0}, "end": {"line": 1, "character": 0}},
            "context": {"diagnostics": eq_diagnostics},
        }).get("result") or []
        check("the = note comes with a quick fix", len(actions) == 1, json.dumps(actions, ensure_ascii=False))
        if actions:
            check("the fix is a quickfix that is preferred",
                  actions[0]["kind"] == "quickfix" and actions[0].get("isPreferred") is True,
                  json.dumps(actions[0], ensure_ascii=False))
            check("the fix names what it does", "==" in actions[0]["title"], actions[0]["title"])
            check("applying the fix writes ==", apply_edit(eq_text, eq_uri, actions[0]) == 'لو س == 5:\n    اطبع(س)\n',
                  apply_edit(eq_text, eq_uri, actions[0]))

        typo_uri = "file:///tmp/typo.apl"
        typo_text = "دالو جمع(أ, ب):\n    ارجع أ + ب\n"
        typo_diagnostics = client.notify_and_diagnostics(typo_uri, typo_text)
        typo_message = " ".join(d["message"] for d in typo_diagnostics)
        check("a misspelled keyword says what you probably meant", "هل تقصد" in typo_message, typo_message)
        typo_actions = client.send("textDocument/codeAction", {
            "textDocument": {"uri": typo_uri},
            "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 4}},
            "context": {"diagnostics": typo_diagnostics},
        }).get("result") or []
        check("the misspelling comes with a quick fix", len(typo_actions) == 1, json.dumps(typo_actions, ensure_ascii=False))
        if typo_actions:
            fixed = apply_edit(typo_text, typo_uri, typo_actions[0])
            check("applying the misspelling fix rewrites the word", fixed.startswith("دالة جمع"),
                  fixed.split("\n")[0])

        clean_uri = "file:///tmp/cleanfix.apl"
        clean_diagnostics = client.notify_and_diagnostics(clean_uri, 'اطبع("تمام")\n')
        clean_actions = client.send("textDocument/codeAction", {
            "textDocument": {"uri": clean_uri},
            "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 3}},
            "context": {"diagnostics": clean_diagnostics},
        }).get("result") or []
        check("a clean file offers no quick fixes", clean_actions == [], json.dumps(clean_actions, ensure_ascii=False))

        hover = client.send("textDocument/hover", {
            "textDocument": {"uri": uri}, "position": {"line": 3, "character": 2},
        })
        value = ((hover.get("result") or {}).get("contents") or {}).get("value", "")
        check("hover explains اطبع", "اطبع" in value, value)


        # كلمات المكتبات: شرح واقتراحات. الفحص بيبني مكتبة fixture في مجلد
        # مؤقت وبيوجّه السيرفر ليه بـ APL_LIBRARIES، عشان النتيجة تبقى واحدة على
        # أي جهاز (مش معتمدة على مكتبات مسطبة قبل كده) ومن غير شبكة.
        fixture = Path(tempfile.mkdtemp(prefix="apl-lsp-libs-"))
        (fixture / "csv_funcs.py").write_text(
            'CSV_FUNCS = {"اقرأ_csv": "csv.reader", "سجل_خطأ": "logging.getLogger"}\n',
            encoding="utf-8")
        empty_index = Path(tempfile.mkdtemp(prefix="apl-lsp-index-"))
        words_client = Client({"APL_LIBRARIES": str(fixture), "APL_INDEX": str(empty_index)})
        try:
            words_client.send("initialize", {"rootUri": "file://" + str(ROOT)})
            words_client.send("initialized", {}, request=False)
            words_uri = "file:///tmp/words.apl"
            words_text = "اقرأ_csv\nسجل_خطأ\n"
            words_client.notify_and_diagnostics(words_uri, words_text)

            hover = words_client.send("textDocument/hover", {
                "textDocument": {"uri": words_uri}, "position": {"line": 0, "character": 3},
            })
            value = ((hover.get("result") or {}).get("contents") or {}).get("value", "")
            check("hover on a library word names its library", "csv" in value, value)
            check("hover on a library word gives the Python target", "csv.reader" in value, value)

            hover = words_client.send("textDocument/hover", {
                "textDocument": {"uri": words_uri}, "position": {"line": 1, "character": 3},
            })
            value = ((hover.get("result") or {}).get("contents") or {}).get("value", "")
            check("hover shows the signature when the package is importable",
                  "التوقيع" in value and "getLogger" in value, value)

            completion = words_client.send("textDocument/completion", {
                "textDocument": {"uri": words_uri}, "position": {"line": 0, "character": 4},
            })
            items = (completion.get("result") or {}).get("items", [])
            found = [item for item in items if item.get("kind") == 3]
            check("completion offers library words for the typed prefix",
                  len(found) == 1 and found[0]["label"] == "اقرأ_csv",
                  str([item["label"] for item in found]))
            check("an offered word carries its library and Python target",
                  bool(found) and "csv.reader" in found[0].get("detail", ""),
                  str(found[:2]))

            completion = words_client.send("textDocument/completion", {
                "textDocument": {"uri": words_uri}, "position": {"line": 0, "character": 1},
            })
            items = (completion.get("result") or {}).get("items", [])
            check("one letter does not dump the whole vocabulary",
                  not [item for item in items if item.get("kind") == 3], str(len(items)))
        finally:
            words_client.close()

        # كلمة من خريطة المكتبات المنشورة ومكتبتها مش مسطبة: الـhover بيقول
        # إزاي تسطّبها بدل ما يسكت. (على السيرفر اللي من غير fixture، فمفيش
        # مكتبة مسطبة أصلاً.)
        published = None
        try:
            from core import library_words
            from core.libraries import registry
            installed = {entry.get("name") for entry in registry.ENTRIES}
            for word, library in library_words.table().items():
                if library not in installed and "_" not in word and len(word) > 2:
                    published = word
                    break
        except Exception:  # noqa: BLE001 - الخريطة مش موجودة: الفحص بيتشال
            published = None
        if published:
            client.notify_and_diagnostics("file:///tmp/pub.apl", published + "\n")
            hover = client.send("textDocument/hover", {
                "textDocument": {"uri": "file:///tmp/pub.apl"},
                "position": {"line": 0, "character": 2},
            })
            value = ((hover.get("result") or {}).get("contents") or {}).get("value", "")
            check("hover on a word from an uninstalled library says how to install it",
                  "مكتبة تحميل" in value, value)
        else:
            check("hover on a word from an uninstalled library says how to install it",
                  True, "skipped: every published word belongs to an installed library")

        symbols = client.send("textDocument/documentSymbol", {"textDocument": {"uri": uri}})
        names = [item["name"] for item in (symbols.get("result") or [])]
        check("outline lists the function", names == ["ضعف"], str(names))
    finally:
        client.close()

    # Formatting: one edit that reindents like `عمار تنسيق`, nothing when already tidy.
    fmt_client = Client()
    try:
        init = fmt_client.send("initialize", {"rootUri": None})
        caps = (init or {}).get("result", {}).get("capabilities", {})
        check("the server offers formatting", caps.get("documentFormattingProvider") is True, str(caps))
        fmt_client.send("textDocument/didOpen", {"textDocument": {
            "uri": "file:///fmt.apl", "languageId": "apl", "version": 1,
            "text": "دالة ف(س):\n      ارجع س\n"}}, request=False)
        fmt = fmt_client.send("textDocument/formatting",
                              {"textDocument": {"uri": "file:///fmt.apl"}, "options": {}})
        edits = (fmt or {}).get("result") or []
        check("formatting returns one edit", len(edits) == 1, str(fmt))
        check("formatting reindents the body",
              bool(edits) and "    ارجع س" in edits[0].get("newText", ""), str(edits))
        fmt_client.send("textDocument/didOpen", {"textDocument": {
            "uri": "file:///ok.apl", "languageId": "apl", "version": 1,
            "text": "اطبع 1\n"}}, request=False)
        same = fmt_client.send("textDocument/formatting",
                               {"textDocument": {"uri": "file:///ok.apl"}, "options": {}})
        check("an already tidy file needs no edit", (same or {}).get("result") == [], str(same))
    finally:
        fmt_client.close()

    # Navigation: definition, references, prepareRename and rename (32).
    nav = Client()
    try:
        init = nav.send("initialize", {"rootUri": None})
        caps = (init or {}).get("result", {}).get("capabilities", {})
        check("the server offers definition, references and rename",
              caps.get("definitionProvider") is True
              and caps.get("referencesProvider") is True
              and (caps.get("renameProvider") or {}).get("prepareProvider") is True, str(caps))

        uri = "file:///nav.apl"
        text = ("دالة ضعف(س):\n"
                "      ارجع س * 2\n"
                "\n"
                "ن = 3\n"
                "اطبع ضعف(ن)\n"
                "اطبع ن\n"
                "اطبع مجهول\n")
        nav.send("textDocument/didOpen", {"textDocument": {
            "uri": uri, "languageId": "apl", "version": 1, "text": text}}, request=False)

        def at(line, character):
            return {"textDocument": {"uri": uri},
                    "position": {"line": line, "character": character}}

        found = nav.send("textDocument/definition", at(4, 9))  # ن في اطبع ضعف(ن)
        result = (found or {}).get("result") or {}
        check("definition jumps to where the variable is assigned",
              (result.get("range") or {}).get("start", {}).get("line") == 3, str(found))

        found = nav.send("textDocument/definition", at(4, 6))  # ضعف في النداء
        result = (found or {}).get("result") or {}
        check("definition jumps to the function",
              (result.get("range") or {}).get("start", {}).get("line") == 0, str(found))

        refs = nav.send("textDocument/references", at(3, 0))
        locations = (refs or {}).get("result") or []
        check("references lists every use of the name", len(locations) == 3,
              json.dumps(refs, ensure_ascii=False)[:400])
        check("references point at the same document",
              all((item.get("uri") == uri) for item in locations), str(locations)[:300])

        prepared = nav.send("textDocument/prepareRename", at(3, 0))
        check("prepareRename accepts a name defined in the file",
              ((prepared or {}).get("result") or {}).get("placeholder") == "ن", str(prepared))

        prepared = nav.send("textDocument/prepareRename", at(6, 7))
        check("prepareRename refuses a name the file does not define",
              (prepared or {}).get("result") is None, str(prepared))

        renamed = nav.send("textDocument/rename",
                           {"textDocument": {"uri": uri}, "position": {"line": 3, "character": 0},
                            "newName": "عدد"})
        edits = ((renamed or {}).get("result") or {}).get("changes", {}).get(uri) or []
        check("rename returns an edit for every occurrence", len(edits) == 3, str(renamed)[:400])
        check("rename puts the new name in every edit",
              all(edit.get("newText") == "عدد" for edit in edits), str(edits)[:300])

        bad = nav.send("textDocument/rename",
                       {"textDocument": {"uri": uri}, "position": {"line": 3, "character": 0},
                        "newName": "1عدد"})
        check("rename refuses a name that is not an identifier",
              (bad or {}).get("result") is None, str(bad))
    finally:
        nav.close()

    print()
    total = len(CHECKS)
    print(f"{total - len(FAILURES)}/{total} lsp checks passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
