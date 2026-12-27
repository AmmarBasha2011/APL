#!/usr/bin/env python3
"""Per-release notes from the merged changes between two tags.

    python tools/release_notes.py TAG [PREVIOUS_TAG] > notes.md

Every merged change is one line, but the lines are grouped the way a reader
wants them: the features first (named, without the `feat(scope):` prefix), then
the fixes, then the library batches, then tooling and CI. Long groups sit behind
a <details> so the top of the page stays readable. The release workflow uses it.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = "AmmarBasha2011/APL"
FOOT = ("المثبّتات غير موقّعة: ويندوز SmartScreen يطلب Run anyway، وماك كليك يمين ثم Open. "
        "الإصدار تجريبي (Alpha) وأكيد فيه أخطاء. "
        "اتأكد من الملف بالبصمة في SHA256SUMS.txt اللي جنبه قبل ما تشغّله.")

PREFIX = re.compile(r"^(feat|fix|ci|chore|docs|perf|pipeline|refactor|test|build|style|deps)"
                    r"(\([^)]*\))?:\s*", re.I)
CATALOG = re.compile(r"^(catalog:|Add \d+ Arabized librar|Add .*librar)", re.I)
PR = re.compile(r"\(#(\d+)\)\s*$")
LEAD = re.compile(r"^([^:：]{1,24})[:：]\s*")
TOOLING = ("ci", "chore", "docs", "perf", "pipeline", "refactor", "test", "build", "style", "deps",
           "اختبارات")

# Older merged work in this repo was titled "Language: ...", "Tests: ...",
# "مكتبة: ..." and so on instead of a conventional-commit prefix. Those are the
# user-visible features, so they belong with the features and not in the tail.
FEATURE_LEADS = {
    "language", "tests", "test runner", "errors", "error", "types", "console",
    "explain", "download page", "library", "libraries", "safety", "coverage",
    "dap", "crash", "profiler", "bench", "debugger", "playground", "sandbox",
    "publish", "release", "notebook", "tutorials", "tutorial", "store", "studio",
    "lsp", "cli", "project", "examples", "packaging", "formatter", "imports",
    "search", "site", "page", "web", "installer",
    "إكمال", "مكتبة", "الميزة", "الصفحة المصدرة", "الرمل", "التوثيق", "الموقع",
    "المختبر", "الأمثلة", "اللغة",
    # نفس الأقسام دي مكتوبة بالعربي في كوميتات كتير: «لغة:»، «أخطاء:»، «أصناف:»،
    # «رسائل:». من غيرهم كانوا بينزلوا في «تغييرات تانية» بدل «الميزات».
    "لغة", "أخطاء", "أصناف", "رسائل",
}

# Feature numbers in this repo are written like "(#47)" or "(#24)" too, and
# they are not pull requests. Nothing user-facing was ever a PR below 100.
FEATURE_NUMBER_MAX = 100


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def previous_tag(tag):
    tags = [t for t in git("tag", "--sort=-v:refname").split() if t != tag]
    return tags[0] if tags else None


def changes(previous, head):
    rng = f"{previous}..{head}" if previous else head
    out = []
    for line in git("log", "--format=%s", rng).splitlines():
        line = line.strip()
        if line and not line.startswith("Merge"):
            out.append(line)
    return out


def lead_name(raw):
    """The leading label, without a number: "الميزة 29" is the "الميزة" label."""
    return re.sub(r"\s*\d+\s*$", "", raw.strip().lower())


def kind(subject):
    """Which group a merged change belongs to."""
    found = PREFIX.match(subject)
    if found:
        name = found.group(1).lower()
        if name == "feat":
            return "features"
        if name == "fix":
            return "fixes"
        if name in TOOLING:
            return "tooling"
    if CATALOG.match(subject):
        return "libraries"
    if re.match(r"^Add .*(workflow|scan)", subject, re.I):
        return "tooling"  # the template security workflows
    lead = LEAD.match(subject)
    if lead:
        name = lead_name(lead.group(1))
        if name in FEATURE_LEADS:
            return "features"
        if name in TOOLING:
            return "tooling"
    if subject.lower().startswith(("bump ", "dependabot")):
        return "tooling"
    return "other"


def title(subject):
    """The subject without its prefix and without the trailing reference."""
    text = PREFIX.sub("", PR.sub("", subject).strip())
    lead = LEAD.match(text)
    if lead and lead_name(lead.group(1)) in FEATURE_LEADS:
        text = text[lead.end():]
    return text.strip()


def line(subject):
    found = PR.search(subject)
    text = title(subject)
    if not found:
        return f"- {text}"
    number = int(found.group(1))
    if number <= FEATURE_NUMBER_MAX:
        # "(#24)" on an old feature commit is the feature's number, not a PR.
        return f"- {text} (ميزة {number})"
    return f"- {text} ([#{number}](https://github.com/{REPO}/pull/{number}))"


def counts(groups):
    return (f"**{len(groups['features'])} ميزة، {len(groups['fixes'])} إصلاح، "
            f"{len(groups['libraries'])} دفعة مكتبات، {len(groups['tooling'])} تغيير في "
            f"الأدوات والـCI، {len(groups['other'])} تغيير تاني.**")


def section(body, heading, items, collapsed=False):
    if not items:
        return
    body.append(f"### {heading}")
    body.append("")
    if collapsed:
        body.append(f"<details><summary>{len(items)} تغيير</summary>")
        body.append("")
    body.extend(items)
    if collapsed:
        body.append("")
        body.append("</details>")
    body.append("")


def render(tag, previous, lines):
    groups = {"features": [], "fixes": [], "libraries": [], "tooling": [], "other": []}
    seen = set()
    for subject in lines:
        text = line(subject)
        if text in seen:  # a rebased or cherry-picked commit lands twice
            continue
        seen.add(text)
        groups[kind(subject)].append(text)

    body = [f"## الجديد في {tag}", ""]
    if not lines:
        body.append("- تغييرات داخلية بس، مفيش جديد للمستخدم.")
        body.append("")
    else:
        body.append(counts(groups))
        body.append("")
        notes_dir = os.environ.get("APL_RELEASE_NOTES_DIR") or str(
            Path(__file__).resolve().parent.parent / "docs" / "releases")
        highlights = Path(notes_dir) / f"{tag}.md"
        if highlights.is_file():
            body.append("### أهم الجديد")
            body.append("")
            body.append(highlights.read_text(encoding="utf-8").strip())
            body.append("")
        section(body, "الميزات", groups["features"])
        section(body, "الإصلاحات", groups["fixes"])
        section(body, "المكتبات", groups["libraries"], collapsed=len(groups["libraries"]) > 8)
        section(body, "الأدوات والـCI", groups["tooling"], collapsed=len(groups["tooling"]) > 8)
        section(body, "تغييرات تانية", groups["other"], collapsed=len(groups["other"]) > 8)

    if previous:
        body.append(f"كل التغييرات: https://github.com/{REPO}/compare/{previous}...{tag}")
        body.append("")
    body.append(FOOT)
    return "\n".join(body) + "\n"


def main(argv):
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أي طباعة عربي
    # ويوقف الأداة (بناء alpha.27 وقف كده). نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if not argv:
        print(__doc__)
        return 2
    tag = argv[0]
    previous = argv[1] if len(argv) > 1 else previous_tag(tag)
    head = tag if subprocess.run(["git", "rev-parse", "-q", "--verify", tag], capture_output=True).returncode == 0 else "HEAD"
    sys.stdout.write(render(tag, previous, changes(previous, head)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
