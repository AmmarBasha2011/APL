"""قاعدة CLAIMS.md: مفيش مسار بيتركّب من اسم جاي من بره — كفحص ثابت.

الفحص ده بيمسك الشكل اللي Bearer وقف عليه خمس مرات في ثيمة المكتبات، قبل ما
يوصل الـCI: اسم جايب من بيان مكتبة بيتحوّل لمسار ملف.

الفحص الثابت اللي محدش شافه بيحمرّ مش فحص. عشان كده الفحص هنا بيثبت الحاجتين:

1. المستودع نضيف دلوقتي.
2. لو حطّينا مخالفة في نسخة مؤقتة، الفحص بيحمرّ ويسمّي الملف والسطر.
3. الوحدة اللي في القايمة ومش موجودة بتفشل الفحص، فالقايمة مابتعفّنش.

Usage:  python tests/test_claims_path_rule.py
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from tools import check_claims  # noqa: E402

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:700]))
    failures += 0 if ok else 1


def run(root):
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "check_claims.py"),
                           "--root", str(root)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=str(ROOT))
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def plant(root, relative, line):
    """يحط سطر مخالف في نسخة من الوحدة."""
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(path.read_text(encoding="utf-8") + "\n" + line + "\n", encoding="utf-8")


def main() -> int:
    problems, missing = check_claims.scan(ROOT)
    check("الوحدات اللي القاعدة بتحكمها كلها موجودة", not missing, "، ".join(missing))
    check("المستودع نضيف من المسارات المركّبة", not problems,
          "\n".join(f"{label}:{number}: {line}" for label, number, line in problems))
    check("القاعدة بتحكم خمس وحدات على الأقل", len(check_claims.MODULES) >= 5,
          check_claims.MODULES)

    # مخالفة مزروعة: لازم الفحص يمسكها.
    with tempfile.TemporaryDirectory(prefix="apl-claims-") as work:
        copy = Path(work)
        for relative in check_claims.MODULES:
            source = ROOT / relative
            if source.is_file():
                target = copy / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
        code, out = run(copy)
        check("نسخة نضيفة = 0", code == 0, out[-400:])

        plant(copy, check_claims.MODULES[0], "    target = home / name")
        code, out = run(copy)
        check("مخالفة مزروعة = 1", code == 1, out[-400:])
        check("الفحص بيسمّي الملف والسطر", check_claims.MODULES[0] in out, out[-400:])
        check("الفحص بيوري السطر نفسه", "home / name" in out, out[-400:])

        # الاستثناء المكتوب في نفس السطر مسموح.
        plant(copy, check_claims.MODULES[1], "    other = base / name  # claims-ok: مطابق فوق")
        code, out = run(copy)
        check("claims-ok بيسمح بالسبب المكتوب", code == 1 and check_claims.MODULES[1] not in out,
              out[-400:])

    # وحدة ناقصة: القايمة مابتعفّنش.
    with tempfile.TemporaryDirectory(prefix="apl-claims-") as work:
        code, out = run(Path(work))
        check("وحدة ناقصة = 1", code == 1, out[-400:])
        check("بيقول أنهي وحدة ناقصة", "مش موجودة" in out, out[-400:])

    print()
    print("كله نجح" if failures == 0 else "%d فشل" % failures)
    return 1 if failures != 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
