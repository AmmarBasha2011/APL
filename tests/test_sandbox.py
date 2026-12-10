"""الرمل: منع الكتابة بره مجلد التشغيل، الشبكة، والوقت.

Usage:  python tests/test_sandbox.py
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

from core import sandbox  # noqa: E402

FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


work = Path(tempfile.mkdtemp(prefix="apl-sandbox-test-"))
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}


def program(name, code):
    path = work / name
    path.write_text(code, encoding="utf-8")
    return path


def run_cli(*args):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(work), timeout=120)


# ---------- وحدات صافية ----------
policy = sandbox.Policy(write_roots=[work])
check("الكتابة جوه المجلد مسموحة", policy.may_write(work / "a.txt"))
check("الكتابة بره ممنوعة", not policy.may_write(Path("/etc/passwd")))
check("مجلد فرعي جوه مسموح", policy.may_write(work / "داخل" / "b.txt"))
check("مسار فاضي مسموح", policy.may_write(""))
check("ملف النظام /dev/null مسموح", policy.may_write(os.devnull))
check("--كتابة بتفتح كل حاجة", sandbox.Policy(write_roots=[work], allow_write=True).may_write("/etc/x"))
check("وضع الكتابة w", sandbox._write_intent("w", None))
check("وضع القراءة r", not sandbox._write_intent("r", None))
check("وضع a+", sandbox._write_intent("a+", None))
check("أعلام O_CREAT", sandbox._write_intent(None, os.O_CREAT | os.O_WRONLY))
check("أعلام قراءة بس", not sandbox._write_intent(None, os.O_RDONLY))
check("_split بفاصل", sandbox._split(["a.apl", "--", "س", "ص"]) == ("a.apl", ["س", "ص"]))
check("_split من غير فاصل", sandbox._split(["a.apl"]) == ("a.apl", []))
check("_split فاضي", sandbox._split([]) == (None, []))

# ---------- من الطرفية ----------
ok = program("سليم.apl", 'اطبع("جوه الرمل")\n')
done = run_cli("شغل", str(ok), "--رمل")
text = clean(done.stdout)
check("برنامج سليم = 0", done.returncode == 0, text + clean(done.stderr))
check("برنامج سليم بيطبع", "جوه الرمل" in text, text)
check("بيقول مجلد التشغيل", "مجلد التشغيل" in text, text)

def apl_path(path):
    """مسار جوه نص APL: كل شرطة مزدوجة، عشان مسار ويندوز فيه \\a و\\b وغيرهم."""
    return str(path).replace("\\", "\\\\")


outside = work / "بره.txt"
bad = program("خطر.apl", f'اكتب("{apl_path(outside)}", "خطر")\nاطبع("كتبت")\n')
done = run_cli("شغل", str(bad), "--رمل")
text = clean(done.stdout + done.stderr)
check("كتابة بره = 7", done.returncode == 7, text)
check("الملف مكتوبش", not outside.exists(), text)
check("الرسالة بتقول إيه اتمنع", "الرمل منع" in text and "كتابة" in text, text)

inside = program("داخل.apl", 'اكتب("نسبي.txt", "تمام")\nاطبع("كتبت جوه")\n')
folder = work / "مجلد-التشغيل"
done = run_cli("رمل", str(inside), "--مجلد", str(folder))
text = clean(done.stdout + done.stderr)
check("كتابة نسبية جوه = 0", done.returncode == 0, text)
check("الملف اتكتب في مجلد التشغيل", (folder / "تشغيل" / "نسبي.txt").is_file(),
      list(folder.rglob("*")) if folder.exists() else "")

net = program("شبكة.apl", 'اطبع(طلب("http://127.0.0.1:9/"))\n')
done = run_cli("شغل", str(net), "--رمل")
text = clean(done.stdout + done.stderr)
check("الشبكة ممنوعة = 7", done.returncode == 7, text)
check("الرسالة بتقول شبكة", "شبكة" in text, text)

done = run_cli("شغل", str(net), "--رمل", "--نت")
text = clean(done.stdout + done.stderr)
check("--نت مابيمنعش الشبكة", done.returncode != 7, text)

write_flag = program("كتابة.apl", f'اكتب("{apl_path(outside)}", "مسموح")\n')
done = run_cli("شغل", str(write_flag), "--رمل", "--كتابة")
text = clean(done.stdout + done.stderr)
check("--كتابة بتسمح بالكتابة بره", done.returncode == 0 and outside.is_file(), text)
outside.unlink(missing_ok=True)

loop = program("لوب.apl", 'طالما 1 == 1:\n    س = 1\n')
done = run_cli("شغل", str(loop), "--رمل", "--مهلة", "2")
text = clean(done.stdout + done.stderr)
check("الوقت خلص = 124", done.returncode == 124, text)
check("الرسالة بتقول الوقت خلص", "الوقت خلص" in text, text)

fails = program("غلط.apl", 'اطبع(مش_موجود)\n')
done = run_cli("شغل", str(fails), "--رمل")
text = clean(done.stdout + done.stderr)
check("خطأ في البرنامج = 1", done.returncode == 1, (done.returncode, text[:300]))
check("خطأ البرنامج بيبان", "مش_موجود" in text, text[:300])

done = run_cli("شغل", str(work / "مفيش.apl"), "--رمل")
check("ملف مش موجود = 2", done.returncode == 2, done.returncode)

done = run_cli("رمل", "--help")
check("--help شغال", done.returncode == 0 and "--نت" in clean(done.stdout), done.stdout[:200])

done = run_cli("مساعدة")
check("الرمل مذكور في المساعدة", "--رمل" in clean(done.stdout), clean(done.stdout)[:200])

# ---------- فحص الأمان قبل التشغيل ----------
safety = __import__("core.safety", fromlist=["safety"])
check("الفحص بيلاقي os.system",
      [(line, label) for line, _name, label in safety.scan('استورد os\nos.system("echo hi")\n')]
      == [(2, "تشغيل أمر نظام")], safety.scan('استورد os\nos.system("echo hi")\n'))
check("الفحص بيلاقي eval",
      [label for _line, _name, label in safety.scan('المتغير ن = eval("1+1")\n')]
      == ["تنفيذ كود من نص"], safety.scan('المتغير ن = eval("1+1")\n'))
check("الفحص بيلاقي الشبكة من طلب",
      [label for _line, _name, label in safety.scan('المتغير ج = طلب("http://127.0.0.1:9/")\n')]
      == ["شبكة"], safety.scan('المتغير ج = طلب("http://127.0.0.1:9/")\n'))
check("اسم خطر جوه نص مش تحذير", safety.scan('اطبع("eval و os.system")\n') == [],
      safety.scan('اطبع("eval و os.system")\n'))
check("القراءة من ملف مش تحذير", safety.scan('المتغير س = اقرأ("a.txt")\n') == [],
      safety.scan('المتغير س = اقرأ("a.txt")\n'))
check("رقم السطر هو سطر APL",
      safety.scan('اطبع("اول")\nاطبع("تاني")\nos.system("echo hi")\n')[0][0] == 3,
      safety.scan('اطبع("اول")\nاطبع("تاني")\nos.system("echo hi")\n'))

# البرنامج النضيف مايحمّلش المترجم أصلًا: التشغيل المخزّن ميتأثرش بالفحص.
probe = subprocess.run([sys.executable, "-c",
                        "import sys; sys.path.insert(0, %r)\n"
                        "from core import safety\n"
                        "safety.scan('اطبع(1)')\n"
                        "print('compiler' if 'core.runner.compiler' in sys.modules else 'clean')"
                        % str(ROOT)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, cwd=str(work), timeout=60)
check("برنامج نضيف مش بيحمّل المترجم", probe.stdout.strip().endswith("clean"),
      (probe.stdout, probe.stderr[-300:]))

risky = program("خطر-امن.apl", 'استورد os\nos.system("echo hi")\nاطبع("شغلت")\n')
done = run_cli("شغل", str(risky))
text = clean(done.stdout + done.stderr)
check("تحذير قبل التشغيل والبرنامج بيكمّل",
      done.returncode == 0 and "تحذير أمان" in text and "شغلت" in text, text)
check("التحذير بيقول سطر إيه", "سطر 2" in text and "تشغيل أمر نظام" in text, text)

done = run_cli("شغل", str(risky), "--أمان-صارم")
text = clean(done.stdout + done.stderr)
check("--أمان-صارم = 8", done.returncode == safety.UNSAFE, (done.returncode, text))
check("--أمان-صارم بيمنع التشغيل فعلًا", "شغلت" not in text, text)

safe = program("سليم-امن.apl", 'اطبع("مفيش خطر")\n')
done = run_cli("شغل", str(safe))
text = clean(done.stdout + done.stderr)
check("برنامج نضيف من غير تحذير", done.returncode == 0 and "تحذير أمان" not in text, text)

done = run_cli("شغل", str(risky), "--رمل")
text = clean(done.stdout + done.stderr)
check("التحذير بييجي مع --رمل كمان", "تحذير أمان" in text, text)
check("الرمل لسه بيمنع = 7", done.returncode == 7, (done.returncode, text))

done = run_cli("رمل", str(risky), "--أمان-صارم")
text = clean(done.stdout + done.stderr)
check("عمار رمل --أمان-صارم = 8", done.returncode == safety.UNSAFE, (done.returncode, text))

# --- أذونات المكتبة (31) --------------------------------------------------------
from core import library_permissions  # noqa: E402

check("أذونات: الحقل العربي بيتقرا", library_permissions.parse({"أذونات": ["شبكة"]})[0] == {"network"})
check("أذونات: الحقل الإنجليزي بيتقرا",
      library_permissions.parse({"permissions": ["network", "files"]})[0] == {"network", "files"})
check("أذونات: نص واحد بيتقبل", library_permissions.parse({"أذونات": "ملفات"})[0] == {"files"})
check("أذونات: إذن مش مفهوم بيتقال",
      library_permissions.parse({"أذونات": ["شبكة", "طيران"]})[1] == ["طيران"])
check("أذونات: مكتبة من غير حقل = مفيش أذونات",
      library_permissions.parse({"name": "x"})[0] == set())
check("أذونات: استيراد ملف .apl مش مكتبة",
      library_permissions.imports_of('استورد "مساعد.apl"\\n') == [])

libs = work / "home" / ".apl" / "libraries"
# مكتبات الاختبار في مجلد مؤقت: APL_LIBRARIES هو اللي بيوجّه المكتبة (وAPL_HOME
# بيوجّه مجلد المستخدم، مش مجلد المكتبات).
os.environ["APL_LIBRARIES"] = str(libs)
env["APL_LIBRARIES"] = str(libs)

MODULE = """NET_FUNCS = {{"{word}": "__import__('socket').create_connection"}}
NET_PATTERN = r"(?<![\\w.\\u0600-\\u06FF])({word})\\s*\\("
"""


def library(name, word, permissions=None):
    folder = libs / name
    folder.mkdir(parents=True)
    meta = {"name": name, "entry": f"{name}_funcs.py"}
    if permissions is not None:
        meta["أذونات"] = permissions
    (folder / "apl-library.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    (folder / f"{name}_funcs.py").write_text(MODULE.format(word=word), encoding="utf-8")
    return folder


library("طلبات", "اتصل_بالشبكة", ["شبكة"])
library("هادية", "اتصل_ساكت")

from core.libraries import registry  # noqa: E402
registry.refresh()

total, _detail, _unknown = library_permissions.for_source('اتصل_بالشبكة(("127.0.0.1", 1))\n')
check("أذونات: مكتبة معلنة شبكة بتدي شبكة", "network" in total, total)

total, _detail, _unknown = library_permissions.for_source("اطبع 1\n")
check("أذونات: برنامج مش بيستعمل مكتبات = مفيش أذونات", total == set(), total)

total, _detail, _unknown = library_permissions.for_source("من طلبات استورد حاجة\n")
check("أذونات: استيراد صريح بالاسم بيتقرا كمان", "network" in total, total)

using_declared = program("بيستعمل_معلنة.apl", 'اتصل_بالشبكة(("127.0.0.1", 1))\n')
using_silent = program("بيستعمل_ساكتة.apl", 'اتصل_ساكت(("127.0.0.1", 1))\n')

done = run_cli("رمل", str(using_declared))
text = clean(done.stdout + done.stderr)
check("مكتبة معلنة شبكة: الرمل بيفتح الشبكة ويقول السبب",
      "معلنة شبكة" in text and "الشبكة مسموحة" in text, text)
check("مكتبة معلنة شبكة: مش بيتمنع بكود 7", done.returncode != 7, (done.returncode, text))

done = run_cli("رمل", str(using_silent))
text = clean(done.stdout + done.stderr)
check("مكتبة مش معلنة: الشبكة بتفضل مقفولة = 7", done.returncode == 7, (done.returncode, text))
check("مكتبة مش معلنة: الرسالة بتقول للمؤلف يعلنها",
      "مش معلنة" in text and "أذونات" in text, text)

# ---------- سجل المحاولات الممنوعة (الميزة 50) ----------
from datetime import datetime  # noqa: E402

blocked_program = program("ممنوع.apl", 'استورد os\nos.system("echo هاي")\n')
done = run_cli("شغل", "ممنوع.apl", "--رمل")
text = clean(done.stdout + done.stderr)
check("الرمل منع المحاولة", done.returncode == 7, (done.returncode, text))
check("الملخص بيطلع في آخر التشغيل وبيقول مكان السجل",
      "الرمل منع" in text and "sandbox-blocked.jsonl" in text, text)

log_path = work / "home" / "sandbox-blocked.jsonl"
check("السجل مكتوب على القرص", log_path.is_file(), str(log_path))


def logged():
    if not log_path.is_file():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


# اختبارات الرمل اللي فوق منعوا محاولات هم كمان، فالقراءة هنا بتبص على محاولات
# الملف ده بالاسم، مش على طول السجل.
mine = [row for row in logged() if str(row.get("الملف", "")).endswith("ممنوع.apl")]
check("السجل فيه المحاولة: العملية والملف والوقت",
      len(mine) == 1 and mine[0].get("العملية") == "تشغيل أمر نظام"
      and bool(datetime.fromisoformat(mine[0].get("الوقت", ""))), mine)
check("تفصيل المحاولة نص مقروء مش repr بايتات",
      "echo" in str(mine[0].get("التفصيل", "")) and "b'" not in str(mine[0].get("التفصيل", "")), mine)

done = run_cli("رمل", "السجل")
text = clean(done.stdout)
check("عمار رمل السجل بيقرا التقرير",
      done.returncode == 0 and "تشغيل أمر نظام" in text and "ممنوع.apl" in text, text)

total_before = len(logged())
run_cli("شغل", "ممنوع.apl", "--رمل")
done = run_cli("رمل", "السجل", "--json")
data = json.loads(clean(done.stdout))
after = [row for row in logged() if str(row.get("الملف", "")).endswith("ممنوع.apl")]
check("السجل بيجمّع المحاولات من كل التشغيلات",
      len(after) == 2 and data.get("العدد") == len(logged()) == total_before + 1, data)

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)
