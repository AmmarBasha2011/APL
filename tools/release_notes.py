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

# الملاحظات بتتنشر على GitHub باسم المشروع، والمشروع لغته عربية. كوميتات كتير
# عنوانها إنجليزي، فبتطلع إنجليزي وسط عربي. الترجمات دي بتتنفّذ وقت العرض بس:
# التصنيف والنسب والترتيب زي ما هما. اللي مش مترجم بيفضل زي ما هو.
TRANSLATIONS = {
    "import a library when its name is used, not every one at startup":
        "المكتبة بتتستورد لما اسمها يتستخدم، مش كل المكتبات عند البدء",
    "an index the registry can trust, so startup stops reading every package config twice":
        "فهرس يثق فيه الريجستري، فبدء التشغيل مابقاش يقرا إعدادات كل حزمة مرتين",
    "compare generated_at with the last merge that ADDED rows":
        "مقارنة `generated_at` بآخر دمج زوّد صفوف، مش بآخر دمج",
    "a dotted requirement keeps its full name, and pip decides which name is real":
        "المتطلب اللي فيه نقطة بيحتفظ باسمه الكامل، وpip هي اللي تحدد الاسم الحقيقي",
    "document two empty excepts CodeQL flagged":
        "توثيق `except` فاضيين CodeQL أشار ليهم",
    "drop an unused import, make the marker check a real error":
        "شيل import مش مستخدم، وفحص العلامة يبقى خطأ حقيقي",
    "drop two unused imports, document the empty except":
        "شيل import‑ين مش مستخدمين، وتوثيق الـ`except` الفاضي",
    "the refresher reads a pin line that carries a comment":
        "المحدّث بيقرا سطر التثبيت اللي عليه تعليق",
    "the pin decides which database is scanned":
        "التثبيت هو اللي بيحدد أنهي قاعدة بيانات بتتفحص",
    "stop the pinned database age from reddening main":
        "عمر قاعدة البيانات المثبتة مابقاش يحمّر main",
    "clear the two alerts tonight opened":
        "إقفال التنبيهين اللي فتحوا الليلة",
    "note why the failing-check print carries no secret (CodeQL 2752)":
        "توضيح ليه طباعة الفحص الفاشل مابتشيلش سر (CodeQL 2752)",
    "print a path, never the program's output":
        "اطبع مسار، ومتطبعش خرج البرنامج أبدًا",
    "build the child's environment instead of borrowing it":
        "بناء بيئة العملية الابنة بدل استعارتها",
    "stop feeding the CI environment to the program under test":
        "البرنامج اللي بيتفحص مابقاش ياخد بيئة الـCI",
    "drop a binding nothing reads":
        "شيل ربط مفيش حاجة بتقراه",
    "keep B101 out of tests/, with the reason in the file":
        "B101 برة tests/، والسبب مكتوب في الملف",
    "record the stale 85-100 in the perf workflow header as debt":
        "تسجيل الـ85–100 القديمة في هيدر workflow الأداء كدين",
    "the performance gate takes 57-96 minutes, and here is its margin":
        "بوابة الأداء بتاخد 57–96 دقيقة، وده هامشها",
    "stop running the mac tests on every push to main":
        "اختبارات الماك مابقتش تشتغل على كل دفع لـmain",
    "one catalog PR at a time, whatever the rows":
        "PR كتالوج واحد في المرة، مهما كان عدد الصفوف",
    "move the scanner to v0.36.0 (Trivy 0.70.0)":
        "ترقية الماسح لـv0.36.0 (Trivy 0.70.0)",
    "wait must read every check-run, not the first page":
        "الانتظار لازم يقرا كل check-run، مش أول صفحة",
    "a failed pull-request call prints the API answer and fails":
        "نداء الـPR الفاشل بيطبع رد الـAPI وبيفشل",
    "refuse to open a second PR for rows an open wave3 PR already carries":
        "رفض فتح PR تاني لصفوف موجودة أصلًا في PR موجة 3 مفتوح",
    "make a rejected push stop the merge opener instead of opening a stale PR":
        "الدفع المرفوض بيوقف فاتح الـPR بدل ما يفتح PR قديم",
    "a neutral or skipped check is not a failure in the merge wait":
        "الفحص المحايد أو المتخطى مش فشل في انتظار الدمج",
    "say which merge trigger is primary, with the firing counts":
        "توضيح أنهي trigger للدمج هو الأساسي، مع عدد مرات الاشتغال",
    "download the pinned release and check its sha256":
        "تنزيل الإصدار المثبت والتحقق من sha256 بتاعه",
    "create ~/w3 before writing the pending file":
        "إنشاء ~/w3 قبل كتابة ملف المعلّق",
    "read the count from its marker, and give the word refresh time":
        "قراية العدد من علامته، ومساحة وقت لتحديث الكلمات",
    "pin the actions in the two catalog merge workflows":
        "تثبيت الـactions في الـworkflowين بتوع دمج الكتالوج",
    "refresh the scheduled scan inventory":
        "تحديث جرد الفحص المجدول",
    "open the catalog merge on a clock, and regenerate the doc facts in the merge path":
        "فتح دمج الكتالوج على ميعاد، وتوليد حقائق التوثيق في مسار الدمج",
    "a merge that should have fired and did not fails on APL's scheduler":
        "الدمج اللي كان المفروض يشتغل وماشتغلش بيفشل على جدولة APL",
    "write down the scheduled security scans":
        "تسجيل الفحوص الأمنية المجدولة",
    "allow running this workflow on demand":
        "السماح بتشغيل الـworkflow ده عند الطلب",
    "the generated word tables are not secrets":
        "جداول الكلمات المولّدة مش أسرار",
    "v3 -> v4, pinned to the peeled commit":
        "من v3 لـv4، مثبتة على الكوميت المفكوك",
    "pin schema 6.1.11, and let patch-level database bumps through":
        "تثبيت schema 6.1.11، والسماح بترقيات قاعدة البيانات على مستوى الـpatch",
    "what a Python version move would take, and why it is not now":
        "اللي هيحتاجه نقل نسخة بايثون، وليه مش دلوقتي",
    "data: drop safetensors_dataset from pending merge (probe-crashed, row goes back to queued)":
        "بيانات: شيل safetensors_dataset من الدمج المعلّق (الـprobe وقع، والصف رجع للطابور)",
    "data: refresh library_word_scan to the merged catalog (8429)":
        "بيانات: تحديث library_word_scan على الكتالوج المدمج (8429)",
    "watch(catalog): 10 h and 16 h lines for a four-runs-a-day schedule, and log the 26 Dec late merge":
        "مراقبة الكتالوج: سطور 10س و16س لجدول أربع تشغيلات في اليوم، وتسجيل دمج 26 ديسمبر المتأخر",
    "watch(catalog): add the selftest workflow and script":
        "مراقبة الكتالوج: إضافة workflow وسكربت الفحص الذاتي",
    "watch(catalog): a red watch means a real defect, never a rehearsal":
        "مراقبة الكتالوج: المراقبة الحمرا معناها عيب حقيقي، مش بروفة",
    "watch(catalog): a merge is only late when rows are waiting":
        "مراقبة الكتالوج: الدمج بيتأخر بس لما يكون فيه صفوف مستنية",
    "pending_merge: refresh generated_at after verifying the catalog gap is exactly these 3 rows (gap 3, file 3)":
        "الدمج المعلّق: تحديث `generated_at` بعد التأكد إن فرق الكتالوج هو الـ3 صفوف دول بالظبط (فرق 3، ملف 3)",
    "pending_merge: add reclaim_python_sdk (row 1333)":
        "الدمج المعلّق: إضافة reclaim_python_sdk (صف 1333)",
    "pending_merge: add nex_face (row 1332)":
        "الدمج المعلّق: إضافة nex_face (صف 1332)",
    "pending_merge: add SCINApy (row 1331)":
        "الدمج المعلّق: إضافة SCINApy (صف 1331)",
    "pending_merge: drop the 6 mypy-boto3 stub rows (type stubs, undeclared runtime dependency)":
        "الدمج المعلّق: شيل الـ6 صفوف stubs بتاعة mypy-boto3 (type stubs، واعتماد وقت تشغيل مش معلن)",
    "pending_merge: drop types-boto3-athena (undeclared runtime dependency)":
        "الدمج المعلّق: شيل types-boto3-athena (اعتماد وقت تشغيل مش معلن)",
    "Restore setuptools_odoo: it was removed on a false positive (catalog 8425)":
        "إرجاع setuptools_odoo: اتشال على إنذار كاذب (كتالوج 8425)",
    "merger: retire the pyrefly exemption, it has no evidence left":
        "أداة الدمج: إلغاء استثناء pyrefly، مابقاش له دليل",
    "merger: name the non-gating checks instead of merging past them by hand":
        "أداة الدمج: تسمية الفحوص اللي مش حاكمة بدل الدمج اليدوي من فوقها",
    "refresh_library_words: retry a failed fetch in the same run":
        "تحديث كلمات المكتبات: إعادة محاولة الجلب الفاشل في نفس التشغيل",
    "refresh_library_words: checkpoint the read so a run resumes instead of starting over":
        "تحديث كلمات المكتبات: نقطة حفظ للقراية عشان التشغيل يكمّل بدل ما يبدأ من الأول",
    "runner: fork the pool for .apl mains":
        "المشغّل: عمل fork للـpool في برامج .apl اللي ليها main",
    "perf gate: interleave the arms and compare against the merge-base":
        "بوابة الأداء: تناوب الذراعين والمقارنة بالـmerge-base",
    "workflows: the lane opens catalog PRs, the workflows stay read-only":
        "الـworkflows: الـlane هو اللي بيفتح PRs الكتالوج، والـworkflows بتفضل للقراية بس",
    "opener: refuse a second catalog PR while one is open":
        "فاتح الـPR: رفض PR كتالوج تاني وواحد مفتوح",
    "merge opener: only refuse a stale file when it still has work in it":
        "فاتح الدمج: يرفض الملف القديم بس لما يكون فيه شغل لسه",
    "words: record the libraries that read with no words, and refuse a jump":
        "الكلمات: تسجيل المكتبات اللي بتتقرا من غير كلمات، ورفض القفزة",
    "words: read the funcs file the repo actually has, so 30 libraries stop reading as empty":
        "الكلمات: قراية ملف الدوال اللي المستودع فيه فعلًا، فـ30 مكتبة مابقتش تتقرا فاضية",
    "words: fail on a stale grammar and on a shrinking library read":
        "الكلمات: فشل على قواعد قديمة وعلى قراية مكتبة بتقل",
    "words: regenerate the library word map and make the refresh fail loudly":
        "الكلمات: توليد خريطة كلمات المكتبات تاني، والتحديث يفشل بصوت عالي",
    "catalog: PINS.md — كل حد أعلى في requires مسجّل في ملف واحد":
        "الكتالوج: PINS.md — كل حد أعلى في requires مسجّل في ملف واحد",
}

# العائلات المتكررة (دفعات المكتبات وصفوف الكتالوج) مش قاموس: نمط بيتحوّل لعربي
# وبياخد أرقامه زي ما هي.
def arabic_number(count, one, two, few, many):
    """صيغة العدد: ١ و٢ بالكلام، و٣–١٠ جمع، و١١+ مفرد منصوب. الرقم نفسه بيفضل رقم."""
    number = int(count)
    if number == 1:
        return one
    if number == 2:
        return two
    if 3 <= number <= 10:
        return "%d %s" % (number, few)
    return "%d %s" % (number, many)


def library_count(count):
    """«مكتبة واحدة معرّبة»، «مكتبتين معرّبتين»، «3 مكتبات معرّبة»، «22 مكتبة معرّبة»."""
    return arabic_number(count, "مكتبة واحدة معرّبة", "مكتبتين معرّبتين",
                         "مكتبات معرّبة", "مكتبة معرّبة")


def published_count(count):
    return arabic_number(count, "مكتبة واحدة منشورة", "مكتبتين منشورتين",
                         "مكتبات منشورة", "مكتبة منشورة")


def row_count(count):
    return arabic_number(count, "صف واحد", "صفّين", "صفوف", "صف")


TRANSLATION_PATTERNS = (
    (re.compile(r"^Add (\d+) Arabized librar(?:y|ies), wave (\d+) \(catalog (\d+)\)$"),
     lambda found: "إضافة %s، موجة %s (كتالوج %s)" % (
         library_count(found.group(1)), found.group(2), found.group(3))),
    (re.compile(r"^data: add (\d+) published librar(?:y|ies) \(([\d,]+) -> ([\d,]+)\)$"),
     lambda found: "بيانات: إضافة %s (%s ← %s)" % (
         published_count(found.group(1)), found.group(2), found.group(3))),
    (re.compile(r"^data: add (\S+) \(([\d,]+) -> ([\d,]+)\)$"),
     lambda found: "بيانات: إضافة %s (%s ← %s)" % (
         found.group(1), found.group(2), found.group(3))),
    (re.compile(r"^data: pending merge rows \((\d+)\) refreshed by the flip$"),
     lambda found: "بيانات: تحديث الدمج المعلّق (%s)" % row_count(found.group(1))),
    (re.compile(r"^merge closed: (\d+) row(?:s|\(s\))? verified in the catalog, (\d+) kept for the next line$"),
     lambda found: "دمج مقفول: الكتالوج اتأكد فيه %s؛ المحجوز للسطر اللي بعده: %s" % (
         row_count(found.group(1)), row_count(found.group(2)))),
    (re.compile(r"^merge closed: (\d+) row(?:s|\(s\))? verified in the catalog, pending list emptied$"),
     lambda found: "دمج مقفول: الكتالوج اتأكد فيه %s، وقايمة المعلّق اتفرّغت" % row_count(found.group(1))),
    (re.compile(r"^Remove (\d+) rows that do not import on the catalog's Python \(catalog (\d+)\)$"),
     lambda found: "شيل %s من الكتالوج — مش بتستورد على بايثون الكتالوج (كتالوج %s)" % (
         row_count(found.group(1)), found.group(2))),
    (re.compile(r"^Remove (\d+) type-stub rows from the catalog \(catalog (\d+)\)$"),
     lambda found: "شيل %s type-stub من الكتالوج (كتالوج %s)" % (
         row_count(found.group(1)), found.group(2))),
    (re.compile(r"^Remove (\d+) rows that import an undeclared distribution \(catalog (\d+)\)$"),
     lambda found: "شيل %s من الكتالوج — بتستورد توزيعة مش معلنة (كتالوج %s)" % (
         row_count(found.group(1)), found.group(2))),
)


def translated(text):
    """العنوان بالعربي لو ليه ترجمة، وإلا زي ما هو."""
    for pattern, replacement in TRANSLATION_PATTERNS:
        found = pattern.match(text)
        if found:
            return replacement(found)
    return TRANSLATIONS.get(text, text)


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
    return translated(text.strip())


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
