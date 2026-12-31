Last updated: 2026-12-29

# APL for AI agents

Read this whole file before you write any APL code. It teaches you the language from zero.
Everything marked `apl` below was run and works. Blocks marked `apl-error` fail on purpose to show an error.

## 1. What APL is

APL ("عمار", Ammar Programming Language) is an Arabic programming language that compiles to Python and runs on it.
You write Arabic keywords (`اطبع`, `لو`, `دالة`, `صنف`), APL turns the file into Python and runs it.

Rules of thumb that explain most of the language:

1. **Python is underneath.** Plain Python syntax is accepted in the same file: `if`, `for`, `def`, `class`, `import`, `try/except`, `raise`, `lambda`, f-strings, comprehensions with `for`. When an Arabic keyword does not exist, use the Python one.
2. **Blocks use a colon and indentation**, like Python.
3. **All Python built-ins and the whole Python standard library work.** Names like `sorted`, `sum`, `max`, `len`, `range`, `json`, `os`, `math` keep their English names. Only a fixed set of words has an Arabic spelling (listed below).
4. **Libraries are separate.** The language core ships no vocabulary beyond that fixed set. Libraries (<!--عدد_المكتبات-->8585<!--/عدد_المكتبات--> of them, one GitHub repo each, `apl-<name>`) add Arabic words for Python packages. See section 7.
5. Arabic identifiers (variable, function and class names) are fine.
6. Comments start with `#`.

Install: download the installer from <https://github.com/AmmarBasha2011/APL/releases> (Windows `.exe`, macOS `.pkg`, Linux `.deb`, Python 3.11 is bundled), or from source: `git clone https://github.com/AmmarBasha2011/APL.git` and run `python apl.py ...` (Python 3.11 is what is tested). Once installed the command is `عمار`. From source use `python apl.py` instead of `عمار`.

## 2. Commands

```
عمار شغل ملف.apl [args]       run a program (sys.argv holds the args)
عمار شغل ملف.apl --راقب        rerun whenever the file or a neighbouring .apl changes
عمار فحص ملف.apl               check syntax only (does not run)
عمار فحص-الجودة ملف.apl        lint: unused import/variable, dead code
عمار فحص-أنواع ملف.apl         check type hints (optional; follows variables and simple expressions, and runs mypy too when it is installed)
عمار ترجمة ملف.apl             print the generated Python
عمار -c 'اطبع("hi")'           run a snippet
عمار طرفية                     interactive prompt (REPL)
عمار اختبار [مسار]             run tests (see section 9)
عمار تنسيق ملف.apl [--كتابة]   format (--كتابة writes the file)
عمار تتبع ملف.apl              print every executed line
عمار مصحح ملف.apl              step debugger (--توقف 3,7 sets breakpoints)
عمار مصحح ملف.apl --راقب س    same, printing س before every step
عمار بروفايل ملف.apl           slowest lines (--ذاكرة for memory)
عمار بناء ملف.apl [--اسم x] [--ضم مسار]   standalone executable (installed APL only)
عمار مشروع جديد <اسم>          new project folder
عمار مشروع تشغيل               run the project in the current folder
عمار واجب اعمل <اسم> --تمارين 1 3   homework set over the built-in exercises (teacher mode)
عمار واجب سلّم <اسم> --طالب س --حل مجلد   collect one student's solutions and grade them
عمار واجب تقرير <اسم>          class score table
عمار مكتبة بحث <كلمة> [فلتر]   search libraries, filtered by catalog metadata
عمار مكتبة تحميل <اسم>         install a library
عمار مكتبة قائمة               installed libraries
عمار بلاغ                      prepare a crash report (asks the user before opening a browser)
عمار افحص-العطل                open a session on the last crash's variables
عمار شغل ملف.apl --أمان-صارم   refuse to run when the code uses eval, os.system or the network

### Classroom mode (`عمار واجب`)

Teacher mode is files in a folder, offline: no accounts, no network, no server.
`عمار واجب اعمل واجب1 --تمارين 1 3` writes `واجبات/واجب1/واجب.json` naming the
exercises from `عمار تمارين`. A student submits a folder holding one file per
exercise, named `<number>.apl`; `عمار واجب سلّم واجب1 --طالب سارة --حل حل-سارة/`
grades it with the same line-by-line comparison the exercises use, and stores
`تسليمات/سارة.json`. `عمار واجب تقرير واجب1` prints the class table and the
average. Grading runs the student's code locally in the same sandbox the
exercises use.

### Debugging from an editor

`عمار dap` (or `python apl.py dap`) is a Debug Adapter Protocol server on stdin/stdout: VS Code starts it, and
it answers the same requests the editor sends any debugger (initialize, launch, setBreakpoints, configurationDone,
threads, stackTrace, scopes, variables, evaluate, continue, next, stepIn, stepOut, disconnect, terminate).
The program runs on a worker thread with its own tracer while the adapter keeps answering, the frames it reports
carry APL line numbers through the same line map the terminal debugger uses, the variable list holds the
program's own names, and the program's prints arrive as `output` events instead of touching the socket.
The extension wires it up in `editors/vscode`; `tests/test_dap.py` drives it with a Python DAP client.

### After a crash: the state, not just the trace

Every crash already writes `last-crash.json` for `عمار بلاغ`. It now also records the program's own variables
at the moment it fell over: name, type and a short repr, scrubbed and cut. `عمار افحص-العطل` prints the error,
lists those variables and opens the normal REPL on them, so `اطبع(س)` works on the value `س` had when the
program died. Values whose text is a literal (numbers, strings, lists, dicts) come back as real values; anything
else is shown as text and named in the "اتعرضت كنص بس" line, never faked.

### Memory, not just time

`عمار بروفايل ملف.apl --ذاكرة` (or `--memory`) runs the program with `tracemalloc` on and prints two tables:

- the biggest objects the program still holds at the end, each with its variable name, type and shallow size
  (`sys.getsizeof`: a list of lists counts the list itself, not what is inside it);
- the APL lines holding the most bytes, so the blame lands on a line rather than on the whole program,
  plus the peak memory of the run.

Only the program's own variables are listed, never the runtime's modules and helpers, and the line table
comes from the allocator, so a line that builds a big structure shows up even when the structure is stored
in a variable declared elsewhere.
عمار مساعدة                    full help
```

Use `عمار فحص` after every edit. It is fast and catches syntax errors without running side effects. Aliases exist in English too (`run`, `check`, `test`, `lint`, `library`).

## 3. The language

### Printing, variables, numbers

`اطبع` prints. Parentheses are optional. The word `المتغير` before an assignment is optional.

```apl
اطبع "أهلاً بالعالم"
المتغير س = 5
ص = 3
اطبع(س + ص, س * ص, س / ص, س // ص, س % ص, س ** ص)
اطبع "a", "b"
اطبع_بدون("بدون سطر جديد ")
اطبع()
اطبع(٣ + ٢)
```

Arabic-Indic digits (`٣`) are numbers, equal to `3`. Digits inside strings are left alone.

**Numbers and counted nouns.** `عدد_ومعدود(3, "كتاب")` gives «3 كتب», `عدد_ومعدود(1, "كتاب")` gives «كتاب واحد», `عدد_ومعدود(2, "كتاب")` gives «كتابين», `عدد_ومعدود(11, "كتاب")` gives «11 كتابًا», and `عدد_ومعدود(100, "كتاب")` gives «100 كتاب». Pass `مؤنث=True` for a feminine noun (`مكتبة واحدة`), and a third argument when you know the plural (`عدد_ومعدود(3, "كتاب", "أسفار")`). The built-in table covers common words; anything else takes its sound plural (`زجاجة` → `زجاجات`) or keeps its own shape rather than inventing one, so pass the plural for an unusual noun.

### Strings and interpolation

A `{name}` inside **any** string literal is replaced by the variable's value, with no `f` needed. `f"..."` also works.

```apl
اسم = "عمار"
عمر = 25
اطبع "أهلاً {اسم}، عمرك {عمر}"
اطبع(f"بعد سنة: {عمر + 1}")
اطبع("طول الاسم:", طول(اسم))
اطبع("abc".علوي(), "  x ".تقليم(), "a,b".تقسيم(","), "-".ضم(["1", "2"]))
اطبع("مرحبا".استبدال("ا", "ى"))
```

Careful: a `{name}` where `name` is a plain identifier is replaced, so `"{abc}"` raises a NameError when `abc` is not defined. A format spec works there too, with no `f` in front: `"{س:>5}"` pads `س` to five characters, `"{نسبة:.1%}"` gives a percent, and the same holds in a triple-quoted string. Everything else in braces is left as it is (`"{1, 2}"`, `"{}"`, `"{f(x)}"`, JSON text like `'{"a": 1}'`), and a colon followed by Arabic words is ordinary text, not a spec. Calls are NOT evaluated in a plain string: use `f"..."` for `{f(x)}`. If you need a literal `{name}`, build it with `+`, for example `chr(123) + "name}"`.

**Backslashes.** `\n`, `\r`, `\t`, `\\`, `\"`, `\'` and `\0` are escapes, and `\x`, `\u`, `\U` and `\N{...}` are read when the right number of hex digits or a valid name follows. Every other backslash is just a backslash, so a Windows path works as typed: `"C:\Users\me\AppData\Local"` keeps its text, and `\a`, `\b`, `\f`, `\v` are letters, not control characters. Write `\x07` if you want the bell. The literal ones are listed so nobody is surprised: `\a \b \f \v` are ordinary characters, and `\x07`, `\x08`, `\x0c`, `\x0b` give the bell, backspace, form feed and vertical tab.

### Conditions and loops

```apl
درجة = 75
لو درجة >= 90:
    اطبع "ممتاز"
والا لو درجة >= 60:
    اطبع "ناجح"
والا:
    اطبع "حاول تاني"

لكل ع في نطاق(3):
    اطبع ع

ن = 0
طالما ن < 3:
    ن += 1
    لو ن == 2:
        اكمل
    اطبع("ن =", ن)

لكل أ في [1, 2, 3, 4]:
    لو أ == 4:
        توقف
اطبع(1 if درجة > 50 else 0)
```

- `لو` = if, `والا لو` = elif, `والا` = else, `لكل ... في` = for, `طالما` = while, `توقف` = break, `اكمل` = continue.
- Ternary: `أ لو شرط والا ب` is `a if cond else b`, and it nests (`أ لو س والا ب لو ص والا ج`). The Python form `a if cond else b` works too, as do `إذا` and `وإلا` in place of `لو` and `والا`.
- Logical words: `و` (and), `أو` (or), `ليس` (not), `في` (in). `==`, `!=`, `<`, `>`, `<=`, `>=`, and `is` are as in Python.
- Truth values: `صواب` True, `خطأ` False, `لا_شيء` None.

### Lists, dictionaries, sets, comprehensions

```apl
أرقام = [1, 2, 3, 4]
أرقام.أضف(5)
اطبع([ع * 2 لكل ع في أرقام])
اطبع([ع لكل ع في أرقام لو ع % 2 == 0])
م = {"أ": 1, "ب": 2}
م["ج"] = 3
اطبع(م["أ"], طول(م), م.اجلب("د", 0))
لكل مفتاح, قيمة في م.items():
    اطبع(مفتاح, قيمة)
اطبع({k: v for k, v in م.items() if v > 1})
اطبع(sorted(أرقام, reverse=True), sum(أرقام), max(أرقام), min(أرقام))
اطبع(مجموعة([1, 2]), قائمة(نطاق(3)))
```

Arabic spellings of common methods, all of which also work in English:

| Arabic | Python | Arabic | Python |
|---|---|---|---|
| `.أضف(x)` | `.append` | `.تقسيم(s)` | `.split` |
| `.ضم(l)` | `.join` | `.استبدال(a,b)` | `.replace` |
| `.علوي()` `.سفلي()` | `.upper` `.lower` | `.تقليم()` | `.strip` |
| `.بداية(x)` `.نهاية(x)` | `.startswith` `.endswith` | `.أزل(x)` | `.remove` |
| `.وسع(l)` | `.extend` | `.أدخل(i,x)` | `.insert` |
| `.عكس()` `.فرز()` | `.reverse` `.sort` | `.حذف()` | `.pop` |
| `.نسخ()` | `.copy` | `.عد(x)` | `.count` |
| `.المفاتيح()` `.القيم()` `.العناصر()` | `.keys` `.values` `.items` | `.اجلب(k, d)` | `.get` |
| `.اتحاد` `.تقاطع` `.فرق` | `.union` `.intersection` `.difference` | `.تنسيق()` | `.format` |

Type words: `صحيح` int, `نص` str, `عشري` float, `منطق` bool, `قائمة` list, `مجموعة` tuple (note: a tuple, not a set), `مصفوفة` set, `قاموس` dict, `بايت` bytes. Other helpers: `نطاق` range, `طول` len. Everything else (`sorted`, `sum`, `max`, `min`, `abs`, `enumerate`, `zip`, `isinstance`, `type`) is the English Python name.
Constants: `ط` pi, `ه` e, `تاو` tau, `لانهائي_موجب` inf.

### Functions and lambdas

```apl
دالة جمع(أ, ب=10):
    ارجع أ + ب

دالة عاملي(ن):
    لو ن <= 1:
        ارجع 1
    ارجع ن * عاملي(ن - 1)

دالة مجموع_الكل(*أعداد, **خيارات):
    ارجع sum(أعداد)

اطبع(جمع(1), جمع(1, 2), جمع(ب=1, أ=2), عاملي(5), مجموع_الكل(1, 2, 3))
مضاعف = (س) => س * 2
اطبع(مضاعف(4))
اطبع(list(map(lambda x: x + 1, [1, 2])))
```

### Classes

`صنف` = class, `دالة_إنشاء` = `__init__`, `ذات` = `self` (it is always the first parameter). Inheritance is `صنف ابن(أب):`.

```apl
صنف حيوان:
    دالة_إنشاء(ذات, اسم):
        ذات.اسم = اسم

    دالة صوت(ذات):
        ارجع ذات.اسم + " بيصوّت"

    def __str__(self):
        return "حيوان:" + self.اسم

صنف كلب(حيوان):
    دالة صوت(ذات):
        ارجع ذات.اسم + ": هو هو"

ك = كلب("ريكس")
اطبع(ك.صوت())
اطبع(isinstance(ك, حيوان), str(ك))
```

### Errors

```apl
حاول:
    س = 1 / 0
امسك ZeroDivisionError مثل خطأ_ما:
    اطبع("قسمة على صفر:", خطأ_ما)
أخيراً:
    اطبع("خلصنا")

حاول:
    ارفع ValueError("قيمة غلط")
امسك (ValueError, KeyError) مثل e:
    اطبع("ممسوك:", e)
```

`ارفع` is `raise`, with or without an exception: `ارفع ValueError("قيمة غلط")` raises one, and a bare `ارفع` inside `امسك` re-raises the error that was caught. The Python `raise` works as well.

`حاول` = try, `امسك X مثل e` = except X as e, `أخيراً` = finally, `ارفع` = raise. Do not use a bare name like `خطأ` as the exception variable name: `خطأ` means False. Pick another name (`e`, `ع`, `خطأ_ما`).

Uncaught errors stop the program, go to **stderr**, are in Arabic and give the file, line and column plus a hint. Exit code is 1. Every message starts with a stable code such as `[APL-E002]`, so CI can filter on it: `grep -o "APL-E[0-9]\{3\}" log`. `عمار شرح-خطأ APL-E002` explains a code, `عمار شرح-خطأ --الأكواد` lists them all, and `عمار شرح-خطأ --الأكثر` ranks the errors this machine has hit most (counted locally in `APL_HOME/error-counts.json`, never sent anywhere).

### Match

```apl
س = 2
حالة س:
    قيمة 1:
        اطبع("واحد")
    قيمة 2:
        اطبع("اتنين")
    افتراضي:
        اطبع("تاني")
```

### Files, input, with

```apl
استورد json, os
بيانات = {"اسم": "عمار", "أرقام": [1, 2]}
اكتب("/tmp/apl_guide_demo.json", json.dumps(بيانات, ensure_ascii=False))
م = json.loads(اقرأ("/tmp/apl_guide_demo.json"))
اطبع(م["اسم"], os.path.exists("/tmp/apl_guide_demo.json"))
مع فتح("/tmp/apl_guide_demo.txt", "w", encoding="utf-8") مثل ف:
    ف.write("سطر")
اطبع(اقرأ("/tmp/apl_guide_demo.txt"))
```

`اقرأ(path)` returns the whole file as text, `اكتب(path, text)` writes it, `فتح` is `open`, `ادخل("سؤال؟ ")` reads a line from the user (blocks when stdin is empty, so avoid it in programs that must run unattended), `طلب(url)` is an HTTP fetch.

### Async

```apl
استورد asyncio

دالة_غير_متزامنة جلب(ن):
    await asyncio.sleep(0)
    ارجع ن * 2

دالة_غير_متزامنة رئيسي():
    نتائج = await asyncio.gather(جلب(1), جلب(2))
    اطبع(نتائج)

asyncio.run(رئيسي())
```

`دالة_غير_متزامنة` = `async def`, `ترقب` = `await` (the English `await` works as well).

### Importing

```apl
استورد math
من collections استورد Counter
اطبع(math.sqrt(16), Counter("aab").most_common(1))
```

Another APL file in the same project: `استورد "مساعد.apl"`. This brings that file's names straight into the current file (no prefix). To keep them apart, name the file instead: `استورد "مساعد.apl" مثل مس` (or `كـ مس`), and call `مس.مربع(5)`; nothing enters the current file's namespace except the name `مس`. See the project example in section 8.

## 4. Mistakes agents make (read this list)

1. **Inventing Arabic words.** If you are not sure a word exists, use the Python word. `اطلق` and `نوع(x)` do NOT exist. Type with `type(x)`; sort with `sorted`, sum with `sum`. (`ارفع` does exist: it is `raise`.)
2. **Ternary and dict comprehensions.** Use `a if c else b` and `{k: v for k, v in ...}` with Python's `for` and `if`. The Arabic comprehension form (`لكل ... لو`) works for lists only.
3. **`مجموعة` is a tuple.** A set is `مصفوفة(...)` or `set(...)`.
4. **Reusing `خطأ`** as a variable (it is False). Reusing `ط`, `ه` (pi, e) as variable names also breaks math.
5. **Braces in strings** that look like `{name}` are interpolated. See section 3.
6. **Parsing program output.** When a printed line contains Arabic letters, `اطبع` wraps it with invisible direction marks (U+202B before, U+202C after, plus a space) so it displays right. If a program must write exact bytes (for a file, a pipe, JSON), use `sys.stdout.write(text + "\n")` or write to a file with `اكتب`/`open`. Do not compare stdout of Arabic lines with `==` in tests; test the functions' return values instead. `APL_DIGITS=ar` makes printed digits Arabic-Indic (٣ instead of 3); leave it unset when a program's output must stay parseable.
7. **Library words clash.** A library word that equals a core word or another library's word is rewritten and breaks. If a word in a library does not behave, check its README table and your imports.
8. **Words from a library that is not installed.** The error says which library owns the word and prints the install command. Install it with `عمار مكتبة تحميل <اسم>`.
9. **Forgetting the colon** after `لو`, `لكل`, `طالما`, `دالة`, `صنف`, `حاول`, `امسك`, `أخيراً`, `والا`.
10. **Mixed tabs and spaces.** Use 4 spaces. `عمار فحص` warns about tabs and trailing spaces.
11. **`ادخل` in unattended runs** hangs waiting for stdin. Inside `عمار اختبار` the per-test cap (30s by default, `--مهلة`) turns that hang into a failed test instead of a stuck CI job. `عمار اختبار --junit` writes test-results.xml (JUnit, for GitHub Actions and any CI reader) and `--html` writes a single self-contained Arabic page with every test and its status. Parallel runs are opt-in for now: `--عمّال` (or `--عمّال عدد`) runs the files on parallel processes, up to 8, and the report keeps the file order; it becomes the default after a release. Without the flag files run one after another, so two tests that share a temp file or a port cannot race.
12. Case: the interpreter is case-sensitive; Arabic has no case, so `اطبع` is the only spelling.

When you get a syntax error, the message shows the line, a caret, and often `هل تقصد: ...؟` (did you mean) with the closest known word. Believe it, then fix the word.

## 5. Writing good APL

- Put reusable code in functions, and keep a `رئيسي()` entry function or top-level script. There is no required `main` function.
- Prefer Arabic names for your own functions and variables when the program is meant for Arabic readers, English when the code is meant to be shared with English readers. Both work.
- Do not parse your own output. Return values from functions, test those.
- Use the Python standard library for what APL has no word for (`json`, `csv`, `sqlite3`, `datetime`, `pathlib`, `re`, `argparse`).
- Keep each file a few hundred lines. Split with `استورد "ملف.apl"`.

## 6. Command-line arguments

```apl
استورد sys
اسم = sys.argv[1] if len(sys.argv) > 1 else "ضيف"
اطبع("أهلاً", اسم)
```

Run `عمار شغل prog.apl عمار` and `sys.argv[1]` is `عمار`.

## 7. Libraries

A library is a GitHub repo named `apl-<name>` under `AmmarBasha2011` (<!--عدد_المكتبات-->8585<!--/عدد_المكتبات--> of them) that wraps a real Python package and adds Arabic words for its functions. Most programs need none. Reach for one when the user asks for a package's features (tables, dates, HTTP, data files...).

```
عمار مكتبة بحث tabulate           search by name or word
عمار مكتبة بحث --فئة ويب --حديث 6   filter by category, licence, words, recency, tests
عمار مكتبة تحميل tabulate          install (also pip-installs the Python package it wraps)
عمار ثبت tabulate                  shorter spelling of the same command
عمار مكتبة قائمة                   what is installed
عمار مكتبة حذف tabulate            remove
عمار مكتبة تحميل tabulate@1.0.0    a fixed version
عمار مكتبة تحميل owner/repo        any GitHub repo that has an apl-library.json
عمار مكتبة تحميل ./folder          a local folder
عمار مكتبة تحميل <اسم> --بدون-اعتمادات   do not pip-install the Python packages
عمار مكتبة قفل   /   عمار مكتبة استعادة   lock file in ~/.apl/lock.json / restore from it
```

After install, the library's words work in every program with no import line. The words and what they map to are in `~/.apl/libraries/<name>/README.md` (a table) and in the library repo's README `https://github.com/AmmarBasha2011/apl-<name>`. Always read that table before you use a library: use the exact Arabic word, and call it like the Python function it maps to (same arguments).

Example with `tabulate` (first run `عمار مكتبة تحميل tabulate`). The words: `جدول_نصي` is `tabulate.tabulate`, `نمط_شبكة` is the `'grid'` format.

```apl-library
جدول_نصي([[1, 2], [3, 4]], headers=["أ", "ب"], tablefmt=نمط_شبكة)
```

Common keyword-argument names also have Arabic spellings, in any call and any library: `رؤوس` is `headers`, `مهلة` is `timeout`, `جدول_تنسيق` is `tablefmt`, `ترميز_خط` is `charset`, `بيانات` is `data`, `مصدر` is `source`, `هدف` is `target`, `ملف` is `file`, `حد` is `limit`, `عمق` is `depth`, `ارتفاع` is `height`, `لون` is `color`, `بادئة` is `prefix`, `لاحقة` is `suffix`. They translate only in argument position, after `(` or `,`: `جدول_نصي(صفوف, رؤوس=["أ"])` is `tabulate(صفوف, headers=["أ"])`, while `رؤوس = 3` keeps the name `رؤوس`. A library that needs a name outside this list declares it in its own `KWARGS` table.

Installing code from a library runs with the user's permissions when used, like any program. Only install libraries the user asked for or that come from `AmmarBasha2011/apl-*`. Installing does not run the library code; using it does.

Make your own library: a public repo with an `apl-library.json` (`name`, `version`, `entry`, `requires`, `license`) and a Python file with tables like `MYLIB_FUNCS = {"قراءة": "json.loads"}` plus `MYLIB_PATTERN`. Full steps are in the APL README (section "إنشاء مكتبة بنفسك").

## 8. Project structure

`عمار مشروع جديد myproj` creates:

```
myproj/
  main.apl            entry point (what `عمار مشروع تشغيل` runs)
  apl.toml            name, entry, libraries = ["tabulate"]
  اختبار_رئيسي.apl    a sample test file
  README.md
  .gitignore
```

`apl.toml`:

```
name = "myproj"
entry = "main.apl"
libraries = []
```

Typical layout for something bigger: `main.apl`, one `.apl` per concern (`مساعد.apl`, `بيانات.apl`), tests next to them named `اختبار_*.apl`, and `عمار مشروع تشغيل` or `عمار شغل main.apl` to start. `عمار مشروع بيئة` installs the project's libraries into the project instead of the machine.

A small full project, `مساعد.apl`:

```apl-snippet
دالة ترحيب(اسم):
    ارجع "أهلاً " + اسم
```

and `main.apl`:

```apl-snippet
استورد "مساعد.apl"
اطبع(ترحيب("عمار"))
```

Run with `عمار شغل main.apl`.

## 9. Tests

The CI also runs a performance gate: `.github/workflows/performance.yml` runs `عمار قياس --cli --أساس data/bench-baseline-ci.json --حد 20`, which compares each benchmark's APL ÷ Python ratio to the committed baseline and fails the job when a test got more than 20% slower. The comparison is on the ratio, not raw seconds, because the ratio is measured on the same machine at the same moment, so a CI runner and a developer laptop are comparable. `--اكتب-الأساس ملف` rewrites the baseline from a run, and `--فقط id,id` limits the run to a few benchmarks.

There are two baseline files because the ratio depends on the CPython version, not only on the machine: `data/bench-baseline.json` is measured on a developer machine (CPython 3.10) and `data/bench-baseline-ci.json` on the GitHub Actions runner (CPython 3.11). The CI gate compares against the second one; locally, regenerate your own with `عمار قياس --cli --اكتب-الأساس data/bench-baseline.json` when your Python version changes.

Test files are named `اختبار_*.apl` (or `test_*.apl`, `*_اختبار.apl`, `*_test.apl`). Each function named `اختبار_*` (or `test_*`) is a test. It passes if it finishes without an error. A test that needs a table of cases takes parameters and registers them with `حالات(اختبار_س, [(1, 1, 2), (2, 3, 5)])`: the runner calls it once per row and counts each row as its own test (`اختبار_س[1]`, `اختبار_س[2]`, or your own names via `أسماء=["صغير", "كبير"]`). Helpers are available in the file with no import: `تأكد`, `تأكد_يساوي(الفعلي, المتوقع)`, `تأكد_مختلف(أ, ب)`, `تأكد_خطأ(دالة, نوع)`, `تأكد_قريب(أ, ب)`, `تأكد_فيه(عنصر, مجموعة)`, `تأكد_يرفع(دالة, نص)`, `تخطى(السبب)`, `متوقع_يفشل(دالة, السبب)`, `بديل_وهمي(دالة, بيرجع=None, بيرفع=None)`, `بديل_مكتبة(مكتبة, "اسم", بيرجع=None)`, `نداءات_البديل`, `عدد_النداءات`, `آخر_نداء`, `استرجع_الأصل`.

`تخطى("السبب")` marks the test skipped instead of failing it, and the run reports it as `اتخطى`. `متوقع_يفشل(دالة)` runs a callable whose failure is expected: the test counts as an expected failure (`فشل متوقع`) when it raises, and fails when it does not. Neither one changes the exit code of the run; a real failure still does.

`بديل_وهمي(دالة, بيرجع=قيمة)` returns a stand-in that records every call and returns the value you give instead of running the original: `البديل.نداءات` holds one dict per call (`وسائط`, `مسمّاة`), and `عدد_النداءات`/`آخر_نداء` read it. `بديل_مكتبة(مكتبة, "اسم", بيرجع=قيمة)` swaps a library function for one of those stand-ins and puts the original back after the test, so a patch cannot leak into the next test; `استرجع_الأصل` puts it back early. Pass `بيرفع=خطأ` to make the stand-in raise, or a function as `بيرجع` to compute the answer.

`اختبار_حساب.apl`:

```apl-snippet
دالة اختبار_جمع():
    تأكد 1 + 1 == 2

دالة اختبار_يساوي():
    تأكد_يساوي(2 * 3, 6)

دالة اختبار_خطأ():
    تأكد_خطأ(lambda: 1 / 0, ZeroDivisionError)
```

Run `عمار اختبار` in the folder. It prints `✗` and the line for each failure and ends with a count. In a normal program `تأكد(شرط)` is an assert that stops the program with an Arabic message.

## 10. Full examples

### A. Inventory with a class, a dict and errors

```apl
صنف مخزن:
    دالة_إنشاء(ذات):
        ذات.أصناف = {}

    دالة أضف_صنف(ذات, اسم, كمية):
        لو كمية <= 0:
            raise ValueError("الكمية لازم تكون موجبة")
        ذات.أصناف[اسم] = ذات.أصناف.get(اسم, 0) + كمية

    دالة اسحب(ذات, اسم, كمية):
        لو اسم ليس في ذات.أصناف:
            raise KeyError(اسم)
        لو ذات.أصناف[اسم] < كمية:
            raise ValueError("مفيش كفاية من " + اسم)
        ذات.أصناف[اسم] -= كمية

    دالة الإجمالي(ذات):
        ارجع sum(ذات.أصناف.values())

م = مخزن()
م.أضف_صنف("تفاح", 10)
م.أضف_صنف("موز", 5)
م.اسحب("تفاح", 3)
اطبع("الإجمالي:", م.الإجمالي())
لكل محاولة في [("موز", 9), ("برتقال", 1)]:
    حاول:
        م.اسحب(*محاولة)
    امسك ValueError مثل e:
        اطبع("رفض:", e)
    امسك KeyError مثل e:
        اطبع("مش موجود:", e)
```

### B. Word counter that reads a file

```apl
استورد re
from collections import Counter

النص = "ا ب ا ج ب ا"
اكتب("/tmp/apl_guide_words.txt", النص)

دالة عد_الكلمات(مسار):
    كلمات = re.findall(r"\w+", اقرأ(مسار))
    ارجع Counter(كلمات)

عدّاد = عد_الكلمات("/tmp/apl_guide_words.txt")
لكل كلمة, ن في عدّاد.most_common():
    اطبع(كلمة, ن)
```

### C. A tiny command-line tool with SQLite

```apl
استورد sqlite3

دالة جهّز(اتصال):
    اتصال.execute("create table if not exists مهام (id integer primary key, نص text, تم integer default 0)")

دالة أضف(اتصال, نص):
    اتصال.execute("insert into مهام (نص) values (?)", (نص,))
    اتصال.commit()

دالة اعرض(اتصال):
    لكل صف في اتصال.execute("select id, نص, تم from مهام order by id"):
        علامة = "x" if صف[2] else " "
        اطبع("[" + علامة + "]", صف[0], صف[1])

اتصال = sqlite3.connect(":memory:")
جهّز(اتصال)
أضف(اتصال, "اشتري خبز")
أضف(اتصال, "ذاكر APL")
اتصال.execute("update مهام set تم = 1 where id = 1")
اعرض(اتصال)
```

### D. JSON in, report out

```apl
استورد json

طلبات = json.loads('[{"اسم": "أحمد", "مبلغ": 120}, {"اسم": "سارة", "مبلغ": 80}, {"اسم": "أحمد", "مبلغ": 30}]')
مجاميع = {}
لكل ط في طلبات:
    مجاميع[ط["اسم"]] = مجاميع.get(ط["اسم"], 0) + ط["مبلغ"]
لكل اسم, مبلغ في sorted(مجاميع.items(), key=lambda x: -x[1]):
    اطبع(اسم, ":", مبلغ)
اطبع("المجموع:", sum(مجاميع.values()))
```

### E. A failing program, to see the error format

```apl-error
دالة قسمة(أ, ب):
    ارجع أ / ب
اطبع(قسمة(1, 0))
```

The error shows `APL-ZeroDivisionError`, the file, line and column, the source line with a caret, the stable code (`[APL-E001]`) and exit code 1.

## 11. Workflow for an AI agent building an APL project

1. Read this file. Run `عمار نسخة` to confirm APL is installed. If the command is missing, install it (section 1).
2. `عمار مشروع جديد <اسم>` and `cd` into it.
3. Decide if a library is needed. If so, `عمار مكتبة بحث <كلمة>`, install it, read its README word table.
4. Write the code in small files. After **each** edit run `عمار فحص <ملف>`, then `عمار شغل <ملف>`.
5. Add tests as `اختبار_*.apl` and run `عمار اختبار`. Fix until all pass.
6. Run `عمار فحص-الجودة` for lint notes.
7. If the user wants a single file to share: `عمار بناء main.apl --اسم برنامجي` (works from an installed APL, produces an executable that needs neither APL nor Python).
8. When you hit a bug that looks like APL's own fault (a word rewritten wrongly, a crash in APL itself), run `عمار بلاغ`. It shows the report text and asks the user before opening a GitHub issue. Never send reports on your own.

## 12. Where to look things up

- Language and tools docs: <https://github.com/AmmarBasha2011/APL-Docs> (site: <https://ammarbasha2011.github.io/APL-Docs/>)
- 2008 runnable examples, with search: <https://github.com/AmmarBasha2011/APL-Examples>, or `عمار مثال بحث <كلمة>`, `عمار مثال جرب <اسم>`
- Try code with no install: <https://ammarbasha2011.github.io/APL/playground/>
- Lessons in the terminal: `عمار درس` (10 short lessons)
- Source and issues: <https://github.com/AmmarBasha2011/APL>
