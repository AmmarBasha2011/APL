"""`عمار تحقق-تنزيل` — يتأكد إن الملف اللي نزّلته هو اللي اتنشر فعلًا.

المثبّتات مش موقّعة (مفيش شهادة توقيع كود)، فالتأكد من البصمة هو اللي بيقول
إن الملف سليم. الأمر بياخد الملف وبصماته من `SHA256SUMS.txt` اللي بينزل مع
كل إصدار، ويقارن. لو البصمة مختلفة أو الملف مش في القائمة، بيرجع بكود 1.

    عمار تحقق-تنزيل APL-1.2.3-linux-amd64.deb
    عمار تحقق-تنزيل APL-Setup-1.2.3.exe --بصمات SHA256SUMS.txt

من غير `--بصمات` بيدوّر على `SHA256SUMS.txt` جنب الملف.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

SUMS_NAME = "SHA256SUMS.txt"

HELP = f"""عمار تحقق-تنزيل — يتأكد إن ملف التنزيل مطابق لبصمته

  عمار تحقق-تنزيل <ملف> [--بصمات SHA256SUMS.txt]

بيقارن بصمة SHA-256 للملف بالبصمة المكتوبة في {SUMS_NAME} اللي بينزل مع
كل إصدار (من غير --بصمات بيدوّر على الملف جنب الملف اللي بيفحصه).

لو البصمة مطابقة بيطبع البصمة وخلاص. لو مختلفة، أو الملف مش في القائمة،
بيرجع بكود 1 ويقول السبب. المثبّتات مش موقّعة، فالتحقق ده هو اللي يقول
إن الملف سليم.
"""


def sha256_file(path, chunk=1 << 20):
    """بصمة SHA-256 للملف، مقروء على أجزاء عشان الملفات الكبيرة."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(chunk), b""):
            digest.update(block)
    return digest.hexdigest()


def read_sums(path):
    """SHA256SUMS.txt → dict اسم الملف → البصمة (بحروف صغيرة)."""
    sums = {}
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            continue
        digest, name = parts[0].lower(), parts[1].lstrip("*").strip()
        if len(digest) == 64 and all(char in "0123456789abcdef" for char in digest):
            sums[name] = digest
    return sums


def check(file_path, sums_path=None):
    """بيرجّع (كود الخروج، السطور اللي تتطبع)."""
    target = Path(file_path).expanduser()
    if not target.is_file():
        return 1, [f"مفيش ملف في: {target}"]
    sums = Path(sums_path).expanduser() if sums_path else target.parent / SUMS_NAME
    if not sums.is_file():
        return 1, [f"مفيش ملف بصمات في: {sums}",
                   "نزّل SHA256SUMS.txt من نفس صفحة الإصدار، أو مرّره بـ--بصمات."]
    try:
        table = read_sums(sums)
    except OSError as error:
        return 1, [f"مش قادر أقرا البصمات: {error}"]
    if not table:
        return 1, [f"مفيش بصمات مفهومة في: {sums}"]
    expected = table.get(target.name)
    if expected is None:
        known = "، ".join(sorted(table)[:5])
        return 1, [f"{target.name} مش في {sums.name}.",
                   f"الملفات اللي في القائمة: {known}" + ("…" if len(table) > 5 else "")]
    actual = sha256_file(target)
    if actual != expected:
        return 1, [f"{target.name}: البصمة مش مطابقة.",
                   f"  المتوقع: {expected}",
                   f"  اللي عندك: {actual}",
                   "الملف مش هو اللي اتنشر. نزّله تاني من صفحة الإصدار."]
    return 0, [f"{target.name}: سليم.", f"  SHA-256: {actual}"]


def main(argv):
    args = list(argv)
    if not args or any(item in ("-h", "--help", "مساعدة") for item in args):
        print(HELP)
        return 0 if args else 2
    sums_path = None
    for flag in ("--بصمات", "--sums"):
        if flag in args:
            at = args.index(flag)
            if at + 1 >= len(args):
                print(f"حدد مسار ملف البصمات بعد {flag}.", file=sys.stderr)
                return 2
            sums_path = args[at + 1]
            del args[at:at + 2]
    plain = [item for item in args if not item.startswith("-")]
    if not plain:
        print("حدد الملف اللي هيتفحص. مثال: عمار تحقق-تنزيل APL-Setup.exe", file=sys.stderr)
        return 2
    code, lines = check(plain[0], sums_path)
    stream = sys.stdout if code == 0 else sys.stderr
    for line in lines:
        print(line, file=stream)
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
