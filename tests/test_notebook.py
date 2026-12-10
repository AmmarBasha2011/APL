"""`عمار دفتر`: خلايا بتشتغل بالترتيب في نفس المساحة، وتصدير للقراءة.

Usage:  python tests/test_notebook.py
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
APL = ROOT / "apl.py"
sys.path.insert(0, str(ROOT))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from core import figures  # noqa: E402
from core.notebook import (from_source, load, new_notebook, run, save,  # noqa: E402
                           store_figures, to_html, to_markdown)

work = Path(tempfile.mkdtemp(prefix="apl-notebook-"))
env = {**os.environ, "APL_HOME": str(work / "home"), "HOME": str(work / "home"),
       "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PATH": "/usr/bin:/bin"}
FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:700]))
    if not condition:
        FAILURES.append(name)


def clean(text):
    """رسائل عمار بتتحاط بعلامات اتجاه عربي؛ نشيلها قبل ما نقرا JSON."""
    for mark in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f":
        text = text.replace(mark, "")
    return text


def run_cli(*args, cwd=None):
    return subprocess.run([sys.executable, str(APL), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, cwd=str(cwd or work), timeout=120)


book = new_notebook("تجربة", [
    {'نوع': 'نص', 'المصدر': '# تجربة'},
    {'نوع': 'كود', 'المصدر': 'المتغير س = 5'},
    {'نوع': 'كود', 'المصدر': 'اطبع(س * 2)'},
])
result = run(book)
check("الخلايا بتشتغل بالترتيب", result['ok'] and result['results'][-1]['output'].strip() == "10", result)
check("خلايا النص مش بتتشغل", result['code_cells'] == 2 and len(result['results']) == 2, result)

broken = new_notebook("خطأ", [
    {'نوع': 'كود', 'المصدر': 'اطبع(غير_موجود)'},
    {'نوع': 'كود', 'المصدر': 'اطبع(9)'},
])
result = run(broken)
check("أول خطأ بيوقف", not result['ok'] and len(result['results']) == 1, result)
check("الخطأ بيقول رقم الخلية", "خلية 1" in result['results'][0]['error'], result['results'][0]['error'])
check("الخطأ بالعربي", "خطأ" in result['results'][0]['error'], result['results'][0]['error'])

good = run(book)
markdown = to_markdown(book, good)
check("ماركداون فيه الكود", "```apl" in markdown and "المتغير س = 5" in markdown, markdown[:400])
check("ماركداون فيه الناتج", "10" in markdown, markdown[:400])
page = to_html(book, good)
check("html فيه اتجاه عربي", 'dir="rtl"' in page and "اطبع" in page, page[:300])
check("html فيه الناتج", 'class="out"' in page, page[:400])

source = from_source("المتغير ص = 1\nاطبع(ص)\n\nالمتغير ع = 2\nاطبع(ع)\n", "برنامج")
check("من-ملف بيقسم لخلايا", sum(1 for c in source['الخلايا'] if c['نوع'] == 'كود') == 2, source)

done = run_cli("دفتر", "جديد", "ج.aplnb")
check("جديد بيعمل ملف", done.returncode == 0 and (work / "ج.aplnb").is_file(), done.stdout + done.stderr)
done = run_cli("دفتر", "شغّل", "ج.aplnb")
check("تشغيل الدفتر الجديد", done.returncode == 0 and "10" in done.stdout, done.stdout + done.stderr)

data = json.loads((work / "ج.aplnb").read_text(encoding="utf-8"))
check("الملف JSON فيه الخلايا", data.get("apl_notebook") == 1 and data.get("الخلايا"), data)

bad = work / "مش_دفتر.aplnb"
bad.write_text("{}", encoding="utf-8")
done = run_cli("دفتر", "شغّل", str(bad))
check("ملف مش دفتر: رسالة واضحة", done.returncode == 2 and "الخلايا" in done.stdout + done.stderr,
      done.stdout + done.stderr)

done = run_cli("دفتر", "شغّل", str(work / "مفيش.aplnb"))
check("ملف مش موجود", done.returncode == 2, done.stdout + done.stderr)

done = run_cli("دفتر", "شغّل", "ج.aplnb", "--json")
check("json صالح", done.returncode == 0 and json.loads(clean(done.stdout))["ok"] is True, done.stdout[:300])

done = run_cli("دفتر", "حوّل", "ج.aplnb", "--إلى", "md")
check("تصدير md", done.returncode == 0 and (work / "ج.md").is_file(), done.stdout + done.stderr)
done = run_cli("دفتر", "حوّل", "ج.aplnb", "--إلى", "html")
check("تصدير html", done.returncode == 0 and (work / "ج.html").is_file(), done.stdout + done.stderr)

(work / "ب.apl").write_text("المتغير ص = 1\nاطبع(ص)\n\nالمتغير ع = 2\nاطبع(ع)\n", encoding="utf-8")
done = run_cli("دفتر", "من-ملف", "ب.apl", "-o", "ب.aplnb")
check("من-ملف بينشئ دفتر", done.returncode == 0 and (work / "ب.aplnb").is_file(), done.stdout + done.stderr)
done = run_cli("دفتر", "شغّل", "ب.aplnb")
check("الدفتر المحوّل بيشتغل", done.returncode == 0 and "2" in done.stdout, done.stdout + done.stderr)

done = run_cli("مساعدة")
check("الأمر في المساعدة", "عمار دفتر" in done.stdout, done.stdout[-800:])

# --------------------------------------------------------------- رسوم وصور

def png_bytes(width, height, rgb):
    """PNG حقيقي بحجم معروف، من غير أي مكتبة."""
    raw = b''.join(b'\x00' + bytes(rgb) * width for _ in range(height))

    def chunk(tag, data):
        body = tag + data
        return struct.pack('>I', len(data)) + body + struct.pack('>I', zlib.crc32(body) & 0xffffffff)

    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def shapes_in(svg):
    """عدد الأشكال زي ما XML بيفكها، مش زي ما النص مكتوب."""
    root = ET.fromstring(svg)
    counts = {}
    labels = []
    colors = []
    for node in root.iter():
        tag = node.tag.split('}')[-1]
        counts[tag] = counts.get(tag, 0) + 1
        if tag == 'text':
            labels.append(node.text or '')
        for name in ('fill', 'stroke'):
            if name in node.attrib:
                colors.append(node.attrib[name])
    return counts, labels, colors


drawing = new_notebook("رسم", [
    {'نوع': 'كود', 'المصدر': 'اللوحة = لوحة(400, 300)\n'
                            'اللوحة.خط(10, 10, 390, 290, اللون="أزرق")\n'
                            'اللوحة.دائرة(200, 150, 60, التعبئة="أحمر")\n'
                            'اللوحة.تسمية(200, 40, "دالة")\n'
                            'اللوحة.اعرض("شكل أول")\n'
                            'اطبع("خلص")'},
    {'نوع': 'كود', 'المصدر': 'لكل س في نطاق(0, 4):\n    اللوحة.نقطة(50 + س * 40, 250, حجم=6)'},
])
drawn = run(drawing)
check("خلية الرسم اشتغلت", drawn['ok'] and drawn['figures'] == 1, drawn)
check("الرسم اتربط بالخلية اللي رسمته",
      len(drawn['results'][0]['figures']) == 1 and drawn['results'][1]['figures'] == [], drawn)
check("الرسم مش بيوقف الخرج العادي", clean(drawn['results'][0]['output']).strip() == "خلص",
      drawn['results'][0]['output'])

first = drawn['results'][0]['figures'][0]
svg = base64.b64decode(figures.data_uri(first).split(',', 1)[1]).decode('utf-8')
counts, labels, colors = shapes_in(svg)
check("الرسم SVG سليم وبيتفك", counts.get('svg') == 1 and counts.get('line') == 1, counts)
check("الدائرة والتسمية موجودين كعناصر", counts.get('circle') == 1 and counts.get('text') == 1, counts)
check("الكلام اللي على الرسم هو اللي اتكتب", labels == ["دالة"], labels)
check("اللون العربي اتحوّل للون حقيقي", '#d32f2f' in colors and '#1565c0' in colors, colors)

page = to_html(drawing, drawn)
markdown = to_markdown(drawing, drawn)
check("html فيه شكل", '<figure class="fig">' in page and page.count('<img ') == 1, page[:400])
check("ماركداون فيه صورة مدمجة", '![شكل أول](data:image/svg+xml;base64,' in markdown, markdown[:400])

page_path = work / "رسوم.html"
page_path.write_text(page, encoding="utf-8")
harness = ROOT / "tests" / "notebook_figures_node.js"
if shutil.which("node") and harness.is_file():
    ran = subprocess.run(["node", str(harness), str(page_path)], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=120)
    check("node قرا الصفحة", ran.returncode == 0 and ran.stdout.strip().startswith('{'),
          ran.stdout + ran.stderr)
    seen = json.loads(ran.stdout)
    shot = (seen.get("figures") or [{}])[0]
    check("الشكل جوه body والصفحة rtl", seen.get("htmlDir") == "rtl" and shot.get("inBody"),
          {k: v for k, v in seen.items() if k != 'figures'})
    check("الصورة اللي في الصفحة SVG متفكوك", shot.get("srcPrefix") == "svg" and shot.get("bytes", 0) > 0,
          shot)
    check("الأشكال اللي في الصفحة زي اللي اترسمت",
          shot.get("shapes") == {'rect': 1, 'line': 1, 'circle': 1, 'text': 1},
          shot.get("shapes"))
    check("الكلام على الرسم وصل للصفحة", shot.get("labels") == ["دالة"], shot.get("labels"))
    check("caption فيه اسم الشكل", shot.get("caption") == "شكل أول", shot.get("caption"))
else:
    print("SKIP  node مش متثبت")

logo = work / "لوجو.png"
logo.write_bytes(png_bytes(7, 5, (0, 128, 255)))
pictures = new_notebook("صور", [
    {'نوع': 'كود', 'المصدر': f'اعرض_صورة("{logo}", "اللوجو")'},
])
shot_book = run(pictures)
check("الصورة اتحفظت في الخلية", shot_book['ok'] and shot_book['figures'] == 1, shot_book)
picture = shot_book['results'][0]['figures'][0]
uri = figures.data_uri(picture)
embedded = base64.b64decode(uri.split(',', 1)[1])
check("الصورة المدمجة هي نفس ملف الصورة", uri.startswith('data:image/png;base64,') and embedded == logo.read_bytes(),
      uri[:60])
check("البايتات صورة PNG حقيقية",
      embedded[:8] == b'\x89PNG\r\n\x1a\n' and struct.unpack('>II', embedded[16:24]) == (7, 5),
      embedded[:24])
page = to_html(pictures, shot_book)
check("الصفحة فيها الصورة نفسها", f'alt="اللوجو"' in page and 'data:image/png;base64,' in page, page[:300])

missing = new_notebook("ناقص", [{'نوع': 'كود', 'المصدر': 'اعرض_صورة("مفيش-خالص.png")'}])
result = run(missing)
check("صورة مش موجودة: رسالة عربي", not result['ok'] and "مفيش صورة" in result['results'][0]['error'],
      result['results'][0]['error'])
online = new_notebook("نت", [{'نوع': 'كود', 'المصدر': 'اعرض_صورة("https://example.com/x.png")'}])
result = run(online)
check("صورة من النت: مرفوضة بوضوح", not result['ok'] and "من غير نت" in result['results'][0]['error'],
      result['results'][0]['error'])
huge = work / "كبيرة.png"
huge.write_bytes(b'\x89PNG\r\n\x1a\n' + b'0' * (3 * 1024 * 1024))
heavy = new_notebook("تقيل", [{'نوع': 'كود', 'المصدر': f'اعرض_صورة("{huge}")'}])
result = run(heavy)
check("صورة أكبر من الحد: مرفوضة", not result['ok'] and "أكبر من" in result['results'][0]['error'],
      result['results'][0]['error'])

half = new_notebook("نص-نص", [
    {'نوع': 'كود', 'المصدر': 'لوحة(200, 100).دائرة(50, 50, 20).اعرض("نص الطريق")\nاطبع(غير_موجود)'},
])
result = run(half)
check("رسم قبل الخطأ مش بيضيع", not result['ok'] and len(result['results'][0]['figures']) == 1, result)

saved = work / "رسوم.aplnb"
save(drawing, saved)
keep = run_cli("دفتر", "شغّل", "رسوم.aplnb", "--احفظ")
check("الشغّل مع --احفظ", keep.returncode == 0, keep.stdout + keep.stderr)
stored = json.loads(saved.read_text(encoding="utf-8"))
check("الرسم اتخزن جوه ملف الدفتر",
      [bool(cell.get("الرسوم")) for cell in stored["الخلايا"]] == [True, False], stored)
reloaded = load(saved)
check("الدفتر المحفوظ بيتقرا برسومه", bool(reloaded["الخلايا"][0].get("الرسوم")), reloaded)
check("تصدير من غير تشغيل بيطلّع الرسم", '<figure class="fig">' in to_html(reloaded),
      to_html(reloaded)[:300])
check("الرسوم المحفوظة بتعدي التحقق", figures.normalize_all(reloaded["الخلايا"][0]["الرسوم"]),
      reloaded["الخلايا"][0]["الرسوم"])

broken_book = work / "رسم_غلط.aplnb"
broken_book.write_text(json.dumps({"apl_notebook": 1, "العنوان": "غلط", "الخلايا": [
    {"نوع": "كود", "المصدر": "اطبع(1)", "الرسوم": [{"نوع": "فيديو", "المحتوى": "س"}]},
]}, ensure_ascii=False), encoding="utf-8")
done = run_cli("دفتر", "شغّل", "رسم_غلط.aplnb")
check("رسم محفوظ بايظ: رسالة واضحة بالخلية",
      done.returncode == 2 and "خلية 1" in done.stdout + done.stderr and "نوع رسم" in done.stdout + done.stderr,
      done.stdout + done.stderr)

print()
print(f"{len(FAILURES)} فشل" if FAILURES else "كله نجح")
raise SystemExit(1 if FAILURES else 0)
