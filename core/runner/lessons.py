"""Short lessons that run inside the tool: `عمار درس` lists them, `عمار درس 3` teaches one.

Every lesson has a text, an example program that really runs, and a small exercise.
tests/test_lessons.py runs every example, so a lesson never teaches broken code.
Only words of the language itself are used (no library needed).
"""

LESSONS = [
    {
        "title": "أول برنامج",
        "text": "اطبع بتعرض أي حاجة على الشاشة. النص بيتكتب بين علامتي تنصيص.",
        "code": 'اطبع "أهلاً يا عالم"\nاطبع "أنا بتعلم APL"\n',
        "exercise": "غيّر النص واطبع اسمك.",
    },
    {
        "title": "المتغيرات والحساب",
        "text": "المتغير صندوق بتحط فيه قيمة. بتعرّفه بكلمة المتغير، وبعدها تستخدمه في الحساب.",
        "code": "المتغير س = 5\nالمتغير ص = 3\nاطبع س + ص\nاطبع س * ص\nاطبع س / ص\n",
        "exercise": "اطبع مساحة مستطيل طوله 7 وعرضه 4.",
    },
    {
        "title": "النصوص",
        "text": "جوه النص تقدر تحط قيمة متغير بين أقواس { }. وطول يعد الحروف.",
        "code": 'المتغير اسم = "عمار"\nاطبع "أهلاً {اسم}"\nاطبع طول(اسم)\nاطبع "abc".علوي()\n',
        "exercise": "اطبع جملة فيها اسمك وعدد حروفه.",
    },
    {
        "title": "الشروط (لو)",
        "text": "لو بتنفّذ الكود اللي تحتها لو الشرط صح. والا لو لشرط تاني، والا لباقي الحالات. لاحظ النقطتين والمسافة.",
        "code": 'المتغير درجة = 75\nلو درجة >= 90:\n    اطبع "ممتاز"\nوالا لو درجة >= 60:\n    اطبع "ناجح"\nوالا:\n    اطبع "حاول تاني"\n',
        "exercise": "غيّر الدرجة وشوف النتيجة بتتغير إزاي.",
    },
    {
        "title": "التكرار (لكل وطالما)",
        "text": "لكل بتلف على مجموعة عناصر. طالما بتكرر طول ما الشرط صح. نطاق(3) يدّيك 0 و1 و2.",
        "code": 'لكل ع في نطاق(3):\n    اطبع ع\nالمتغير ن = 0\nطالما ن < 3:\n    ن += 1\nاطبع ن\n',
        "exercise": "اطبع الأرقام من 1 لـ 5.",
    },
    {
        "title": "القوائم والقواميس",
        "text": "القائمة مجموعة مرتبة بين [ ]. القاموس بيربط مفتاح بقيمة بين { }.",
        "code": 'المتغير أرقام = [1, 2, 3, 4]\nاطبع [ع * 2 لكل ع في أرقام]\nاطبع [ع لكل ع في أرقام لو ع % 2 == 0]\nالمتغير م = {"أ": 1, "ب": 2}\nاطبع م["أ"] + م["ب"]\nاطبع طول(م)\n',
        "exercise": "اعمل قائمة بأسماء 3 أصحابك واطبع كل اسم.",
    },
    {
        "title": "الدوال",
        "text": "الدالة كود بتديله اسم وتستدعيه وقت ما تحتاج. ارجع بترجّع النتيجة.",
        "code": "دالة جمع(أ, ب):\n    ارجع أ + ب\nاطبع جمع(2, 3)\nدالة عاملي(ن):\n    لو ن <= 1:\n        ارجع 1\n    ارجع ن * عاملي(ن - 1)\nاطبع عاملي(5)\n",
        "exercise": "اكتب دالة بتضرب رقم في نفسه.",
    },
    {
        "title": "الأخطاء (حاول وامسك)",
        "text": "حاول تجرب كود ممكن يفشل. لو فشل، امسك بتتعامل مع الخطأ من غير ما البرنامج يقف. أخيراً بتتنفذ في كل الأحوال. ولو عايز تمسك نوع معيّن وتحتفظ بالخطأ: امسك مثل ValueError ك خطأ.",
        "code": 'حاول:\n    المتغير س = 1 / 0\nامسك مثل خطأ:\n    اطبع "امسكنا الخطأ"\nأخيراً:\n    اطبع "خلصنا"\n',
        "exercise": "حاول تحوّل النص \"abc\" لرقم صحيح وامسك الخطأ.",
    },
    {
        "title": "الأصناف (صنف)",
        "text": "الصنف قالب لكائنات. دالة_إنشاء بتتنفذ وقت ما تعمل كائن، وذات هو الكائن نفسه. صنف تاني ممكن يرث من الأول. ولو الابن كتب دالة_إنشاء، بينادي باني الأب بـ سوبر().دالة_إنشاء(...).",
        "code": 'صنف حيوان:\n    دالة_إنشاء(ذات, اسم):\n        ذات.اسم = اسم\n    دالة صوت(ذات):\n        ارجع ذات.اسم + " بيصوّت"\nصنف كلب(حيوان):\n    دالة صوت(ذات):\n        ارجع ذات.اسم + ": هو هو"\nالمتغير ك = كلب("ريكس")\nاطبع ك.صوت()\n',
        "exercise": "اعمل صنف قطة بصوت مختلف.",
    },
    {
        "title": "الاختبارات (تأكد)",
        "text": "تأكد بتتحقق إن الشرط صح، ولو غلط بتوقف وتقولك. دوال اسمها اختبار_ بتتشغل بأمر عمار اختبار.",
        "code": "دالة ضعف(ن):\n    ارجع ن * 2\nتأكد(ضعف(4) == 8)\nاطبع \"الاختبار نجح\"\n",
        "exercise": "اكتب تأكد لدالة جمع بتاعتك.",
    },
]


def titles():
    return [lesson["title"] for lesson in LESSONS]


def render(number):
    """The text of one lesson (1-based) as printed lines, without the output."""
    lesson = LESSONS[number - 1]
    lines = [f"درس {number} من {len(LESSONS)}: {lesson['title']}", "", lesson["text"], "", "المثال:", ""]
    lines += ["    " + line for line in lesson["code"].rstrip("\n").splitlines()]
    return lines


def run_example(number):
    """Run the example; returns (exit code, text printed)."""
    import contextlib
    import io
    import os
    import tempfile
    from core.runner.execution import execute_file
    buffer = io.StringIO()
    handle, path = tempfile.mkstemp(suffix=".apl")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write(LESSONS[number - 1]["code"])
        code = 0
        with contextlib.redirect_stdout(buffer):
            execute_file(path)
    finally:
        os.unlink(path)
    return (code or 0), buffer.getvalue()
