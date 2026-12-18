"""كم ميزة من الخمسين (واللي بعدها) اتبنت فعلاً على main، بالدليل مش بالملاحظات.

كل ميزة ليها دليل واحد: ملف موجود أو رمز موجود في ملف، وده اللي بيحدد إن
الميزة نفسها موجودة (مش مجرد ملف اختبار بيحمل اسمها). الشغل اللي اتعمل بره
الريبو (ملفات winget/Homebrew/AUR، صفحات موقع التوثيق) بيتحسب ناقص لأنه مش
على main. والميزات اللي طلعت موجودة على main قبل ما نبدأ (53 و57 و58) مالهاش
فحص بناء هنا، وبتتطبع تحت «موجود على main قبل ما نبدأ» عشان محدش يفتكر إننا
بنيناها.

    python3 tools/feature_audit.py [--ref origin/main]
"""
import argparse, os, re, subprocess, sys, tempfile

# كونسول ويندوز بترميز cp1252 بيرمي UnicodeEncodeError على أول سطر عربي،
# والأداة كلها بتشتغل وقت الاستيراد فمفيش main تحط فيه الحاجز. نفس الحل
# اللي باقي أدوات الريبو بتستخدمه.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

def show(ref, path):
    r = subprocess.run(["git","show",f"{ref}:{path}"],capture_output=True,text=True)
    return r.stdout if r.returncode==0 else None
def has(ref, path, pattern):
    text = show(ref, path)
    return bool(text and re.search(pattern, text))
def exists(ref, path):
    return subprocess.run(["git","cat-file","-e",f"{ref}:{path}"],capture_output=True).returncode==0
def runs(ref, path, pattern):
    # الفحص بيشغّل السكربت نفسه (نسخة المرجع) ويدوّر على النص في اللي بيطبعه،
    # مش في ملف المصدر: نص موجود في الملف ومش بيتطبع ما يعدّيش.
    src = show(ref, path)
    if not src:
        return False
    # نسخة الـCI shallow وبتنزل من غير tags، فبنرجع للمرجع نفسه: السكربت
    # بياخد HEAD لو الوسيط مش tag موجود.
    tag = subprocess.run(["git","describe","--tags","--abbrev=0",ref],
                         capture_output=True,text=True).stdout.strip() or ref
    fd, tmp = tempfile.mkstemp(suffix=".py")
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            f.write(src)
        r = subprocess.run([sys.executable,tmp,tag],capture_output=True,text=True,
                           encoding="utf-8", errors="replace",
                           env={**os.environ,"PYTHONIOENCODING":"utf-8","PYTHONUTF8":"1"})
        return r.returncode==0 and bool(re.search(pattern, r.stdout))
    finally:
        os.unlink(tmp)

PARTIAL = {
    47: "الملفات وCI التركيب جوه الريبو (اسم AUR بقى apl-lang)، بس النشر على winget-pkgs وHomebrew tap وAUR لسه بيد صاحب المشروع",
}
REF = "origin/main"
PROBES = {
 1:("code","core/runner/transpiler.py",r'startswith\("ارفع"\)'),
 2:("code","core/runner/patterns.py",r"رؤوس"),
 3:("code","core/console_bidi.py",r"APL_DIGITS"),
 4:("code","core/runner/transpiler.py",r"استورد"),
 5:("code","core/runner/transpiler.py",r"شرط"),
 6:("code","core/runner/patterns.py",r"تنسيق"),
 7:("code","core/runner/runtime.py",r"عدد_ومعدود"),
 8:("file","core/error_counts.py",None),
 9:("file","core/explain.py",None),
 10:("code","core/runner/errors.py",r"APL-E001"),
 11:("file","core/runner/typecheck.py",None),
 12:("code","core/testing.py",r"تخطى"),
 13:("code","core/testing.py",r"مهلة"),
 14:("code","core/testing.py",r"junit"),
 15:("code","core/testing.py",r"حالات"),
 16:("code","core/testing.py",r"عمّال"),
 17:("code","core/testing.py",r"بديل_وهمي"),
 18:("code","core/runner/debugger.py",r"def condition_holds"),
 19:("code",".github/workflows/performance.yml",r"--حد 20"),
 20:("file","core/runner/profiler.py",None),
 21:("file","core/crash.py",None),
 22:("file","core/runner/dap.py",None),
 23:("code","core/coverage.py",r"partial"),
 24:("file","core/safety.py",None),
 25:("file","core/library_catalog.py",None),
 26:("file","core/library_words.py",None),
 27:("file","core/project_lock.py",None),
 28:("file","core/library_audit.py",None),
 29:("file","core/offline_bundle.py",None),
 30:("file","core/library_scaffold.py",None),
 31:("file","core/library_permissions.py",None),
 32:("code","editors/lsp/apl_lsp.py",r"rename"),
 33:("code","core/apps/studio.py",r"def replace_everything"),
 34:("file","core/completion.py",None),
 35:("code","editors/lsp/apl_lsp.py",r"codeAction"),
 36:("file","core/frompython.py",None),
 37:("code","core/webexport.py",r'<textarea id="src"'),
 38:("code","playground/sw.js",r"caches\.open"),
 39:("code","playground/index.html",r"micropip"),
 40:("file","core/figures.py",None),
 41:("file","editors/jupyter/apl_kernel/kernel.py",None),
 42:("code","core/exercises.py",r"(?s)def hints\(.*--تلميح"),
 43:("file","playground/lessons.json",None),
 44:("file","core/classroom.py",None),
 45:("code","tools/build_doc_facts.py",r"def rewrite\("),
 46:("code","tools/build_pages_site.py",r"build_word_pages"),
 47:("code",".github/workflows/manifests.yml",r"makepkg"),
 48:("run","tools/release_notes.py",
      r"المثبّتات غير موقّعة[\s\S]*SHA256SUMS\.txt"),
 49:("code","core/cli.py",r"بدون-رمل"),
 50:("code","core/sandbox.py",r"sandbox-blocked\.jsonl"),
 51:("code","core/runner/runtime.py",r"class تاريخ_هجري[\s\S]*def ميلادي\("),
 52:("code","core/runner/runtime.py",r"def بالحروف\([\s\S]*def بالأرقام\("),
 54:("code","core/runner/runtime.py",r"class _AplEnum[\s\S]*def تعداد\("),
 55:("code","core/runner/transpiler.py",r"@_apl_dataclass"),
 56:("code","core/runner/runtime.py",r"def قاموس_بافتراضي\([\s\S]*def عدّ_عناصر\("),
 59:("code","core/compare.py",r"مفيش فرق[\s\S]*def main\("),
 60:("code","core/runner/execution.py",r"def _عمود_الخطأ\([\s\S]*_عمود_الخطأ\(error, excerpt\)"),
 61:("code","core/cleanup.py",r"def main\([\s\S]*تحذير جديد"),
 62:("code","core/runner/patterns.py",r"\"سوبر\": \"super\""),
 64:("code","core/runner/runtime.py",r"def مدة\([\s\S]*def توقيت\("),
 65:("code","core/digits.py",r"def تحويل_كود\([\s\S]*def main\("),
 66:("code","core/runner/runtime.py",r"def اقرأ_json\([\s\S]*def إلى_csv\("),
 67:("code","core/random_example.py",r"def اختَر\([\s\S]*def main\("),
 69:("code","core/colors.py",r"def مدعوم\([\s\S]*def لوّن\("),
 68:("code","core/wordprefs.py",r"def تحقق\([\s\S]*def أعد_كتابة\("),
 # 68: الكلمات المفضّلة اختيار بين كلمات موجودة، مش أسماء بديلة.
 # الفكرة البديلة (alias يخلي «كرر» تعني «لكل» من ملف) اترفضت:
 # ملف إعدادات يغيّر معنى الكود بيخلي نفس البرنامج معناه مختلف على
 # جهاز تاني، ومكانش ده المطلوب. اللي عايزها يبنيها كميزة لوحدها.
 70:("code","core/pdfexport.py",r"def ابنِ_pdf\([\s\S]*def main\("),
 63:("code","core/runner/runtime.py",r"def مفتاح_عربي\([\s\S]*def رتّب_عربي\("),
 # 63 كانت «نصوص متعددة الأسطر ونماذج نصية»، وهي موجودة على main من a735d26
 # (نص بثلاث علامات تنصيص، و{اسم} بيتحوّل لـf-string)، فاتستبدلت زي 53 و57 و58.
 # البديلين اللي اترفضوا:
 # بالفواصل (فواصل آلاف وعملة): مفيد بس مكتبة التنسيق بتعملها، ومكانها مش اللغة.
 # اختصر (تقصير نص عند حد كلمة): سلوك عرض في الواجهات، مش حاجة اللغة تفرضها.
}
# قائمة الـ20 التانية (51-70). اللي منها كان موجود على main قبل ما نبدأ مش
# من شغلنا، وبنقوله هنا صريح بدل ما يتعدّ علينا. واللي لسه في الطابور مالوش
# فحص، فبيتعدّ لوحده أول ما يبقى له واحد.
TWENTY = list(range(51, 71))
ALREADY_EXISTED = {
    53: ("مولّدات بالعربي: ولد/ولّد بدل yield", "core/runner/transpiler.py",
         r'startswith\(\("ولد ", "ولّد ", "yield "\)\)'),
    57: ("الطرفية بتاريخ: ↑ للأوامر السابقة بين الجلسات",
         "core/runner/interactive.py", r"read_history_file"),
    58: ("إكمال تلقائي بالـTab: كلمات اللغة وأسماء الجلسة",
         "core/runner/interactive.py", r"def completions\("),
}
PARTIAL_TWENTY = {}
#: البدائل المعتمدة بدل اللي كان موجود على main قبلنا (53 و57 و58). كل بديل
#: بياخد فحصه في نفس الـPR اللي بيبنيه، و(b) و(c) مالهمش فحص لحد ما يتبنوا.
SWAPS = {
    "a": ("تطبيع النص العربي للبحث", 53, "core/runner/runtime.py",
          r"def تطبيع\([\s\S]*def فيه_عربي\("),
    "b": ("مدقّق همزات وإملاء عربي", 57, "core/runner/runtime.py",
          r"def تدقيق\([\s\S]*def فيه_أخطاء\("),
    "c": ("تشكيل تلقائي للنصوص", 58, "core/runner/runtime.py",
          r"def شكّل\([\s\S]*def من_غير_تشكيل\("),
}
parser = argparse.ArgumentParser()
parser.add_argument("--ref", default="origin/main")
parser.add_argument("--all", action="store_true")
parser.add_argument("--allow-any-ref", action="store_true",
                    help="اسمح بالعدّ على فرع مش مدموج على main (بيتحسب كله ناقص تقريبًا)")
args = parser.parse_args()
REF = args.ref


def _sha(ref):
    r = subprocess.run(["git", "rev-parse", "--verify", f"{ref}^{{commit}}"],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


SHA = _sha(REF)
if not SHA:
    sys.exit(f"المرجع «{REF}» مش موجود في الريبو، اكتب ref صحيح")
MAIN = _sha("origin/main")
ON_MAIN = bool(MAIN) and subprocess.run(
    ["git", "merge-base", "--is-ancestor", SHA, MAIN]).returncode == 0
print(f"المرجع {REF} ({SHA[:7]}) — على origin/main: {'أيوه' if ON_MAIN else 'لأ'}")
if not ON_MAIN and not args.allow_any_ref:
    sys.exit("المرجع ده مش مدموج على main، فالعدّ مش عدّ main. "
             "لو قاصد تقيس فرع: زوّد --allow-any-ref")

rows=[]
for num,(kind,path,pattern) in sorted(PROBES.items()):
    if kind=="file":
        ok = exists(REF,path)
    elif kind=="run":
        ok = runs(REF,path,pattern)
    else:
        ok = has(REF,path,pattern)
    if num in PARTIAL:
        ok = False
    rows.append((num,kind,path,ok))
merged=[r[0] for r in rows if r[3]]
missing=[r[0] for r in rows if not r[3]]
partial = sorted(n for n in missing if n in PARTIAL)
unbuilt = sorted(n for n in missing if n not in PARTIAL)
file_probes = sum(1 for k, _, _ in PROBES.values() if k == "file")
print("فحص «الملف موجود» بيثبت إن الموديول موجود، مش إنه متوصّل بأمر؛ "
      f"{file_probes} ميزة بتتفحص كده، وده حد معروف في الأداة مش عيب فيها.")
print(f"complete {len(merged)} | partial {len(partial)} {partial} | not built {len(unbuilt)} {unbuilt}")
for num in partial + unbuilt:
    print(f"  {num:>2} {PARTIAL.get(num, 'مش موجود على main')}")
built20 = [n for n in TWENTY
           if any(r[0] == n and r[3] for r in rows)]
already20 = [n for n in TWENTY
             if n in ALREADY_EXISTED and has(REF, ALREADY_EXISTED[n][1],
                                             ALREADY_EXISTED[n][2])]
partial20 = sorted(n for n in TWENTY if n in PARTIAL_TWENTY)
queued20 = [n for n in TWENTY
            if n not in built20 and n not in already20 and n not in partial20]
print(f"قائمة الـ20 (51-70): مبني {len(built20)} {built20} | "
      f"موجود على main قبل ما نبدأ {len(already20)} {already20} | "
      f"جزئي {len(partial20)} {partial20} | في الطابور {len(queued20)}")
for num in already20:
    name, path, _ = ALREADY_EXISTED[num]
    print(f"  {num:>2} {name} — موجود على main قبل ما نبدأ ({path})، مش من شغلنا")
for num in partial20:
    print(f"  {num:>2} {PARTIAL_TWENTY[num]}")
built_swaps = [k for k, (_, _, path, pattern) in sorted(SWAPS.items())
               if path and pattern and has(REF, path, pattern)]
print(f"البدائل المعتمدة بدل 53 و57 و58: مبني {len(built_swaps)} {built_swaps} | "
      f"في الطابور {len(SWAPS) - len(built_swaps)}")
for key, (name, replaced, path, pattern) in sorted(SWAPS.items()):
    state = "مبني" if key in built_swaps else "لسه"
    print(f"  {key} {name} — بديل {replaced}، {state}")
if "--all" in sys.argv:
    for num,kind,path,ok in rows:
        print(f"{num:>2} {'yes' if ok else 'NO ':>3} {path}")
