"""شرح الأخطاء بالعربي من غير إنترنت: `عمار شرح-خطأ`.

كل موضوع فيه: الاسم، معناه، أشهر أسبابه، الحل، ومثال غلط ومثال صح.
tests/test_explain.py بيشغّل كل مثال صح، فمافيش شرح بيعرض كود مكسور.

وفيه كمان قارئ لرسالة الخطأ كاملة زي اللي الطرفية بتطبعها: بيطلّع منها نوع
الخطأ والمكان والسطر، وبيعرض نفس الشرح اللي بيتعرض لما تكتب اسم الخطأ.
"""
from __future__ import annotations

import re

TOPICS = {
    "ZeroDivisionError": {
        "name": "القسمة على صفر",
        "aliases": ("division by zero", "integer division or modulo by zero"),
        "what": "إنت بتقسم رقم على صفر، والرياضيات ملهاش ناتج للعملية دي.",
        "causes": [
            "المقام متغير قيمته صفر (مثلاً عداد لسه مابدأش)",
            "قسمة على طول قائمة فاضية: المجموع / طول(قائمة)",
            "باقي القسمة % على صفر",
        ],
        "fix": "اتأكد إن المقام مش صفر قبل القسمة، ولو ممكن يبقى صفر اتعامل مع الحالة لوحده.",
        "fix_en": "Check the divisor is not zero before dividing, and handle the zero case separately.",
        "example": 'المتغير عدد = 0\nاطبع 10 / عدد',
        "good": 'المتغير عدد = 0\nلو عدد == 0:\n    اطبع "مش ممكن نقسم على صفر"\nوالا:\n    اطبع 10 / عدد',
    },
    "IndexError": {
        "name": "الفهرس خارج حدود القائمة",
        "aliases": ("list index out of range", "tuple index out of range", "string index out of range"),
        "what": "إنت بتطلب عنصر برقم أكبر من آخر عنصر في القائمة (أو النص).",
        "causes": [
            "الفهرسة بتبدأ من 0، فآخر عنصر رقمه طول - 1",
            "بتلف على القائمة وتزيد الفهرس بعد آخر عنصر",
            "قائمة فاضية وعايز أول عنصر",
        ],
        "fix": "اتأكد إن الفهرس أصغر من طول القائمة، واستخدم -1 لآخر عنصر.",
        "fix_en": "Keep the index below the list length; use -1 for the last item.",
        "example": 'المتغير أرقام = [10, 20, 30]\nاطبع أرقام[3]',
        "good": 'المتغير أرقام = [10, 20, 30]\nاطبع أرقام[طول(أرقام) - 1]\nاطبع أرقام[-1]',
    },
    "KeyError": {
        "name": "المفتاح مش موجود في القاموس",
        "aliases": ("keyerror",),
        "what": "إنت بتطلب مفتاح في قاموس، والمفتاح ده مش متسجل فيه.",
        "causes": [
            "غلطة في كتابة المفتاح",
            "المفتاح بيتضاف في مكان تاني من البرنامج ولسه ماتضافش",
            "بتقرأ من قاموس فاضي",
        ],
        "fix": "استخدم .اجلب(المفتاح, قيمة_افتراضية) بدل الأقواس، أو اتحقق بـ لو المفتاح في القاموس.",
        "fix_en": "Use .اجلب(key, default) instead of brackets, or check with `لو key في dict:` first.",
        "example": 'المتغير أسعار = {"تفاح": 10}\nاطبع أسعار["موز"]',
        "good": 'المتغير أسعار = {"تفاح": 10}\nلو "موز" في أسعار:\n    اطبع أسعار["موز"]\nوالا:\n    اطبع "الموز مش متسجل"',
    },
    "NameError": {
        "name": "اسم غير معرّف",
        "aliases": ("is not defined",),
        "what": "البرنامج شاف اسم مش عارفه: متغير مااتعرّفش، أو دالة مكاتبة غلط، أو كلمة مش من كلمات اللغة.",
        "causes": [
            "نسيت تكتب المتغير قبل استخدامه",
            "غلطة إملائية في الاسم",
            "المتغير معرّف جوه دالة وعايز تستخدمه برّاها",
        ],
        "fix": "عرّف المتغير قبل ما تستخدمه، وراجع الحروف. الموجّه بيقولك هل تقصد كذا.",
        "fix_en": "Define the name before using it and check the spelling; the REPL suggests the closest name.",
        "example": 'اطبع مجموع\nالمتغير مجموع = 5',
        "good": 'المتغير مجموع = 5\nاطبع مجموع',
    },
    "AttributeError": {
        "name": "خاصية أو دالة مش موجودة",
        "aliases": ("has no attribute",),
        "what": "إنت بتستخدم .اسم على قيمة، والقيمة دي ماعندهاش الاسم ده.",
        "causes": [
            "غلطة إملائية في اسم الدالة (علوي مش علوى)",
            "بتستخدم دالة نصوص على قائمة أو العكس",
            "المتغير قيمته مش النوع اللي إنت فاكره (نص بدل رقم)",
        ],
        "fix": "راجع نوع القيمة واسم الدالة. الموجّه بيقترح أقرب اسم موجود.",
        "fix_en": "Check the value's type and the method name; the REPL suggests the closest existing name.",
        "example": 'المتغير اسم = "عمار"\nاطبع اسم.علوى()',
        "good": 'المتغير اسم = "عمار"\nاطبع اسم.علوي()',
    },
    "TypeError": {
        "name": "نوع البيانات غلط",
        "aliases": ("unsupported operand type", "can only concatenate", "not subscriptable",
                    "not callable", "object is not iterable"),
        "what": "العملية اللي بتعملها مش مسموحة بين الأنواع دي: جمع نص مع رقم، أو استدعاء قيمة مش دالة.",
        "causes": [
            'جمع نص مع رقم: "العمر: " + 20',
            "استدعاء متغير مش دالة: المتغير د = 5 ثم د()",
            "فهرسة قيمة مش قائمة ولا نص",
            "تمرير عدد غلط من القيم لدالة",
        ],
        "fix": 'حوّل النوع الأول: نص(20) أو صحيح("20")، وراجع الدالة بتاخد كام قيمة.',
        "fix_en": 'Convert one side first: نص(20) or صحيح("20"), and check how many arguments the function takes.',
        "example": 'المتغير عمر = 20\nاطبع "العمر: " + عمر',
        "good": 'المتغير عمر = 20\nاطبع "العمر: {عمر}"',
    },
    "ValueError": {
        "name": "القيمة غلط",
        "aliases": ("invalid literal for int", "could not convert string to float", "math domain error"),
        "what": "النوع صح بس القيمة نفسها مش مقبولة: نص مش رقم بتحاول تحوّله، أو رقم سالب في دالة بتحتاج موجب.",
        "causes": [
            'تحويل نص فيه حروف لرقم: صحيح("12a")',
            "إدخال المستخدم فيه مسافات أو فاصلة بدل نقطة",
            "جذر عدد سالب",
        ],
        "fix": "نضّف النص الأول (شيل المسافات) واتأكد إنه رقم، وامسك الخطأ لو المستخدم ممكن يغلط.",
        "fix_en": "Clean the text first (strip spaces), confirm it is a number, and catch the error on user input.",
        "example": 'المتغير نص_العمر = " عشرين "\nاطبع صحيح(نص_العمر)',
        "good": 'المتغير نص_العمر = "20"\nاطبع صحيح(نص_العمر.تقليم()) + 1',
    },
    "SyntaxError": {
        "name": "خطأ في الصياغة",
        "aliases": ("invalid syntax", "was never closed", "unmatched", "unterminated string",
                    "expected ':'", "cannot assign to"),
        "what": "اللغة مافهمتش السطر. ده بيظهر قبل ما البرنامج يشتغل خالص.",
        "causes": [
            "قوس أو علامة تنصيص اتفتح ومااتقفلش",
            "ناقص نقطتين (:) بعد لو أو دالة أو لكل",
            "غلطة إملائية في كلمة من كلمات اللغة",
            "استخدام = بدل == في المقارنة",
        ],
        "fix": "بص على السطر اللي قبله كمان. الموجّه بيحدد السطر والعمود ويحط علامة ^ تحت الغلطة.",
        "fix_en": "Look at the line before it too; the message marks the line, column and a ^ under the spot.",
        "example": 'لو 1 == 1\n    اطبع "تمام"',
        "good": 'لو 1 == 1:\n    اطبع "تمام"',
    },
    "IndentationError": {
        "name": "مشكلة في المسافات البادئة",
        "aliases": ("expected an indented block", "unexpected indent", "unindent does not match"),
        "what": "APL بتعرف الأوامر اللي جوه لو أو دالة من المسافة اللي في أول السطر، والمسافات مش مظبوطة.",
        "causes": [
            "نسيت تسيب مسافة تحت لو أو دالة",
            "خلط مسافات وتابات في نفس الملف",
            "سطر رجع لورا من غير سبب",
        ],
        "fix": "استخدم 4 مسافات لكل مستوى، وما تخلطش تابات ومسافات.",
        "fix_en": "Use 4 spaces per level and never mix tabs with spaces.",
        "example": 'لو 1 == 1:\nاطبع "تمام"',
        "good": 'لو 1 == 1:\n    اطبع "تمام"',
    },
    "FileNotFoundError": {
        "name": "الملف مش موجود",
        "aliases": ("no such file or directory",),
        "what": "البرنامج حاول يقرأ أو يكتب ملف، والمسار مش موجود.",
        "causes": [
            "غلطة في اسم الملف أو امتداده",
            "الملف في مجلد تاني والمسار ناقص",
            "بتشغّل البرنامج من مكان غير اللي إنت فاكره",
        ],
        "fix": "اطبع المسار الكامل قبل الفتح، واتأكد إن الملف موجود، أو اتعامل مع الحالة بـ حاول/امسك.",
        "fix_en": "Print the full path, confirm the file exists, or handle it with حاول/امسك.",
        "example": 'المتغير نص = اقرأ("بيانات.csv")',
        "good": 'حاول:\n    المتغير نص = اقرأ("بيانات.csv")\nامسك مثل خطأ:\n    اطبع "الملف مش موجود، راجع الاسم"',
    },
    "PermissionError": {
        "name": "مفيش صلاحية",
        "aliases": ("permission denied",),
        "what": "الملف موجود بس نظام التشغيل مش سايب البرنامج يقراه أو يكتب فيه.",
        "causes": [
            "الملف مفتوح في برنامج تاني (إكسل مثلاً)",
            "بتكتب في مجلد النظام",
            "الملف محمي من التعديل",
        ],
        "fix": "اقفل الملف في البرنامج التاني، أو اكتب في مجلد المشروع بدل مجلدات النظام.",
        "fix_en": "Close the file in the other program, or write inside the project folder instead of system folders.",
        "example": 'اكتب("/etc/ملف_محمي.txt", "مرحبا")',
        "good": 'اطبع "اكتب في مجلد المشروع، واقفل الملف في البرنامج التاني الأول"',
    },
    "ModuleNotFoundError": {
        "name": "الوحدة مش موجودة",
        "aliases": ("no module named",),
        "what": "إنت بتحاول تستخدم وحدة أو مكتبة مش متسطبة على الجهاز.",
        "causes": [
            "المكتبة مش متسطبة",
            "غلطة إملائية في اسم المكتبة",
            "مكتبة اتسطبت لباثون تاني غير اللي بيشغّل APL",
        ],
        "fix": "سطّب المكتبة: عمار مكتبة نزّل <الاسم>، أو شيل الاستيراد لو مش محتاجه.",
        "fix_en": "Install it with `عمار مكتبة نزّل <name>`, or drop the import.",
        "example": 'استورد مكتبة_مش_موجودة',
        "good": 'استورد json\nاطبع "المكتبات الجاهزة زي json بتتستورد من غير تسطيب"',
    },
    "UnboundLocalError": {
        "name": "متغير محلي قبل ما ياخد قيمة",
        "aliases": ("referenced before assignment", "cannot access local variable"),
        "what": "جوه دالة، إنت بتقرأ متغير قبل ما تحطله قيمة، فبايثون بتعتبره محلي فاضي.",
        "causes": [
            "نسيت تعطي المتغير قيمة في أول الدالة",
            "المتغير جاي من برّا الدالة وبتستخدمه جواها من غير ما تمرره",
        ],
        "fix": "اعطي المتغير قيمة أول الدالة، أو مرّره كقيمة للدالة بدل ما تقراه من برّا.",
        "fix_en": "Give the variable a value at the top of the function, or pass it in as an argument.",
        "example": 'دالة متوسط(أرقام):\n    مجموع = مجموع + ع لكل ع في أرقام\n    ارجع مجموع\nاطبع متوسط([1, 2, 3])',
        "good": 'دالة متوسط(أرقام):\n    المتغير مجموع = 0\n    لكل ع في أرقام:\n        مجموع += ع\n    ارجع مجموع\nاطبع متوسط([1, 2, 3])',
    },
    "RecursionError": {
        "name": "الاستدعاء المتكرر أعمق من المسموح",
        "aliases": ("maximum recursion depth exceeded",),
        "what": "دالة بتنادي نفسها من غير حالة توقف، فبتفضل تنادي لحد ما الذاكرة ترفض.",
        "causes": [
            "نسيت حالة التوقف (لو ن <= 1: ارجع 1)",
            "حالة التوقف موجودة بس الرقم مابيوصلش ليها (ن - 2 مع ن فردي)",
        ],
        "fix": "اتأكد إن كل نداء بيقرّب من حالة التوقف، وإن فيه حالة توقف بتوقف السلسلة.",
        "fix_en": "Make sure every call moves toward a base case, and that a base case exists.",
        "example": 'دالة عد(ن):\n    ارجع عد(ن + 1)\nعد(1)',
        "good": 'دالة عد(ن):\n    لو ن <= 0:\n        ارجع 0\n    ارجع ن + عد(ن - 1)\nاطبع عد(5)',
    },
    "OverflowError": {
        "name": "تجاوز السعة",
        "aliases": ("math range error", "overflow"),
        "what": "الناتج أكبر من أكبر رقم يقدر النوع يستوعبه (بيحصل مع دوال math والأرقام العشرية الضخمة).",
        "causes": [
            "دالة زي math.exp أو math.pow على رقم كبير جداً",
            "ضرب أرقام عشرية ضخمة في بعض",
        ],
        "fix": "استخدم أرقام صحيحة بدل عشرية لو ممكن، أو اشتغل باللوغاريتم بدل الرقم نفسه.",
        "fix_en": "Prefer integers, or work with logarithms instead of the huge number itself.",
        "example": 'استورد math\nاطبع math.exp(1000)',
        "good": 'استورد math\nاطبع صحيح(math.exp(10))',
    },
    "UnicodeDecodeError": {
        "name": "ترميز النص مش مفهوم",
        "aliases": ("codec can't decode", "invalid start byte"),
        "what": "الملف مش مكتوب بترميز UTF-8، والبرنامج بيحاول يقراه على إنه UTF-8.",
        "causes": [
            "ملف محفوظ بترميز ويندوز القديم (cp1256 أو latin-1)",
            "ملف مش نص أصلاً (صورة أو PDF)",
        ],
        "fix": "افتح الملف بالترميز الصح، أو حوّله لـ UTF-8 مرة واحدة.",
        "fix_en": "Open the file with the right encoding, or convert it to UTF-8 once.",
        "example": 'المتغير نص = اقرأ("قديم.txt")',
        "good": 'حاول:\n    المتغير نص = اقرأ("قديم.txt")\nامسك مثل خطأ:\n    اطبع "الملف مش UTF-8، حوّله الأول"',
    },
    "JSONDecodeError": {
        "name": "نص JSON غير صالح",
        "aliases": ("expecting value", "expecting property name", "extra data"),
        "what": "إنت بتحوّل نص لـ JSON، والنص مش JSON سليم.",
        "causes": [
            "النص فاضي",
            "علامة تنصيص أو قوس ناقص",
            "فاصلة زيادة في آخر عنصر",
        ],
        "fix": "اطبع النص الأول وشوفه، وجرب تحوّله بأداة JSON خارجية لو طويل.",
        "fix_en": "Print the text first and inspect it; validate it with an external JSON tool if it is long.",
        "example": 'استورد json\nاطبع json.loads("[1, 2,")',
        "good": 'استورد json\nاطبع json.loads("[1, 2, 3]")',
    },
    "EOFError": {
        "name": "مفيش بيانات إدخال",
        "aliases": ("eof when reading a line",),
        "what": "البرنامج طلب إدخال من المستخدم (ادخل) ومفيش إدخال خالص: زي لما تشغّل ملف من غير ما حد يكتب.",
        "causes": [
            "ادخل() في برنامج بيتشغل لوحده من غير مستخدم",
            "إدخال المستخدم خلص والبرنامج لسه بيطلب",
        ],
        "fix": "امسك الخطأ وحدد قيمة افتراضية، أو خلي البرنامج يسأل بس لما يكون فيه مستخدم.",
        "fix_en": "Catch it and fall back to a default, or only prompt when a person is actually there.",
        "example": 'المتغير اسم = ادخل("اسمك: ")\nاطبع اسم',
        "good": 'حاول:\n    اسم = ادخل("اسمك: ")\nامسك مثل خطأ:\n    اسم = "ضيف"\nاطبع اسم',
    },
    "AssertionError": {
        "name": "التحقق فشل",
        "aliases": ("assertionerror",),
        "what": "تأكد(شرط) لقى الشرط غلط، فوقف البرنامج. ده مش عيب في اللغة، ده اختبار كشف غلط.",
        "causes": [
            "الدالة بترجع قيمة غير اللي متوقع",
            "الاختبار نفسه غلط",
        ],
        "fix": "بص على القيمة الحقيقية: اطبعها قبل تأكد، وصلّح الدالة أو الاختبار.",
        "fix_en": "Print the real value before the تأكد line, then fix either the function or the test.",
        "example": 'دالة ضعف(ن):\n    ارجع ن + 2\nتأكد(ضعف(4) == 8)',
        "good": 'دالة ضعف(ن):\n    ارجع ن * 2\nتأكد(ضعف(4) == 8)',
    },
    "UnicodeEncodeError": {
        "name": "النص مش قابل للترميز",
        "aliases": ("codec can't encode", "unicodeencodeerror", "ordinal not in range"),
        "what": "بتكتب نص فيه حروف عربية (أو أي حرف بره ASCII) بترميز مايعرفش الحروف دي، زي ascii.",
        "causes": [
            "كتبت ملف بترميز ascii بدل utf-8",
            "طبعت عربي على طرفية قديمة ترميزها مش utf-8",
            "بتبعت نص عربي لواجهة بتقبل ASCII بس",
        ],
        "fix": "استخدم ترميز utf-8 في الكتابة والقراءة، وفي ويندوز اتأكد إن الطرفية UTF-8.",
        "fix_en": "Write and read with utf-8; on Windows make sure the console is UTF-8.",
        "example": 'اكتب("ملف.txt", "أهلاً", "w", "ascii")',
        "good": 'اكتب("ملف.txt", "أهلاً", "w", "utf-8")\nاطبع(اقرأ("ملف.txt"))',
    },
    "IsADirectoryError": {
        "name": "ده مجلد مش ملف",
        "aliases": ("is a directory", "isadirectoryerror"),
        "what": "بتقرأ أو تكتب على مسار هو مجلد، والعمليات دي بتشتغل على ملفات بس.",
        "causes": [
            "نسيت تكتب اسم الملف بعد المجلد",
            "المسار بينتهي بشرطة مائلة / وهو مجلد",
            "غلطة في اسم الملف فبقى اسم مجلد موجود",
        ],
        "fix": "اتأكد إن المسار بيشاور على ملف، وضيف اسم الملف بعد المجلد.",
        "fix_en": "Point the path at a file, not a directory, and add the file name after the folder.",
        "example": 'اطبع(اقرأ("."))',
        "good": 'حاول:\n    اطبع(اقرأ("."))\nامسك مثل خطأ:\n    اطبع("ده مجلد مش ملف")',
    },
    "ConnectionError": {
        "name": "فشل الاتصال",
        "aliases": ("connection refused", "connection reset", "failed to establish", "getaddrinfo",
                    "urlopen error", "name or service not known"),
        "what": "البرنامج حاول يوصل لخدمة على الشبكة وماقدرش.",
        "causes": [
            "مفيش إنترنت",
            "الخدمة واقفة أو العنوان غلط",
            "جدار حماية بيمنع الاتصال",
        ],
        "fix": "اتأكد من الإنترنت والعنوان، ولف المحاولة بـ حاول/امسك مع إعادة محاولة.",
        "fix_en": "Check the connection and the address, and wrap the call in حاول/امسك with a retry.",
        "example": 'استورد urllib.request\nاطبع urllib.request.urlopen("https://example.invalid").read()',
        "good": 'اطبع "اتأكد من الإنترنت والعنوان، وجرّب تاني بعد شوية"',
    },
    "FileExistsError": {
        "name": "الملف أو المجلد موجود بالفعل",
        "aliases": ("file exists", "fileexistserror"),
        "what": "بتحاول تعمل مجلد أو ملف باسم موجود قبل كده، والعملية دي ماتقبلش الاستبدال.",
        "causes": [
            "شغلت البرنامج مرتين وهو بيعمل نفس المجلد",
            "اسم المجلد متكرر في المسار",
        ],
        "fix": "استخدم exist_ok=True مع makedirs، أو اتأكد الأول إن المسار مش موجود.",
        "fix_en": "Pass exist_ok=True to makedirs, or check the path does not exist first.",
        "example": 'استورد os\nos.mkdir(".")',
        "good": 'استورد os\nos.makedirs(".", exist_ok=True)\nاطبع "تمام"',
    },
    "TimeoutError": {
        "name": "انتهت المهلة",
        "aliases": ("timed out", "timeouterror"),
        "what": "العملية استنت أكتر من الوقت المسموح ومالقتش رد.",
        "causes": [
            "الخدمة بطيئة أو واقفة",
            "المهلة المحددة قصيرة قوي",
        ],
        "fix": "زوّد المهلة لو الخدمة بطيئة، ولف المحاولة بـ حاول/امسك مع إعادة محاولة.",
        "fix_en": "Raise the timeout if the service is slow, and wrap the call in حاول/امسك with a retry.",
        "example": 'ارفع TimeoutError("انتهت المهلة")',
        "good": 'حاول:\n    ارفع TimeoutError("انتهت المهلة")\nامسك مثل خطأ:\n    اطبع "هجرب تاني بعد شوية"',
    },
    "NotImplementedError": {
        "name": "الدالة دي لسه ماتكتبتش",
        "aliases": ("notimplementederror", "not implemented"),
        "what": "استدعيت دالة أو ميزة متعلّم عليها إنها لسه ما اتنفذتش.",
        "causes": [
            "كلاس أب سايب دالة فاضية وإنت ما كتبتهاش في الكلاس الابن",
            "الميزة مش مدعومة على نظامك",
        ],
        "fix": "اكتب الدالة في الكلاس الابن، أو استخدم بديل مدعوم.",
        "fix_en": "Implement the method in the subclass, or use a supported alternative.",
        "example": 'ارفع NotImplementedError()',
        "good": 'حاول:\n    ارفع NotImplementedError()\nامسك مثل خطأ:\n    اطبع "الميزة دي مش متاحة"',
    },
    "StopIteration": {
        "name": "مفيش عناصر تانية",
        "aliases": ("stopiteration",),
        "what": "طلبت العنصر اللي بعده من مكرر خلص كل عناصره.",
        "causes": [
            "next على قائمة أو مكرر فاضي",
            "نداء next أكتر من عدد العناصر",
        ],
        "fix": "مرر قيمة افتراضية: next(مكرر, None)، أو استخدم حلقة لكل بدل next.",
        "fix_en": "Pass a default, next(it, None), or use a for loop instead of next.",
        "example": 'اطبع next(iter([]))',
        "good": 'اطبع next(iter([]), "فاضي")',
    },
}

#: ترتيب العرض في القائمة.
ORDER = list(TOPICS)


def keys():
    return list(ORDER)


_CODE_RE = re.compile(r"^APL-E\d{3}$", re.IGNORECASE)


def code_for(key):
    """الكود الثابت اللي بيتكتب في رسالة الخطأ، أو '' لو الموضوع مالوش كود."""
    from core.runner import errors
    for code, pattern, _replacement in errors._AR_MESSAGES:
        if pattern and errors.code_topic(code) == key:
            return code
    for code, name in sorted(errors._CLASS_CODES.items()):
        if name == key:
            return code
    return ""


def codes_for(key):
    """كل الأكواد اللي بتشاور على الموضوع ده."""
    from core.runner import errors
    found = [code for code, _text in errors.codes() if errors.code_topic(code) == key]
    return found


def resolve(text):
    """يقبل اسم الخطأ أو رسالته أو كلمته العربية أو كوده الثابت (APL-E002)، ويرجّع المفتاح أو None."""
    text = (text or "").strip()
    if not text:
        return None
    if _CODE_RE.match(text):
        from core.runner import errors
        key = errors.code_topic(text)
        return key if key in TOPICS else None
    low = text.lower()
    for key in ORDER:
        if low == key.lower() or text == TOPICS[key]["name"]:
            return key
    for key in ORDER:
        topic = TOPICS[key]
        if low in key.lower() or any(alias in low for alias in topic["aliases"]):
            return key
    for key in ORDER:
        if text in TOPICS[key]["name"]:
            return key
    return None


def key_for(error):
    """مفتاح الموضوع اللي يخص الخطأ ده، أو None."""
    for kind in type(error).__mro__:
        if kind.__name__ in TOPICS:
            return kind.__name__
    if isinstance(error, ConnectionError):
        return "ConnectionError"
    return resolve(str(error))


#: أكواد ليها سطر حل أدق من سطر النوع كله: الرسالة نفسها بتقول المشكلة،
#: وسطر النوع (زي «نضّف النص») بيوديه في اتجاه تاني.
_CODE_HINTS = {
    "APL-E048": ("الحل: المدعوم في مواصفة التنسيق: عرض زي >6، أصفار زي 03d، "
                 "دقة زي .2f، ونسبة زي .1%. لو محتاج غيرهم، استخدم format() من بايثون."),
    # قائمة فاضية: سطر نوع الخطأ (ValueError) بيتكلم عن تنظيف النص وتحويله
    # لرقم، والمشكلة هنا إن القائمة نفسها مفيهاش عناصر.
    "APL-E049": ("الحل: اتأكد إن القائمة فيها عناصر قبل ما تسأل عن الأكبر، "
                 "ولو ينفع تبقى فاضية امسك الحالة: لو القائمة: اطبع(أقصى(القائمة))."),
    "APL-E050": ("الحل: اتأكد إن القائمة فيها عناصر قبل ما تسأل عن الأصغر، "
                 "ولو ينفع تبقى فاضية امسك الحالة: لو القائمة: اطبع(أدنى(القائمة))."),
    # البلوك الفاضي: من غير الكلمة دي مفيش شكل يكتبه المستخدم، والرسالة لازم
    # تقولها له بدل ما تسيبه يخمّن.
    "APL-E034": ("الحل: استخدم 4 مسافات لكل مستوى، وما تخلطش تابات ومسافات. "
                 "ولو البلوك المفروض يبقى فاضي (زي كلاس بيرث ومش بيضيف حاجة)، "
                 "اكتب «فراغ» في أول سطر جواه."),
}
_CODE_HINTS_EN = {
    "APL-E048": ("Fix: supported format specs are width (>6), zero padding (03d), "
                 "precision (.2f) and percent (.1%). For anything else, use Python's format()."),
    "APL-E049": ("Fix: check the list has items before asking for the largest one. "
                 "If it can be empty, handle it: if القائمة: print(أقصى(القائمة))."),
    "APL-E050": ("Fix: check the list has items before asking for the smallest one. "
                 "If it can be empty, handle it: if القائمة: print(أدنى(القائمة))."),
    "APL-E034": ("Fix: use 4 spaces per level and do not mix tabs and spaces. "
                 "If the block is meant to be empty (a subclass that adds nothing), "
                 "write «فراغ» as its first line."),
}


def hint_for(error, lang="ar"):
    """سطر حل قصير للخطأ، أو '' لو الخطأ مش في الجدول."""
    from core.runner import errors
    code = ""
    try:
        code = errors.code_for(error) or ""
    except Exception:  # noqa: BLE001 - سطر الحل مالوش لازمة لو الكود مش معروف
        code = ""
    if code in _CODE_HINTS:
        return _CODE_HINTS_EN[code] if lang == "en" else _CODE_HINTS[code]
    key = key_for(error)
    if not key:
        return ""
    if lang == "en":
        return "Fix: " + TOPICS[key]["fix_en"]
    return "الحل: " + TOPICS[key]["fix"]


def render(key):
    """شرح موضوع كامل كسطور للطباعة."""
    topic = TOPICS[key]
    lines = [f"{topic['name']}  ({key})", "", "إيه معناه: " + topic["what"], "", "أشهر الأسباب:"]
    lines += ["  - " + cause for cause in topic["causes"]]
    lines += ["", "الحل: " + topic["fix"], "", "مثال غلط:", ""]
    lines += ["    " + line for line in topic["example"].splitlines()]
    lines += ["", "مثال صح:", ""]
    lines += ["    " + line for line in topic["good"].splitlines()]
    return lines


#: علامات الاتجاه اللي الطرفية بتحطها حوالين السطر العربي.
_BIDI = "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f"
_ERROR_CODE = re.compile(r"\[(APL-E\d{3})\]")
_TRACE_TYPE = re.compile(r"APL-([A-Za-z_][A-Za-z0-9_.]*)")
_TRACE_WHERE = re.compile(r"(?P<file>(?:[A-Za-z]:)?[^\s:]+):(?P<line>\d+):(?P<column>\d+)")


def clean(text):
    """يشيل علامات الاتجاه اللي الطرفية بتضيفها، عشان التحليل يبقى على النص نفسه."""
    for mark in _BIDI:
        text = text.replace(mark, "")
    return text


def parse_trace(text):
    """يقرا رسالة خطأ APL كاملة ويرجّع أجزاءها.

    الشكل اللي APL بيطبعه:

        APL-ZeroDivisionError: برنامج.apl:2:1
        خطأ: القسمة على صفر: قسمة على صفر
        الحل: اتأكد إن المقام مش صفر قبل القسمة...
        اطبع(10 / س)
        ^

    ولو النص مش رسالة خطأ، بيرجع dict فاضي القيم (key = None).
    """
    lines = [clean(line).rstrip() for line in (text or "").splitlines()]
    parts = {"type": "", "file": "", "line": 0, "column": 0,
             "message": "", "hint": "", "code": "", "error_code": "", "key": None}
    for line in lines:
        found = _TRACE_TYPE.search(line)
        if found and not parts["type"]:
            parts["type"] = found.group(1)
            where = _TRACE_WHERE.search(line)
            if where:
                parts["file"] = where.group("file")
                parts["line"] = int(where.group("line"))
                parts["column"] = int(where.group("column"))
            continue
        stripped = line.strip()
        if stripped.startswith("الحل:") and not parts["hint"]:
            parts["hint"] = stripped[len("الحل:"):].strip()
        elif stripped.startswith("خطأ") and ":" in stripped and not parts["message"]:
            parts["message"] = stripped.split(":", 1)[1].strip()
    for index, line in enumerate(lines):
        if line.strip().startswith("^") and index:
            parts["code"] = lines[index - 1].strip()
            break
    for line in lines:
        found = _ERROR_CODE.search(line)
        if found:
            parts["error_code"] = found.group(1).upper()
            break
    parts["key"] = trace_key(parts)
    return parts


def trace_key(parts):
    """مفتاح الموضوع اللي يخص الرسالة المقروءة، أو None."""
    for candidate in (parts.get("type", ""), parts.get("message", ""), parts.get("code", "")):
        key = resolve(candidate)
        if key:
            return key
    return None


def render_trace(parts):
    """نفس الشرح، ومعاه مكان الخطأ والسطر والرسالة اللي جت من البرنامج."""
    lines = render(parts["key"]) if parts.get("key") else []
    extra = []
    if parts.get("file"):
        extra.append(f"المكان: {parts['file']}:{parts['line']}:{parts['column']}")
    if parts.get("code"):
        extra.append("السطر: " + parts["code"])
    if parts.get("error_code"):
        extra.append("الكود: " + parts["error_code"])
    if parts.get("message"):
        extra.append("الرسالة: " + parts["message"])
    if not lines:
        return extra
    return lines + ([""] + extra if extra else [])
