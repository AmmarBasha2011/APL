"""عمار شغل ملف.apl --رمل: تشغيل كود مش موثوق في صندوق مقفول.

الصندوق بيمنع أربع حاجات افتراضيًا: الكتابة بره مجلد تشغيل مؤقت، الشبكة،
تشغيل برامج تانية (subprocess)، وتحميل مكتبات بايثون الأصلية (ctypes).
وبيحط سقف للذاكرة والوقت.

بيشتغل إزاي: البرنامج بيتشغّل في عملية بايثون منفصلة، وجوّاها بنحط audit hook
(حاجة رسمية في بايثون 3.8+) بيرفض العمليات دي قبل ما تحصل. الحاجات المسموحة:
القراءة من أي مكان (المكتبات والملفات المحتاجة للقراءة)، والكتابة جوه مجلد
التشغيل بس.

حدود لازم تتقال بصراحة: ده مش عزل على مستوى نظام التشغيل (مش حاوية ولا
namespace). بيوقف الكود العادي اللي بيحاول يكتب أو يتصل بالشبكة، لكنه مش
مضاد لخصم مصمم يستغل ثغرة في بايثون نفسها. لو محتاج عزل حقيقي: شغّله في
حاوية أو جهاز منفصل.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

VIOLATION = 7
TIMEOUT = 124

#: كل محاولة منعها الرمل بتتكتب هنا، والمدرّس يقدر يقراها بعد الحصة.
LOG_NAME = "sandbox-blocked.jsonl"

#: الكتابة في السجل نفسها بتفتح ملف، والفتح ده بيمر على نفس الـ audit hook.
#: من غير العلامة دي، تسجيل محاولة بيفجّر محاولة تانية… لحد ما الاستدعاء المتكرر يقع.
_RECORDING = False

DEFAULT_SECONDS = 10
DEFAULT_MEMORY_MB = 512

HELP = """عمار شغل ملف.apl --رمل — تشغيل كود مش موثوق في صندوق مقفول

  عمار شغل برنامج.apl --رمل                منع الكتابة بره مجلد مؤقت، ومنع الشبكة
                                           وتشغيل برامج تانية، وسقف 10 ثانية و512 م.ب
  --أمان-صارم                              امنع التشغيل لو الكود فيه eval أو os.system أو شبكة
  --مهلة ثانية                             سقف الوقت (0 = من غير سقف)
  --ذاكرة م.ب                              سقف الذاكرة
  --نت                                     اسمح بالشبكة
  --كتابة                                  اسمح بالكتابة في أي مكان
  --مجلد مسار                              مجلد التشغيل (الافتراضي مجلد مؤقت بيتمسح)

رموز الخروج: 0 تمام، 1 خطأ في البرنامج، 7 محاولة اتمنعت، 8 فحص الأمان منع التشغيل، 124 الوقت خلص.

كل محاولة اتمنعت بتتكتب في سجل على القرص مع وقتها والملف اللي حاول، وملخصها
بيطلع في آخر التشغيل. تشوف السجل كله بـ: عمار رمل السجل [--الكل] [--json]

أذونات المكتبة: مكتبة مسطّبة فيها apl-library.json بتعلن اللي محتاجاه، زي
{"أذونات": ["شبكة"]}. لو البرنامج بيستورد مكتبة معلنة شبكة، الشبكة بتتفتح
للتشغيل ده ويقول السبب. المكتبة اللي مش معلنة بتفضل الشبكة عليها مقفولة،
والرسالة بتقول للمؤلف إزاي يعلنها. إعلان «ملفات» بيتسجل ويظهر في الرسالة،
والكتابة بتفضل جوه مجلد التشغيل لكل المكتبات.
"""

#: أحداث بايثون اللي بنراقبها. أي حدث منهم بيتشيك قبل ما يحصل.
BLOCKED_EVENTS = {
    "os.system": "تشغيل أمر نظام",
    "os.exec": "تشغيل عملية",
    "os.posix_spawn": "تشغيل عملية",
    "os.spawn": "تشغيل عملية",
    "os.fork": "تفريع عملية",
    "os.forkpty": "تفريع عملية",
    "subprocess.Popen": "تشغيل برنامج خارجي",
    "pty.spawn": "تشغيل برنامج خارجي",
    "ctypes.dlopen": "تحميل مكتبة أصلية",
    "ctypes.dlsym": "تحميل دالة أصلية",
    "socket.connect": "اتصال شبكة",
    "socket.getaddrinfo": "بحث شبكة",
    "socket.gethostbyname": "بحث شبكة",
    "socket.sendto": "إرسال شبكة",
}

#: عمليات الملفات: كلها مسموحة جوه مجلد التشغيل بس.
PATH_EVENTS = {
    "os.remove": "حذف ملف",
    "os.rename": "نقل ملف",
    "os.mkdir": "إنشاء مجلد",
    "os.rmdir": "حذف مجلد",
    "os.chmod": "تغيير صلاحيات",
    "os.chown": "تغيير مالك",
    "os.link": "ربط ملف",
    "os.symlink": "ربط رمزي",
    "os.truncate": "قص ملف",
    "os.utime": "تغيير وقت ملف",
}

_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC


class Policy:
    """اللي مسموح واللي ممنوع في الرمل."""

    def __init__(self, write_roots=(), allow_network=False, allow_write=False):
        self.write_roots = [Path(p).resolve() for p in write_roots]
        self.allow_network = allow_network
        self.allow_write = allow_write

    def may_write(self, path):
        if self.allow_write:
            return True
        if not path:
            return True
        # /dev/null مش تخزين: رسائل التشخيص بتكتب فيه.
        if str(path) == os.devnull:
            return True
        try:
            target = Path(os.fspath(path)).resolve()
        except (TypeError, ValueError, OSError):
            return True
        return any(target == root or root in target.parents for root in self.write_roots)


def log_file() -> Path:
    """مكان سجل المحاولات الممنوعة: جوه مجلد APL، زي عدّاد الأخطاء."""
    from core.homedir import apl_home
    return apl_home() / LOG_NAME


def record(path, program, what, detail=""):
    """بتضيف محاولة ممنوعة للسجل على القرص. لو الكتابة فشلت، التشغيل بيكمل."""
    global _RECORDING
    entry = {"الوقت": datetime.now().astimezone().isoformat(timespec="seconds"),
             "الملف": str(program or ""),
             "العملية": str(what),
             "التفصيل": str(detail or "")}
    if _RECORDING:
        return entry
    _RECORDING = True
    try:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass
    finally:
        _RECORDING = False
    return entry


def attempts(path=None, limit=None):
    """المحاولات المسجلة، الأقدم الأول. limit بياخد آخر كام واحدة."""
    target = Path(path) if path else log_file()
    if not target.is_file():
        return []
    rows = []
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows[-limit:] if limit else rows


def _write_intent(mode, flags):
    if isinstance(mode, str) and any(ch in mode for ch in "wax+"):
        return True
    if isinstance(flags, int) and flags & _WRITE_FLAGS:
        return True
    return False


def _readable(value):
    """تفصيل المحاولة كنص مقروء: os.system بيوصل بايتات، والتقرير مش مكان لـ repr."""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value or "")


def install(policy, stderr=None, log=None, program=""):
    """يحط الـ audit hook. بيرجع عدد المحاولات الممنوعة (قايمة بتتحدث)."""
    blocked = []
    stream = stderr or sys.stderr

    def refuse(what, detail=""):
        blocked.append(what)
        if log:
            record(log, program, what, _readable(detail))
        try:
            stream.write("الرمل منع: %s%s\n" % (what, (" — " + str(detail)) if detail else ""))
            stream.flush()
        finally:
            os._exit(VIOLATION)

    def hook(event, args):
        if _RECORDING:   # سطر السجل نفسه مش محاولة من البرنامج
            return
        if event == "open":
            path, mode, flags = (list(args) + [None, None, None])[:3]
            if _write_intent(mode, flags) and not policy.may_write(path):
                refuse("كتابة ملف بره مجلد التشغيل", path)
            return
        label = BLOCKED_EVENTS.get(event)
        if label:
            if policy.allow_network and label in ("اتصال شبكة", "بحث شبكة", "إرسال شبكة"):
                return
            refuse(label, args[0] if args else "")
        label = PATH_EVENTS.get(event)
        if label:
            target = args[0] if args else ""
            if not policy.may_write(target):
                refuse(label + " بره مجلد التشغيل", target)

    sys.addaudithook(hook)
    return blocked


def _limit_memory(megabytes):
    """سقف ذاكرة للعملية الحالية. مش موجود على ويندوز، وبيرجع False هناك."""
    try:
        import resource
    except ImportError:
        return False
    limit = int(megabytes) * 1024 * 1024
    try:
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    except (ValueError, OSError):
        return False
    return True


def child(argv):
    """جوه العملية المنفصلة: يقرا الخطة، يحط الحدود، ويشغّل البرنامج."""
    from argparse import ArgumentParser

    parser = ArgumentParser(add_help=False)
    parser.add_argument("--work", required=True)
    parser.add_argument("--home", required=True)
    parser.add_argument("--allow-write", action="append", default=[])
    parser.add_argument("--allow-network", action="store_true")
    parser.add_argument("--allow-any-write", action="store_true")
    parser.add_argument("--memory", type=int, default=DEFAULT_MEMORY_MB)
    parser.add_argument("--log", default="")
    parser.add_argument("rest", nargs="*")
    options = parser.parse_args(argv)
    program, program_args = _split(options.rest)
    if not program:
        print("الرمل: مفيش ملف", file=sys.stderr)
        return 2
    _limit_memory(options.memory)
    policy = Policy(write_roots=[options.work, options.home, *options.allow_write],
                    allow_network=options.allow_network, allow_write=options.allow_any_write)
    install(policy, log=options.log or None, program=program)
    from core.runner.execution import execute_file
    try:
        execute_file(program, program_args)
    except SystemExit as exit_signal:
        return int(exit_signal.code or 0)
    return 0


def _split(items):
    """(ملف البرنامج, وسايطه) من قايمة فيها فاصل -- اختياري."""
    items = list(items)
    if "--" in items:
        index = items.index("--")
        items = items[:index] + items[index + 1:]
    if not items:
        return None, []
    return items[0], items[1:]


def run(program, program_args=(), seconds=DEFAULT_SECONDS, memory=DEFAULT_MEMORY_MB,
        allow_network=False, allow_write=False, work_dir=None, keep=False, libraries=None):
    """يشغّل برنامج APL في الرمل. بيرجع (رمز الخروج, مسار مجلد التشغيل)."""
    program = Path(program).resolve()
    if not program.is_file():
        print(f"مفيش ملف اسمه {program}", file=sys.stderr)
        return 2, None
    root = Path(work_dir).resolve() if work_dir else Path(tempfile.mkdtemp(prefix="apl-sandbox-"))
    work = root / "تشغيل"
    home = root / "home"
    tmp = root / "tmp"
    for folder in (work, home, tmp):
        folder.mkdir(parents=True, exist_ok=True)
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "PYTHONPATH": str(Path(__file__).resolve().parent.parent),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUTF8": "1",
        "APL_HOME": str(home),
        "HOME": str(home),
        "TMPDIR": str(tmp),
        "TEMP": str(tmp),
        "TMP": str(tmp),
        "APL_SANDBOX": "1",
        # ترجمة مخزنة جنب الملف الأصلي = كتابة بره الرمل، فبنطفي الكاش هنا.
        "APL_NO_CACHE": "1",
    }
    # البرنامج اللي بيستورد مكتبة محتاج يشوف المكتبات المسطّبة، وإلا الاستيراد
    # بيفشل جوه الرمل. بنمرّر مجلد المكتبات نفسه (قراءة بس) لما يكون في
    # مكتبة مستوردة، وبنمرّره عشان أذونات المكتبة تتنفّذ.
    if libraries:
        env["APL_LIBRARIES"] = str(libraries)
    log = log_file()
    before = len(attempts(log))
    command = [sys.executable, "-m", "core.sandbox", "--child", "--work", str(work),
               "--home", str(home), "--memory", str(memory), "--log", str(log)]
    if allow_network:
        command.append("--allow-network")
    if allow_write:
        command.append("--allow-any-write")
    command += [str(program), "--", *[str(a) for a in program_args]]
    print(f"الرمل: {program.name} — مجلد التشغيل {work}")
    try:
        done = subprocess.run(command, cwd=str(work), env=env, text=True,
                              encoding="utf-8", errors="replace",
                              timeout=seconds or None)
    except subprocess.TimeoutExpired:
        print(f"الوقت خلص ({seconds} ثانية) — البرنامج اتوقف.", file=sys.stderr)
        return TIMEOUT, work
    if done.returncode == VIOLATION:
        print_blocked(log, before)
        return VIOLATION, work
    return done.returncode, work


def print_blocked(log, before):
    """ملخص اللي اتمنع في التشغيل ده: العملية والملف والوقت."""
    fresh = attempts(log)[before:]
    if not fresh:
        return
    word = "محاولة" if len(fresh) == 1 else "محاولات"
    print(f"الرمل منع {len(fresh)} {word} — السجل: {log}")
    for entry in fresh[:5]:
        detail = f" ({entry['التفصيل']})" if entry.get("التفصيل") else ""
        print(f"  {entry.get('الوقت', '')} — {entry.get('العملية', '')}{detail}")
    if len(fresh) > 5:
        print(f"  … وفيه {len(fresh) - 5} كمان في السجل.")


def report(rest):
    """`عمار رمل السجل`: تقرير بكل محاولة منعها الرمل."""
    as_json = any(word in ("--json", "--جيسون") for word in rest)
    everything = any(word in ("--الكل", "--all") for word in rest)
    path = log_file()
    rows = attempts(path, None if everything else 20)
    if as_json:
        print(json.dumps({"السجل": str(path), "المحاولات": rows, "العدد": len(rows)},
                         ensure_ascii=False, indent=2))
        return 0
    if not rows:
        print(f"مفيش محاولات ممنوعة في السجل ({path}).")
        return 0
    print(f"آخر {len(rows)} محاولة منعها الرمل ({path}):")
    for entry in rows:
        detail = f" — {entry.get('التفصيل')}" if entry.get("التفصيل") else ""
        print(f"  {entry.get('الوقت', '')}  {entry.get('العملية', '')}{detail}")
        print(f"     الملف: {entry.get('الملف', '')}")
    if not everything:
        print("السجل كله بـ: عمار رمل السجل --الكل")
    return 0


def main(argv):
    args = list(argv)
    if any(a in ("-h", "--help", "مساعدة") for a in args):
        print(HELP)
        return 0
    if args and args[0] in ("السجل", "سجل", "log", "history"):
        return report(args[1:])
    seconds = DEFAULT_SECONDS
    memory = DEFAULT_MEMORY_MB
    strict = any(a in ("--أمان-صارم", "--strict-safety") for a in args)
    allow_network = any(a in ("--نت", "--net", "--allow-network") for a in args)
    allow_write = any(a in ("--كتابة", "--write", "--allow-write") for a in args)
    work_dir = None
    rest = []
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ("--مهلة", "--timeout") and index + 1 < len(args):
            try:
                seconds = max(0, int(float(args[index + 1])))
            except ValueError:
                return _error(f"مهلة مش رقم: {args[index + 1]}")
            index += 2
            continue
        if arg in ("--ذاكرة", "--memory") and index + 1 < len(args):
            try:
                memory = max(64, int(float(args[index + 1])))
            except ValueError:
                return _error(f"ذاكرة مش رقم: {args[index + 1]}")
            index += 2
            continue
        if arg in ("--مجلد", "--dir", "--work-dir") and index + 1 < len(args):
            work_dir = args[index + 1]
            index += 2
            continue
        if arg in ("--نت", "--net", "--allow-network", "--كتابة", "--write", "--allow-write",
                   "--رمل", "--sandbox", "--أمان-صارم", "--strict-safety"):
            index += 1
            continue
        rest.append(arg)
        index += 1
    if not rest:
        print(HELP)
        return 2
    # نفس فحص الأمان اللي في `عمار شغل`: برنامج بيستخدم eval أو os.system أو شبكة
    # بيتحذّر منه قبل ما يتشغّل، و--أمان-صارم بيمنعه خالص.
    from core import safety
    from core.runner.source import read_source
    try:
        source = read_source(rest[0])
    except Exception:  # noqa: BLE001 - ملف مش موجود أو مكسور: الرمل هو اللي هيقول
        source = ""
    blocked = safety.gate(source, rest[0], strict=strict)
    if blocked:
        return blocked
    # أذونات المكتبات: مكتبة معلنة شبكة بتفتح الشبكة للتشغيل ده، واللي مش
    # معلنة بتفضل مقفولة والرسالة بتقول للمؤلف إزاي يعلنها.
    from core import library_permissions
    granted, lines = library_permissions.note(source)
    for line in lines:
        print(line)
    if 'network' in granted and not allow_network:
        allow_network = True
        print("الرمل: الشبكة مسموحة في التشغيل ده عشان مكتبة مستوردة معلنة شبكة.")
    from core.libraries.registry import library_home
    _total, detail, _unknown = library_permissions.for_source(source)
    uses_libraries = any(folder is not None for folder, _g, _b in detail.values())
    code, _work = run(rest[0], rest[1:], seconds=seconds, memory=memory,
                      allow_network=allow_network, allow_write=allow_write, work_dir=work_dir,
                      libraries=library_home() if uses_libraries else None)
    if code == 0:
        print("خلص من غير مشاكل.")
    elif code == VIOLATION:
        print("اتمنع: البرنامج حاول يعمل حاجة ممنوعة في الرمل (فوق).")
    return code


def _error(message):
    print(message, file=sys.stderr)
    return 2


if __name__ == "__main__":
    arguments = sys.argv[1:]
    if arguments[:1] == ["--child"]:
        raise SystemExit(child(arguments[1:]))
    raise SystemExit(main(arguments))
