"""فحص أمان قبل التشغيل: يقول إن البرنامج بيستخدم eval أو os.system أو شبكة.

ده فحص **ثابت** بيقرا الكود قبل ما البرنامج يشتغل، مش منع. المنع وقت التشغيل
في `core/sandbox.py` بـaudit hook، والاتنين مالهمش علاقة ببعض.

بيشتغل إزاي: البرنامج بيترجم لبايثون، وبنمشي على شجرة الكود بـ`ast` وندوّر
على النداءات الخطرة. الشجرة بتشوف النداءات بس، فالاسم اللي جوه نص أو تعليق
مش بيتحسب (وده اللي بيمنع الإنذارات الكدابة). وكل حاجة بنلاقيها بترجع برقم
سطر APL بتاعك، مش رقم سطر جوه الكود المولّد.

دوال الـruntime اللي بتلمس الشبكة أو بتشغّل برامج (`_apl_fetch` اللي ورا
`طلب`، ودوال المقابس) بتتعرف من `core/runner/runtime.py` نفسه: أي دالة
مساعد بتستورد socket أو urllib أو subprocess وأخواتهم بتتحسب خطرة. فلو حد
ضاف مساعد شبكة جديد بكرة، الفحص بيلقطه من غير ما حد يفتكر يحدّث الجدول.

الحد بصراحة: ده فحص للنداءات الظاهرة. كود بيبني اسم الدالة من نص
(`getattr(...)`، أو `__import__` جوه دالة مساعدة) مش هيتلقط. عشان كده هو
تحذير قبل التشغيل، مش ضمان، والرمل هو اللي بيمنع فعلًا.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

#: كود الخروج لما الفحص الصارم يمنع التشغيل.
UNSAFE = 8

#: نداءات بايثون تستاهل تحذير قبل التشغيل: (البادئة, الشرح).
RISKY = (
    ("eval", "تنفيذ كود من نص"),
    ("exec", "تنفيذ كود من نص"),
    ("compile", "تجميع كود من نص"),
    ("__import__", "تحميل مكتبة بالاسم"),
    ("os.system", "تشغيل أمر نظام"),
    ("os.popen", "تشغيل أمر نظام"),
    ("os.exec", "تشغيل برنامج خارجي"),
    ("os.spawn", "تشغيل برنامج خارجي"),
    ("os.fork", "تفريع عملية"),
    ("subprocess", "تشغيل برنامج خارجي"),
    ("pty.spawn", "تشغيل برنامج خارجي"),
    ("ctypes", "تحميل مكتبة أصلية"),
    ("socket", "شبكة"),
    ("ssl", "شبكة"),
    ("urllib", "شبكة"),
    ("http.client", "شبكة"),
    ("requests", "شبكة"),
    ("httpx", "شبكة"),
    ("ftplib", "شبكة"),
    ("smtplib", "شبكة"),
    ("imaplib", "شبكة"),
    ("telnetlib", "شبكة"),
    ("asyncio.open_connection", "شبكة"),
    ("pickle.load", "تحميل كائنات بايثون (بتنفّذ كود وقت التحميل)"),
)

#: مكتبات لو دالة مساعدة في الـruntime بتستوردها، فالنداء عليها تحذير.
MODULES = {
    "socket": "شبكة",
    "ssl": "شبكة",
    "urllib": "شبكة",
    "http": "شبكة",
    "ftplib": "شبكة",
    "smtplib": "شبكة",
    "imaplib": "شبكة",
    "telnetlib": "شبكة",
    "subprocess": "تشغيل برنامج خارجي",
    "ctypes": "تحميل مكتبة أصلية",
}

_RUNTIME = Path(__file__).resolve().parent / "runner" / "runtime.py"
_helpers = None


def runtime_source():
    """نص البرولوج اللي بيتحط قبل كل برنامج: `runtime.py` بيحفظه في نص، مش دوال."""
    try:
        text = _RUNTIME.read_text(encoding="utf-8")
    except OSError:
        return ""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return ""
    for node in tree.body:
        if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str) and "def _apl_" in node.value.value):
            return node.value.value
    return ""


def helpers():
    """{اسم الدالة المساعدة: الشرح} لكل دالة في الـruntime بتلمس الشبكة أو التشغيل."""
    global _helpers
    if _helpers is not None:
        return _helpers
    found = {}
    source = runtime_source()
    try:
        tree = ast.parse(source) if source else None
    except SyntaxError:
        tree = None
    for node in (tree.body if tree else []):
        if not isinstance(node, ast.FunctionDef) or not node.name.startswith("_apl_"):
            continue
        for inner in ast.walk(node):
            if isinstance(inner, ast.Import):
                names = [alias.name for alias in inner.names]
            elif isinstance(inner, ast.ImportFrom):
                names = [inner.module or ""]
            elif isinstance(inner, ast.Name):
                # مكتبة في الـruntime بتبقى اسم جاهز (lazy module)، مش import جوه الدالة.
                names = [inner.id]
            else:
                continue
            for name in names:
                label = MODULES.get(name.split(".")[0])
                if label and node.name not in found:
                    found[node.name] = label
    _helpers = found
    return found


#: كلمات لو ماظهرتش في النص خالص، مش محتاجين نترجم البرنامج عشان نفحصه.
#: أكتر من اللازم عن قصد: اللي بيعدّي منها بيدخل الفحص الكامل، واللي مابيعدّيش
#: مضمون إنه مالوش نداء خطر.
HINTS = ("eval", "exec", "compile", "__import__", "os.", "subprocess", "pty",
         "ctypes", "socket", "ssl", "urllib", "http", "requests", "httpx",
         "ftplib", "smtplib", "imaplib", "telnetlib", "asyncio", "pickle",
         "_apl_", "طلب", "اتصال", "مقبس", "بريد")


def _name_of(node):
    """اسم النداء بنقطه: os.system، requests.get، eval."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return ""


def label_for(name, table=None):
    """شرح النداء ده لو بيستاهل تحذير، وإلا None."""
    if not name:
        return None
    for prefix, label in RISKY:
        if name == prefix or name.startswith(prefix + "."):
            return label
    if "." in name:
        return None
    # جدول الدوال المساعدة كل مفاتيحه _apl_*، فمفيش داعي نبنيه (بنقرا runtime.py
    # ونحلله) إلا لو النداء نفسه _apl_*. البرامج العادية بتخلص من غير التكلفة دي.
    if not name.startswith("_apl_"):
        return None
    return (helpers() if table is None else table).get(name)


def _findings(tree, mapping):
    found, seen = [], set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _name_of(node.func)
        label = label_for(name)
        if not label:
            continue
        line = mapping.get(node.lineno, node.lineno)
        if (line, label) in seen:
            continue
        seen.add((line, label))
        found.append((line, name, label))
    found.sort()
    return found


def scan(source):
    """[(سطر APL, اسم النداء, الشرح)] — بترجم البرنامج الأول، للمسارات اللي معاها نص APL بس."""
    text = source or ""
    # قبل أي ترجمة: لو مفيش ولا كلمة من دول في النص، مفيش خطر ومش محتاجين
    # نحمّل المترجم أصلًا (برنامج مخزّن بيبدأ من غير ما يلمس الترجمة).
    if not any(hint in text for hint in HINTS):
        return []
    from core.runner.compiler import transpile
    from core.runner.debugger import line_map

    try:
        python = transpile(text)
        tree = ast.parse(python)
    except Exception:  # noqa: BLE001 - برنامج مكسور: المترجم هو اللي هيقول
        return []
    return _findings(tree, line_map(python))


def scan_python(python):
    """زي scan بس على البايثون اللي المترجم طلعه خلاص.

    مسار التشغيل بيستخدم دي: الترجمة بتتعمل مرة واحدة في Compilation، والفحص
    بيمشي على نفس الناتج بدل ما يترجم البرنامج تاني (كان بيضيف ~20 ms لكل تشغيل).
    """
    from core.runner.debugger import line_map

    try:
        tree = ast.parse(python)
    except SyntaxError:
        return []
    return _findings(tree, line_map(python))


def gate(source, filename="", strict=False, stream=None):
    """يطبع التحذيرات قبل التشغيل. بيرجع 0، أو UNSAFE لو صارم وفيه حاجة."""
    return _report(scan(source), strict=strict, stream=stream)


def gate_python(python, strict=False, stream=None):
    """زي gate، بس على البايثون المولّد الجاهز (مسار التشغيل)."""
    return _report(scan_python(python), strict=strict, stream=stream)


def _report(findings, strict=False, stream=None):
    if not findings:
        return 0
    stream = stream or sys.stderr
    for line, name, label in findings:
        stream.write("  تحذير أمان: سطر %d — %s (%s)\n" % (line, label, name))
    if strict:
        stream.write("  البرنامج ماشتغلش: %d حاجة محتاجة انتباه، وانت اخترت --أمان-صارم.\n"
                     % len(findings))
        return UNSAFE
    stream.write("  بيكمّل عادي. لو عايز تمنع التشغيل: --أمان-صارم.\n")
    return 0
