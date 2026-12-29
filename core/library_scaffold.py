"""مولّد مكتبة من حزمة: أمر واحد بياخد حزمة بايثون ويعمل مكتبة APL كاملة.

المكتبة اللي بتطلع فيها `apl-library.json` وجدول كلمات وREADME، بنفس القواعد
اللي خط الإنتاج الداخلي بيستخدمها للمكتبات المنشورة: بيتمشّى على موديولات
الحزمة، وبياخد الأسماء العامة اللي بتتحل فعلاً بمشي السمات، وبيسمّي كل اسم
بكلمة من قاموس الكلمات الشائعة أو بتحويل حرفي للاسم الإنجليزي.

الكلام المهم اللي بيتقال في المخرَج وفي الـ README: الكلمات دي **تحويل حرفي**
للأسماء الإنجليزية، مش ترجمة. اللي عايز يسمّي بعربي حقيقي، أو يعرف الأسماء
اللي مالهاش كلمة، عنده `عمار مكتبة ناقص`.

الأمر بيكتب مجلد المكتبة بس. مابيعملش ريبو ومابينشرش حاجة.
"""
from __future__ import annotations

import importlib
import inspect
import json
import pkgutil
import re
import sys
from datetime import date
from pathlib import Path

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



#: موديولات مش جزء من الواجهة العامة للحزمة.
BAD_MOD = {"tests", "test", "testing", "conftest", "__main__", "setup"}

SIMPLE = (int, float, str, bool, bytes)

HELP = """عمار مكتبة ولّد <حزمة> — مكتبة APL كاملة من حزمة بايثون مسطّبة

  عمار مكتبة ولّد humanize             مكتبة في مجلد المكتبات
  --خرج مجلد                          مكان تاني
  --اسم اسم                           اسم المكتبة (افتراضي: اسم الحزمة)
  --عنوان "عنوان بالعربي"               عنوان يتحط في apl-library.json والـ README

بيطلّع: apl-library.json، <الاسم>_funcs.py، README.md.

الكلمات اللي بتتولّد **تحويل حرفي** لأسماء بايثون (من قاموس الكلمات الشائعة،
وإلا حرف بحرف)، مش ترجمة. اللي عايز يسمّي بعربي حقيقي، أو يعرف الأسماء اللي
مالهاش كلمة: عمار مكتبة ناقص <الاسم>.

الأمر بيكتب مجلد المكتبة بس: مابيعملش ريبو ومابينشرش حاجة.
"""


def _resolves(path):
    """هل المسار بيتوصل بمشي السمات من الموديول الأول؟ (ده اللي APL بيعمله)"""
    parts = path.split(".")
    try:
        obj = importlib.import_module(parts[0])
        for part in parts[1:]:
            obj = getattr(obj, part)
        return True
    except (Exception, SystemExit):
        return False


def collect(top):
    """({مسار: أجزاء}, {مسار: أجزاء}, موديولات) للأسماء اللي بتتحل فعلاً."""
    root = importlib.import_module(top)
    found = [root]
    if hasattr(root, "__path__"):
        for item in pkgutil.walk_packages(root.__path__, top + ".", onerror=lambda name: None):
            parts = item.name.split(".")
            if any(part.startswith("_") or part in BAD_MOD for part in parts[1:]):
                continue
            try:
                found.append(importlib.import_module(item.name))
            except (Exception, SystemExit):
                continue
    funcs, consts, mods = {}, {}, set()
    for mod in found:
        module_name = mod.__name__
        rel = module_name.split(".")[1:]
        for name, obj in sorted(vars(mod).items()):
            if name.startswith("_"):
                continue
            if inspect.isclass(obj) or inspect.isfunction(obj) or inspect.isbuiltin(obj):
                if getattr(obj, "__module__", None) != module_name:
                    continue
                if getattr(obj, "__qualname__", name) != name:
                    continue
                items = [([*rel, name], f"{module_name}.{name}")]
                if inspect.isclass(obj):
                    for attribute, value in sorted(vars(obj).items()):
                        if attribute.startswith("_"):
                            continue
                        raw = value
                        if isinstance(raw, (staticmethod, classmethod)):
                            raw = raw.__func__
                        if (inspect.isfunction(raw) or inspect.isbuiltin(raw)
                                or inspect.ismethoddescriptor(raw)):
                            items.append(([*rel, name, attribute],
                                          f"{module_name}.{name}.{attribute}"))
                        elif attribute.isupper() and isinstance(value, SIMPLE):
                            consts[f"{module_name}.{name}.{attribute}"] = [*rel, name, attribute]
                for parts, path in items:
                    funcs.setdefault(path, parts)
                    mods.add(module_name)
            elif name.isupper() and isinstance(obj, SIMPLE):
                consts[f"{module_name}.{name}"] = [*rel, name]
                mods.add(module_name)
    funcs = {path: parts for path, parts in funcs.items() if _resolves(path)}
    consts = {path: parts for path, parts in consts.items() if _resolves(path)}
    return funcs, consts, sorted(mods | {top})


def build(top, prefix, existing_keys=()):
    """جداول الكلمات: كل اسم بياخد كلمة، ومفيش كلمتين لنفس الاسم."""
    funcs, consts, mods = collect(top)
    keys = set(existing_keys)
    # الكلمات بتتكتب من غير بادئة المكتبة: دالة الترجمة اللي في الملف
    # (`<NAME>_SUBSTITUTE`) بتدوّر على الكلمة زي ما هي في البرنامج.
    prefix = ""

    def assign(source):
        out = {}
        for path, parts in sorted(source.items()):
            key = ar_name(parts, prefix).lstrip("_")
            base = key
            number = 2
            while key in keys:
                key = f"{base}_{number}"
                number += 1
            keys.add(key)
            out[key] = path
        return dict(sorted(out.items()))

    return assign(funcs), assign(consts), mods


def collisions(words):
    """كلمات موجودة قبل كده في كتالوج الكلمات وبتشاور على مكتبة تانية."""
    from core import library_words
    catalog = library_words.table()
    return sorted((word, catalog[word]) for word in words if word in catalog)


def write_library(top, out_dir, lib, title):
    """يكتب مجلد المكتبة. بيرجّع (المسار، المعلومات) أو (None، رسالة الخطأ)."""
    out = Path(out_dir).expanduser() / lib
    if (out / "apl-library.json").is_file():
        return None, f'فيه مكتبة اسمها {lib} في {out} بالفعل. ماباتكتبش فوقها.'
    try:
        importlib.import_module(top)
    except Exception as error:  # noqa: BLE001 - حزمة مش مسطّبة أو مكسورة
        return None, f'مش قادر أستورد الحزمة {top}: {error}'
    funcs, consts, mods = build(top, lib)
    if not funcs:
        return None, f'الحزمة {top} مافيهاش أسماء عامة تتحوّل لمكتبة.'
    upper = lib.upper()
    table = TEMPLATE_TAIL.format(mods=mods, top=top, U=upper, l=lib, lib=lib, title=title)
    lines = [f'"""مولّد تلقائياً — مكتبة {lib} لـ APL.', '',
             f'{title}.', '',
             f'كل الأسماء اتولّدت آلياً من معرّفات الحزمة الحقيقية {top}.',
             'الكلمات دي تحويل حرفي للأسماء الإنجليزية، مش ترجمة.',
             f'الأسماء اللي مالهاش كلمة: عمار مكتبة ناقص {lib}', '"""', '', 'import re', '']

    def dump(name, data):
        lines.append(f'{upper}_{name} = {{')
        for key, value in data.items():
            lines.append(f'    {json.dumps(key, ensure_ascii=False)}: {json.dumps(value)},')
        lines.append('}')
        lines.append('')

    dump('FUNCS', funcs)
    dump('CONSTS', consts)
    out.mkdir(parents=True, exist_ok=True)
    (out / f'{lib}_funcs.py').write_text('\n'.join(lines) + table, encoding='utf-8')
    meta = {'name': lib, 'title': title, 'version': '0.1.0',
            'entry': f'{lib}_funcs.py', 'requires': [top], 'libraries': [],
            'generated_from': top,
            # أذونات المكتبة: اللي محتاجاه فعلًا، والرمل بيمشي على كلامها.
            # المكتبة اللي بتوصل لشبكة لازم تعلنها هنا، وإلا الرمل بيمنعها.
            'أذونات': []}
    (out / 'apl-library.json').write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (out / 'README.md').write_text(_readme(top, lib, title, funcs, consts), encoding='utf-8')
    return out, {'funcs': funcs, 'consts': consts, 'mods': mods}


def _readme(top, lib, title, funcs, consts, updated=None):
    # السطر الأول بيقول إمتى الـREADME ده اتولّد أو اتحدّث آخر مرة. النشر بيحدّثه
    # بتاريخ كل تعديل، وده بيخلّي القارئ يعرف إذا كان اللي بيقراه قديم.
    stamp = updated or date.today().isoformat()
    lines = [f'Last updated: {stamp}', '',
             f'# مكتبة {title} — `{lib}`', '',
             f'اتولّدت من الحزمة `{top}`: {len(funcs)} دالة و{len(consts)} ثابت.', '',
             '**الكلمات هنا تحويل حرفي للأسماء الإنجليزية، مش ترجمة.** '
             'الاسم الإنجليزي في العمود التاني هو الحقيقة، والكلمة العربية طريقة كتابة.', '',
             'الأسماء اللي مالهاش كلمة خالص، أو اللي عايز تسمّيها بعربي حقيقي:', '',
             '```', f'عمار مكتبة ناقص {lib}', '```', '']
    for label, data in (('الدوال', funcs), ('الثوابت', consts)):
        if not data:
            continue
        lines += [f'## {label} ({len(data)})', '', '| الكلمة | Python |', '|--------|--------|']
        lines += [f'| `{key}` | `{value}` |' for key, value in data.items()]
        lines.append('')
    lines += ['## النشر', '',
              'الأمر ده كتب المجلد بس، ماعملش ريبو ومانشرش حاجة.',
              'لو عايز تنشرها، حط المجلد في ريبو اسمه `apl-' + lib + '` وبعدها:',
              '', '```', f'عمار مكتبة تحميل {lib}', '```', '']
    return '\n'.join(lines)


def main(argv):
    args = list(argv)
    if any(item in ('-h', '--help', 'مساعدة') for item in args):
        print(HELP)
        return 0
    out_dir = name = title = None
    for flag, key in (('--خرج', 'out'), ('--out', 'out'), ('--اسم', 'name'),
                      ('--name', 'name'), ('--عنوان', 'title'), ('--title', 'title')):
        if flag in args:
            at = args.index(flag)
            if at + 1 >= len(args):
                print(f'حدد القيمة بعد {flag}.', file=sys.stderr)
                return 2
            value = args[at + 1]
            del args[at:at + 2]
            if key == 'out':
                out_dir = value
            elif key == 'name':
                name = value
            else:
                title = value
    plain = [item for item in args if not item.startswith('-')]
    if not plain:
        print(HELP)
        return 2
    top = plain[0]
    from core.libraries.registry import library_home
    target = out_dir or str(library_home())
    lib = name or re.sub(r'[-_.]+', '_', top.lower())
    title = title or f'مكتبة {lib}'
    out, info = write_library(top, target, lib, title)
    if out is None:
        print(info, file=sys.stderr)
        return 1
    print(f'اتعملت مكتبة {lib} في: {out}')
    print(f'  {info["funcs"]} دالة و{info["consts"]} ثابت، من {len(info["mods"])} موديول في {top}')
    print('  الكلمات تحويل حرفي للأسماء الإنجليزية، مش ترجمة.')
    print(f'  الأسماء اللي مالهاش كلمة: عمار مكتبة ناقص {lib}')
    clashes = collisions(list(info['funcs']) + list(info['consts']))
    if clashes:
        print(f'  تنبيه: {len(clashes)} كلمة موجودة قبل كده لمكتبة تانية، زي: '
              + '، '.join(f'{word} ({owner})' for word, owner in clashes[:5]))
    print(f'  جرّبها: عمار مكتبة جرّب {lib}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
