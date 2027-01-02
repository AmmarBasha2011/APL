#!/usr/bin/env python3
"""Build the tutorial series docs/tutorials/*.md.

    python tools/build_tutorials.py            write the files
    python tools/build_tutorials.py --check    fail if the committed files are out of date

Every code block is run with the real interpreter and its real output is written
under it, so a lesson cannot show output that the language does not print.
Lesson text lives in LESSONS below: (title, intro, [(explanation, code), ...]).
"""
import os, re, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "tutorials"
sys.path.insert(0, str(ROOT))
from core.apps.playground import share_link  # noqa: E402
MARKS = re.compile("[\u202a-\u202e]")

#: تاريخ آخر تغيير في نص الدروس (LESSONS) وآخر تغيير في نص فهرس README. بيتكتب
#: في أول كل ملف مولّد، لأن الملفات دي بتتولّد من هنا: تاريخ الملف هو تاريخ
#: المحتوى اللي جواه. زوّد التاريخ ده لما تعدّل LESSONS أو نص الفهرس.
LESSONS_UPDATED = "2027-01-02"
README_UPDATED = "2026-12-21"

LESSONS = [
 ("أول برنامج", "هنكتب أول برنامج ونشغله. الملف بامتداد .apl وبيتشغل بـ `عمار ملف.apl`.", [
   ("`اطبع` بتعرض أي حاجة على الشاشة:", 'اطبع "أهلا يا عالم"'),
   ("ممكن تطبع أرقام وعمليات حسابية:", "اطبع 2 + 3\nاطبع 10 / 4"),
 ]),
 ("المتغيرات", "المتغير اسم بيشيل قيمة. بنعرّفه بـ `المتغير`.", [
   ("عرّف متغير واستخدمه:", 'المتغير اسم = "عمار"\nالمتغير سنة = 2026\nاطبع اسم\nاطبع سنة + 1'),
   ("النصوص ليها دوال جاهزة من بايثون بعد النقطة:", 'المتغير كلمة = "apl"\nاطبع كلمة.upper()\nاطبع طول(كلمة)'),
 ]),
 ("الشروط", "`لو` و`والا` بيخلوا البرنامج ياخد قرار. لاحظ النقطتين والمسافة البادئة.", [
   ("قرار بسيط:", 'المتغير درجة = 75\nلو درجة >= 50:\n    اطبع "نجح"\nوالا:\n    اطبع "رسب"'),
 ]),
 ("التكرار", "`لكل` بتلف على عناصر، و`طالما` بتكرر لحد ما الشرط يبطل.", [
   ("لف على نطاق من الأرقام:", "لكل ع في نطاق(1, 4):\n    اطبع ع"),
   ("`طالما`:", "المتغير ن = 3\nطالما ن > 0:\n    اطبع ن\n    ن -= 1"),
 ]),
 ("القوائم والقواميس", "القائمة بين [ ] والقاموس بين { } بمفتاح وقيمة.", [
   ("قائمة وإضافة عنصر:", "المتغير قائمة = [3, 1, 2]\nقائمة.append(0)\nاطبع قائمة\nاطبع طول(قائمة)"),
   ("قاموس:", 'المتغير شخص = {"اسم": "منى"}\nشخص["سن"] = 30\nاطبع شخص["اسم"]\nاطبع شخص'),
 ]),
 ("الدوال", "`دالة` بتجمع كود تقدر تناديه كذا مرة. `ارجع` بترجع الناتج.", [
   ("دالة بمعاملين:", "دالة جمع(أ, ب):\n    ارجع أ + ب\n\nاطبع جمع(2, 3)\nاطبع جمع(10, 20)"),
 ]),
 ("الأخطاء", "`حاول` و`امسك` بيمنعوا البرنامج من الوقوع لما يحصل خطأ متوقع. ولو الخطأ مش متمسك، APL بيطبع سطر أول فيه نوع الخطأ والملف والسطر والعمود، وبعده سطر فيه كود ثابت زي `[APL-E001]` ورسالة عربية وحل مقترح، وتحته السطر اللي وقع وعليه مؤشّر. اكتب `عمار شرح-خطأ APL-E001` يشرح الكود، و`عمار شرح-خطأ --الأكواد` بيطبع كل الأكواد عشان تفلتر بيها في الـCI، و`عمار شرح-خطأ --الأكثر` بيرتب الأخطاء اللي قابلتك بالعدد (العدّ على جهازك بس).", [
   ("قسمة على صفر من غير ما البرنامج يقع:", 'حاول:\n    اطبع 1 / 0\nامسك مثل خطأ:\n    اطبع "مش ممكن نقسم على صفر"'),
 ]),
 ("الأصناف", "`صنف` بيجمع بيانات ودوال في حاجة واحدة. الباني اسمه `دالة_إنشاء`، وأول معامل في أي دالة جوه الصنف هو `ذات` (زي self في بايثون).", [
   ("صنف بسيط:", 'صنف حيوان:\n    دالة_إنشاء(ذات, اسم):\n        ذات.اسم = اسم\n\n    دالة صوت(ذات):\n        ارجع ذات.اسم + " بيصوّت"\n\nح = حيوان("القط")\nاطبع ح.صوت()'),
 ]),
 ("المكتبات", "الكتالوج فيه أكتر من 8,500 مكتبة بايثون بنسخة عربية: الكلمات والأسماء عربي، والحزمة الأصلية هي اللي بتشتغل تحتها. `عمار ثبت <اسم>` بيثبت المكتبة، و`عمار بحث-كلمة` بيدوّر على الكلمة العربية في فهرس الكلمات — النسخة المبنية بيبقى فيها الفهرس جاهز، ولو شغال من المصدر ابنيه بـ`python tools/build_word_index.py`.", [
   # الأسماء العربية هنا مش زخرفة: هي اللي بتثبت إن الترجمة شغالة. الدرس ده كان متعدّل في
   # docs/tutorials/09.md المولّد مش في LESSONS، فأي تشغيل للمولّد كان بيرجّعه (28 Dec).
   ("مكتبة math بعد `عمار ثبت math`:", "استورد math\nاطبع جذر(16)\nاطبع قوة(2, 10)"),
 ]),
]
NEEDS = {"المكتبات": ["math"]}

def run(code, env):
    f = Path(env["APL_HOME"]) / "lesson.apl"; f.write_text(code + "\n", encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "apl.py"), str(f)], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
    out = "\n".join(l.strip() for l in MARKS.sub("", r.stdout).strip().splitlines())
    return r.returncode, out, r.stderr

def render():
    home = tempfile.mkdtemp(prefix="apltut-"); env = dict(os.environ, APL_HOME=home, PYTHONIOENCODING="utf-8")
    subprocess.run([sys.executable, str(ROOT / "apl.py"), "ثبت", "math"], capture_output=True, text=True, env=env, timeout=120)
    files = {}
    for i, (title, intro, steps) in enumerate(LESSONS, 1):
        nxt = f"\n\nالدرس الجاي: [{LESSONS[i][0]}]({i + 1:02d}.md)" if i < len(LESSONS) else "\n\nخلصت السلسلة. جرّب `عمار تمارين` للتدريب."
        parts = [f"Last updated: {LESSONS_UPDATED}\n", f"# الدرس {i}: {title}\n", intro + "\n"]
        for text, code in steps:
            rc, out, err = run(code, env)
            if rc != 0:
                raise SystemExit(f"الدرس {i} فشل:\n{code}\n{out}\n{err[-300:]}")
            parts += [text + "\n", "```apl\n" + code + "\n```\n", "الناتج:\n", "```text\n" + out + "\n```\n"]
            if not code.lstrip().startswith("استورد") and "\nاستورد" not in code:  # الملعب مفيهوش مكتبات
                link = share_link(code + "\n")
                if link:
                    parts.append(f"[جرّبه في الملعب]({link})\n")
        files[f"{i:02d}.md"] = "\n".join(parts).rstrip("\n") + nxt + "\n"
    idx = [f"Last updated: {README_UPDATED}\n", "# سلسلة دروس APL\n", "تسع دروس قصيرة من أول برنامج لحد الأصناف والمكتبات. كل كود اتشغّل فعلاً والناتج تحته حقيقي.\n"]
    idx += [f"{i}. [{t}]({i:02d}.md)" for i, (t, _a, _b) in enumerate(LESSONS, 1)]
    idx += ["", "## الدروس بتتجرّب", "",
            "الأمثلة هنا بتتشغّل وقت التوليد، فالناتج اللي تحت كل مثال هو اللي اللغة",
            "بتطبعه فعلًا مش اللي مكتوب بإيد. وللتأكد على جهازك انت، فيه أمر بيشغّل",
            "أمثلة الدروس ويقارنها بالناتج المكتوب:", "",
            "```", "عمار درس شغّل        # الدروس التسعة كلها",
            "عمار درس شغّل 1 7    # دروس بعينها", "```", "",
            "بيقول لكل مثال لوحده: رقم الدرس، ترتيب المثال، وأول سطر مختلف لو فيه فرق.",
            "الأمر بيقرا ويشغّل ويقارن بس، مابيكتبش في ملف الدرس.", "",
            "## المانيفست بيتأكد في الـCI",
            "",
            "`manifest.json` بيسجّل الدروس وكود كل مثال وناتجه المتوقع، و",
            "`tests/test_tutorial_manifest.py` بيقارن الدروس بالمانيفست وبيشغّل كل مثال",
            "في الـCI. يعني درس اتغيّر أو مثال اتشال بيتلقط من غير ما حد يفتكر يشغّل حاجة.",
            "",
            "```",
            "python tools/build_tutorial_manifest.py           # بعد أي تعديل في الدروس",
            "python tools/build_tutorial_manifest.py --check   # يقول لو المانيفست قديم",
            "```",
            "",
            "المانيفست مابيخترعش ناتج: الناتج بيتاخد من الدرس زي ما هو، فتجديده بعد",
            "درس غلط بينقل الغلط والفحص بيفضل أحمر."]
    files["README.md"] = "\n".join(idx) + "\n"
    return files

def main(argv):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"): s.reconfigure(encoding="utf-8", errors="replace")
    files = render()
    if "--check" in argv:
        stale = [n for n, t in files.items() if not (OUT / n).is_file() or (OUT / n).read_text(encoding="utf-8") != t]
        print("محدّث" if not stale else "قديم: " + ", ".join(stale)); return 1 if stale else 0
    OUT.mkdir(parents=True, exist_ok=True)
    for n, t in files.items(): (OUT / n).write_text(t, encoding="utf-8")
    print(f"كتبت {len(files)} ملف في {OUT}"); return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
