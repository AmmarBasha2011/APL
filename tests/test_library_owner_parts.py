"""أجزاء مسار الخطأ بتتقرأ كنص، ومفيش مسار بيتركّب من قيمة جوه رسالة خطأ."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import library_owner  # noqa: E402

failures = 0


def check(label, ok):
    global failures
    print(('PASS  ' if ok else 'FAIL  ') + label)
    if not ok:
        failures += 1


def main():
    posix = library_owner._parts('/home/u/site-packages/requests/api.py')
    check('مسار لينكس بيتقسم صح', posix == ('home', 'u', 'site-packages', 'requests', 'api.py'))
    windows = library_owner._parts(r'C:\Users\u\AppData\requests\api.py')
    check('مسار ويندوز بيتقسم صح', 'requests' in windows and 'api.py' in windows)
    check('الشرطة المقلوبة مبتفضلش في الجزء', all('\\' not in part for part in windows))
    check('.. مالوش معنى هنا', library_owner._parts('../../etc/passwd')[:2] == ('..', '..'))
    check('اللي مش نص بيرجع فاضي', library_owner._parts(None) == () and library_owner._parts(3) == ())
    check('مفيش Path على قيمة خارجية في الملف',
          'Path(filename)' not in Path(library_owner.__file__).read_text(encoding='utf-8'))
    print('كله نجح' if failures == 0 else '%d فشل' % failures)
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
