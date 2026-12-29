"""صفحة التحميل: تحذير واضح إن المثبّتات مش موقّعة، وإزاي تتأكد من الملف بالبصمة.

التحذير ده بديل شهادة توقيع الكود: المستخدم لازم يعرف إن ويندوز هيقول
"Unknown publisher"، وإن الملف بيتأكد منه بـ SHA256SUMS.txt اللي في نفس الإصدار.

Usage:  python tests/test_download_page.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

FAILURES = []


def check(name, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + name + ("" if condition else "\n" + str(detail)[:600]))
    if not condition:
        FAILURES.append(name)


page = (ROOT / "index.html").read_text(encoding="utf-8")
readme = (ROOT / "README.md").read_text(encoding="utf-8")

# --- التحذير موجود جوه قسم التحميل نفسه، مش في صفحة تانية -------------------
start = page.find('id="download"')
end = page.find("</section>", start)
section = page[start:end] if start >= 0 else ""
check("صفحة التحميل فيها قسم التحذير", 'id="unsigned"' in section, section[:300])
warn_at = page.find('id="unsigned"')
check("التحذير جوه قسم التحميل", start >= 0 and start < warn_at < end, (start, warn_at, end))
check("التحذير فوق زراير التنزيل", 'id="unsigned"' in page and page.find('id="unsigned"') < page.find('id="os-windows"'))

# --- نص التحذير: مش موقّعة + اللي هيحصله على ويندوز وماك --------------------
check("التحذير بيقول إن المثبّتات مش موقّعة", "مش موقّعة" in section, section[:300])
check("التحذير بيشرح رسالة ويندوز", "Unknown publisher" in section and "Run anyway" in section, section[:600])
check("التحذير بيشرح خطوات ماك", "كليك يمين" in section and "Open" in section, section[:600])
check("التحذير بيقول إن التحذير مش معناه فيروس",
      "فيروس" in section and "طبيعي" in section, section[:600])

# --- إزاي يتأكد من الملف -----------------------------------------------------
check("التحذير بيوجّه لملف البصمات", "SHA256SUMS.txt" in section, section[:600])
check("فيه أمر ويندوز للبصمة", "Get-FileHash" in section and "-Algorithm SHA256" in section)
check("فيه أمر لينكس للبصمة", "sha256sum APL-*" in section)
check("فيه أمر ماك للبصمة", "shasum -a 256 APL-*" in section)
check("أوامر البصمة إنجليزي خالص، مفيش عربي جوه الأمر نفسه",
      all(line.isascii() for block in re.findall(r"<pre>(.*?)</pre>", section, re.S)
          for line in block.splitlines() if line.strip()),
      re.findall(r"<pre>(.*?)</pre>", section, re.S))
check("التحذير بيقول يعمل إيه لو البصمة مختلفة", "لو مختلفة" in section, section[:600])

# --- أيقونات الأنظمة SVG، مش حروف بتعتمد على خط مثبّت على الجهاز --------------
bigs = re.findall(r'<div class="big">(.*?)</div>', page, re.S)
check("أربع أيقونات للأنظمة", len(bigs) == 4, bigs)
check("الأيقونات SVG جوه الصفحة نفسها", all(b.strip().startswith("<svg") and b.strip().endswith("</svg>") for b in bigs), bigs)
check("كل أيقونة ليها aria-label", all("aria-label" in b for b in bigs), bigs)

# --- رابط البصمات بيتولّد من نفس الإصدار بتاع روابط التنزيل -----------------
js = page[page.find("<script>"):]
check("رابط البصمات من نفس مجلد الإصدار",
      re.search(r'DL\s*\+\s*"SHA256SUMS\.txt"', js) is not None,
      js[:400])
check("رابط البصمات ليه id يتربط بيه", 'id="sumsLink"' in page)
links = re.search(r"var LINKS = \{(.*?)\};", js, re.S)
check("روابط التنزيل كلها من مجلد الإصدار نفسه", links is not None and links.group(1).count("DL +") == 4,
      links.group(1) if links else "no LINKS")

# --- نفس الكلام في README، اللي بيقراه اللي بينزّل من GitHub ----------------
check("README فيه تحذير التوقيع",
      "مش موقّعة" in readme or "not signed" in readme, readme[:400])
# من 48 بقى التأكد بأمر عمار نفسه، مش بأوامر بصمة بالإيد زي ما كان قبل كده.
check("README فيه خطوات التأكد من البصمة",
      "SHA256SUMS.txt" in readme and "عمار تحقق-تنزيل" in readme,
      readme[:600])
check("README مابقاش بيطلب مقارنة بصمة بالإيد",
      "Get-FileHash" not in readme and "shasum -a 256" not in readme)

# --- كل أيقونة في الصفحة SVG، مفيش حرف إيموجي بيعتمد على خط مش موجود -------------
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u2B00-\u2BFF\u25A0-\u25FF\uFE0F]")
leftovers = sorted(set(EMOJI.findall(page)))
check("مفيش إيموجي في الصفحة كلها", not leftovers, [(c, hex(ord(c))) for c in leftovers])

ics = re.findall(r'<span class="ic">(.*?)</span>', page, re.S)
check("كل كروت المميزات ليها أيقونة", len(ics) == 12, len(ics))
check("أيقونات الكروت SVG جوه الصفحة",
      all(b.strip().startswith("<svg") and b.strip().endswith("</svg>") for b in ics), ics)
check("كل أيقونة كارت ليها aria-label", all("aria-label" in b for b in ics), ics)

head = re.search(r'<h3[^>]*>(.*?)</h3>', section, re.S)
check("عنوان التحذير ليه أيقونة SVG", head is not None and "<svg" in head.group(1) and "aria-label" in head.group(1),
      head.group(1) if head else "مفيش عنوان")

js = page[page.find("<script>"):]
check("زراير التنزيل والملعب بتستخدم SVG مش حرف", "⬇" not in js and "▶" not in js and js.count("ICO_") >= 2, js[:400])


print()
if FAILURES:
    print(f"{len(FAILURES)} فشل: " + ", ".join(FAILURES))
    sys.exit(1)
print("كل فحوص صفحة التحميل نجحت")
