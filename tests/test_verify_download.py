"""`عمار تحقق-تنزيل`: الملف اللي نزّلته هو اللي اتنشر، ولا لأ.

Usage:  python tests/test_verify_download.py
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import utf8_streams, clean_text  # noqa: E402

utf8_streams()

from core import verify_download  # noqa: E402

work = Path(tempfile.mkdtemp(prefix="apl-verify-"))
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name
          + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def run_cli(*args):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(work), timeout=180)


def sums_for(entries, path):
    path.write_text("".join(f"{digest}  {name}\n" for name, digest in entries.items()),
                    encoding="utf-8")
    return path


installer = work / "APL-Setup-1.2.3.exe"
installer.write_bytes(b"installer bytes\n" * 100)
digest = hashlib.sha256(installer.read_bytes()).hexdigest()
good_sums = sums_for({"APL-Setup-1.2.3.exe": digest,
                      "APL-1.2.3-macos-arm64.pkg": "b" * 64,
                      "APL-1.2.3-linux-amd64.deb": "c" * 64}, work / "SHA256SUMS.txt")

# --- المطابق -------------------------------------------------------------------
code, lines = verify_download.check(str(installer))
check("بصمة مطابقة: الكود صفر", code == 0, lines)
check("بصمة مطابقة: بيطبع إن الملف سليم", any("سليم" in line for line in lines), lines)
check("بصمة مطابقة: بيطبع البصمة نفسها", any(digest in line for line in lines), lines)

# --- المختلِف ------------------------------------------------------------------
bad = sums_for({"APL-Setup-1.2.3.exe": "0" * 64}, work / "bad.txt")
code, lines = verify_download.check(str(installer), str(bad))
check("بصمة مختلفة: الكود واحد", code == 1, lines)
check("بصمة مختلفة: بيقول مش مطابقة", any("مش مطابقة" in line for line in lines), lines)
check("بصمة مختلفة: بيوري المتوقع والموجود",
      any("0" * 64 in line for line in lines) and any(digest in line for line in lines), lines)

# --- مش في القائمة --------------------------------------------------------------
other = sums_for({"APL-1.2.3-linux-amd64.deb": "c" * 64}, work / "other.txt")
code, lines = verify_download.check(str(installer), str(other))
check("ملف مش في القائمة: الكود واحد", code == 1, lines)
check("ملف مش في القائمة: بيقول كده وبيوري اللي في القائمة",
      any("مش في" in line for line in lines)
      and any("linux-amd64.deb" in line for line in lines), lines)

# --- حالات الملفات --------------------------------------------------------------
code, lines = verify_download.check(str(work / "مفيش.exe"))
check("ملف مش موجود: الكود واحد وبيقول المسار",
      code == 1 and any("مفيش ملف في" in line for line in lines), lines)

alone = work / "لوحده"
alone.mkdir()
solo = alone / "APL-Setup-1.2.3.exe"
solo.write_bytes(b"x")
code, lines = verify_download.check(str(solo))
check("من غير ملف بصمات: الكود واحد وبيقول إزاي تجيبه",
      code == 1 and any("SHA256SUMS.txt" in line for line in lines)
      and any("--بصمات" in line for line in lines), lines)

code, lines = verify_download.check(str(installer), str(good_sums))
check("--بصمات من مكان تاني: بيشتغل", code == 0, lines)

empty = work / "empty.txt"
empty.write_text("", encoding="utf-8")
code, lines = verify_download.check(str(installer), str(empty))
check("بصمات فاضية: الكود واحد", code == 1 and any("مفيش بصمات مفهومة" in line for line in lines),
      lines)

upper = sums_for({"APL-Setup-1.2.3.exe": digest.upper()}, work / "upper.txt")
code, lines = verify_download.check(str(installer), str(upper))
check("بصمة بحروف كبيرة: بتتقبل", code == 0, lines)

binary = work / "binary.txt"
binary.write_text(f"{digest} *APL-Setup-1.2.3.exe\n", encoding="utf-8")
code, lines = verify_download.check(str(installer), str(binary))
check("علامة * بتاعة الوضع الثنائي: بتتقبل", code == 0, lines)

commented = work / "comments.txt"
commented.write_text(f"# بصمات الإصدار\n{digest}  APL-Setup-1.2.3.exe\n", encoding="utf-8")
code, lines = verify_download.check(str(installer), str(commented))
check("سطر تعليق في ملف البصمات: بيتخطى", code == 0, lines)

# --- الأمر ---------------------------------------------------------------------
result = run_cli("تحقق-تنزيل", str(installer))
check("أمر: بيطبع سليم وبيرجع صفر",
      result.returncode == 0 and "سليم" in clean_text(result.stdout),
      result.stdout + result.stderr)

result = run_cli("تحقق-تنزيل", str(installer), "--بصمات", str(bad))
check("أمر: بصمة غلط بترجع بكود فشل",
      result.returncode == 1 and "مش مطابقة" in clean_text(result.stderr),
      result.stdout + result.stderr)

result = run_cli("تحقق-تنزيل")
check("أمر: من غير ملف بيرجع بكود 2", result.returncode == 2, result.stdout + result.stderr)

result = run_cli("مساعدة")
check("مساعدة: فيها سطر تحقق-تنزيل", "عمار تحقق-تنزيل" in clean_text(result.stdout),
      clean_text(result.stdout)[:900])

# --- التوثيق والمثبّت -----------------------------------------------------------
readme = (ROOT / "README.md").read_text(encoding="utf-8")
check("README: بيشاور على الأمر", "عمار تحقق-تنزيل" in readme, "مفيش سطر في README")
check("README: مابقاش بيطلب مقارنة بصمة بالإيد",
      "Get-FileHash" not in readme and "shasum -a 256" not in readme, "لسه فيه أوامر يدوية")

iss = (ROOT / "packaging" / "apl.iss").read_text(encoding="utf-8")
check("المثبّت: صفحة الترحيب بتقول إن المثبّت مش موقّع", "مش موقّع" in iss, iss[:1200])
check("المثبّت: وصفحة الترحيب بتشاور على تحقق-تنزيل", "تحقق-تنزيل" in iss, iss[:1200])

source = Path(verify_download.__file__).read_text(encoding="utf-8")
check("كود: مفيش شبكة",
      not any(word in source for word in ("socket", "urllib", "http", "requests")),
      "verify_download.py بستخدم حاجة شبكة")

print()
if FAILURES:
    print(f"FAILED ({len(FAILURES)}): " + "، ".join(FAILURES))
    raise SystemExit(1)
print("كل الفحوص نجحت")
