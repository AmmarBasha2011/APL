"""tools/build_glossary.py: the glossary matches the real transpiler.

Usage:  python tests/test_glossary.py
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "build_glossary.py"
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

import build_glossary as tool  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:600]))
    if not condition:
        FAILURES.append(name)


def run_tool(*args):
    return subprocess.run([sys.executable, str(TOOL)] + list(args), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=300)


# 1. Every statement word translates the way the table claims.
check("every statement word matches the transpiler", tool.verify_statements() == [],
      tool.verify_statements())

# 2. The generated page has a row per term and every section is non-empty.
sections, problems = tool.build()
check("no problems while building", problems == [], problems)
total = sum(len(rows) for _t, _n, rows in sections)
check("the glossary has well over 100 terms", total > 100, total)
check("every section has rows", all(rows for _t, _n, rows in sections),
      [(t, len(r)) for t, _n, r in sections])
check("the glossary covers the language keywords",
      any(a == "لو" for a, _p in sections[0][2]) and any(a == "طالما" for a, _p in sections[0][2]),
      sections[0][2][:5])

# 3. The Markdown has a table per section and the error table too.
markdown = tool.as_markdown(sections, problems)
check("the page starts with a heading", markdown.startswith("# "), markdown[:60])
check("the page has one table header per section",
      markdown.count("| العربي | بايثون |") == len(sections),
      markdown.count("| العربي | بايثون |"))
check("the page lists the explained errors", "الأخطاء الشائعة" in markdown, markdown[-500:])
check("a pipe inside a cell is escaped", "\\|" in markdown or all("|" not in p for _a, p in sections[0][2]),
      "no pipe found")

# 4. --check passes on the repo and --json parses.
result = run_tool("--check")
check("--check exits 0", result.returncode == 0, result.stdout + result.stderr)
check("--check reports the term count", "مصطلح" in result.stdout, result.stdout)
result = run_tool("--json")
data = json.loads(result.stdout) if result.returncode == 0 else {}
check("--json parses", isinstance(data.get("sections"), list), result.stdout[:300])
check("--json counts the terms", data.get("total") == total, data.get("total"))

# 5. A word that the transpiler stops honouring is caught, not printed.
saved = tool.STATEMENTS
tool.STATEMENTS = saved + [("كلمة_مش_موجودة", "nothing", "اطبع 1", "xyz_مش_موجود")]
try:
    broken = tool.verify_statements()
finally:
    tool.STATEMENTS = saved
check("a wrong row is reported", len(broken) == 1, broken)

# 6. --out writes the page where it is told to.
import tempfile  # noqa: E402

target = Path(tempfile.mkdtemp(prefix="aplglossary")) / "docs" / "المصطلحات.md"
result = run_tool("--out", str(target))
check("--out writes the file", target.is_file() and result.returncode == 0, result.stdout + result.stderr)
check("the written file is the same page", target.read_text(encoding="utf-8").startswith("# المصطلحات"),
      target.read_text(encoding="utf-8")[:80] if target.is_file() else "missing")

# 7. صفحة لكل كلمة: الأداة بتكتب فهرس وصفحة لكل مصطلح، والفهرس بيوصل لكل
#    الصفحات، وسكريبت الفهرس نفسه بيتشغّل في node فالبحث بيتمدّد على الصفحة
#    الحقيقية مش على نص بنقارنه.
WORDS_TOOL = ROOT / "tools" / "build_word_pages.py"
pages_dir = Path(tempfile.mkdtemp(prefix="aplwords")) / "word"
result = subprocess.run([sys.executable, str(WORDS_TOOL), "--out", str(pages_dir)],
                        capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=300)
check("صفحات الكلمات بتتبني",
      result.returncode == 0 and (pages_dir / "index.html").is_file(),
      result.stdout + result.stderr)
written = sorted(pages_dir.glob("*.html"))
check("صفحة لكل مصطلح زيادة الفهرس", len(written) == total + 1, len(written))

index_text = (pages_dir / "index.html").read_text(encoding="utf-8")
found = re.search(r"const WORDS = (\[.*?\]);", index_text, re.S)
linked = json.loads(found.group(1)) if found else []
check("الفهرس فيه كل المصطلحات", len(linked) == total, len(linked))
check("كل رابط في الفهرس له ملف",
      bool(linked) and all((pages_dir / row["u"]).is_file() for row in linked),
      [row["u"] for row in linked if not (pages_dir / row["u"]).is_file()][:5])

sample = pages_dir / "اطبع.html"
sample_text = sample.read_text(encoding="utf-8") if sample.is_file() else ""
check("صفحة الكلمة فيها مقابلها في بايثون", "print" in sample_text, sample_text[:300])
check("صفحة الكلمة فيها المثال اللي بيتشغّل", "أهلاً" in sample_text and "اطبع" in sample_text,
      sample_text[:300])

harness = ROOT / "tests" / "word_pages_node.js"
if shutil.which("node") and harness.is_file():
    node = subprocess.run(["node", str(harness), str(pages_dir), "اطبع", "print", "كلمة-مش-موجودة"],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=180)
    answers = {}
    for line in node.stdout.splitlines():
        if line.startswith("{"):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            answers[row.get("q")] = row
    arabic = answers.get("اطبع", {}).get("top") or [{}]
    python = answers.get("print", {}).get("top") or [{}]
    check("بحث الفهرس بيلاقي الكلمة بالعربي", arabic[0].get("word") == "اطبع", node.stdout[:400] + node.stderr[:200])
    check("بحث الفهرس بيلاقيها بمقابلها في بايثون",
          any(item.get("word") == "اطبع" for item in python), node.stdout[:400])
    check("كلمة مش موجودة بترجع فاضي", answers.get("كلمة-مش-موجودة", {}).get("total") == 0,
          node.stdout[:400])
else:
    print("SKIP  فحص البحث في الفهرس (node مش موجود)")

print()
if FAILURES:
    print(f"{len(FAILURES)} فشل: " + ", ".join(FAILURES))
    sys.exit(1)
print("كل فحوص المصطلحات نجحت")
