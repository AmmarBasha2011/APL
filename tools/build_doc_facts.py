"""يولّد الأرقام المكتوبة في التوثيق من الكتالوج نفسه.

الرقم اللي بيتكتب بالإيد في README أو في دليل الوكلاء بيقدم لوحده: الكتالوج
كبر والرقم فضل زي ما هو. هنا كل رقم بيتحسب من `data/libraries.json` وبس،
وبيتكتب بين علامتين:

    <!--عدد_المكتبات-->6948<!--/عدد_المكتبات-->

العلامات مش بتظهر في GitHub ولا في أي عارض Markdown، والنص اللي بينها هو
اللي القارئ بيشوفه. أي رقم جديد محتاج سطر في `FACTS` وسطر بيتحسب في
`computed`، ومكان في التوثيق بين العلامتين.

    python tools/build_doc_facts.py          # يكتب الأرقام في مكانها
    python tools/build_doc_facts.py --check  # يرجع 1 لو أي رقم مش مطابق
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DOCS = ("README.md", "APL-for-AI-agents.md", "editors/lsp/README.md")


def catalog():
    return json.loads((ROOT / "data/libraries.json").read_text(encoding="utf-8"))


def computed() -> dict[str, str]:
    """كل رقم في التوثيق، ومصدره الوحيد هنا."""
    libraries = catalog()
    return {
        # عدد المكتبات المنشورة: كل مدخل في الكتالوج ريبو مستقل.
        "عدد_المكتبات": f"{len(libraries):,}".replace(",", ""),
        # عدد المكتبات اللي ليها ريبو منظم تحت AmmarBasha2011.
        "عدد_مكتباتنا": str(sum(1 for e in libraries if str(e.get("repo", "")).startswith("AmmarBasha2011/"))),
    }


def span(name: str, value: str) -> str:
    return f"<!--{name}-->{value}<!--/{name}-->"


def rewrite(text: str, facts: dict[str, str]) -> str:
    for name, value in facts.items():
        text = re.sub(rf"<!--{name}-->.*?<!--/{name}-->", span(name, value), text, flags=re.S)
    return text


def main(argv: list[str]) -> int:
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أي طباعة عربي
    # ويوقف الأداة (بناء alpha.27 وقف كده). نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    check = "--check" in argv
    facts = computed()
    changed, stale = [], []
    for rel in DOCS:
        path = ROOT / rel
        before = path.read_text(encoding="utf-8")
        after = rewrite(before, facts)
        if before == after:
            continue
        if check:
            stale.append(rel)
        else:
            path.write_text(after, encoding="utf-8")
            changed.append(rel)
    if check:
        if stale:
            print("أرقام مش مطابقة للكتالوج في: " + ", ".join(stale))
            print("شغّل: python tools/build_doc_facts.py")
            return 1
        print("أرقام التوثيق مطابقة للكتالوج")
        return 0
    print("اتحدّث: " + ", ".join(changed) if changed else "كل الأرقام مطابقة، مفيش تغيير")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
