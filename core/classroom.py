"""وضع مدرّس: واجب، تسليم، تصحيح، وتقرير — كله ملفات في مجلد، من غير نت.

المدرّس بيعمل واجب من التمارين اللي في اللغة (`عمار تمارين`)، الطالب بيسلّم
ملف حله، والتصحيح بيشتغل على الجهاز بنفس مقارنة المخرَج اللي التمارين
بتستخدمها، والتقرير بيطلع جدول بدرجات الفصل.

مفيش حسابات ومفيش سيرفر ومفيش شبكة: المجلد هو الفصل.

    واجب/<اسم>/
        واجب.json          اسم الواجب وتمارينه
        تسليمات/<طالب>.json درجة الطالب وتفصيل كل تمرين
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

DEFAULT_FOLDER = "واجبات"
ASSIGNMENT_FILE = "واجب.json"
SUBMISSIONS = "تسليمات"

HELP = """عمار واجب — وضع مدرّس: واجب، تسليم، تصحيح، وتقرير (ملفات في مجلد، من غير نت)

  عمار واجب اعمل <اسم> --تمارين 1 3 5      واجب من تمارين اللغة
  عمار واجب سلّم <اسم> --طالب <اسم> --حل مجلد      الطالب بيسلّم حله
  عمار واجب صحّح <اسم>                     يعيد التصحيح وبيطبع النتيجة
  عمار واجب تقرير <اسم>                    جدول درجات الفصل
  --مجلد مجلد                              مكان الواجبات (افتراضي: واجبات)

كل حاجة ملفات في المجلد: واجب.json وملف لكل طالب في تسليمات/.
حل الطالب مجلد فيه ملف لكل تمرين باسم <رقم التمرين>.apl (ولو الواجب تمرين
واحد، ممكن ملف واحد). مفيش حسابات ومفيش شبكة ومفيش سيرفر.
"""


def _folder(path=None):
    return Path(path or DEFAULT_FOLDER).expanduser()


def assignment_path(folder, name):
    return _folder(folder) / name / ASSIGNMENT_FILE


def read_assignment(folder, name):
    """الواجب كـ dict، أو None لو مش موجود."""
    path = assignment_path(folder, name)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def create(name, exercises, folder=None, titles=None):
    """يعمل واجب. بيرجّع (المسار، رسالة خطأ)."""
    from core import exercises as exercise_bank
    numbers = []
    for item in exercises:
        try:
            number = int(item)
        except (TypeError, ValueError):
            return None, f'رقم تمرين مش مفهوم: {item}'
        if not 1 <= number <= len(exercise_bank.EXERCISES):
            return None, (f'مفيش تمرين رقم {number}. التمارين من 1 لـ '
                          f'{len(exercise_bank.EXERCISES)}: عمار تمارين')
        if number not in numbers:
            numbers.append(number)
    if not numbers:
        return None, 'حدد التمارين. مثال: عمار واجب اعمل واجب1 --تمارين 1 3'
    path = assignment_path(folder, name)
    if path.is_file():
        return None, f'فيه واجب بالاسم ده بالفعل: {path}'
    data = {"name": name, "exercises": numbers,
            "titles": [exercise_bank.EXERCISES[number - 1]['title'] for number in numbers]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return path, ''


def _sources(data, solution):
    """ملف حل لكل تمرين. بيرجّع (dict تمرين→كود، رسالة خطأ).

    الحل ممكن يكون مجلد فيه <رقم التمرين>.apl، أو ملف واحد لو الواجب تمرين واحد.
    """
    path = Path(solution).expanduser()
    numbers = [int(number) for number in data.get("exercises") or []]
    if path.is_dir():
        sources = {}
        missing = []
        for number in numbers:
            item = path / f"{number}.apl"
            if item.is_file():
                sources[number] = item.read_text(encoding="utf-8", errors="replace")
            else:
                missing.append(item.name)
        if missing:
            return None, (f'ناقص حل تمرين في {path}: ' + '، '.join(missing)
                          + ' (كل تمرين في ملف <رقمه>.apl)')
        return sources, ''
    if not path.is_file():
        return None, f'مفيش ملف حل في: {path}'
    if len(numbers) != 1:
        return None, (f'الواجب فيه {len(numbers)} تمارين، فالتسليم لازم يكون مجلد فيه '
                      + '، '.join(f"{number}.apl" for number in numbers))
    return {numbers[0]: path.read_text(encoding="utf-8", errors="replace")}, ''


def submit(name, student, solution, folder=None):
    """يستلم حل طالب، يصحّحه، ويكتب النتيجة. بيرجّع (السجل، رسالة خطأ)."""
    from core import exercises as exercise_bank
    data = read_assignment(folder, name)
    if data is None:
        return None, f'مفيش واجب اسمه {name}. اعمله: عمار واجب اعمل {name} --تمارين 1'
    if not student or not str(student).strip():
        return None, 'حدد اسم الطالب: --طالب اسم'
    sources, error = _sources(data, solution)
    if sources is None:
        return None, error
    record = grade(data, sources, exercise_bank)
    record["student"] = str(student).strip()
    record["solution"] = str(solution)
    path = _folder(folder) / name / SUBMISSIONS / (str(student).strip() + '.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return record, ''


def grade(data, sources, exercise_bank=None):
    """يصحّح حل طالب: كود لكل تمرين، والدرجة عدد التمارين اللي عدّت."""
    if exercise_bank is None:
        from core import exercises as exercise_bank
    results = []
    score = 0
    for number in data.get("exercises") or []:
        number = int(number)
        source = sources.get(number, '')
        if not source.strip():
            passed, message = False, 'مفيش حل للتمرين ده'
        else:
            passed, message, _output = exercise_bank.check(number, source)
        if passed:
            score += 1
        results.append({"exercise": number,
                        "title": exercise_bank.EXERCISES[number - 1]['title'],
                        "passed": bool(passed), "message": message})
    return {"assignment": data.get("name"), "score": score,
            "total": len(data.get("exercises") or []), "results": results}


def submissions(folder, name):
    """سجلات التسليم كلها، مرتّبة بالاسم."""
    path = _folder(folder) / name / SUBMISSIONS
    records = []
    if not path.is_dir():
        return records
    for item in sorted(path.glob("*.json")):
        try:
            data = json.loads(item.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            records.append(data)
    return records


def report_rows(records):
    """صفوف التقرير: (الطالب، الدرجة، الكل، تمارين غلط)."""
    rows = []
    for record in records:
        wrong = [str(item["exercise"]) for item in record.get("results") or []
                 if not item.get("passed")]
        rows.append((record.get("student") or '؟', record.get("score") or 0,
                     record.get("total") or 0, '، '.join(wrong) or '—'))
    return rows


def main(argv):
    args = list(argv)
    if not args or any(item in ('-h', '--help', 'مساعدة') for item in args):
        print(HELP)
        return 0 if args else 2
    action = args[0]
    rest = args[1:]
    folder = None
    student = None
    solution = None
    numbers = []
    for flag, key in (('--مجلد', 'folder'), ('--folder', 'folder'), ('--طالب', 'student'),
                      ('--student', 'student'), ('--حل', 'solution'), ('--solution', 'solution')):
        while flag in rest:
            at = rest.index(flag)
            if at + 1 >= len(rest):
                print(f'حدد القيمة بعد {flag}.', file=sys.stderr)
                return 2
            value = rest[at + 1]
            del rest[at:at + 2]
            if key == 'folder':
                folder = value
            elif key == 'student':
                student = value
            else:
                solution = value
    if '--تمارين' in rest:
        at = rest.index('--تمارين')
        numbers = []
        for item in rest[at + 1:]:
            if item.startswith('-'):
                break
            numbers.append(item)
        del rest[at:]
    plain = [item for item in rest if not item.startswith('-')]
    if action in ('اعمل', 'create'):
        if not plain:
            print('حدد اسم الواجب. مثال: عمار واجب اعمل واجب1 --تمارين 1 3', file=sys.stderr)
            return 2
        path, error = create(plain[0], numbers, folder=folder)
        if path is None:
            print(error, file=sys.stderr)
            return 1
        data = read_assignment(folder, plain[0]) or {}
        print(f'اتعمل الواجب {plain[0]} في: {path}')
        for number, title in zip(data.get("exercises") or [], data.get("titles") or []):
            print(f'  تمرين {number}: {title}')
        print('  الطلبة بيسلّموا مجلد فيه ملف لكل تمرين (رقم-التمرين.apl) بـ: '
              f'عمار واجب سلّم {plain[0]} --طالب اسم --حل مجلد')
        return 0
    if action in ('سلّم', 'سلّم', 'submit'):
        if not plain:
            print('حدد اسم الواجب. مثال: عمار واجب سلّم واجب1 --طالب سارة --حل حل-سارة/',
                  file=sys.stderr)
            return 2
        record, error = submit(plain[0], student, solution, folder=folder)
        if record is None:
            print(error, file=sys.stderr)
            return 1
        print(f'{record["student"]}: {record["score"]}/{record["total"]}')
        for item in record["results"]:
            mark = 'صح' if item["passed"] else 'غلط'
            print(f'  تمرين {item["exercise"]} ({item["title"]}): {mark}'
                  + ('' if item["passed"] else f' — {item["message"]}'))
        return 0
    if action in ('صحّح', 'صحح', 'grade'):
        if not plain:
            print('حدد اسم الواجب.', file=sys.stderr)
            return 2
        data = read_assignment(folder, plain[0])
        if data is None:
            print(f'مفيش واجب اسمه {plain[0]}.', file=sys.stderr)
            return 1
        records = submissions(folder, plain[0])
        if not records:
            print('مفيش تسليمات لسه.')
            return 0
        for record in records:
            print(f'{record.get("student") or "؟"}: '
                  f'{record.get("score") or 0}/{record.get("total") or 0}')
        return 0
    if action in ('تقرير', 'report'):
        if not plain:
            print('حدد اسم الواجب.', file=sys.stderr)
            return 2
        data = read_assignment(folder, plain[0])
        if data is None:
            print(f'مفيش واجب اسمه {plain[0]}.', file=sys.stderr)
            return 1
        records = submissions(folder, plain[0])
        print(f'واجب {plain[0]}: {len(data.get("exercises") or [])} تمرين، '
              f'{len(records)} تسليم')
        if not records:
            return 0
        print()
        print('الطالب                 الدرجة   غلط فيه')
        for student, score, total, wrong in report_rows(records):
            print(f'{student:<22} {score}/{total:<6} {wrong}')
        average = sum(row[1] for row in report_rows(records)) / len(records)
        print()
        print(f'متوسط الفصل: {average:.1f} من {records[0].get("total") or 0}')
        return 0
    print(f'أمر غير معروف: {action}', file=sys.stderr)
    print(HELP)
    return 2


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
