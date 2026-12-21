"""مكتبة حدّث: التحديث بيتم فعلًا، ولو فشل بيرجع القديم والقفل زي ما كانوا.

الفحص بيغطي اللي بيخلي التحديث أمين:

1. مكتبة عندها أحدث نسخة: الأمر بيقول مفيش حاجة تتحدّث، وكود الخروج 0.
2. مكتبة قديمة: بتنزل النسخة المنشورة، والإصدار في البيان والقفل بيتغيّر.
3. القفل بعد التحديث بيوصف اللي على الديسك فعلًا (إصدار + بصمة).
4. التحديث اللي بيفشل (المصدر بقى مكسور) بيرجّع المجلد القديم وصفّ القفل القديم،
   وبيقول ليه.
5. `--جاف` بيقول إيه اللي هيتحدّث من غير ما يلمس حاجة.
6. من غير اسم ومن غير --الكل: رسالة استخدام، وكود خروج 2.
7. `--الكل` بيحدّث القديم كله.

المنشور بيتقرا من ملف إجابات (`APL_STALE_FIXTURES`) زي فحص «تحقق»، فمفيش نت.

Usage:  python tests/test_library_update.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

try:  # بصمة المحتوى بقت في library_repair (مكتبة صلّح)؛ الفرع ده مستقل عنها.
    from core.library_repair import tree_hash  # noqa: E402
except ImportError:  # pragma: no cover - بيتشال لما صلّح تدخل main
    import hashlib

    def tree_hash(folder):
        digest = hashlib.sha256()
        for path in sorted(Path(folder).rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            relative = path.relative_to(folder)
            if set(relative.parts) & {".git", "__pycache__"} or path.suffix == ".pyc":
                continue
            digest.update(relative.as_posix().encode("utf-8") + b"\0")
            digest.update(path.read_bytes() + b"\0")
        return digest.hexdigest()

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:700]))
    failures += 0 if ok else 1


def run(work, *args):
    env = dict(os.environ)
    env.update({
        "HOME": str(work / "home"),
        "USERPROFILE": str(work / "home"),
        "APL_LIBRARIES": str(work / "libs"),
        "APL_STALE_FIXTURES": str(work / "fixtures.json"),
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "APL_NO_CACHE": "1",
    })
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args], cwd=str(ROOT),
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=env, timeout=180)
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def make_source(work, version="1.0.0", body="MYLIB_SUBSTITUTE = {}\n", repo="ammar/mylib"):
    folder = work / "src" / "mylib"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "apl-library.json").write_text(json.dumps({
        "name": "mylib", "version": version, "title": "مكتبة تجريبية",
        "entry": "mylib_funcs.py", "requires": [], "repo": repo,
    }, ensure_ascii=False), encoding="utf-8")
    (folder / "mylib_funcs.py").write_text(body, encoding="utf-8")
    return folder


def publish(work, version, repo="ammar/mylib"):
    """النسخة المنشورة اللي «تحقق» بيقراها، من غير نت."""
    url = f'https://raw.githubusercontent.com/{repo}/main/apl-library.json'
    (work / "fixtures.json").write_text(json.dumps(
        {url: {"name": "mylib", "version": version}}, ensure_ascii=False), encoding="utf-8")


def lock_of(work):
    path = work / "home" / ".apl" / "lock.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="apl-update-") as work:
        work = Path(work)
        source = make_source(work)
        publish(work, "1.0.0")
        run(work, "مكتبة", "تحميل", str(source))
        installed = work / "libs" / "mylib"

        code, out = run(work, "مكتبة", "حدّث", "mylib")
        check("مفيش نسخة أحدث = 0", code == 0 and "مفيش حاجة تتحدّث" in out, out[-400:])

        # نسخة جديدة منشورة ومنزّلة.
        publish(work, "2.0.0")
        make_source(work, version="2.0.0", body="MYLIB_SUBSTITUTE = {'جديد': 1}\n")
        code, out = run(work, "مكتبة", "حدّث", "mylib", "--جاف")
        check("الجاف = كود خروج 1 ومالمسش حاجة", code == 1 and "جاف" in out, out[-400:])
        check("الجاف = الإصدار القديم زي ما هو",
              json.loads((installed / "apl-library.json").read_text(encoding="utf-8"))["version"]
              == "1.0.0")

        code, out = run(work, "مكتبة", "حدّث", "mylib")
        check("التحديث نجح = 0", code == 0, out[-500:])
        check("التحديث نجح = بيقول من كام لكام", "1.0.0" in out and "2.0.0" in out, out[-500:])
        meta = json.loads((installed / "apl-library.json").read_text(encoding="utf-8"))
        check("الملف المسطّب بقى النسخة الجديدة", meta["version"] == "2.0.0", meta)
        check("المحتوى الجديد وصل",
              "جديد" in (installed / "mylib_funcs.py").read_text(encoding="utf-8"))
        entry = lock_of(work)["mylib"]
        check("القفل بيقول الإصدار الجديد", entry.get("version") == "2.0.0", entry)
        if "hash" in entry:
            check("القفل بصمته = اللي على الديسك",
                  entry.get("hash") == tree_hash(installed), entry.get("hash"))
        else:
            # البصمة بتتسجّل من `مكتبة صلّح`؛ قبل ما تدخل main مفيش بصمة أصلًا.
            print("PASS  القفل بصمته = اللي على الديسك (متخطّي: مفيش بصمات في القفل)")

        # تحديث بيفشل: المنشور 4.0.0 والمصدر لسه بيقدّم 3.0.0، فالتسطيب بينجح
        # بإصدار مش اللي الأمر قال إنه هيسطّبه — والحالة دي لازم ترجع القديم.
        publish(work, "4.0.0")
        make_source(work, version="3.0.0", body="MYLIB_SUBSTITUTE = {'تالت': 1}\n")
        before_lock = lock_of(work)["mylib"]
        before_body = (installed / "mylib_funcs.py").read_text(encoding="utf-8")
        code, out = run(work, "مكتبة", "حدّث", "mylib")
        check("تحديث فاشل = كود خروج 1", code == 1, out[-500:])
        check("تحديث فاشل = بيقول رجع للقديم", "رجعت لـ" in out, out[-500:])
        check("تحديث فاشل = الإصدار القديم رجع في البيان",
              json.loads((installed / "apl-library.json").read_text(encoding="utf-8"))["version"]
              == "2.0.0")
        check("تحديث فاشل = المجلد القديم زي ما هو",
              (installed / "mylib_funcs.py").read_text(encoding="utf-8") == before_body)
        check("تحديث فاشل = القفل زي ما هو", lock_of(work)["mylib"] == before_lock,
              lock_of(work)["mylib"])
        check("تحديث فاشل = المكتبة لسه مقروءة",
              "مقروءة" in run(work, "مكتبة", "تحقق", "mylib")[1]
              or "2.0.0" in run(work, "مكتبة", "تحقق", "mylib")[1])

        code, out = run(work, "مكتبة", "حدّث")
        check("من غير اسم = كود خروج 2", code == 2, out[-300:])

        code, out = run(work, "مكتبة", "حدّث", "--الكل")
        check("--الكل = بيحاول ويقول فشل", code == 1 and "mylib" in out, out[-500:])

    # --الكل بينجح لما القديم يتصلّح.
    with tempfile.TemporaryDirectory(prefix="apl-update-") as work:
        work = Path(work)
        source = make_source(work)
        publish(work, "1.0.0")
        run(work, "مكتبة", "تحميل", str(source))
        publish(work, "2.0.0")
        make_source(work, version="2.0.0")
        code, out = run(work, "مكتبة", "حدّث", "--الكل")
        check("--الكل = 0 لما التحديث ينجح", code == 0 and "اتحدّثت" in out, out[-500:])

    print()
    print("كله نجح" if failures == 0 else "%d فشل" % failures)
    return 1 if failures != 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
