#!/usr/bin/env python3
"""Generate an APL library for one real Python package (daily-5 job)."""
import sys, os, re, json, inspect, pkgutil, importlib, warnings
warnings.filterwarnings("ignore")
ROOT = os.path.expanduser("~/apl")
sys.path.insert(0, ROOT)

WORDS = dict(
 get="جلب", set="ضبط", add="أضف", remove="احذف", create="إنشاء", new="جديد", update="حدّث", delete="احذف",
 read="اقرأ", write="اكتب", open="افتح", close="أغلق", list="قائمة", dict="قاموس", string="نص", str="نص",
 int="صحيح", float="عشري", number="رقم", numbers="أرقام", time="وقت", date="تاريخ", file="ملف", path="مسار",
 name="اسم", value="قيمة", values="قيم", key="مفتاح", keys="مفاتيح", items="عناصر", item="عنصر", size="حجم",
 length="طول", len="طول", count="عدد", max="أقصى", min="أدنى", sum="مجموع", sort="رتّب", sorted="مرتب",
 reverse="اعكس", copy="انسخ", clear="امسح", pop="اسحب", insert="أدرج", index="فهرس", find="جد", split="قسّم",
 join="اربط", map="طبّق", filter="صفّي", iter="تكرار", iterator="مكرر", next="التالي", first="أول", last="آخر",
 all="كل", any="أي", default="افتراضي", error="خطأ", exception="استثناء", retry="إعادة_محاولة", wait="انتظار",
 stop="إيقاف", start="بدء", run="شغّل", call="استدعاء", cache="ذاكرة_مؤقتة", has="يملك", to="إلى",
 from_="من", of="من", with_="مع", by="حسب", on="عند", before="قبل", after="بعد", at="عند", for_="لكل", in_="في",
 and_="و", or_="أو", not_="ليس", if_="إذا", else_="وإلا", while_="طالما", take="خذ", drop="أسقط", chunk="مقطع",
 chunked="مقطّع", window="نافذة", windows="نوافذ", pairs="أزواج", pair="زوج", zip="اضمم", repeat="كرر",
 flatten="سطّح", unique="فريد", distinct="مميز", group="جمّع", grouped="مجمّع", partition="قسّم", split_="قسّم",
 range="مدى", sequence="تسلسل", stream="تدفق", seq="تسلسل", lazy="كسول", peekable="قابل_للاطلاع", peek="اطّلع",
 tuple="صف", set_="مجموعة", dict_="قاموس", bool="منطقي", true="صحيح", false="خطأ", none="لاشيء", default_="افتراضي",
 base="أساس", abstract="مجرد", config="إعداد", options="خيارات", option="خيار", state="حالة", result="نتيجة",
 attempt="محاولة", attempts="محاولات", delay="تأخير", sleep="نوم", timeout="مهلة", limit="حد", rate="معدل",
 random="عشوائي", exponential="أسّي", fixed="ثابت", jitter="تذبذب", before_="قبل", log="سجل", logging="تسجيل",
 callback="رد_نداء", wrapper="غلاف", decorator="مزخرف", wraps="يغلف", async_="غير_متزامن", sync="تزامن",
 natural="طبيعي", delta="فرق", day="يوم", days="أيام", hour="ساعة", hours="ساعات", minute="دقيقة", minutes="دقائق",
 second="ثانية", seconds="ثوانٍ", month="شهر", year="سنة", week="أسبوع", ordinal="ترتيبي", word="كلمة",
 words="كلمات", comma="فاصلة", intcomma="فواصل_أرقام", intword="رقم_كلمات", apnumber="رقم_صحفي", ordinal_="ترتيبي",
 filesize="حجم_ملف", naturalsize="حجم_طبيعي", naturaltime="وقت_طبيعي", naturalday="يوم_طبيعي",
 naturaldate="تاريخ_طبيعي", naturaldelta="فرق_طبيعي", precisedelta="فرق_دقيق", scientific="علمي", fractional="كسري",
 metric="متري", clamp="قيّد", activate="فعّل", deactivate="عطّل", i18n="تعريب", locale="لغة", translation="ترجمة",
 lfu="الأقل_استخداماً", lru="الأقل_حديثاً", fifo="الأول_دخولاً", mru="الأحدث", rr="دوري", ttl="مدة_حياة",
 expire="انتهاء", expired="منتهي", expires="ينتهي", ttl_="مدة_حياة", keyfunc="دالة_مفتاح", hashkey="مفتاح_تجزئة",
 typedkey="مفتاح_مكتوب", cached="مخزّن", cachedmethod="طريقة_مخزّنة", lock="قفل", info="معلومات", maxsize="أقصى_حجم",
 currsize="الحجم_الحالي", popitem="اسحب_عنصراً", setdefault="ضبط_افتراضي", getsizeof="حجم_كائن", weak="ضعيف",
 sortedlist="قائمة_مرتبة", sorteddict="قاموس_مرتب", sortedset="مجموعة_مرتبة", bisect="تنصيف", irange="مدى_فهرسي",
 islice="شريحة_تكرار", bisect_left="تنصيف_يسار", bisect_right="تنصيف_يمين", left="يسار", right="يمين",
 update_="حدّث", discard="تجاهل", union="اتحاد", intersection="تقاطع", difference="فرق", issubset="جزئية",
 issuperset="شاملة", symmetric="متماثل", view="عرض", views="عروض", load="حمّل", dump="فرّغ", add_="أضف",
 append="ألحق", extend="مدّد", count_="عدد", remove_="احذف", reversed="معكوس", rotate="دوّر", bias="انحياز",
 plus="زائد", minus="ناقص", head="رأس", tail="ذيل", head_="رأس", seek="ابحث", chain="سلسلة", cycle="دورة",
 product="ضرب", permutations="تباديل", combinations="توافيق", powerset="مجموعة_القوى", accumulate="راكم",
 consume="استهلك", nth="الترتيب", ncycles="دورات", padnone="حشو_لاشيء", pad="حشو", dotproduct="جداء_نقطي",
 convolve="التفاف", transpose="بدّل", matmul="ضرب_مصفوفات", polynomial="كثير_حدود", sieve="غربال",
 factor="عامل", totient="توتيينت", iterate="كرر", tabulate="جدولة", quantify="قدّر", tail_="ذيل",
 before_and_after="قبل_وبعد", takewhile="خذ_طالما", dropwhile="أسقط_طالما", ilen="طول_تكرار",
 unzip="فك_الضم", interleave="تشابك", intersperse="تخلل", collapse="اطوِ", always="دائماً", never="أبداً",
 exactly="بالضبط", one="واحد", only="فقط", many="كثير", longest="الأطول", shortest="الأقصر", strict="صارم",
 stagger="تدرّج", sliding="منزلق", sliced="مشرّح", slice="شريحة", sample="عينة", random_="عشوائي",
 time_="وقت", datetime="تاريخ_ووقت", timedelta="فرق_زمني", deadline="موعد_نهائي", elapsed="منقضي",
 stat="حالة", stats="إحصاءات", statistics="إحصاءات", total="إجمالي", average="متوسط", mean="متوسط",
 median="وسيط", mode="نمط", flag="علم", flags="أعلام", type="نوع", types="أنواع", class_="صنف", error_="خطأ",
 condition="شرط", predicate="محمول", exclude="استثناء", include="تضمين", match="طابق", matches="مطابقات",
 contains="يحتوي", contain="يحتوي", end="نهاية", ends="نهاية", begin="بداية", head__="رأس", whole="كامل",
 part="جزء", parts="أجزاء", lines="أسطر", line="سطر", text="نص", char="حرف", bytes="بايتات", data="بيانات",
)

WORDS["is"] = "هل"
KEEP_LATIN = re.compile(r"^[A-Z0-9]{1,5}$")
CONS = dict(b="ب", c="ك", d="د", f="ف", g="ج", h="ه", j="ج", k="ك", l="ل", m="م", n="ن", p="ب", q="ق",
            r="ر", s="س", t="ت", v="ف", w="و", x="كس", z="ز")
DIG = [("sh","ش"),("ch","تش"),("th","ث"),("kh","خ"),("ph","ف"),("gh","غ"),("ck","ك"),("qu","كو"),
       ("oo","و"),("ee","ي"),("ou","او"),("ea","ي"),("ai","ي"),("ay","ي"),("oa","و"),("ie","ي")]
VOW = dict(a="ا", e="ي", i="ي", o="و", u="و", y="ي")

def translit(word):
    w = word.lower()
    out = []
    i = 0
    if len(w) > 2 and w.endswith("e") and w[-2] not in "aeiouy":
        w = w[:-1]
    while i < len(w):
        ch = w[i]
        for d, ar in DIG:
            if w.startswith(d, i):
                out.append(ar); i += len(d); break
        else:
            if ch in VOW:
                out.append(VOW[ch] if i == 0 and ch == "a" else ("أ" if i == 0 and ch == "a" else VOW[ch]))
            elif ch in CONS:
                if ch == "c" and i + 1 < len(w) and w[i+1] in "eiy":
                    out.append("س")
                else:
                    out.append(CONS[ch])
            elif ch.isdigit():
                out.append(ch)
            i += 1
    s = "".join(out)
    s = re.sub(r"(.)\1+", r"\1", s)
    return s or word

def split_words(name):
    name = name.strip("_")
    parts = re.split(r"_+", name)
    res = []
    for p in parts:
        if not p:
            continue
        if p.lower() in WORDS:
            res.append(p)
            continue
        if p.isupper() or p.isdigit():
            res.append(p)
            continue
        res += re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", p) or [p]
    return res

def ar_word(w):
    if KEEP_LATIN.match(w) or w.isdigit():
        return w
    lw = w.lower()
    if lw in WORDS:
        return WORDS[lw]
    return translit(w)

def ar_name(path_parts, prefix):
    toks = []
    for part in path_parts:
        for w in split_words(part):
            toks.append(ar_word(w))
    return prefix + "_" + "_".join(toks)

BAD_MOD = {"tests", "test", "testing", "conftest", "__main__", "setup"}

def walk_modules(top):
    root = importlib.import_module(top)
    mods = [root]
    if hasattr(root, "__path__"):
        for mi in pkgutil.walk_packages(root.__path__, top + ".", onerror=lambda n: None):
            parts = mi.name.split(".")
            if any(p.startswith("_") or p in BAD_MOD for p in parts[1:]):
                continue
            try:
                mods.append(importlib.import_module(mi.name))
            except (Exception, SystemExit):
                # A module that raises while importing is skipped, not fatal: some packages
                # call sys.exit() at import time, so SystemExit is caught here too.
                pass
    return mods

SIMPLE = (int, float, str, bool, bytes)

def collect(top):
    """أسماء الحزمة الحقيقية: بالاستيراد، وبالـAST بديل لما الاستيراد يطلّع صفر.

    الاستيراد هو الأساس لأنه بيشوف الحزمة وهي شغالة: الثوابت اللي بتتحسب وقت التشغيل
    وإعادة التصدير بيشوفها، والـAST لأ. والـAST مش مكمّل — بديل بس لما الاستيراد يفشل
    تمامًا (مكتبة ويندوز على رانر لينكس، زي pycaw: صفر دوال بالاستيراد و91 بالـAST).
    الخلط بينهم كان هيغيّر صفوف شغالة كويس من غير مكسب، فمفيش خلط في نفس الصف.

    بيرجع (funcs, consts, mods, extraction) وextraction بتتسجل في الصف نفسه.
    """
    try:
        funcs, consts, mods = _collect_import(top)
    except (Exception, SystemExit):
        # الحزمة بترمي وقت الاستيراد (تبعية ويندوز ناقصة، أو Windows API) — ده مش عيب في
        # الصف، وده بالظبط اللي الـAST بيتخطاه: comtypes بيرمي، adbutils ناقصه deprecation.
        funcs, consts, mods = {}, {}, [top]
    try:
        import ast_collect
        af, ac = ast_collect.collect_ast(top)
    except Exception:  # noqa: BLE001 - a broken fallback must not become a verdict about the row
        af, ac = {}, {}
    if not (af or ac):
        return funcs, consts, mods, "import", set()
    if not (funcs or consts):
        # الحزمة ماباستوردتش هنا خالص: الـAST هو اللي جاب الكلمات
        return af, ac, mods or [top], "ast", set(af) | set(ac)
    # الاتحاد (28 Dec): كل طريقة بتشوف حاجة التانية مابتشوفهاش، والقياس بيقول مفيش خسارة.
    # الاستيراد بيكسب عند التعارض لأنه بيشوف الحزمة وهي شغالة — الثوابت المحسوبة وإعادة
    # التصدير. الـAST بيضيف اللي الاستيراد ماوصلوش: pywinauto استورد جزئيًا وطلّع 54،
    # والـAST شاف 996؛ وtqdm الاستيراد 103 والـAST 123 (موديولات تبعياتها اختيارية).
    added = set()
    for k, v in af.items():
        if k not in funcs:
            funcs[k] = v
            added.add(k)
    for k, v in ac.items():
        if k not in consts:
            consts[k] = v
            added.add(k)
    return funcs, consts, mods, ("import+ast" if added else "import"), added


def _collect_import(top):
    import check_dups_shim as cd
    mods = walk_modules(top)
    funcs, consts, seen = {}, {}, {}
    used_mods = set()
    for mod in mods:
        mn = mod.__name__
        rel = mn.split(".")[1:]
        for name, obj in sorted(vars(mod).items()):
            if name.startswith("_"):
                continue
            if inspect.isclass(obj) or inspect.isfunction(obj) or inspect.isbuiltin(obj):
                if getattr(obj, "__module__", None) != mn:
                    continue
                if getattr(obj, "__qualname__", name) != name:
                    continue
                items = [([*rel, name], f"{mn}.{name}")]
                if inspect.isclass(obj):
                    for an, av in sorted(vars(obj).items()):
                        if an.startswith("_"):
                            continue
                        raw = av
                        if isinstance(raw, (staticmethod, classmethod)):
                            raw = raw.__func__
                        if inspect.isfunction(raw) or inspect.isbuiltin(raw) or inspect.ismethoddescriptor(raw):
                            items.append(([*rel, name, an], f"{mn}.{name}.{an}"))
                        elif an.isupper() and isinstance(av, SIMPLE):
                            consts_key = ([*rel, name, an], f"{mn}.{name}.{an}")
                            consts[consts_key[1]] = consts_key[0]
                for parts, path in items:
                    c = cd.canonical(path)
                    if c is not None:
                        if c in seen:
                            continue
                        seen[c] = path
                    funcs[path] = parts
                    used_mods.add(mn)
            elif name.isupper() and isinstance(obj, SIMPLE):
                consts[f"{mn}.{name}"] = [*rel, name]
                used_mods.add(mn)
    return funcs, consts, sorted(used_mods | {top})

def build(top, prefix, libname, title, existing_keys):
    funcs, consts, mods, extraction, ast_only = collect(top)
    keys = set(existing_keys)
    def assign(src):
        out = {}
        for path, parts in sorted(src.items()):
            k = ar_name(parts, prefix)
            base = k
            n = 2
            while k in keys:
                k = f"{base}_{n}"; n += 1
            keys.add(k)
            out[k] = path
        return dict(sorted(out.items()))
    return assign(funcs), assign(consts), mods, extraction, ast_only

TEMPLATE_TAIL = '''
IMPORT_MODULES = {mods!r}
IMPORT_CHECK = r"(?<![\\w.])(?:{top})\\."
IMPORT_STATEMENT = "import " + ", ".join(IMPORT_MODULES)

{U}_HELP = [
    "# {lib} - {title}",
]

_{U}_TOKEN = re.compile(
    r"(?P<dot>\\.)?"
    r"(?P<word>(?!\\d)[\\w\\u064B-\\u065F\\u0670]+)"
    r"(?P<open>\\s*\\()?"
)

USER_NAMES = set()


def _{l}_replace(match):
    dot = match.group("dot")
    word = match.group("word")
    open_paren = match.group("open")
    if word in USER_NAMES:
        return match.group(0)
    if dot:
        return match.group(0)
    if word in {U}_CONSTS:
        return {U}_CONSTS[word]
    if word in {U}_FUNCS:
        return {U}_FUNCS[word] + (open_paren or "")
    return match.group(0)


def {U}_SUBSTITUTE(text):
    """يترجم كلمات المكتبة في نص واحد ويُرجع المترجم."""
    if not text:
        return text
    return _{U}_TOKEN.sub(_{l}_replace, text)
'''

def write(top, prefix, lib, title, desc, funcs, consts, mods):
    U = lib.upper()
    lines = ['"""مولّد تلقائياً — مكتبة %s لـ APL.' % lib, "", title + ".", "",
             "كل الأسماء وُلّدت آلياً من معرّفات الحزمة الحقيقية %s، وتُرجم كل اسم إلى مسار" % top,
             "Python كامل. كل عنصر يشير إلى كائن Python حقيقي فريد لا تغطّيه مكتبة أخرى،",
             'والأسماء فريدة عبر كل مكتبات APL ونواة اللغة.', '"""', "", "import re", ""]
    def dump(name, d):
        lines.append(f"{U}_{name} = {{")
        for k, v in d.items():
            lines.append(f"    {json.dumps(k, ensure_ascii=False)}: {json.dumps(v)},")
        lines.append("}")
        lines.append("")
    dump("FUNCS", funcs)
    dump("CONSTS", consts)
    text = "\n".join(lines) + TEMPLATE_TAIL.format(mods=mods, top=top, U=U, l=lib, lib=lib, title=title)
    with open(f"{ROOT}/core/libraries/{lib}_funcs.py", "w", encoding="utf-8") as f:
        f.write(text)
    # docs
    d = [f"# مكتبة {title} — `{lib}`", "",
         f"**{len(funcs)+len(consts)} عنصراً عربياً** (الدوال: {len(funcs)}، الثوابت: {len(consts)}).", ""]
    for label, name, dd in (("الدوال", "FUNCS", funcs), ("الثوابت", "CONSTS", consts)):
        if not dd: continue
        d += [f"## {label} ({len(dd)}) — `{U}_{name}`", "", "| العربي | Python |", "|--------|--------|"]
        d += [f"| `{k}` | `{v}` |" for k, v in dd.items()]
        d.append("")
    with open(f"{ROOT}/docs/{lib}-library.md", "w", encoding="utf-8") as f:
        f.write("\n".join(d))
    # registry
    p = f"{ROOT}/core/libraries/registry.json"
    with open(p, encoding="utf-8") as f:
        reg = json.load(f)
    reg = [e for e in reg if e["name"] != lib]
    reg.append({"name": lib, "module": f"{lib}_funcs", "substitute": f"{U}_SUBSTITUTE",
                "import_check": f"(?<![\\w.])(?:{top})\\.", "import_statement": None,
                "import_modules": mods, "docs": f"docs/{lib}-library.md"})
    with open(p, "w", encoding="utf-8") as f:
        f.write(json.dumps(reg, ensure_ascii=False, indent=2) + "\n")

if __name__ == "__main__":
    top, prefix, lib, title = sys.argv[1:5]
    from core.libraries import LIBRARIES
    existing = set()
    for m in LIBRARIES.values():
        for a in dir(m):
            v = getattr(m, a)
            if a.isupper() and isinstance(v, dict):
                existing |= set(v)
    funcs, consts, mods, extraction, ast_only = build(top, prefix, lib, title, existing)
    write(top, prefix, lib, title, title, funcs, consts, mods)
    print(lib, len(funcs), len(consts), len(mods), extraction)
