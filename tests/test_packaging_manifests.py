"""ملفات تعريف مديري الحزم: winget وHomebrew وAUR بتتولّد من الإصدار وبصماته.

Usage:  python tests/test_packaging_manifests.py
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "make_package_manifests.py"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import utf8_streams, clean_text  # noqa: E402

utf8_streams()

work = Path(tempfile.mkdtemp(prefix="apl-manifests-"))
FAILURES = []
VERSION = "1.2.3"
ASSETS = {
    f"APL-Setup-{VERSION}.exe": "a" * 64,
    f"APL-{VERSION}-macos-arm64.pkg": "b" * 64,
    f"APL-{VERSION}-macos-intel.pkg": "c" * 64,
    f"APL-{VERSION}-linux-amd64.deb": "d" * 64,
}


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name
          + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def write_sums(path, assets):
    path.write_text("".join(f"{digest}  {name}\n" for name, digest in assets.items()),
                    encoding="utf-8")
    return path


def _yaml_ok(path):
    """الملف لازم يتقرا كـYAML؛ الوصف فيه «:» فلو مش متلفّف بيتكسر."""
    try:
        import yaml
    except ImportError:
        # من غير PyYAML: أي سطر «مفتاح: قيمة» والقيمة فيه «: » لازم تكون بين
        # علامتي تنصيص، وإلا الملف مش YAML سليم.
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith(("#", " ", "-")):
                continue
            _, sep, value = line.partition(": ")
            if sep and ": " in value and value[0] not in "'\"":
                return False
        return True
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception:
        return False
    return isinstance(data, dict) and data.get("PackageIdentifier") == "AmmarBasha.APL"


def run(*args, cwd=None):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1",
           "NO_PROXY": "*", "no_proxy": "*"}
    return subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env,
                          cwd=str(cwd or work), timeout=120)


sums = write_sums(work / "SHA256SUMS.txt", ASSETS)
source = work / "APL-1.2.3.tar.gz"
source.write_bytes(b"source archive placeholder\n")
source_sha = hashlib.sha256(source.read_bytes()).hexdigest()

result = run("--إصدار", VERSION, "--بصمات", str(sums), "--خرج", str(work / "out"),
             "--مصدر", str(source))
out = work / "out"
check("توليد: الأداة بتنجح", result.returncode == 0, result.stdout + result.stderr)

winget_version = out / "winget" / "AmmarBasha.APL.yaml"
winget_installer = out / "winget" / "AmmarBasha.APL.installer.yaml"
winget_locale = out / "winget" / "AmmarBasha.APL.locale.en-US.yaml"
winget_files = (winget_version, winget_installer, winget_locale)
cask = out / "homebrew" / "Casks" / "apl.rb"
pkgbuild = out / "aur" / "PKGBUILD"
srcinfo = out / "aur" / ".SRCINFO"
check("توليد: الملفات اتولّدت",
      all(path.is_file() for path in (*winget_files, cask, pkgbuild, srcinfo)),
      sorted(str(p) for p in out.rglob("*")))

# --- winget ---------------------------------------------------------------------
# مستودع microsoft/winget-pkgs بيرفض الـsingleton: كل إصدار لازم يتكوّن من تلات
# ملفات (version + installer + defaultLocale) على سكيما واحدة. الفحص الرسمي
# `winget validate` بيشتغل في CI على ويندوز (workflows/manifests.yml)؛ اللي هنا
# بيحرس الشكل والاتساق من غير ما يحتاج ويندوز أو نت.
SCHEMA = "1.28.0"
version_text = winget_version.read_text(encoding="utf-8") if winget_version.is_file() else ""
installer_text = (winget_installer.read_text(encoding="utf-8")
                  if winget_installer.is_file() else "")
locale_text = winget_locale.read_text(encoding="utf-8") if winget_locale.is_file() else ""
all_winget = version_text + installer_text + locale_text

check("winget: التلات ملفات موجودة بأسماء المستودع",
      [p.name for p in winget_files] == ["AmmarBasha.APL.yaml",
                                         "AmmarBasha.APL.installer.yaml",
                                         "AmmarBasha.APL.locale.en-US.yaml"],
      [p.name for p in winget_files])
check("winget: مفيش singleton في أي ملف", "singleton" not in all_winget, all_winget[:400])
check("winget: كل ملف بيعلن سكيما 1.28.0 الصح لنوعه",
      f"$schema=https://aka.ms/winget-manifest.version.{SCHEMA}.schema.json" in version_text
      and f"$schema=https://aka.ms/winget-manifest.installer.{SCHEMA}.schema.json" in installer_text
      and f"$schema=https://aka.ms/winget-manifest.defaultLocale.{SCHEMA}.schema.json" in locale_text,
      all_winget[:600])
check("winget: ManifestType وManifestVersion في كل ملف",
      "ManifestType: version" in version_text
      and "ManifestType: installer" in installer_text
      and "ManifestType: defaultLocale" in locale_text
      and all_winget.count(f"ManifestVersion: {SCHEMA}") == 3, all_winget[:600])
check("winget: نفس المعرّف والإصدار في التلات ملفات",
      all_winget.count("PackageIdentifier: AmmarBasha.APL") == 3
      and all_winget.count(f"PackageVersion: {VERSION}") == 3, all_winget[:600])
check("winget: ملف الإصدار فيه اللغة الافتراضية ومفيهوش مثبّتات",
      "DefaultLocale: en-US" in version_text and "Installers:" not in version_text,
      version_text)
check("winget: رابط المثبّت هو ملف الإصدار ده",
      f"InstallerUrl: https://github.com/AmmarBasha2011/APL/releases/download/v{VERSION}"
      f"/APL-Setup-{VERSION}.exe" in installer_text, installer_text)
check("winget: البصمة هي بصمة الملف اللي في SHA256SUMS.txt",
      f"InstallerSha256: {ASSETS[f'APL-Setup-{VERSION}.exe'].upper()}" in installer_text,
      installer_text)
check("winget: مثبّت Inno لمستخدم واحد",
      "InstallerType: inno" in installer_text and "Scope: user" in installer_text,
      installer_text)
check("winget: أنماط التثبيت سلاسل (زي سكيما 1.28، مش كاينات بمفاتيح)",
      "InstallModes:\n- interactive\n- silent\n- silentWithProgress\n" in installer_text,
      installer_text)
check("winget: ملف اللغة فيه الاسم والوصف والوسم",
      "PackageName: APL" in locale_text and "ShortDescription: " in locale_text
      and "Moniker: apl" in locale_text and "Installers:" not in locale_text, locale_text)
check("winget: الترخيص PSF-2.0 في ملف اللغة", "License: PSF-2.0" in locale_text, locale_text)
check("winget: كل ملف YAML سليم (النقطتين في الوصف مش بتكسر الملف)",
      all(_yaml_ok(path) for path in winget_files), all_winget[:600])
check("winget: أوامر النشر بتشاور على مجلد التلات ملفات وعلى مسار المستودع الصح",
      "winget validate --manifest" in result.stdout
      and "manifests/a/AmmarBasha/APL/" in result.stdout, result.stdout[-800:])

# --- homebrew -------------------------------------------------------------------
cask_text = cask.read_text(encoding="utf-8") if cask.is_file() else ""
check("Homebrew: الإصدار في الـcask", f'version "{VERSION}"' in cask_text, cask_text)
check("Homebrew: الرابط فيه #{version} (وإلا brew audit بيرفضه)",
      'releases/download/v#{version}/APL-#{version}-macos-arm64.pkg' in cask_text
      and 'releases/download/v#{version}/APL-#{version}-macos-intel.pkg' in cask_text, cask_text)
check("Homebrew: بصمة ومسار لكل معمارية",
      ASSETS[f"APL-{VERSION}-macos-arm64.pkg"] in cask_text
      and ASSETS[f"APL-{VERSION}-macos-intel.pkg"] in cask_text
      and "on_arm do" in cask_text and "on_intel do" in cask_text, cask_text)
check("Homebrew: بيتثبّت بـpkg وبيتشال بـpkgutil",
      'pkg "APL-#{version}-macos-' in cask_text
      and 'uninstall pkgutil: "io.github.ammarbasha2011.apl"' in cask_text, cask_text)
check("Homebrew: الـcask بيقول إن المثبّت مش موقّع", "مش موقّع" in cask_text, cask_text)
check("Homebrew: أقواس Ruby مش سايبة حاجة من بايثون",
      "{{" not in cask_text and "}}" not in cask_text, cask_text)

# --- AUR ------------------------------------------------------------------------
pkg_text = pkgbuild.read_text(encoding="utf-8") if pkgbuild.is_file() else ""
check("AUR: اسم الحزمة apl-lang (اسم apl محجوز على AUR) والإصدار",
      "pkgname=apl-lang" in pkg_text and f"pkgver={VERSION}" in pkg_text, pkg_text)
check("AUR: بيقول إنه بيتعارض مع حزمة apl", "conflicts=('apl')" in pkg_text, pkg_text)
check("AUR: المصدر هو أرشيف الإصدار من GitHub",
      f"https://github.com/AmmarBasha2011/APL/archive/refs/tags/v$pkgver.tar.gz" in pkg_text,
      pkg_text)
check("AUR: البصمة هي بصمة أرشيف المصدر", f"sha256sums=('{source_sha}')" in pkg_text, pkg_text)
check("AUR: بيثبّت الشجرة وبيشغّلها على بايثون النظام",
      'cp -a apl.py core data assets "$pkgdir/usr/lib/apl/"' in pkg_text
      and 'exec python /usr/lib/apl/apl.py' in pkg_text, pkg_text)
check("AUR: depends على python ومفيش PyInstaller",
      "depends=('python')" in pkg_text and "pyinstaller" not in pkg_text.lower(), pkg_text)
check("AUR: بينصّب apl و عمار",
      '"$pkgdir/usr/bin/apl"' in pkg_text and '"$pkgdir/usr/bin/عمار"' in pkg_text, pkg_text)
check("AUR: بيكتب رقم الإصدار في الشجرة المثبّتة",
      '"$pkgdir/usr/lib/apl/core/release_tag.py"' in pkg_text, pkg_text)
check("AUR: الترخيص والترخيص المرفق",
      "custom:PSF-2.0" in pkg_text and "/usr/share/licenses/$pkgname/LICENSE" in pkg_text,
      pkg_text)
info = srcinfo.read_text(encoding="utf-8") if srcinfo.is_file() else ""
check("AUR: .SRCINFO فيه الاسم والإصدار والبصمة",
      "pkgbase = apl-lang" in info and "pkgname = apl-lang" in info
      and f"pkgver = {VERSION}" in info and f"sha256sums = {source_sha}" in info, info)

# --- النشر ----------------------------------------------------------------------
printed = clean_text(result.stdout)
check("نشر: الأداة بتقول إنها متنشرتش", "متنشرتش" in printed, printed)
for manager, hint in (("winget", "microsoft/winget-pkgs"), ("Homebrew", "brew install --cask"),
                      ("AUR", "aur@aur.archlinux.org:apl-lang.git")):
    check(f"نشر: أمر {manager} مطبوع", hint in printed, printed)

# --- الحالات اللي بترفض ---------------------------------------------------------
no_source = run("--إصدار", VERSION, "--بصمات", str(sums), "--خرج", str(work / "out2"))
check("من غير بصمة مصدر: ملف AUR ماتولّدش",
      no_source.returncode == 0 and not (work / "out2" / "aur" / "PKGBUILD").exists(),
      no_source.stdout + no_source.stderr)
check("من غير بصمة مصدر: السبب مكتوب",
      "بصمة أرشيف المصدر" in clean_text(no_source.stderr), no_source.stderr)
check("من غير بصمة مصدر: winget وHomebrew اتولّدوا",
      (work / "out2" / "winget" / "AmmarBasha.APL.yaml").is_file()
      and (work / "out2" / "homebrew" / "Casks" / "apl.rb").is_file(), "")

short = dict(ASSETS)
short.pop(f"APL-{VERSION}-macos-intel.pkg")
missing = run("--إصدار", VERSION, "--بصمات", str(write_sums(work / "short.txt", short)),
              "--خرج", str(work / "out3"))
check("بصمة ناقصة: الأداة بترفض وتقول الملف الناقص",
      missing.returncode == 1 and f"APL-{VERSION}-macos-intel.pkg" in clean_text(missing.stderr),
      missing.stdout + missing.stderr)
check("بصمة ناقصة: مفيش ملفات اتكتبت", not (work / "out3").exists()
      or not any((work / "out3").rglob("*")), "")

bad_version = run("--إصدار", "مش-إصدار", "--بصمات", str(sums), "--خرج", str(work / "out4"))
check("إصدار غلط: الأداة بترفض", bad_version.returncode == 2, bad_version.stdout)

empty = work / "empty.txt"
empty.write_text("", encoding="utf-8")
no_sums = run("--إصدار", VERSION, "--بصمات", str(empty), "--خرج", str(work / "out5"))
check("بصمات فاضية: الأداة بترفض", no_sums.returncode == 2, no_sums.stdout)

# --- الصياغة ---------------------------------------------------------------------
if sys.platform == "win32":
    # bash على ويندوز هو WSL مش الصدفة اللي بتشغّل PKGBUILD، فمفيش حاجة تتفحص هنا.
    print("SKIP  صياغة: PKGBUILD bash مش بيتفحص على ويندوز (bash هناك WSL)")
else:
    bash_syntax = subprocess.run(["bash", "-n", str(pkgbuild)], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace")
    check("صياغة: PKGBUILD bash سليم", bash_syntax.returncode == 0,
          bash_syntax.stdout + bash_syntax.stderr)

ruby = shutil.which("ruby")
if ruby:
    ruby_syntax = subprocess.run([ruby, "-c", str(cask)], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace")
    check("صياغة: الـcask Ruby سليم", ruby_syntax.returncode == 0,
          ruby_syntax.stdout + ruby_syntax.stderr)
else:
    print("SKIP  صياغة: مفيش ruby على الجهاز ده")

# --- الملفات اللي في الريبو -----------------------------------------------------
doc = ROOT / "packaging" / "README.md"
check("توثيق: فيه صفحة لملفات مديري الحزم", doc.is_file(), str(doc))
doc_text = doc.read_text(encoding="utf-8") if doc.is_file() else ""
for hint in ("winget", "brew", "AUR", "make_package_manifests.py", "بيد صاحب المشروع"):
    check(f"توثيق: بيشرح {hint}", hint in doc_text, doc_text[:600])
readme = (ROOT / "README.md").read_text(encoding="utf-8")
check("توثيق: README بيشاور على مديري الحزم",
      "packaging/README.md" in readme, "مفيش سطر في README")

# --- التجربة في CI ---------------------------------------------------------------
ci = ROOT / ".github" / "workflows" / "manifests.yml"
check("CI: فيه workflow لملفات مديري الحزم", ci.is_file(), str(ci))
ci_text = ci.read_text(encoding="utf-8") if ci.is_file() else ""
check("CI: Arch بينصّب الحزمة بـmakepkg",
      "makepkg" in ci_text and "pacman -U" in ci_text, ci_text[:400])
check("CI: ويندوز بيمشّي winget validate", "winget validate" in ci_text, ci_text[:400])
check("CI: ماك بيمشّي brew audit", "brew audit --cask" in ci_text, ci_text[:400])
ci_code = "\n".join(line for line in ci_text.splitlines() if not line.lstrip().startswith("#"))
check("CI: مفيش نشر من الـworkflow (ولا push ولا رفع لمستودع مدير حزم)",
      not any(word in ci_code for word in ("aur@aur.archlinux.org", "ghcr.io", "winget-pkgs",
                                           "git push", "docker push")), ci_code[:600])


print()
if FAILURES:
    print(f"FAILED ({len(FAILURES)}): " + "، ".join(FAILURES))
    raise SystemExit(1)
print("كل الفحوص نجحت")
