#!/usr/bin/env python3
"""Per-release notes from the merged changes between two tags.

    python tools/release_notes.py TAG [PREVIOUS_TAG] > notes.md

Each line is a merged pull request title ("... (#123)"), so the notes say what
changed in this release and nothing else. The release workflow uses it.
"""
import re
import subprocess
import sys

REPO = "AmmarBasha2011/APL"
FOOT = ("المثبّتات غير موقّعة: ويندوز SmartScreen يطلب Run anyway، وماك كليك يمين ثم Open. "
        "الإصدار تجريبي (Alpha) وأكيد فيه أخطاء. "
        "اتأكد من الملف بالبصمة في SHA256SUMS.txt اللي جنبه قبل ما تشغّله.")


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


def render(tag, previous, lines):
    pr = re.compile(r"\(#(\d+)\)\s*$")
    body = [f"## الجديد في {tag}", ""]
    if not lines:
        body.append("- تغييرات داخلية بس، مفيش جديد للمستخدم.")
    for line in lines:
        found = pr.search(line)
        if found:
            title = pr.sub("", line).strip()
            body.append(f"- {title} ([#{found.group(1)}](https://github.com/{REPO}/pull/{found.group(1)}))")
        else:
            body.append(f"- {line}")
    body.append("")
    if previous:
        body.append(f"كل التغييرات: https://github.com/{REPO}/compare/{previous}...{tag}")
        body.append("")
    body.append(FOOT)
    return "\n".join(body) + "\n"


def main(argv):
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
