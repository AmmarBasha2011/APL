"""عمار تحديث: هل نسختك آخر إصدار؟ وتنزيل آخر إصدار لجهازك.

الفكرة: `عمار تحديثات` (نافذة) بتوريك الجديد وتفتح صفحة الإصدارات. الأمر ده
هو نسخة الطرفية اللي بتشتغل من غير شاشة: بيقارن نسختك بآخر إصدار منشور،
وبينزّل ملف التثبيت الصح لجهازك مع التحقق من البصمة (SHA256)، وبعدها بيقولك
تشغّله إزاي. مش بيثبّت حاجة لوحده: تثبيت ملف تنفيذي فوق نسخة شغالة قرار
المستخدم وبيختلف من نظام لنظام.
"""
from __future__ import annotations

import hashlib
import os
import platform as _platform
import sys
import urllib.request
from pathlib import Path

RELEASES = "https://api.github.com/repos/AmmarBasha2011/APL/releases?per_page=8"
SUMS_NAME = "SHA256SUMS.txt"
USER_AGENT = "APL-update"

#: امتدادات ملف التثبيت لكل نظام، بالأولوية.
SUFFIXES = {
    "windows": (".msi", ".exe"),
    "linux": (".deb", ".AppImage", ".tar.gz", ".sh"),
    "macos": (".pkg", ".dmg"),
}

#: رموز الخروج لـ --تحقق، عشان السكربتات تعرف تقرر.
UP_TO_DATE = 0
NEWER_AVAILABLE = 3
CHECK_FAILED = 2


def _api_url():
    """عنوان قائمة الإصدارات. APL_UPDATE_API بيخلي الاختبارات تشتغل من غير نت."""
    return os.environ.get("APL_UPDATE_API") or RELEASES


def current_version():
    from core.runner.main import __version__
    return __version__


def current_tag():
    return _updater().current_tag()


def _updater():
    from core.apps import updater
    return updater


def platform_key(system=None, machine=None):
    """('windows' | 'linux' | 'macos-arm64' | 'macos-intel') لجهاز زي ده."""
    system = (system or _platform.system() or "").lower()
    machine = (machine or _platform.machine() or "").lower()
    if system.startswith("win"):
        return "windows"
    if system == "darwin":
        return "macos-arm64" if machine in ("arm64", "aarch64") else "macos-intel"
    return "linux"


def platform_name(key):
    return {"windows": "ويندوز", "linux": "لينكس",
            "macos-arm64": "ماك (Apple Silicon)", "macos-intel": "ماك (Intel)"}.get(key, key)


def fetch(url, timeout=20):
    """محتوى عنوان كـ bytes. بيرفع OSError أو ValueError لو مفيش نت."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                   "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def fetch_releases():
    """[(tag, name, body, prerelease)] من الأحدث. بيرفع OSError/ValueError."""
    import json
    return _updater().parse_releases(json.loads(fetch(_api_url()).decode("utf-8")))


def newest(releases):
    """أحدث إصدار: (tag, name, body, prerelease) أو None."""
    key = _updater().version_key
    rows = [r for r in releases if r[0]]
    return max(rows, key=lambda r: key(r[0]), default=None)


def find_release(releases, tag):
    for row in releases:
        if row[0] == tag:
            return row
    return None


def status(releases, tag=None):
    """('latest' | 'older' | 'unknown', أحدث إصدار)."""
    return _updater().status_of(tag if tag is not None else current_tag(), releases)


#: الملفات اللي اسمها بيقول المعمارية على ماك. الإصدار بينزل فيه نسختين
#: (Apple Silicon وIntel)، واللي بياخد أول .pkg بياخد نسخة مش بتاعة جهازه:
#: ماك إنتل كان بينزّل arm64 ويقول للمستخدم ثبّتها. الترتيب من الأخص للأعم.
ARCH_HINTS = {
    "macos-arm64": ("arm64", "aarch64"),
    "macos-intel": ("intel", "x86_64", "x64", "amd64"),
}


def pick_asset(assets, key):
    """ملف التثبيت المناسب للنظام من أصول الإصدار، أو None.

    assets: [{'name', 'browser_download_url', 'size'}]. بيتجاهل ملفات البصمات.
    على ماك بيطابق المعمارية كمان، لأن الإصدار فيه ملف لكل معمارية والترتيب
    مش مضمون. ملف ماك قديم مالوش معمارية في اسمه بيفضل شغال للاتنين.
    """
    names = [a for a in assets or [] if isinstance(a, dict) and a.get("name")]
    family = key if key in SUFFIXES else key.split("-")[0]
    candidates = []
    for suffix in SUFFIXES.get(family, ()):
        for asset in names:
            name = asset["name"].lower()
            if name.endswith(suffix.lower()) and not name.endswith(".sha256"):
                candidates.append(asset)
    if not candidates:
        return None
    hints = ARCH_HINTS.get(key)
    if not hints:
        return candidates[0]
    for hint in hints:
        for asset in candidates:
            if hint in asset["name"].lower():
                return asset
    # ملف واحد مالوش معمارية في اسمه (إصدارات ماك القديمة): هو الصح للاتنين.
    # أما إصدار فيه ملفات بمعماريات ومالوش ملف للجهاز ده، فالأمان إننا نقول
    # «مفيش ملف» بدل ما ننزّل نسخة مش هتشتغل على الجهاز.
    every_hint = tuple(h for group in ARCH_HINTS.values() for h in group)
    for asset in candidates:
        name = asset["name"].lower()
        if not any(hint in name for hint in every_hint):
            return asset
    return None


def checksums(assets, loader=None):
    """{اسم الملف: البصمة} من SHA256SUMS.txt لو موجود في الإصدار، وإلا {}."""
    asset = next((a for a in assets or [] if a.get("name") == SUMS_NAME), None)
    if not asset:
        return {}
    try:
        text = (loader or fetch)(asset["browser_download_url"]).decode("utf-8", "replace")
    except (OSError, ValueError, KeyError):
        return {}
    found = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 64:
            found[parts[-1].lstrip("*")] = parts[0].lower()
    return found


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def default_folder():
    """مجلد التنزيل: ~/Downloads لو موجود، وإلا المجلد الحالي."""
    home = Path.home()
    for name in ("Downloads", "التنزيلات"):
        folder = home / name
        if folder.is_dir():
            return folder
    return Path.cwd()


def is_source_checkout(root=None):
    """هل ده نسخة كود من git (مش ملف تنفيذي مجمّع)؟"""
    root = Path(root or Path(__file__).resolve().parent.parent)
    return (root / ".git").exists()


def _safe_name(name):
    return Path(str(name)).name or "apl-download"


def download_release(tag, key, folder=None, say=print, loader=None):
    """ينزّل ملف التثبيت للإصدار المطلوب ويتحقق من بصمته.

    بيرجع (مسار الملف أو None, رسالة قصيرة). مابيثبّتش حاجة.
    """
    releases = fetch_releases()
    row = find_release(releases, tag) if tag else newest(releases)
    if row is None:
        return None, f"مفيش إصدار بالاسم ده: {tag}"
    rtag, _name, _body, _pre = row
    assets = release_assets(rtag, loader=loader)
    asset = pick_asset(assets, key)
    if asset is None:
        return None, f"إصدار {rtag} مالوش ملف تثبيت لـ{platform_name(key)}"
    target_dir = Path(folder or default_folder())
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / _safe_name(asset["name"])
    data = (loader or fetch)(asset["browser_download_url"])
    target.write_bytes(data)
    expected = checksums(assets, loader=loader).get(asset["name"])
    if expected:
        actual = sha256_of(target)
        if actual != expected:
            target.unlink(missing_ok=True)
            return None, f"البصمة مش مطابقة لـ{asset['name']}، اتمسح الملف"
        note = "والبصمة مطابقة"
    else:
        note = "من غير بصمة في الإصدار"
    size = target.stat().st_size / (1 << 20)
    return target, f"{asset['name']} ({size:.1f} م.ب) {note}"


def release_assets(tag, loader=None):
    """أصول إصدار معيّن. بيقرا قائمة الإصدارات الكاملة (GitHub بيحطها معاها)."""
    import json
    data = json.loads((loader or fetch)(_api_url()).decode("utf-8"))
    for item in data if isinstance(data, list) else []:
        if isinstance(item, dict) and item.get("tag_name") == tag:
            return [a for a in item.get("assets") or [] if isinstance(a, dict)]
    return []


def run_instructions(path, key):
    """إيه اللي المستخدم يعمله بالملف اللي اتنزّل."""
    if key == "windows":
        return f'شغّل الملف: "{path}" (دوس عليه مرتين)، وبعدين افتح عمار من جديد.'
    if key.startswith("macos"):
        return f'افتح الحزمة: "{path}"، وكمّل التثبيت، وبعدين افتح عمار من جديد.'
    if str(path).endswith(".deb"):
        return f'ثبّتها: sudo dpkg -i "{path}"، وبعدين افتح عمار من جديد.'
    if str(path).endswith(".AppImage"):
        return f'خليها قابلة للتشغيل: chmod +x "{path}"، وشغّلها.'
    return f'شغّل الملف: "{path}".'


HELP = """عمار تحديث — هل نسختك آخر إصدار، ونزّل الجديد

  عمار تحديث                  يقولك نسختك إيه، وآخر إصدار إيه، والجديد فيه إيه
  عمار تحديث --تحقق           نفس الكلام من غير تنزيل. الخروج: 0 = آخر إصدار،
                              3 = فيه أحدث، 2 = مش قادر يتحقق (مفيش نت)
  عمار تحديث --نزّل           ينزّل ملف التثبيت الصح لجهازك في مجلد التنزيل
  عمار تحديث --نزّل --خرج مجلد   ينزّله في مجلد تاني
  عمار تحديث --نسخة v1.0.0-alpha.18   يتكلم عن إصدار معيّن بدل الأحدث

بيتحقق من البصمة SHA256 لو الإصدار ناشرها. مابيثبّتش حاجة لوحده: بيقولك
تشغّل الملف إزاي، عشان التثبيت فوق نسخة شغالة قرارك.
"""


def main(argv):
    from core.runner.main import print_help

    args = list(argv)
    if any(a in ("-h", "--help", "مساعدة") for a in args):
        print(HELP)
        return 0
    check_only = any(a in ("--تحقق", "--check") for a in args)
    do_download = any(a in ("--نزّل", "--نزل", "--download", "--تنزيل") for a in args)
    folder = None
    tag = None
    rest = []
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ("--خرج", "--out", "-o") and index + 1 < len(args):
            folder = args[index + 1]
            index += 2
            continue
        if arg in ("--نسخة", "--tag", "--release") and index + 1 < len(args):
            tag = args[index + 1]
            index += 2
            continue
        if arg in ("--تحقق", "--check", "--نزّل", "--نزل", "--download", "--تنزيل"):
            index += 1
            continue
        rest.append(arg)
        index += 1
    unknown = [a for a in rest if a.startswith("-")]
    if unknown:
        return _error(f"خيار مش معروف: {unknown[0]}\n{HELP}")

    have = current_tag()
    try:
        releases = fetch_releases()
    except (OSError, ValueError) as error:
        print(f"مش قادر أوصل لإصدارات APL: {error}")
        print("بصفحة الإصدارات في المتصفح: https://github.com/AmmarBasha2011/APL/releases")
        return CHECK_FAILED
    if not releases:
        print("مفيش إصدارات منشورة لسه.")
        return CHECK_FAILED

    kind, latest = status(releases, have)
    key = platform_key()
    print(f"نسختك: {have or 'من الكود (' + current_version() + ')'} — جهازك: {platform_name(key)}")
    if kind == "latest":
        print(f"✓ إنت على آخر إصدار ({latest})")
    elif kind == "older":
        print(f"فيه إصدار أحدث: {latest}")
    else:
        print(f"آخر إصدار: {latest} (مش عارف نسختك بالظبط)")

    target_tag = tag or latest
    row = find_release(releases, target_tag)
    if row is not None:
        notes = _updater().short_notes(row[2]) or [row[1]]
        print(f"\nالجديد في {target_tag}:")
        for line in notes:
            print("  • " + line)
        print("\nكل التغييرات: " + _updater().release_page(target_tag))

    if check_only:
        return UP_TO_DATE if kind == "latest" else NEWER_AVAILABLE
    if not do_download:
        if kind == "latest":
            return UP_TO_DATE
        print("\nعشان تنزّل ملف التثبيت: عمار تحديث --نزّل")
        return UP_TO_DATE

    path, note = download_release(target_tag, key, folder=folder)
    if path is None:
        print("التنزيل فشل: " + note)
        return CHECK_FAILED
    print(f"\nاتنزّل: {path}\n{note}")
    if is_source_checkout():
        print("ملحوظة: إنت شغال من نسخة كود؛ تحديثها بـ git pull --ff-only.")
    print(run_instructions(path, key))
    return UP_TO_DATE


def _error(message):
    print(message, file=sys.stderr)
    return 2
