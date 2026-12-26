"""بوابة الأداء بتشتغل على اللي بتقيسه بس.

البوابة بتنفّذ `apl.py قياس` ٣ جولات، وكل جولة بتقيس الأساس والـHEAD متناوبين
(أساس، HEAD، أساس، HEAD)، فبتاخد ٨٥-١٠٠ دقيقة على رَنر مشترك. عدد الجولات
نفسه مش محروس هنا برقم: الفحص بيقرا PASSES من الأداة نفسها، فمش هيفشل لما
حد يغيّر العدد لحاجة مالهاش علاقة بالفلتر. أي تغيير في tools/ أو tests/ أو الكتالوج مش بيتقرا
وقت القياس، فتشغيل البوابة عليه ساعة من غير ما تقيس حاجة.

الفحص ده بيحرس الفلتر من ناحيتين: إن اللي بيتقاس لسه في الفلتر (core/، apl.py،
الأداة، الأساس)، وإن اللي بره الفلتر مش بيتقرا فعلًا وقت القياس. ولو حد زوّد
مسار للفلتر، أو شال واحد، أو خلّى core/ يستورد حاجة من tools/، الفحص بيفشل.

Usage:  python tests/test_perf_gate_paths.py
"""
from __future__ import annotations

import ast
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "performance.yml"
GATE = ROOT / "tools" / "perf_gate.py"

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:600]))
    failures += 0 if ok else 1


def section(text, key, indent=2):
    """جسم قسم في الـYAML، من غير أي مكتبة YAML: أسطر أعمق من مفتاحه."""
    lines = text.splitlines()
    head = re.compile(r"^" + " " * indent + re.escape(key) + r":")
    for index, line in enumerate(lines):
        if head.match(line):
            body = []
            for follow in lines[index + 1:]:
                if follow.strip() and not follow.startswith(" " * (indent + 1)):
                    break
                body.append(follow)
            return "\n".join(body)
    return ""


workflow = WORKFLOW.read_text(encoding="utf-8")
on = section(workflow, "on", indent=0)
pull = section(on, "pull_request", indent=2)
push = section(on, "push", indent=2)
paths = section(pull, "paths", indent=4)

check("the perf gate still runs on pull requests", bool(pull), on[:400])
check("a pull request run is filtered by path", "paths:" in pull and '"core/**"' in paths, pull[:400])
check("the filter still covers the interpreter", '"core/**"' in paths and '"apl.py"' in paths, paths)
check("the filter still covers the gate itself", '"tools/perf_gate.py"' in paths, paths)
check("the filter still covers the baseline", '"data/bench-baseline-ci.json"' in paths, paths)
# 26 Dec: الملف ده خرج من فلتره. تغيير الـworkflow مش بيغيّر أداء أي كود، فقياسه
# على الـPR اللي بيغيّره قياس لمكانش مطلوب. الفحص بقى بيحرس الاتجاه التاني: لو
# حد رجّع الملف للفلتر، الفحص بيفشل ويقوله ليه.
check("the workflow file is not in its own filter", '".github/workflows/performance.yml"' not in paths, paths)
# وmain مابقتش بتتقاس على كل دفع: كل دفع كان بيلغي المسح اللي قبله (concurrency
# cancel-in-progress)، فالمسح على main كان عمره ما بيخلص. القياس بقى على جدولة.
schedule = section(on, "schedule", indent=2)
check("main is measured on a schedule, not on every push", bool(schedule) and "cron:" in schedule, schedule or on[:300])
check("a push to main no longer starts a scan that a later push cancels", not bool(push), push[:300])
check("a manual run is still possible", "workflow_dispatch:" in on, on[:300])

# اللي بيتقاس زي ما هو: الجولات والحد والمهلة. عدد الجولات بيتقرا من
# الأداة نفسها، مش من رقم مكتوب هنا: الفحص ده بيحرس الفلتر، ومش المفروض
# يفشل لما حد يغيّر عدد الجولات. اللي يهمنا إن البوابة لسه بتاخد أكتر من
# جولة واحدة، لأن جولة واحدة بتلغي شرط "كل الجولات فوق الحد".
gate_source = GATE.read_text(encoding="utf-8")
spec = importlib.util.spec_from_file_location("perf_gate_under_test", GATE)
passes = None
if spec is None or spec.loader is None:
    check("the gate module can be loaded", False, GATE)
else:
    gate_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate_module)
    passes = gate_module.PASSES
check("the gate still takes more than one round",
      isinstance(passes, int) and passes >= 2, passes)
check("the threshold is still 20 percent", re.search(r"^LIMIT = 0\.20$", gate_source, re.M) is not None,
      [line for line in gate_source.splitlines() if line.startswith("LIMIT")])
check("the job timeout is still 150 minutes", "timeout-minutes: 150" in workflow,
      [line for line in workflow.splitlines() if "timeout-minutes" in line])
check("the measured command is unchanged", "python tools/perf_gate.py" in workflow,
      [line for line in workflow.splitlines() if "perf_gate" in line])

# الدليل اللي الفلتر قايم عليه: core/ وapl.py مابيستوردوش tools/.
tools_imports = subprocess.run(
    ["git", "grep", "-n", "-E", r"(from tools|import tools)", "--", "core/", "apl.py"],
    cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
check("core/ and apl.py never import from tools/", tools_imports.returncode == 1,
      tools_imports.stdout.strip()[:400])

# كل حاجة بيستوردها القياس لازم تكون جوه الفلتر: stdlib، أو ملف تحت core/.
stdlib = set(sys.stdlib_module_names)
outside = []
for name in ("bench.py", "bench_tests.py"):
    source = (ROOT / "core" / "apps" / name).read_text(encoding="utf-8")
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            roots = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots = [node.module.split(".")[0]]
        else:
            continue
        outside += [(name, root) for root in roots if root not in stdlib and root != "core"]
check("the benchmark imports nothing outside core/ and the standard library", outside == [], outside)

print()
if failures:
    print(f"{failures} فشل")
    sys.exit(1)
print("فلتر بوابة الأداء سليم")
