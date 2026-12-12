"""تصدير برنامج كملف PDF للطباعة: كود عربي من اليمين بخط مدمج.

الخط: بنستخدم خط من الجهاز لو موجود، وإلا بنبني خط صغير في الاختبار نفسه
(الجداول اللي قارئ الملف محتاجها بس)، فالاختبار بيمشي على أي جهاز.

Usage:  python tests/test_pdfexport.py
"""
from __future__ import annotations

import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

try:
    from core import pdfexport
except Exception as _import_error:  # noqa: BLE001
    pdfexport = None

failures = 0


def check(name, ok, detail=""):
    global failures
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:400]))
    failures += 0 if ok else 1


def attempt(name, thunk):
    try:
        ok, detail = thunk()
    except Exception as exc:
        ok, detail = False, "%s: %s" % (type(exc).__name__, exc)
    check(name, ok, detail)


def clean(text):
    for mark in ("\u202a", "\u202b", "\u202c", "\u200e", "\u200f", "\u061c"):
        text = text.replace(mark, "")
    return text


# --- خط صغير نبنيه هنا: بس الجداول اللي قارئ الملف بيقراها --------------
def صنّع_خط(حروف):
    """TTF صغير: head/hhea/maxp/hmtx/cmap(4). الحروف بترتيب، كل واحد ليه gid."""
    عدد = len(حروف) + 1
    cmap_حروف = {حرف: i + 1 for i, حرف in enumerate(حروف)}
    # cmap صيغة 4: مقطع واحد لكل حرف
    segments = sorted(cmap_حروف.items())
    seg_count = len(segments) + 1  # + المقطع الأخير 0xFFFF
    end_codes, start_codes, deltas, ranges = [], [], [], []
    for حرف, gid in segments:
        point = ord(حرف)
        end_codes.append(point)
        start_codes.append(point)
        deltas.append((gid - point) & 0xFFFF)
        ranges.append(0)
    end_codes.append(0xFFFF)
    start_codes.append(0xFFFF)
    deltas.append(1)
    ranges.append(0)
    body = struct.pack(">HHH", 4, 0, 0)  # صيغة، طول (يتحسب بعدين)، لغة
    body += struct.pack(">HHHH", seg_count * 2, 0, 0, 0)
    body += b"".join(struct.pack(">H", v) for v in end_codes) + b"\x00\x00"
    body += b"".join(struct.pack(">H", v) for v in start_codes)
    body += b"".join(struct.pack(">H", v) for v in deltas)
    body += b"".join(struct.pack(">H", v) for v in ranges)
    body = body[:2] + struct.pack(">H", len(body) + 2) + body[4:]
    cmap = struct.pack(">HH", 0, 1) + struct.pack(">HHI", 3, 1, 12) + body

    head = bytearray(54)
    struct.pack_into(">I", head, 12, 0x5F0F3CF5)
    struct.pack_into(">H", head, 18, 2000)      # unitsPerEm
    struct.pack_into(">hhhh", head, 36, 0, -400, 1600, 1600)  # bbox
    hhea = bytearray(36)
    struct.pack_into(">hh", hhea, 4, 1600, -400)  # ascent/descent
    struct.pack_into(">H", hhea, 34, عدد)        # numberOfHMetrics
    maxp = struct.pack(">IH", 0x00010000, عدد)
    hmtx = b"".join(struct.pack(">Hh", 1000, 0) for _ in range(عدد))

    tables = {"cmap": cmap, "head": bytes(head), "hhea": bytes(hhea),
              "maxp": maxp, "hmtx": hmtx}
    tags = sorted(tables)
    offset = 12 + 16 * len(tags)
    directory, blobs = b"", b""
    for tag in tags:
        data = tables[tag]
        directory += tag.encode("latin-1") + struct.pack(">III", 0, offset + len(blobs), len(data))
        blobs += data
    header = struct.pack(">IHHHH", 0x00010000, len(tags), 0, 0, 0)
    return header + directory + blobs


الحروف = "ابجدهوزحطيكلمنسعصقرفشتثخذضظغ0123456789()[]{}\"'=:+-*/<>.,أإآةىئؤًٌٍَُِّْ "
خط_الاختبار = Path(tempfile.mkdtemp(prefix="apl-font-")) / "اختبار.ttf"
خط_الاختبار.write_bytes(صنّع_خط(الحروف))

الكود = 'لو 1 == 1:\n    اطبع("أهلاً يا مستخدم")\n'


# --- قراءة الخط ---
def c_font_units():
    f = pdfexport.اقرأ_خط(خط_الاختبار)
    return (f.وحدات == 2000 and f.صعود == 1600 and f.هبوط == -400, (f.وحدات, f.صعود, f.هبوط))


def c_font_map():
    f = pdfexport.اقرأ_خط(خط_الاختبار)
    return (f.الحروف.get(ord("ا")) == 1 and f.الحروف.get(ord("ب")) == 2
            and ord("ز") in f.الحروف, len(f.الحروف))


def c_font_widths():
    f = pdfexport.اقرأ_خط(خط_الاختبار)
    return (f.عرض(1) == 1000 and f.عرض(999) == 1000, f.عرض(1))


def c_font_bad():
    مسار = Path(tempfile.mkdtemp(prefix="apl-font-bad-")) / "مش-خط.ttf"
    مسار.write_bytes(b"not a font at all")
    try:
        pdfexport.اقرأ_خط(مسار)
    except ValueError as error:
        return (True, str(error))
    return (False, "ملف مش خط عدّى")


# --- اختيار الخط ---
def c_font_explicit():
    مسار, f = pdfexport.اختر_خط(الكود, str(خط_الاختبار))
    return (Path(مسار) == خط_الاختبار and f.وحدات == 2000, مسار)


def c_font_explicit_missing():
    try:
        pdfexport.اختر_خط(الكود, "/tmp/مفيش-خط-كده.ttf")
    except RuntimeError as error:
        return ("مفيش خط" in str(error) or "مش مقروء" in str(error), str(error))
    return (False, "خط غلط عدّى")


def c_font_none_on_machine():
    """من غير خطوط الجهاز ومن غير خط محدد: رسالة عربية واضحة."""
    saved = pdfexport.خطوط_الجهاز
    saved_env = os.environ.pop("APL_PDF_FONT", None)
    pdfexport.خطوط_الجهاز = ()
    try:
        pdfexport.اختر_خط(الكود)
    except RuntimeError as error:
        return ("--خط" in str(error), str(error))
    finally:
        pdfexport.خطوط_الجهاز = saved
        if saved_env is not None:
            os.environ["APL_PDF_FONT"] = saved_env
    return (False, "اختار خط من غير ما يكون فيه")


# --- السطور والملف ---
def c_lines_shaped():
    from core import console_bidi
    سطور = pdfexport._سطور_الطباعة(الكود, 11)
    أرقام = [رقم for رقم, _ in سطور]
    أول_سطر = سطور[0][1]
    return (أرقام == [1, 2, 3] and أول_سطر == console_bidi.visual(console_bidi.shape("لو 1 == 1:")),
            (أرقام, أول_سطر))


def c_lines_no_numbers():
    سطور = pdfexport._سطور_الطباعة("اطبع(1)\n", 11, أرقام_الأسطر=False)
    return (سطور[0][0] is None, سطور)


def c_pdf_bytes():
    f = pdfexport.اقرأ_خط(خط_الاختبار)
    data = pdfexport.ابنِ_pdf(الكود, خط_الاختبار, f)
    return (data.startswith(b"%PDF-1.7") and data.rstrip().endswith(b"%%EOF")
            and b"/Type /Font" in data and b"/FontFile2" in data
            and b"/Encoding /Identity-H" in data, len(data))


def c_pdf_embeds_font():
    """الخط نفسه جوه الملف، مش بس اسمه: بايتاته موجودة وطوله مكتوب صح."""
    بيانات_الخط = خط_الاختبار.read_bytes()
    f = pdfexport.اقرأ_خط(خط_الاختبار)
    data = pdfexport.ابنِ_pdf(الكود, خط_الاختبار, f)
    return (بيانات_الخط in data
            and b"/Length1 %d" % len(بيانات_الخط) in data, (len(بيانات_الخط), len(data)))


def c_pdf_widths_scaled():
    """عروض الحروف في الـPDF بوحدات 1/1000: 1000 من 2000 معناها 500 مش 1000."""
    f = pdfexport.اقرأ_خط(خط_الاختبار)
    data = pdfexport.ابنِ_pdf(الكود, خط_الاختبار, f)
    return (b"/DW 500" in data and b"[500]" in data, data[data.find(b"/W ["):][:60])


def c_pdf_pages():
    f = pdfexport.اقرأ_خط(خط_الاختبار)
    كود_طويل = "\n".join('اطبع("سطر رقم %d")' % i for i in range(200))
    data = pdfexport.ابنِ_pdf(كود_طويل, خط_الاختبار, f)
    صفحات = data.count(b"/Type /Page ")
    return (صفحات >= 2, صفحات)


def c_pdf_title():
    f = pdfexport.اقرأ_خط(خط_الاختبار)
    بدون = pdfexport.ابنِ_pdf(الكود, خط_الاختبار, f)
    مع = pdfexport.ابنِ_pdf(الكود, خط_الاختبار, f, عنوان="واجب الأسبوع")
    return (len(مع) > len(بدون), (len(بدون), len(مع)))


# --- من الطرفية ---
def run_cli(*args, cwd=None):
    env = {k: v for k, v in os.environ.items() if k != "APL_PDF_FONT"}
    env.update({"APL_HOME": str(Path(tempfile.mkdtemp(prefix="apl-pdf-home-"))),
                "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
    done = subprocess.run([sys.executable, str(ROOT / "apl.py"), *args],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, cwd=str(cwd or ROOT), timeout=120)
    return done.returncode, clean(done.stdout), clean(done.stderr)


def c_cli_writes_pdf():
    work = Path(tempfile.mkdtemp(prefix="apl-pdf-"))
    (work / "برنامج.apl").write_text(الكود, encoding="utf-8")
    code, out, err = run_cli("تصدير-pdf", "برنامج.apl", "--خط", str(خط_الاختبار), cwd=work)
    ملف = work / "برنامج.pdf"
    return (code == 0 and ملف.is_file() and ملف.read_bytes().startswith(b"%PDF")
            and "اتكتب" in out, (code, out, err, ملف.exists()))


def c_cli_out_flag():
    work = Path(tempfile.mkdtemp(prefix="apl-pdf-out-"))
    (work / "برنامج.apl").write_text(الكود, encoding="utf-8")
    code, out, err = run_cli("تصدير-pdf", "برنامج.apl", "--خرج", "واجب.pdf",
                             "--عنوان", "واجب", "--خط", str(خط_الاختبار), cwd=work)
    ملف = work / "واجب.pdf"
    return (code == 0 and ملف.is_file() and not (work / "برنامج.pdf").exists(),
            (code, out, err))


def c_cli_missing_file():
    work = Path(tempfile.mkdtemp(prefix="apl-pdf-missing-"))
    code, out, err = run_cli("تصدير-pdf", "مفيش.apl", "--خط", str(خط_الاختبار), cwd=work)
    return (code == 1 and "مفيش ملف" in err, (code, err))


def c_cli_bad_size():
    work = Path(tempfile.mkdtemp(prefix="apl-pdf-size-"))
    (work / "برنامج.apl").write_text(الكود, encoding="utf-8")
    code, out, err = run_cli("تصدير-pdf", "برنامج.apl", "--حجم", "كلام", cwd=work)
    return (code == 2 and "--حجم" in err, (code, err))


def c_cli_bad_font():
    work = Path(tempfile.mkdtemp(prefix="apl-pdf-font-"))
    (work / "برنامج.apl").write_text(الكود, encoding="utf-8")
    code, out, err = run_cli("تصدير-pdf", "برنامج.apl", "--خط", "/tmp/مفيش.ttf", cwd=work)
    return (code == 1 and "الخط" in err, (code, err))


def c_cli_no_args():
    code, out, err = run_cli("تصدير-pdf")
    return (code == 2 and "مثال" in err, (code, err))


attempt("الخط: وحداته وصعوده وهبوطه", c_font_units)
attempt("الخط: خريطة الحروف", c_font_map)
attempt("الخط: عروض الحروف", c_font_widths)
attempt("الخط: ملف مش خط", c_font_bad)
attempt("اختيار الخط: اللي المستخدم حدده", c_font_explicit)
attempt("اختيار الخط: مسار غلط", c_font_explicit_missing)
attempt("اختيار الخط: مفيش خط على الجهاز", c_font_none_on_machine)
attempt("السطور: متشكّلة ومرتّبة من اليمين", c_lines_shaped)
attempt("السطور: من غير أرقام", c_lines_no_numbers)
attempt("الملف: PDF سليم بخط مدمج", c_pdf_bytes)
attempt("الملف: بايتات الخط جوه الملف", c_pdf_embeds_font)
attempt("الملف: عروض الحروف بوحدات 1/1000", c_pdf_widths_scaled)
attempt("الملف: كود طويل بيطلع أكتر من صفحة", c_pdf_pages)
attempt("الملف: العنوان بيزوّد محتوى", c_pdf_title)
attempt("الأمر: بيكتب PDF جانب الملف", c_cli_writes_pdf)
attempt("الأمر: --خرج و--عنوان", c_cli_out_flag)
attempt("الأمر: ملف مش موجود", c_cli_missing_file)
attempt("الأمر: --حجم مش رقم", c_cli_bad_size)
attempt("الأمر: --خط مش سليم", c_cli_bad_font)
attempt("الأمر: من غير اسم ملف", c_cli_no_args)

print()
print("كل اختبارات تصدير PDF نجحت" if not failures else "%d اختبار فشل" % failures)
sys.exit(1 if failures else 0)
