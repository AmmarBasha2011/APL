"""تصدير برنامج APL كملف PDF للطباعة: كود عربي من اليمين بخط مدمج.

    عمار تصدير-pdf برنامج.apl
    عمار تصدير-pdf برنامج.apl --خرج واجب.pdf
    عمار تصدير-pdf برنامج.apl --عنوان "واجب الأسبوع"
    عمار تصدير-pdf برنامج.apl --خط /مسار/خط.ttf

الملف اللي بيطلع بيتفتح في أي قارئ PDF من غير ما يحتاج خط على جهاز القارئ:
الخط بيتدمج جوه الملف. العربي بيتشكّل ويتظبط من اليمين لليسار قبل ما يتكتب،
فالسطر بيطلع مقروء للطباعة.

الخط: بياخده من `--خط` أو من `APL_PDF_FONT`، وإلا بيدوّر على خط عربي على
الجهاز (DejaVu، Noto Arabic، Amiri على لينكس؛ Arial Unicode وGeeza Pro على
ماك؛ Tahoma وArial على ويندوز). لو مفيش خط عربي، بيقول كده وبيطلب `--خط`
بدل ما يطلع ملف فيه مربعات.

كود الخروج: 0 لو اتكتب الملف، 1 لو حصلت مشكلة في القراءة أو الكتابة، 2 لو
المدخلات ناقصة أو غلط.
"""
import struct
import sys
from pathlib import Path

USAGE = """عمار تصدير-pdf — تصدير برنامج كملف PDF للطباعة

    عمار تصدير-pdf <ملف.apl> [--خرج ملف.pdf] [--عنوان نص] [--خط ملف.ttf]
                             [--حجم رقم] [--أرقام-الأسطر] [--بلا-أرقام-الأسطر]

    --خرج            مكان ملف الـPDF (الافتراضي: نفس الاسم بـ.pdf)
    --عنوان          عنوان فوق الكود في أول صفحة
    --خط              خط عربي (TTF) بيتدمج جوه الملف
    --حجم            حجم الخط بالنقط (الافتراضي 11)
    --أرقام-الأسطر    أرقام السطور على الشمال (الافتراضي مفعّلة)
"""

# مقاس A4 بالنقط، والهوامش
عرض_الصفحة = 595.276
ارتفاع_الصفحة = 841.89
هامش = 56.0

#: خطوط بنجرّبها بالترتيب لو المستخدم مجابش خط.
خطوط_الجهاز = (
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',
    '/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf',
    '/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf',
    '/usr/share/fonts/truetype/amiri/Amiri-Regular.ttf',
    '/usr/share/fonts/truetype/kacst/KacstOne.ttf',
    '/usr/local/share/fonts/NotoSansArabic-Regular.ttf',
    '/Library/Fonts/Arial Unicode.ttf',
    '/System/Library/Fonts/Supplemental/Arial Unicode.ttf',
    '/System/Library/Fonts/Supplemental/Geeza Pro.ttf',
    '/System/Library/Fonts/Supplemental/Al Nile.ttf',
    'C:/Windows/Fonts/tahoma.ttf',
    'C:/Windows/Fonts/arial.ttf',
    'C:/Windows/Fonts/segoeui.ttf',
)


# --- قراءة ملف الخط ---------------------------------------------------------
class خط:
    """أقل قدر من قراءة TTF: الجداول، خريطة الحروف، وعرض كل حرف."""

    def __init__(self, بيانات):
        self.بيانات = bytes(بيانات)
        self.جداول = self._الجداول()
        for لازم in ('head', 'hhea', 'maxp', 'hmtx', 'cmap'):
            if لازم not in self.جداول:
                raise ValueError(f'الخط مش سليم: جدول {لازم} مش موجود')
        self.وحدات = self._قراءة('head', 18, '>H')
        self.bbox = [self._قراءة('head', 36 + 2 * i, '>h') for i in range(4)]
        self.عدد_الحروف = self._قراءة('maxp', 4, '>H')
        self.صعود = self._قراءة('hhea', 4, '>h')
        self.هبوط = self._قراءة('hhea', 6, '>h')
        self.عدد_العروض = self._قراءة('hhea', 34, '>H')
        self.الحروف = self._خريطة_الحروف()
        self.العروض = self._العروض()

    def _الجداول(self):
        if len(self.بيانات) < 12:
            raise ValueError('الملف مش خط TTF')
        عدد = struct.unpack('>H', self.بيانات[4:6])[0]
        جداول = {}
        for i in range(عدد):
            بداية = 12 + 16 * i
            if بداية + 16 > len(self.بيانات):
                break
            اسم = self.بيانات[بداية:بداية + 4].decode('latin-1')
            إزاحة, طول = struct.unpack('>II', self.بيانات[بداية + 8:بداية + 16])
            جداول[اسم] = (إزاحة, طول)
        return جداول

    def _قراءة(self, جدول, إزاحة, صيغة):
        بداية = self.جداول[جدول][0] + إزاحة
        حجم = struct.calcsize(صيغة)
        return struct.unpack(صيغة, self.بيانات[بداية:بداية + حجم])[0]

    def _خريطة_الحروف(self):
        بداية = self.جداول['cmap'][0]
        عدد = struct.unpack('>H', self.بيانات[بداية + 2:بداية + 4])[0]
        أفضل = None
        for i in range(عدد):
            سجل = بداية + 4 + 8 * i
            منصة, ترميز, إزاحة = struct.unpack('>HHI', self.بيانات[سجل:سجل + 8])
            موضع = بداية + إزاحة
            صيغة = struct.unpack('>H', self.بيانات[موضع:موضع + 2])[0]
            # 3/1 (BMP) و3/10 (كامل) هما اللي بنحتاجهم
            if (منصة, ترميز) in ((3, 1), (3, 10), (0, 3), (0, 4)) and صيغة in (4, 12):
                if صيغة == 12 or أفضل is None:
                    أفضل = (صيغة, موضع)
        if أفضل is None:
            raise ValueError('الخط مفيهوش خريطة حروف مفهومة')
        صيغة, موضع = أفضل
        return self._صيغة_12(موضع) if صيغة == 12 else self._صيغة_4(موضع)

    def _صيغة_4(self, موضع):
        جداول = {}
        segX2 = struct.unpack('>H', self.بيانات[موضع + 6:موضع + 8])[0]
        عدد = segX2 // 2
        نهايات = موضع + 14
        بدايات = نهايات + segX2 + 2
        deltas = بدايات + segX2
        ranges = deltas + segX2
        for i in range(عدد):
            نهاية = struct.unpack('>H', self.بيانات[نهايات + 2 * i:نهايات + 2 * i + 2])[0]
            بداية_ = struct.unpack('>H', self.بيانات[بدايات + 2 * i:بدايات + 2 * i + 2])[0]
            delta = struct.unpack('>h', self.بيانات[deltas + 2 * i:deltas + 2 * i + 2])[0]
            range_offset = struct.unpack('>H', self.بيانات[ranges + 2 * i:ranges + 2 * i + 2])[0]
            if نهاية == 0xFFFF and بداية_ == 0xFFFF:
                continue
            for حرف in range(بداية_, نهاية + 1):
                if range_offset == 0:
                    gid = (حرف + delta) & 0xFFFF
                else:
                    مكان = ranges + 2 * i + range_offset + 2 * (حرف - بداية_)
                    if مكان + 2 > len(self.بيانات):
                        continue
                    gid = struct.unpack('>H', self.بيانات[مكان:مكان + 2])[0]
                    if gid:
                        gid = (gid + delta) & 0xFFFF
                if gid:
                    جداول[حرف] = gid
        return جداول

    def _صيغة_12(self, موضع):
        جداول = {}
        مجموعات = struct.unpack('>I', self.بيانات[موضع + 12:موضع + 16])[0]
        for i in range(مجموعات):
            سجل = موضع + 16 + 12 * i
            بداية_, نهاية, gid = struct.unpack('>III', self.بيانات[سجل:سجل + 12])
            for حرف in range(بداية_, min(نهاية, 0x10FFFF) + 1):
                جداول[حرف] = gid + (حرف - بداية_)
        return جداول

    def _العروض(self):
        بداية = self.جداول['hmtx'][0]
        عروض = []
        for i in range(self.عدد_العروض):
            موضع = بداية + 4 * i
            if موضع + 2 > len(self.بيانات):
                break
            عروض.append(struct.unpack('>H', self.بيانات[موضع:موضع + 2])[0])
        return عروض

    def عرض(self, gid):
        if not self.العروض:
            return self.وحدات // 2
        if gid < len(self.العروض):
            return self.العروض[gid]
        return self.العروض[-1]


def اقرأ_خط(مسار):
    return خط(Path(مسار).read_bytes())


def _تغطية(خط_الملف, حروف):
    return sum(1 for حرف in حروف if ord(حرف) in خط_الملف.الحروف)


def اختر_خط(نص_الكود, مطلوب=None):
    """(مسار الخط، الخط). بيرمي RuntimeError برسالة عربية لو مفيش خط مناسب."""
    import os
    مرشّحون = []
    for مسار in (مطلوب, os.environ.get('APL_PDF_FONT')):
        if مسار:
            مرشّحون.append(مسار)
    # خط المستخدم بالظبط: لو مش سليم بنقول، مش بنستبدله بخط تاني في السكات.
    صريح = bool(مطلوب)
    مرشّحون.extend(خطوط_الجهاز)
    حروف_الكود = {حرف for حرف in نص_الكود if not حرف.isspace()}
    أفضل = None
    for مسار in مرشّحون:
        if not مسار or not Path(مسار).is_file():
            continue
        try:
            ملف_الخط = اقرأ_خط(مسار)
        except (ValueError, OSError, struct.error):
            continue
        درجة = _تغطية(ملف_الخط, حروف_الكود)
        if أفضل is None or درجة > أفضل[0]:
            أفضل = (درجة, مسار, ملف_الخط)
        if درجة == len(حروف_الكود):
            break
    if صريح and (أفضل is None or أفضل[0] == 0 or أفضل[1] != مطلوب):
        raise RuntimeError(
            f'الخط اللي حددته مش مقروء أو مش فيه حروف الكود: {مطلوب}')
    if أفضل is None or أفضل[0] == 0:
        raise RuntimeError(
            'مفيش خط عربي على الجهاز أقدر أدمجه في الـPDF. '
            'حدّد خط بـ: عمار تصدير-pdf ملف.apl --خط مسار/خط.ttf '
            '(أو حط المسار في APL_PDF_FONT).')
    return أفضل[1], أفضل[2]


# --- بناء الـPDF ------------------------------------------------------------
def _هروب_اسم(نص):
    return ''.join(حرف if 32 <= ord(حرف) < 127 and حرف not in '()\\' else '_' for حرف in نص)


def _سطور_الطباعة(نص_الكود, حجم, أرقام_الأسطر=True):
    """سطور الكود بعد التشكيل والترتيب من اليمين لليسار."""
    from core import console_bidi
    سطور = نص_الكود.replace('\r\n', '\n').split('\n')
    النتيجة = []
    for رقم, سطر in enumerate(سطور, start=1):
        بصري = console_bidi.visual(console_bidi.shape(سطر))
        النتيجة.append((رقم if أرقام_الأسطر else None, بصري))
    return النتيجة


def _نص_hex(خط_الملف, نص):
    قطع = []
    for حرف in نص:
        gid = خط_الملف.الحروف.get(ord(حرف), 0)
        قطع.append('%04X' % gid)
    return ''.join(قطع)


def _عرض_السطر(خط_الملف, نص, حجم):
    مجموع = 0
    for حرف in نص:
        مجموع += خط_الملف.عرض(خط_الملف.الحروف.get(ord(حرف), 0))
    return مجموع / max(1, خط_الملف.وحدات) * حجم


def ابنِ_pdf(نص_الكود, مسار_الخط, ملف_الخط, عنوان=None, حجم=11.0,
             أرقام_الأسطر=True):
    """بيرجّع بايتات ملف PDF كامل."""
    سطور = _سطور_الطباعة(نص_الكود, حجم, أرقام_الأسطر)
    ارتفاع_السطر = حجم * 1.6
    أعلى_الصفحة = ارتفاع_الصفحة - هامش
    أول_سطر = أعلى_الصفحة - (ارتفاع_السطر * 2 if عنوان else 0)
    لكل_صفحة = max(1, int((أول_سطر - هامش) // ارتفاع_السطر))

    صفحات = [سطور[i:i + لكل_صفحة] for i in range(0, max(1, len(سطور)), لكل_صفحة)] or [[]]
    مضمون = []

    اسم_الخط = _هروب_اسم(Path(مسار_الخط).stem or 'APLFont')
    for صفحة in صفحات:
        أوامر = []
        y = أعلى_الصفحة
        if عنوان:
            from core import console_bidi
            بصري = console_bidi.visual(console_bidi.shape(عنوان))
            عرض_العنوان = _عرض_السطر(ملف_الخط, بصري, حجم * 1.5)
            أوامر.append('BT /F1 %.2f Tf 1 0 0 1 %.2f %.2f Tm <%s> Tj ET' % (
                حجم * 1.5, عرض_الصفحة - هامش - عرض_العنوان, y,
                _نص_hex(ملف_الخط, بصري)))
            y -= ارتفاع_السطر * 2
        for رقم, سطر in صفحة:
            if سطر.strip():
                عرض = _عرض_السطر(ملف_الخط, سطر, حجم)
                x = عرض_الصفحة - هامش - عرض
                أوامر.append('BT /F1 %.2f Tf 1 0 0 1 %.2f %.2f Tm <%s> Tj ET' % (
                    حجم, max(هامش, x), y, _نص_hex(ملف_الخط, سطر)))
            if رقم is not None:
                رقم_نص = str(رقم)
                أوامر.append('BT /F1 %.2f Tf 1 0 0 1 %.2f %.2f Tm <%s> Tj ET' % (
                    حجم * 0.8, هامش / 2, y, _نص_hex(ملف_الخط, رقم_نص)))
            y -= ارتفاع_السطر
        مضمون.append('\n'.join(أوامر))

    كائنات = []

    def أضف(جسم):
        كائنات.append(جسم)
        return len(كائنات)

    # 1 كتالوج، 2 صفحات، 3 الخط، 4 CIDFont، 5 FontDescriptor، 6 FontFile2
    كتالوج = أضف(None)
    شجرة = أضف(None)
    خط_معرف = أضف(None)
    cid = أضف(None)
    descriptor = أضف(None)
    بيانات_الخط = ملف_الخط.بيانات
    fontfile = أضف((f'<< /Length {len(بيانات_الخط)} /Length1 {len(بيانات_الخط)} >>\nstream\n',
                    بيانات_الخط, '\nendstream'))

    معرفات_الصفحات = []
    for محتوى in مضمون:
        تيار = محتوى.encode('utf-8')
        محتوى_id = أضف((f'<< /Length {len(تيار)} >>\nstream\n', تيار, '\nendstream'))
        صفحة_id = أضف(
            f'<< /Type /Page /Parent {شجرة} 0 R /MediaBox [0 0 {عرض_الصفحة:.2f} '
            f'{ارتفاع_الصفحة:.2f}] /Resources << /Font << /F1 {خط_معرف} 0 R >> >> '
            f'/Contents {محتوى_id} 0 R >>')
        معرفات_الصفحات.append(صفحة_id)

    كائنات[كتالوج - 1] = f'<< /Type /Catalog /Pages {شجرة} 0 R >>'
    كائنات[شجرة - 1] = ('<< /Type /Pages /Count %d /Kids [%s] >>'
                         % (len(معرفات_الصفحات),
                            ' '.join(f'{i} 0 R' for i in معرفات_الصفحات)))
    كائنات[خط_معرف - 1] = ('<< /Type /Font /Subtype /Type0 /BaseFont /%s '
                           '/Encoding /Identity-H /DescendantFonts [%d 0 R] >>'
                           % (اسم_الخط, cid))
    # عروض الحروف في الـPDF بوحدات 1/1000 من حجم الخط، والخط بوحداته هو.
    مقياس = 1000.0 / max(1, ملف_الخط.وحدات)
    عروض = ' '.join('%d [%d]' % (gid, round(ملف_الخط.عرض(gid) * مقياس))
                    for gid in sorted({ملف_الخط.الحروف.get(ord(حرف), 0)
                                       for _, سطر in سطور for حرف in سطر}) if gid)
    كائنات[cid - 1] = ('<< /Type /Font /Subtype /CIDFontType2 /BaseFont /%s '
                       '/CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) '
                       '/Supplement 0 >> /FontDescriptor %d 0 R /DW %d /W [%s] '
                       '/CIDToGIDMap /Identity >>'
                       % (اسم_الخط, descriptor, round(ملف_الخط.وحدات / 2 * مقياس), عروض))
    كائنات[descriptor - 1] = ('<< /Type /FontDescriptor /FontName /%s /Flags 4 '
                              '/FontBBox [%s] /ItalicAngle 0 /Ascent %d /Descent %d '
                              '/CapHeight %d /StemV 80 /FontFile2 %d 0 R >>'
                              % (اسم_الخط, ' '.join(str(v) for v in ملف_الخط.bbox),
                                 ملف_الخط.صعود, ملف_الخط.هبوط,
                                 int(ملف_الخط.صعود * 0.7), fontfile))

    خارج = bytearray(b'%PDF-1.7\n%\xe2\xe3\xcf\xd3\n')
    مواضع = []
    for رقم, جسم in enumerate(كائنات, start=1):
        مواضع.append(len(خارج))
        خارج += b'%d 0 obj\n' % رقم
        if isinstance(جسم, tuple):
            خارج += جسم[0].encode('utf-8') + جسم[1] + جسم[2].encode('utf-8')
        else:
            خارج += str(جسم).encode('utf-8')
        خارج += b'\nendobj\n'
    بداية_xref = len(خارج)
    خارج += b'xref\n0 %d\n' % (len(كائنات) + 1)
    خارج += b'0000000000 65535 f \n'
    for موضع in مواضع:
        خارج += b'%010d 00000 n \n' % موضع
    خارج += (b'trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n'
              % (len(كائنات) + 1, كتالوج, بداية_xref))
    return bytes(خارج)


# --- الأمر ------------------------------------------------------------------
def _خطأ(رسالة, كود=2):
    print('خطأ: ' + رسالة, file=sys.stderr)
    return كود


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    مصدر, خرج, عنوان, خط_مطلوب = None, None, None, None
    حجم = 11.0
    أرقام_الأسطر = True
    i = 0
    while i < len(argv):
        كلمة = argv[i]
        if كلمة in ('-h', '--help', '--مساعدة'):
            print(USAGE.rstrip())
            return 0
        if كلمة in ('--خرج', '--out'):
            i += 1
            if i >= len(argv):
                return _خطأ('--خرج محتاج مسار ملف')
            خرج = argv[i]
        elif كلمة == '--عنوان':
            i += 1
            if i >= len(argv):
                return _خطأ('--عنوان محتاج نص')
            عنوان = argv[i]
        elif كلمة == '--خط':
            i += 1
            if i >= len(argv):
                return _خطأ('--خط محتاج مسار ملف TTF')
            خط_مطلوب = argv[i]
        elif كلمة == '--حجم':
            i += 1
            if i >= len(argv):
                return _خطأ('--حجم محتاج رقم')
            try:
                حجم = float(argv[i])
            except ValueError:
                return _خطأ(f'--حجم محتاج رقم، والقيمة اللي جت: {argv[i]}')
            if not 6 <= حجم <= 40:
                return _خطأ('--حجم لازم يكون بين 6 و40')
        elif كلمة == '--أرقام-الأسطر':
            أرقام_الأسطر = True
        elif كلمة == '--بلا-أرقام-الأسطر':
            أرقام_الأسطر = False
        elif كلمة.startswith('-'):
            return _خطأ(f'خيار مش معروف: {كلمة}\n{USAGE}')
        elif مصدر is None:
            مصدر = كلمة
        else:
            return _خطأ('ملف واحد بس في المرة: عمار تصدير-pdf <ملف.apl>')
        i += 1
    if مصدر is None:
        return _خطأ('اكتب اسم الملف. مثال: عمار تصدير-pdf برنامج.apl')

    مسار_المصدر = Path(مصدر)
    if not مسار_المصدر.is_file():
        return _خطأ(f'مفيش ملف بالاسم ده: {مصدر}', 1)
    try:
        نص_الكود = مسار_المصدر.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as خطأ_قراءة:
        return _خطأ(f'مش قادر أقرا {مصدر}: {خطأ_قراءة}', 1)
    if not نص_الكود.strip():
        return _خطأ(f'{مصدر} فاضي', 1)

    try:
        مسار_الخط, ملف_الخط = اختر_خط(نص_الكود, خط_مطلوب)
    except RuntimeError as عطل:
        return _خطأ(str(عطل), 1)

    مسار_الخرج = Path(خرج) if خرج else مسار_المصدر.with_suffix('.pdf')
    try:
        بيانات = ابنِ_pdf(نص_الكود, مسار_الخط, ملف_الخط, عنوان=عنوان,
                          حجم=حجم, أرقام_الأسطر=أرقام_الأسطر)
        مسار_الخرج.write_bytes(بيانات)
    except OSError as عطل:
        return _خطأ(f'مش قادر أكتب {مسار_الخرج}: {عطل}', 1)

    عدد_السطور = len(نص_الكود.splitlines()) or 1
    print(f'اتكتب: {مسار_الخرج} ({len(بيانات) // 1024} ك.ب، {عدد_السطور} سطر، '
          f'بخط {Path(مسار_الخط).name})')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
