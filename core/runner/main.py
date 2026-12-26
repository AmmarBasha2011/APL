import sys

# Install lazy library proxies BEFORE anything imports a library module. This is
# what removes the ~41 unconditional imports (and their ~1,956 regex compiles)
# from startup: a module is only executed when one of its Arabic keys is used.
from core.libraries import lazy as _apl_lazy
_apl_lazy.install()

from core.libraries.registry import ENTRIES, module

_library_modules = {entry['name']: module(entry) for entry in ENTRIES}
globals().update({entry['module']: _library_modules[entry['name']] for entry in ENTRIES})

# Respect embedding applications and redirected/captured stdout.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if sys.platform == "win32":
    import ctypes
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleOutputCP(65001)
        kernel32.SetConsoleCP(65001)
    except Exception:
        # No console API (piped output, or not Windows): nothing to set.
        pass


from core.runner.compiler import transpile
from core.runner.errors import _ar_message, _get_error_ar
from core.runner.runtime import _RUNTIME

# Still importable from here: core.cli (__version__, run_repl, print_help,
# print_library_help), core.testing (_RUNTIME), the LSP (_get_error_ar) and the
# _RUNTIME prologue itself (_ar_message) all go through core.runner.main.
__all__ = [
    "transpile", "_ar_message", "_get_error_ar", "_RUNTIME", "__version__",
    "run_file", "run_repl", "print_help", "print_library_help",
    "transpile_to_code",
]

def run_file(filepath: str):
    from core.runner.execution import execute_file
    execute_file(filepath)

def transpile_to_code(source: str) -> str:
    return transpile(source)


def _library_folder_hint():
    """Where installed libraries live."""
    from core.libraries.registry import library_home
    return library_home()


def print_library_help():
    """Print the Arabic vocabulary of every installed library."""
    if not ENTRIES:
        print("مفيش مكتبات مثبتة، فمفيش كلمات إضافية تعرضها.")
        return
    for _entry in ENTRIES:
        _mod = _library_modules[_entry['name']]
        _lines = []
        for _attr in dir(_mod):
            if _attr.endswith('_HELP'):
                _value = getattr(_mod, _attr)
                if isinstance(_value, (list, tuple)):
                    _lines = list(_value)
                    break
        print(f"  # مكتبة {_entry['name']}")
        for _line in _lines:
            print(f"    {_line}")
        print()


def print_help():
    """Print help information"""
    print("APL - Ammar Programming Language")
    print("مبنية على Python - رخصة PSF-2.0 | https://www.python.org/psf/license/")
    print()
    print("الاستخدام:")
    print("  عمار شغل ملف.apl [وسائط]   تشغيل برنامج APL")
    print("  عمار فحص ملف.apl           فحص الصياغة بدون تشغيل")
    print("  عمار ترجمة ملف.apl         طباعة كود Python المترجم")
    print("  عمار طرفية                 موجه تفاعلي")
    print("  عمار -c '<كود>'            تنفيذ كود مباشرة")
    print("  عمار بناء ملف.apl          ملف تنفيذي مستقل للبرنامج")
    print("  عمار تتبع ملف.apl          عرض كل سطر بيتنفّذ")
    print("  عمار مصحح ملف.apl          مصحح خطوة بخطوة (--توقف 3,7 أو اسم دالة، وتوقف 3 لو شرط، و--راقب تعبير)")
    print("  عمار فحص-الجودة مسار       ملاحظات الجودة: استيراد/متغير مش مستخدم، كود ميت... (--json)")
    print("  عمار نظّف-كود ملف.apl     يشيل الاستيراد اللي مش مستخدم والمتغير اللي مش بيتقرا (--جرّب، --خرج ملف)")
    print("  عمار قارن أول تاني        مقارنة ناتج برنامجين أو ملفين سطر بسطر (--ملخص، --سياق N)")
    print("  عمار تحويل-أرقام ملف.apl     الأرقام في الكود بين الهندية واللاتينية (--إلى-هندية، --إلى-لاتينية، --جرّب، --خرج)")
    print("  عمار مثال-عشوائي           مثال واحد للتمرين اليومي (--يومي يثبّته طول اليوم، --بحث كلمة، --بذرة رقم)")
    print("  عمار تصدير-pdf ملف.apl    كود عربي من اليمين في PDF للطباعة (--خرج، --عنوان، --خط، --حجم)")
    print("  عمار فحص-أنواع ملف.apl     فحص تلميحات الأنواع قبل التشغيل (اختياري، وبيشغّل mypy لو مسطّب)")
    print("  عمار بروفايل ملف.apl       أبطأ الأسطر في البرنامج (--أعلى 10، و--ذاكرة للذاكرة)")
    print("  عمار اختبار [مسار]         اختبارات اللغة، و--مهلة سقف وقت، و--junit/--html تقارير، و--عمّال تشغيل متوازي (مفعّل بالأمر)")
    print("  عمار تنسيق مسار            تنسيق الكود (--كتابة يحفظ، --تحقق للـ CI، --فرق يعرض الفرق)")
    print("  عمار شغل ملف.apl --راقب    يعيد التشغيل كل ما الملف يتغير")
    print("  عمار شغل ملف.apl --أمان-صارم   يمنع التشغيل لو الكود فيه eval أو os.system أو شبكة")
    print("  عمار شغل ملف.apl --بدون-أمان-صارم   يلغي strict = true اللي في apl.toml")
    print("  عمار بلاغ                  بلاغ عن آخر عطل (بيسألك قبل ما يفتح GitHub)")
    print("  عمار افحص-العطل            طرفية على متغيرات آخر عطل")
    print("  عمار dap                   خادم تصحيح لـVS Code على stdio (VS Code هو اللي بيشغّله)")
    print("  عمار مسار ثبت              إضافة عمار للـ PATH")
    print("  عمار مشروع جديد <اسم>      مجلد مشروع جديد")
    print("  عمار مشروع من-وصف \"بوت بيرد على أسئلة\"   مشروع من وصف بالعربي (قواعد كلمات، مش نموذج لغوي)")
    print("  عمار مشروع تشغيل           تشغيل المشروع الحالي")
    print("  عمار مشروع قفل             apl.lock في جذر المشروع: النسخ اللي المشروع بيستخدمها")
    print("  عمار مشروع استعادة         ثبّت النسخ اللي في apl.lock على أي جهاز (بيعمل بيئة للمشروع لو مش موجودة)")
    print("  عمار ثبت <اسم>             تثبيت مكتبة (مثل: عمار ثبت pygments)")
    print("  عمار احذف <اسم>            حذف مكتبة")
    print("  عمار مكتبة تحميل <اسم>     نفس الأمر بالصيغة الطويلة")
    print("  عمار مكتبة قائمة           المكتبات المثبتة")
    print("  عمار مكتبة تحقق <اسم>      المكتبة اللي عندك قديمة ولا لأ، وأمر التحديث")
    print("  عمار مكتبة جرّب <اسم>      نداء حقيقي واحد من المكتبة في مجلد مؤقت")
    print("  عمار مكتبة ناقص <اسم>      أسماء في الحزمة اللي المكتبة بتلفها ومفيش كلمة بتوصلها")
    print("  عمار مكتبة ثغرات [اسم]     ثغرات معروفة في حزم Python اللي جت مع المكتبات (OSV)")
    print("  عمار مكتبة ولّد <حزمة>     مكتبة APL كاملة من حزمة بايثون (كلمات محوّلة حرفياً)")
    print("  عمار درس [رقم]             دروس قصيرة بأمثلة بتشتغل (10 دروس)")
    print("  عمار تمارين [رقم]          تمارين عملية بتتصحّح لوحدها (--حل ملف، وجوه الطرفية: تمرين 3)")
    print("  عمار شرح-خطأ [اسم|كود]     شرح خطأ شائع بالعربي (--الأكواد لكل الأكواد، --الأكثر لأكتر أخطائك)")
    print("  عمار ويب ملف.apl --خرج ملف.html   برنامجك يشتغل في المتصفح والموبايل (Pyodide)")
    print("  عمار شارك ملف.apl                 لينك متصفح للكود + صفحة HTML محلية")
    print("  عمار متجر --ويب [--خرج store.html] [--نجوم]   متجر المكتبات كصفحة ويب فيها بحث وتقييم")
    print("  عمار دفتر جديد|شغّل|من-ملف|حوّل   دفاتر APL: خلايا كود ونص بتشتغل بالترتيب")
    print("  عمار إضافة [قائمة|ثبت ملف.py|احذف اسم]   ملحقات بتضيف أوامر لعمار")
    print("  عمار وثّق [مسار] --خرج docs/API.md   توثيق من تعليقات الكود (Markdown أو --json)")
    print("  عمار من-بايثون ملف.py -o ملف.apl   تحويل كود بايثون لـ APL")
    print("  عمار وصفات [--تحقق|--خرج cookbook.html]   وصفات صغيرة متجرّبة لكل حاجة شائعة")
    print("  عمار متطلبات <ملف.apl>   المكتبات اللي البرنامج محتاجها وأوامر تسطيبها")
    print("  عمار كلمة <كلمة>   شرح كلمة واحدة: مكتبتها، الدالة البايثون، توقيعها، ومثال نداء")
    print("  عمار كلمة --الأكثر   أكتر الكلمات اللي بتسأل عنها، وعدّها (عدّ محلي على جهازك بس)")
    print("  عمار بحث-كلمة <كلمة أو جملة>   بحث في كلمات كل المكتبات (فهرس محلي، --عدد، --بدون-نت، --json)")
    print("  عمار حزمة-بداية [مجلد]   مجلد مشروع APL جاهز: برنامج، اختبار، README")
    print("  عمار حزمة-بداية --مكتبة <اسم>   مجلد حوالين مكتبة: تسطيب، برنامج شغال من كلماتها، واختبار")
    print("  عمار أوفلاين اعمل|ركّب   حزمة مكتبات وحزمها تتركب في فصل من غير نت")
    print("  عمار إكمال bash|zsh|fish|powershell   سكربت إكمال لأوامر عمار في صدفة")
    print("  عمار واجب اعمل|سلّم|تقرير   وضع مدرّس: واجب، تسليم، تصحيح، وتقرير (ملفات في مجلد، من غير نت)")
    print("  عمار تحقق-تنزيل ملف   يتأكد إن ملف التنزيل مطابق لبصمته في SHA256SUMS.txt")
    print("  عمار أمثلة --ويب --خرج examples.html   كل الأمثلة في صفحة واحدة فيها بحث وكود")
    print("  عمار تغطية [--خرج تقرير.html]   أي سطور من كود APL اتشغلت وقت الاختبارات")
    print("  عمار شغل ملف.apl --رمل      تشغيل كود مش موثوق: منع الكتابة بره مجلد مؤقت والشبكة والبرامج التانية")
    print("  عمار تحديث [--تحقق|--نزّل]  آخر إصدار: هل نسختك قديمة، ونزّل ملف التثبيت لجهازك")
    print()
    print("النوافذ (نفس الحاجة في شاشة):")
    from core.cli import ALIASES
    seen = {}
    for alias, command in ALIASES.items():
        if command.startswith('app-') and command not in seen and any('\u0600' <= ch <= '\u06ff' for ch in alias):
            seen[command] = alias
    names = [seen[command] for command in sorted(seen)]
    for start in range(0, len(names), 6):
        print("  عمار " + " · ".join(names[start:start + 6]))
    print("  عمار نسخة                  رقم الإصدار")
    print("  عمار مساعدة                هذه المساعدة")
    print("  عمار مسح-الكاش [مسار]      حذف الترجمات المخزنة (هنا وفي جذر المشروع)")
    print()
    print("  python apl.py ملف.apl      نفس الأمر بدون التثبيت (لو مش مثبت)")
    print()
    print("Environment switches:")
    print("  APL_LANG=ar|en|both  لغة رسائل الأخطاء (ar هي الافتراضية)")
    print("  APL_NO_CACHE=1   Disable the transpilation cache")
    print("  APL_NO_FOLD=1    Disable constant folding")
    print()
    print("ميزات اللغة:")
    print("  حاول: / امسك مثل خطأ: / أخيراً: / ارفع خطأ   معالجة الأخطاء")
    print("  صنف اسم: + دالة_إنشاء(ذات, ...)   الأصناف والكائنات")
    print("  استورد \"ملف.apl\"                   استيراد ملف APL تاني")
    print("  اقرأ/اكتب/ادخل                    ملفات وإدخال من المستخدم")
    print("  دالة_غير_متزامنة + ترقب            asyncio بالعربي")
    print("  متوازي(دالة, قائمة)                تنفيذ على خيوط (شبكة/ملفات/مهلة)")
    print("  multiprocessing مع دالة في الملف   عمليات حقيقية للحساب الخالص")
    print("  (س) => س * 2                       دوال مختصرة")
    print("  [ع * 2 لكل ع في قائمة]             فهم القوائم")
    print("  \"أهلاً {الاسم}\"                      نص منسّق بالقيم")
    print("  عمار لوحده                         موجّه تفاعلي")
    print()
    print("Language keywords:")
    lang_cmds = [
        "المتغير x = y       - متغير",
        "اطبع / اطبع_بدون     - طباعة",
        "ادخل(...)            - إدخال",
        "لو / الا لو / الا    - شرط",
        "طالما شرط:           - while",
        "لكل x في y:          - for",
        "دالة / ارجع          - function / return",
        "سهم x, y: expr       - lambda",
        "مولد / توقف / اكمل   - yield / break / continue",
        "حاول / إمسك          - try / except",
        "تأكد(شرط)            - assert",
        "خاصية / محدد / محدد_حذف - property/setter/deleter",
        "صنف/قاعدة / تمرير    - class / pass",
        "خاص / عام            - private / public",
        "حالة / قيمة / افتراضي - match / case",
        "مع .. مثل            - with .. as",
        "حذف / أبدا           - del / while True",
        "استورد / من..استورد   - import",
        "فتح / اقرأ / اكتب / اغلق - ملفات",
        "طلب(url)             - HTTP",
        "من(س, نوع)           - isinstance",
        "صحيح/نص/عشري/منطق   - int/str/float/bool",
        "قائمة/مجموعة/مصفوفة/قاموس - list/tuple/set/dict",
        "نطاق/طول            - range/len",
        "عدد(ق)               - enumerate   |   س.عدد(ش) - س.count(ش)",
        "ط/ه/تاو/لانهائي_موجب - pi/e/tau/inf",
        ".تقسيم/.أضف/.ضم     - .split/.append/.join",
        ".علوي/.سفلي/.تقليم  - .upper/.lower/.strip",
        ".استبدال/.بداية/.نهاية - .replace/.startswith/.endswith",
        ".اتحاد/.تقاطع/.فرق   - .union/.intersection/.difference",
        "و / أو / ليس / مثل / في - and/or/not/as/in",
        "صواب / خطأ / لا_شيء  - True / False / None",
    ]
    for cmd in lang_cmds:
        print(f"  {cmd}")
    
    print()
    if ENTRIES:
        print("المكتبات المثبتة:")
        print("  " + "، ".join(entry['name'] for entry in ENTRIES))
        print("  تفاصيل كل مكتبة: عمار مساعدة مكتبات")
    else:
        print("المكتبات: مفيش مكتبات مثبتة. اللغة نفسها مش محتاجة أي مكتبة.")
        print("  مجلد المكتبات: " + str(_library_folder_hint()))
    print()
    print("أمثلة:")
    print("  عمار شغل hello.apl")
    print("  عمار -c 'اطبع \"أهلاً بالعالم\"'")
    print("  عمار طرفية")


__version__ = "1.13"


def _repl_learn(line):
    """دروس وتمارين جوه الطرفية: دروس، درس 3، تمارين، تمرين 3."""
    import re as _re
    from core.runner import lessons
    from core import exercises
    text = line.strip()
    if text in ('دروس', 'lessons'):
        print('دروس APL القصيرة. اكتب: درس <رقم>')
        for number, title in enumerate(lessons.titles(), 1):
            print(f'  {number:>2}. {title}')
        print('وتمارين عملية: تمارين')
        return True
    match = _re.match(r'^(?:درس|lesson)\s+(\d+)$', text)
    if match:
        number = int(match.group(1))
        if not 1 <= number <= len(lessons.LESSONS):
            print(f'الدروس من 1 لـ {len(lessons.LESSONS)}')
            return True
        for row in lessons.render(number):
            print(row)
        print()
        print('الناتج:')
        _, printed = lessons.run_example(number)
        print(printed.rstrip())
        print()
        print('جرب بنفسك: ' + lessons.LESSONS[number - 1]['exercise'])
        print('ولو عايز تمرين بيتصحّح لوحده: تمارين')
        return True
    number, is_exercise = exercises.repl_command(text)
    if not is_exercise:
        return False
    if not number:
        print('تمارين عملية. اكتب: تمرين <رقم>')
        for index, title in enumerate(exercises.titles(), 1):
            print(f'  {index:>2}. {title}')
        return True
    if not 1 <= number <= len(exercises.EXERCISES):
        print(f'التمارين من 1 لـ {len(exercises.EXERCISES)}')
        return True
    for row in exercises.show(number):
        print(row)
    print()
    print('اكتب حلك هنا، وسطر فاضي عشان يصحّح (Ctrl+D للخروج من التمرين):')
    lines = []
    while True:
        try:
            chunk = input('... ')
        except EOFError:
            print()
            return True
        except KeyboardInterrupt:
            print()
            return True
        if not chunk.strip():
            if not lines:
                return True
            ok, message, output = exercises.check(number, '\n'.join(lines) + '\n')
            if output.strip():
                print(output.rstrip())
            print(message)
            if ok:
                print('جرّب اللي بعده: تمارين')
                return True
            lines = []
            print('حاول تاني، وسطر فاضي عشان يصحّح:')
            continue
        lines.append(chunk)


def run_repl(namespace=None):
    """Run interactive REPL, optionally on a namespace that already has values."""
    if namespace is None:
        print("APL - لغة عمار البرمجية")
        print("الطرفية التفاعلية — اكتب خروج (أو Ctrl+D) للخروج")
        print("سطر بينتهي بـ ':' بيكمّل على أسطر لحد سطر فاضي.")
        print()
        namespace = {"__name__": "__console__"}

    # One shared namespace for the whole session, so variables survive between
    # lines (and the runtime prologue is executed only once).
    _namespace = namespace
    if "__name__" not in _namespace:
        _namespace["__name__"] = "__console__"
    exec(_RUNTIME, _namespace)
    from core.runner.interactive import configure, evaluate
    configure(_namespace)

    while True:
        try:
            line = input(">>> ")
        except EOFError:          # end of piped input / Ctrl+D
            print()
            break
        except KeyboardInterrupt:
            print("\nمع السلامة 👋")
            break

        if line.strip().lower() in ('exit', 'اخرج', 'quit', 'خروج', 'خ'):
            print("مع السلامة 👋")
            break
        if not line.strip():
            continue
        from core.runner.interactive import HELP, is_help
        if is_help(line):
            print(HELP)
            continue
        if _repl_learn(line):
            continue

        # A block header (ends with ":") keeps reading indented lines, so
        # `دالة س(ص):` + body works exactly like in a file.
        eof = False
        from core.runner.interactive import needs_more
        if line.rstrip().endswith(':') or needs_more(line):
            block = [line]
            opened_by_brackets = not line.rstrip().endswith(':')
            while True:
                try:
                    cont = input("... ")
                except EOFError:
                    eof = True
                    break
                except KeyboardInterrupt:
                    eof = True
                    print()
                    break
                if opened_by_brackets:
                    block.append(cont)
                    if not needs_more("\n".join(block)):
                        break
                    continue
                if not cont.strip():
                    break
                block.append(cont)
            line = "\n".join(block)

        try:
            # Transpile and execute in the session namespace
            evaluate(line, _namespace)
        except KeyboardInterrupt:
            print("\nمع السلامة 👋")
            break
        except Exception as e:
            from core.runner.interactive import hint
            from core.runner.errors import code_for, describe, fix_hint
            try:
                from core import error_counts
                error_counts.bump(code_for(e))
            except Exception:
                # مقصود: العدّ مش أهم من عرض الخطأ.
                pass
            msg = describe(e)
            extra = hint(e, _namespace)
            if not extra:
                extra = fix_hint(e)
            print(f"\u202B{msg}{chr(10) + extra if extra else ''}\u202C", file=sys.stderr)
        if eof:
            print()
            break
