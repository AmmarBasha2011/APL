"""رسالة الخاصية بتسمّي الكلمة اللي المستخدم كتبها، مش الاسم البايثوني.

المستخدم بيكتب `س.علوي()`، والتحويل بيحوّلها لـ`upper` قبل التنفيذ. فلما تفشل،
الرسالة كانت تقول «'upper'» — اسم مش موجود في كوده، ويدوّر عليه ويقول «هو ده
هو» وهو مش هو. نفس الحكاية في الاقتراح: `س.علويي()` كانت تقترح أسماء إنجليزية.

القاعدة: الرسالة والاقتراح بيتكلموا بلغة الكود اللي قدام المستخدم. اللي كتب
`uppr` لسه بياخد `upper`.

Usage:  python tests/test_error_arabic_name.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")
failures = 0


def check(label, ok, detail=''):
    global failures
    print(('PASS  ' if ok else 'FAIL  ') + label + (('  ' + str(detail)[:300]) if not ok else ''))
    if not ok:
        failures += 1


def run(work, name, source):
    path = work / f'{name}.apl'
    path.write_text(source, encoding='utf-8')
    env = dict(os.environ)
    env.pop('APL_LANG', None)
    result = subprocess.run([sys.executable, str(ROOT / 'apl.py'), str(path)],
                            capture_output=True, text=True, encoding='utf-8',
                            env=env, timeout=120)
    return result.returncode, result.stdout + result.stderr


def main():
    sys.path.insert(0, str(ROOT))
    from core.runner.errors import arabic_word
    check('جدول عكسي: upper ← علوي', arabic_word('upper') == 'علوي', arabic_word('upper'))
    check('جدول عكسي: len ← طول', arabic_word('len') == 'طول', arabic_word('len'))
    check('اسم مش في الجداول بيرجع فاضي', arabic_word('zzz_not_a_name') == '', arabic_word('zzz_not_a_name'))
    check('الجدول بيتبني مرة واحدة', arabic_word('upper') == arabic_word('upper'))

    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)

        code, out = run(work, 'ar_attr', 'س = 5\nاطبع(س.علوي())\n')
        check('الرسالة بتقول الكلمة العربية', "'علوي'" in out and "'upper'" not in out, out)
        check('والبرنامج لسه بيقف', code != 0, out)
        caret = [line for line in out.splitlines() if '^' in line]
        check('والسهم على الكلمة في السطر', caret and caret[-1].index('^') + 1 == 7,
              caret[-1] if caret else None)

        code, out = run(work, 'en_attr', 'س = 5\nاطبع(س.upper())\n')
        check('اللي كتب الاسم الإنجليزي بيشوفه زي ما هو', "'upper'" in out and "'علوي'" not in out, out)

        code, out = run(work, 'ar_typo', 'س = "أ"\nاطبع(س.علويي())\n')
        check('الاقتراح عربي للاسم العربي', 'هل تقصد: علوي' in out, out)

        code, out = run(work, 'en_typo', 'س = "أ"\nاطبع(س.uppr())\n')
        check('والاقتراح إنجليزي للاسم الإنجليزي', 'هل تقصد: upper' in out, out)

        code, out = run(work, 'list_typo', 'ق = [1]\nاطبع(ق.ضف(2))\n')
        check('اقتراح تاني عربي (ضف ← أضف)', 'هل تقصد: أضف' in out, out)

        code, out = run(work, 'plain', 'اطبع(متغير_مش_موجود)\n')
        check('رسالة الاسم العادية زي ما هي', 'متغير_مش_موجود' in out and 'هل تقصد' in out, out)

    print('كله نجح' if failures == 0 else f'{failures} فشل')
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
