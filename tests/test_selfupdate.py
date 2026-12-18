"""عمار تحديث: فحص الإصدار، اختيار ملف التثبيت، والتنزيل بالبصمة.

كل الاختبارات بتشتغل من غير نت: قائمة الإصدارات بتيجي من ملف محلي
(APL_UPDATE_API=file://...) والملفات من نفس المجلد.

Usage:  python tests/test_selfupdate.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
sys.path.insert(0, str(ROOT))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core import selfupdate as su  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


# ---------- وحدات صافية ----------
check("platform_key: ويندوز", su.platform_key("Windows", "AMD64") == "windows")
check("platform_key: ماك أبل", su.platform_key("Darwin", "arm64") == "macos-arm64")
check("platform_key: ماك إنتل", su.platform_key("Darwin", "x86_64") == "macos-intel")
check("platform_key: لينكس", su.platform_key("Linux", "x86_64") == "linux")

assets = [{"name": "APL-linux.deb", "browser_download_url": "file:///x.deb", "size": 1},
          {"name": "APL-windows.msi", "browser_download_url": "file:///x.msi", "size": 1},
          {"name": "APL-macos.pkg", "browser_download_url": "file:///x.pkg", "size": 1},
          {"name": "APL-linux.deb.sha256", "browser_download_url": "file:///x.sha", "size": 1},
          {"name": "SHA256SUMS.txt", "browser_download_url": "file:///x.txt", "size": 1}]
check("pick_asset: لينكس بياخد deb", (su.pick_asset(assets, "linux") or {}).get("name") == "APL-linux.deb")
check("pick_asset: ويندوز بياخد msi", (su.pick_asset(assets, "windows") or {}).get("name") == "APL-windows.msi")
check("pick_asset: ماك بياخد pkg", (su.pick_asset(assets, "macos-arm64") or {}).get("name") == "APL-macos.pkg")

# الإصدار بينزل فيه ملف لكل معمارية، وترتيبه في قائمة الأصول مش مضمون.
# اللي بياخد أول .pkg بياخد نسخة مش بتاعة جهازه: ماك إنتل نزّل arm64 فعلاً
# في بناء alpha.28، والاختبار ده هو اللي وقّف الإصدار.
both_macs = [{"name": "APL-1.0.0-alpha.28-macos-arm64.pkg",
              "browser_download_url": "file:///a.pkg", "size": 1},
             {"name": "APL-1.0.0-alpha.28-macos-intel.pkg",
              "browser_download_url": "file:///i.pkg", "size": 1}]
check("pick_asset: ماك أبل بياخد ملف arm64",
      (su.pick_asset(both_macs, "macos-arm64") or {}).get("name", "").endswith("macos-arm64.pkg"))
check("pick_asset: ماك إنتل بياخد ملف intel",
      (su.pick_asset(both_macs, "macos-intel") or {}).get("name", "").endswith("macos-intel.pkg"))
check("pick_asset: الترتيب في القائمة مش بيفرق",
      (su.pick_asset(both_macs[::-1], "macos-intel") or {}).get("name", "").endswith("macos-intel.pkg"))
check("pick_asset: إصدار فيه arm64 بس = مفيش ملف لماك إنتل",
      su.pick_asset(both_macs[:1], "macos-intel") is None)
check("pick_asset: ملف ماك عام (قديم) للاتنين",
      (su.pick_asset([{"name": "APL-1.0.0-alpha.20-macos.pkg",
                       "browser_download_url": "file:///m.pkg", "size": 1}],
                     "macos-intel") or {}).get("name") == "APL-1.0.0-alpha.20-macos.pkg")
check("pick_asset: مفيش ملف للنظام", su.pick_asset([assets[0]], "windows") is None)
check("pick_asset: قائمة فاضية", su.pick_asset([], "linux") is None)

releases = [("v1.0.0-alpha.18", "a18", "", True), ("v1.0.0-alpha.20", "a20", "", True),
            ("v1.0.0-alpha.19", "a19", "", True)]
check("newest بيختار الأعلى رقم", su.newest(releases)[0] == "v1.0.0-alpha.20")
check("status: أحدث إصدار", su.status(releases, "v1.0.0-alpha.20")[0] == "latest")
check("status: قديم", su.status(releases, "v1.0.0-alpha.18")[0] == "older")
check("status: مش معروف", su.status(releases, "")[0] == "unknown")
check("find_release", (su.find_release(releases, "v1.0.0-alpha.19") or [""])[0] == "v1.0.0-alpha.19")

# ---------- ترتيب الإصدارات ----------
# الأرقام كأرقام: alpha.10 بعد alpha.9، مش قبله زي المقارنة النصية.
key = su._updater().version_key
check("alpha.10 أحدث من alpha.9", key("v1.0.0-alpha.10") > key("v1.0.0-alpha.9"))
check("الإصدار النهائي أحدث من alpha", key("v1.0.0") > key("v1.0.0-alpha.20"))
check("rc أحدث من beta", key("v1.0.0-rc.1") > key("v1.0.0-beta.9"))
check("beta أحدث من alpha", key("v1.0.0-beta.1") > key("v1.0.0-alpha.99"))
check("النهائي أحدث من rc", key("v1.0.0") > key("v1.0.0-rc.2"))
check("نفس الوسم = نفس المفتاح", key("v1.0.0-alpha.20") == key("1.0.0-alpha.20"))
mixed = [("v1.0.0-alpha.9", "a9", "", True), ("v1.0.0-alpha.10", "a10", "", True),
         ("v1.0.0-rc.1", "rc1", "", True), ("v1.0.0", "final", "", False)]
check("newest بترتيب semver", su.newest(mixed)[0] == "v1.0.0")
check("اللي على النهائي مش محتاج تحديث", su.status(mixed, "v1.0.0")[0] == "latest")
check("اللي على rc محتاج تحديث", su.status(mixed, "v1.0.0-rc.1")[0] == "older")
# نسخة الكود (1.13) مش وسم إصدار: بتتعامل كإصدار نهائي بأرقامها، فمش بتنزل نفسها.
check("نسخة الكود مش أقدم من الإصدارات", key("1.13") > key("v1.0.0-alpha.20"))

sums = "abc" + "0" * 61 + "  APL-linux.deb\n" + "d" * 64 + " *APL-windows.msi\n"
parsed = su.checksums([{"name": "SHA256SUMS.txt", "browser_download_url": "file:///s"}],
                      loader=lambda url: sums.encode())
check("checksums بتقرا السطور", parsed.get("APL-linux.deb") == "abc" + "0" * 61, parsed)
check("checksums بتشيل النجمة", parsed.get("APL-windows.msi") == "d" * 64, parsed)
check("checksums من غير ملف", su.checksums(assets, loader=lambda url: b"") == {})
check("run_instructions لينكس deb", "dpkg -i" in su.run_instructions("/tmp/a.deb", "linux"))
check("run_instructions ويندوز", "شغّل الملف" in su.run_instructions("C:/a.msi", "windows"))

# ---------- من الطرفية، بقائمة إصدارات محلية ----------
work = Path(tempfile.mkdtemp(prefix="apl-selfupdate-"))
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}


def make_release(tag, assets, body="- تحسين السرعة\n- إصلاح خطأ"):
    for name, content in assets.items():
        (work / name).write_bytes(content)
    sums = "".join("%s  %s\n" % (su.sha256_of(work / name), name)
                   for name, _ in assets.items() if not name.endswith(".txt"))
    (work / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")
    assets = {**assets, "SHA256SUMS.txt": sums.encode()}
    rows = [{"tag_name": tag, "name": tag, "prerelease": True, "draft": False, "body": body,
             "assets": [{"name": name, "browser_download_url": (work / name).as_uri(),
                         "size": len(content)} for name, content in assets.items()]},
            {"tag_name": "v1.0.0-alpha.1", "name": "قديم", "prerelease": True, "draft": False,
             "body": "- أول إصدار",
             "assets": [{"name": "APL-linux.deb", "browser_download_url": (work / "APL-linux.deb").as_uri(),
                         "size": 9}]}]
    path = work / "releases.json"
    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return path


def run_cli(*args):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(work), timeout=120)


# كل الأنظمة ليها ملف في الإصدار التجريبي، والاختبار بيتوقّع اللي بتاع جهازه:
# قبل كده كان بيفترض لينكس، فكان بيفشل على ماك وويندوز.
PLATFORM = su.platform_key()
ASSET = {"linux": "APL-linux.deb", "windows": "APL-windows.msi",
         "macos-arm64": "APL-macos-arm64.pkg", "macos-intel": "APL-macos-intel.pkg"}[PLATFORM]
ALL_ASSETS = {name: b"APL-BINARY" for name in
              ("APL-linux.deb", "APL-windows.msi", "APL-macos-arm64.pkg", "APL-macos-intel.pkg")}
api = make_release("v1.0.0-alpha.99", dict(ALL_ASSETS))
env["APL_UPDATE_API"] = api.as_uri()

done = run_cli("تحديث")
text = clean(done.stdout)
check("بيقول آخر إصدار إيه", "v1.0.0-alpha.99" in text, text)
check("بيوري الجديد", "تحسين السرعة" in text, text)
check("بيقول إزاي ينزّل", "--نزّل" in text, text)

done = run_cli("تحديث", "--تحقق")
check("--تحقق بيرجع 3 لما فيه أحدث", done.returncode == 3, done.returncode)

out = work / "تنزيل"
done = run_cli("تحديث", "--نزّل", "--خرج", str(out))
text = clean(done.stdout)
check("--نزّل بيرجع 0", done.returncode == 0, text + done.stderr)
check("الملف اتنزّل", (out / ASSET).is_file(), list(out.iterdir()) if out.exists() else "")
check("البصمة اتأكدت", "البصمة مطابقة" in text, text)
check("بيقول تشغّل الملف إزاي", ASSET in text or "dpkg" in text or "تثبيت" in text, text)

# بصمة غلط: الملف لازم يتمسح
(out / ASSET).unlink()
(work / ASSET).write_bytes(b"TAMPERED!!")
bad = work / "bad.json"
rows = json.loads(api.read_text(encoding="utf-8"))
bad.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
env["APL_UPDATE_API"] = bad.as_uri()
done = run_cli("تحديث", "--نزّل", "--خرج", str(out))
text = clean(done.stdout)
check("بصمة غلط = فشل", done.returncode == 2, text + done.stderr)
check("بصمة غلط بتمسح الملف", not (out / ASSET).exists(), text)

# إصدار مالوش ملف للنظام: جهاز ويندوز بس فيه لينكس
make_release("v1.0.0-alpha.99", {"APL-linux.deb": b"APL-BINARY", "APL-windows.msi": b"APL-BINARY"})
env["APL_UPDATE_API"] = api.as_uri()
done = run_cli("تحديث", "--تحقق")
check("--تحقق مش بينزّل حاجة", done.returncode == 3 and not (work / "تنزيل-تاني").exists(), done.returncode)

done = run_cli("تحديث", "--خيار-مش-موجود")
check("خيار غلط = 2", done.returncode == 2, done.returncode)
check("خيار غلط بيوري المساعدة", "عمار تحديث" in clean(done.stderr), done.stderr[:300])

done = run_cli("تحديث", "--help")
check("--help شغال", done.returncode == 0 and "--نزّل" in clean(done.stdout), done.stdout[:300])

env["APL_UPDATE_API"] = (work / "missing.json").as_uri()
done = run_cli("تحديث")
text = clean(done.stdout + done.stderr)
check("من غير نت = 2 ورسالة واضحة", done.returncode == 2 and "مش قادر" in text, text[:400])

done = run_cli("مساعدة")
check("تحديث مذكور في المساعدة", "عمار تحديث" in clean(done.stdout), clean(done.stdout)[:200])

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)
