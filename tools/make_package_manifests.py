"""يولّد ملفات تعريف مديري الحزم (winget وHomebrew وAUR) من إصدار وبصماته.

المدخلات هي اللي الإصدار نفسه بينتجها: رقم الإصدار، و`SHA256SUMS.txt` اللي
بيتنشر مع كل Release. مفيش نت هنا: الملفات بتتولّد محليًا، والنشر نفسه (رفع
الملفات لـmicrosoft/winget-pkgs، مستودع Homebrew، أو AUR) خطوة بيد صاحب
المشروع، والأوامر بتتطبع في الآخر.

    python3 tools/make_package_manifests.py --إصدار 1.2.3 --بصمات SHA256SUMS.txt
    python3 tools/make_package_manifests.py --إصدار 1.2.3 --بصمات SHA256SUMS.txt \
        --مصدر APL-1.2.3.tar.gz

بيتولّد في dist/manifests/:

    winget/AmmarBasha.APL.yaml                ملف الإصدار
    winget/AmmarBasha.APL.installer.yaml      ملف المثبّت (الرابط والبصمة)
    winget/AmmarBasha.APL.locale.en-US.yaml   ملف اللغة (اللي بيظهر للمستخدم)
    homebrew/Casks/apl.rb          cask لـHomebrew (حزمة ماك)
    aur/PKGBUILD و.SRCINFO         حزمة AUR لـArch (بناء من المصدر)

ملف AUR بيتولّد بس لما تكون بصمة أرشيف المصدر معروفة (--مصدر أو
--مصدر-بصمة)، لأن PKGBUILD من غير بصمة حقيقية مش حاجة تنشر.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

REPO = "AmmarBasha2011/APL"
HOME = "https://ammarbasha2011.github.io/APL/"
PUBLISHER = "Ammar Elkhateeb"
PACKAGE_ID = "AmmarBasha.APL"
LICENSE_ID = "PSF-2.0"
LICENSE_URL = f"https://github.com/{REPO}/blob/main/LICENSE"
DESC = ("APL is an Arabic-first programming language: Arabic keywords, Arabic "
        "error messages, and Arabic library names, running on Python.")
SHORT_DESC = "Arabic-first programming language that runs on Python"
PKGUTIL_ID = "io.github.ammarbasha2011.apl"

VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-.][0-9A-Za-z.]+)?$")


def asset_names(version):
    return {"exe": f"APL-Setup-{version}.exe",
            "macos-arm64": f"APL-{version}-macos-arm64.pkg",
            "macos-intel": f"APL-{version}-macos-intel.pkg",
            "deb": f"APL-{version}-linux-amd64.deb"}


def read_sums(path):
    """SHA256SUMS.txt → dict اسم الملف → البصمة."""
    sums = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        digest, name = parts[0].lower(), parts[1].lstrip("*").strip()
        if re.fullmatch(r"[0-9a-f]{64}", digest):
            sums[name] = digest
    return sums


def download_url(base, name):
    return f"{base.rstrip('/')}/{name}"


WINGET_SCHEMA = "1.28.0"
WINGET_SCHEMA_URL = "https://aka.ms/winget-manifest"


def winget_version_manifest(version):
    """ملف الإصدار: رقم الإصدار واللغة الافتراضية بس."""
    return f"""# yaml-language-server: $schema={WINGET_SCHEMA_URL}.version.{WINGET_SCHEMA}.schema.json
PackageIdentifier: {PACKAGE_ID}
PackageVersion: {version}
DefaultLocale: en-US
ManifestType: version
ManifestVersion: {WINGET_SCHEMA}
"""


def winget_installer_manifest(version, sums, base):
    """ملف المثبّت: الرابط والبصمة ونوع المثبّت."""
    names = asset_names(version)
    return f"""# yaml-language-server: $schema={WINGET_SCHEMA_URL}.installer.{WINGET_SCHEMA}.schema.json
PackageIdentifier: {PACKAGE_ID}
PackageVersion: {version}
InstallerLocale: en-US
InstallerType: inno
Scope: user
InstallModes:
- interactive
- silent
- silentWithProgress
UpgradeBehavior: install
Installers:
- Architecture: x64
  InstallerUrl: {download_url(base, names['exe'])}
  InstallerSha256: {sums[names['exe']].upper()}
ManifestType: installer
ManifestVersion: {WINGET_SCHEMA}
"""


def winget_locale_manifest(version):
    """ملف اللغة: اللي بيظهر للمستخدم في winget search وshow."""
    return f"""# yaml-language-server: $schema={WINGET_SCHEMA_URL}.defaultLocale.{WINGET_SCHEMA}.schema.json
PackageIdentifier: {PACKAGE_ID}
PackageVersion: {version}
PackageLocale: en-US
Publisher: {PUBLISHER}
PublisherUrl: https://github.com/{REPO}
PublisherSupportUrl: https://github.com/{REPO}/issues
PackageName: APL
PackageUrl: {HOME}
License: {LICENSE_ID}
LicenseUrl: {LICENSE_URL}
ShortDescription: {SHORT_DESC}
Description: '{DESC}'
Moniker: apl
Tags:
- programming-language
- arabic
- education
- python
ReleaseNotesUrl: https://github.com/{REPO}/releases/tag/v{version}
ManifestType: defaultLocale
ManifestVersion: {WINGET_SCHEMA}
"""


def winget_files(version, sums, base):
    """التلات ملفات اللي مستودع winget-pkgs بيطلبها (الـsingleton ممنوع هناك)."""
    return {f"{PACKAGE_ID}.yaml": winget_version_manifest(version),
            f"{PACKAGE_ID}.installer.yaml": winget_installer_manifest(version, sums, base),
            f"{PACKAGE_ID}.locale.en-US.yaml": winget_locale_manifest(version)}


def homebrew_cask(version, sums, base):
    names = asset_names(version)
    return f'''# تم توليده بـtools/make_package_manifests.py — متعدّلش بالإيد
cask "apl" do
  version "{version}"

  on_arm do
    sha256 "{sums[names['macos-arm64']]}"
    url "https://github.com/{REPO}/releases/download/v#{{version}}/APL-#{{version}}-macos-arm64.pkg"
  end
  on_intel do
    sha256 "{sums[names['macos-intel']]}"
    url "https://github.com/{REPO}/releases/download/v#{{version}}/APL-#{{version}}-macos-intel.pkg"
  end

  name "APL"
  desc "{SHORT_DESC}"
  homepage "{HOME}"

  livecheck do
    skip "الإصدارات بتنشر بإيد، مفيش فحص تلقائي"
  end

  pkg "APL-#{{version}}-macos-#{{Hardware::CPU.arm? ? "arm64" : "intel"}}.pkg"

  uninstall pkgutil: "{PKGUTIL_ID}"

  caveats <<~EOS
    المثبّت مش موقّع (مفيش شهادة توقيع كود)، فماك هيسألك مرة: كليك يمين على
    الحزمة واختار Open. تأكد من الملف بـ: عمار تحقق-تنزيل <الملف> --بصمات SHA256SUMS.txt
  EOS
end
'''


def aur_pkgbuild(version, source_sha, base):
    # الحزمة بتشتغل على بايثون النظام زي أي حزمة Arch، مش ملف تنفيذي مجمّد:
    # PyInstaller مش في مستودعات Arch، وبناء بيحتاج نت جوه build() بيفشل في
    # chroot نضيف، وتجميد المفسّر جوه حزمة Arch عكس عرف التوزيعة.
    return f"""# تم توليده بـtools/make_package_manifests.py — متعدّلش بالإيد
pkgname=apl-lang
pkgver={version}
pkgrel=1
pkgdesc="{SHORT_DESC}"
arch=('any')
url="{HOME}"
license=('custom:{LICENSE_ID}')
# الاسم على AUR «apl» محجوز لحزمة GNU APL، فالحزمة هنا «apl-lang». والأمرين
# apl و عمار اللي جوه الحزمة بيتعارضوا مع /usr/bin/apl بتاع GNU APL، فبنقولها صريح.
conflicts=('apl')
depends=('python')
source=("$pkgname-$pkgver.tar.gz::https://github.com/{REPO}/archive/refs/tags/v$pkgver.tar.gz")
sha256sums=('{source_sha}')

package() {{
  cd "APL-$pkgver"
  install -d "$pkgdir/usr/lib/apl"
  cp -a apl.py core data assets "$pkgdir/usr/lib/apl/"
  printf 'TAG = "v%s"\\n' "$pkgver" > "$pkgdir/usr/lib/apl/core/release_tag.py"
  install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
  install -Dm644 NOTICE "$pkgdir/usr/share/licenses/$pkgname/NOTICE"
  install -d "$pkgdir/usr/bin"
  printf '#!/bin/sh\\nexec python /usr/lib/apl/apl.py "$@"\\n' > "$pkgdir/usr/bin/apl"
  chmod 755 "$pkgdir/usr/bin/apl"
  ln -s apl "$pkgdir/usr/bin/عمار"
}}
"""


def aur_srcinfo(version, source_sha):
    return f"""pkgbase = apl-lang
	pkgdesc = {SHORT_DESC}
	pkgver = {version}
	pkgrel = 1
	url = {HOME}
	arch = any
	license = custom:{LICENSE_ID}
	conflicts = apl
	depends = python
	source = apl-lang-{version}.tar.gz::https://github.com/{REPO}/archive/refs/tags/v{version}.tar.gz
	sha256sums = {source_sha}

pkgname = apl-lang
"""


def publish_commands(version, out_dir):
    return f"""النشر خطوة بيد صاحب المشروع — الملفات دي متولّدة بس ومتنشرتش.

winget (ويندوز) — تلات ملفات مع بعض، لأن المستودع بيرفض الـsingleton:
  winget validate --manifest "{out_dir / 'winget'}"
  winget install --manifest "{out_dir / 'winget'}"
  # وبعدين ارفع التلات ملفات في fork من microsoft/winget-pkgs تحت:
  #   manifests/a/AmmarBasha/APL/{version}/

Homebrew (ماك):
  brew install --cask "{out_dir / 'homebrew' / 'Casks' / 'apl.rb'}"
  # وبعدين ارفعه في مستودع tap باسم homebrew-apl:
  #   Casks/apl.rb

AUR (Arch) — اسم الحزمة apl-lang لأن «apl» محجوز لـGNU APL:
  cd "{out_dir / 'aur'}" && makepkg --printsrcinfo > .SRCINFO
  # وبعدين git push لـ aur@aur.archlinux.org:apl-lang.git
"""


def source_sha256(source_path=None, given=None):
    if given:
        value = given.strip().lower()
        return value if re.fullmatch(r"[0-9a-f]{64}", value) else None
    if source_path:
        digest = hashlib.sha256()
        with open(source_path, "rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
        return digest.hexdigest()
    return None


def main(argv=None):
    # كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أي طباعة عربي
    # ويوقف الأداة بعد ما الملفات اتكتبت خلاص (بناء alpha.27 وقف كده في
    # build_word_index). نفس الحل اللي باقي أدوات الريبو بتستخدمه.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="يولّد ملفات تعريف winget وHomebrew وAUR")
    parser.add_argument("--إصدار", "--version", dest="version", required=True)
    parser.add_argument("--بصمات", "--sums", dest="sums", required=True,
                        help="ملف SHA256SUMS.txt المنشور مع الإصدار")
    parser.add_argument("--خرج", "--out", dest="out", default="dist/manifests")
    parser.add_argument("--مصدر", "--source", dest="source",
                        help="أرشيف المصدر (tar.gz) لحساب بصمة AUR")
    parser.add_argument("--مصدر-بصمة", "--source-sha256", dest="source_sha",
                        help="بصمة أرشيف المصدر لو معروفة من غير الملف")
    parser.add_argument("--قاعدة-الروابط", "--base-url", dest="base",
                        default=f"https://github.com/{REPO}/releases/download/v{{version}}")
    args = parser.parse_args(argv)

    version = str(args.version).lstrip("vV")
    if not VERSION_RE.match(version):
        print(f"رقم إصدار مش مفهوم: {args.version}", file=sys.stderr)
        return 2
    try:
        sums = read_sums(args.sums)
    except OSError as error:
        print(f"مش قادر أقرا البصمات: {error}", file=sys.stderr)
        return 2
    if not sums:
        print(f"مفيش بصمات مفهومة في {args.sums}", file=sys.stderr)
        return 2

    base = args.base.format(version=version)
    out = Path(args.out)
    names = asset_names(version)
    missing = [name for key, name in names.items() if key != "deb" and name not in sums]
    if missing:
        print("البصمات ناقصة: " + "، ".join(missing), file=sys.stderr)
        print("الملفات دي لازم تكون في SHA256SUMS.txt المنشور مع الإصدار.", file=sys.stderr)
        return 1

    (out / "winget").mkdir(parents=True, exist_ok=True)
    for name, text in winget_files(version, sums, base).items():
        (out / "winget" / name).write_text(text, encoding="utf-8")
    (out / "homebrew" / "Casks").mkdir(parents=True, exist_ok=True)
    (out / "homebrew" / "Casks" / "apl.rb").write_text(
        homebrew_cask(version, sums, base), encoding="utf-8")

    sha = source_sha256(args.source, args.source_sha)
    if sha:
        (out / "aur").mkdir(parents=True, exist_ok=True)
        (out / "aur" / "PKGBUILD").write_text(aur_pkgbuild(version, sha, base), encoding="utf-8")
        (out / "aur" / ".SRCINFO").write_text(aur_srcinfo(version, sha), encoding="utf-8")
    else:
        print("ملف AUR ماتولّدش: PKGBUILD محتاج بصمة أرشيف المصدر. "
              "نزّل tar.gz للإصدار ومرّره بـ--مصدر، أو مرّر البصمة بـ--مصدر-بصمة.",
              file=sys.stderr)

    print(f"اتولّد في {out}:")
    for path in sorted(out.rglob("*")):
        if path.is_file():
            print(f"  {path}")
    if "deb" in names and names["deb"] not in sums:
        print(f"ملاحظة: {names['deb']} مش في البصمات (ملف لينكس المباشر مش محتاج ملف تعريف).",
              file=sys.stderr)
    print()
    print(publish_commands(version, out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
