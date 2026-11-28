"""The APL Benchmark test list.

Every test is one APL program and the Python program that does the same work
and prints the same line. `REFERENCE` holds the time (in seconds) a reference
machine needs for the Python side; the benchmark turns the gap between a
machine and the reference into points (1000 points = the reference machine).
"""

CATEGORIES = [
    ("loops", "حلقات وحساب"),
    ("calls", "دوال وتكرار ذاتي"),
    ("text", "نصوص"),
    ("lists", "قوائم وفرز"),
    ("maps", "قواميس ومجموعات"),
    ("objects", "أصناف وكائنات"),
    ("data", "ملفات وبيانات"),
]

# (id, category, name, apl source, python source)
TESTS = [
    ("sum_loop", "loops", "حلقة جمع (6 مليون)",
     "المتغير مجموع = 0\nالمتغير ن = 0\nطالما ن < 6000000:\n    مجموع += ن\n    ن += 1\nاطبع مجموع\n",
     "s = 0\nn = 0\nwhile n < 6000000:\n    s += n\n    n += 1\nprint(s)\n"),
    ("nested", "loops", "حلقات متداخلة (1200 × 1200)",
     "المتغير عدد = 0\nلكل أ في range(1200):\n    لكل ب في range(1200):\n        لو (أ + ب) % 3 == 0:\n            عدد += 1\nاطبع عدد\n",
     "c = 0\nfor a in range(1200):\n    for b in range(1200):\n        if (a + b) % 3 == 0:\n            c += 1\nprint(c)\n"),
    ("collatz", "loops", "خطوات كولاتس (حتى 50 ألف)",
     "المتغير كلي = 0\nلكل ن في range(1, 50000):\n    المتغير ق = ن\n    طالما ق != 1:\n        لو ق % 2 == 0:\n            ق = ق // 2\n        وإلا:\n            ق = 3 * ق + 1\n        كلي += 1\nاطبع كلي\n",
     "t = 0\nfor n in range(1, 50000):\n    q = n\n    while q != 1:\n        if q % 2 == 0:\n            q = q // 2\n        else:\n            q = 3 * q + 1\n        t += 1\nprint(t)\n"),
    ("sieve", "loops", "غربال الأعداد الأولية (1.5 مليون)",
     "المتغير حد = 1500000\nالمتغير غربال = [True] * (حد + 1)\nلكل ع في range(2, 1225):\n    لو غربال[ع]:\n        لكل م في range(ع * ع, حد + 1, ع):\n            غربال[م] = False\nاطبع sum(1 for ع in range(2, حد + 1) if غربال[ع])\n",
     "lim = 1500000\nsv = [True] * (lim + 1)\nfor i in range(2, 1225):\n    if sv[i]:\n        for m in range(i * i, lim + 1, i):\n            sv[m] = False\nprint(sum(1 for i in range(2, lim + 1) if sv[i]))\n"),
    ("float_math", "loops", "حساب عشري: جذور وجيوب (900 ألف)",
     "استورد math\nالمتغير مجموع = 0.0\nلكل ن in range(1, 900000):\n    مجموع += math.sqrt(ن) + math.sin(ن)\nاطبع round(مجموع, 3)\n",
     "import math\ns = 0.0\nfor n in range(1, 900000):\n    s += math.sqrt(n) + math.sin(n)\nprint(round(s, 3))\n"),
    ("gcd", "loops", "القاسم المشترك الأكبر (450 ألف)",
     "دالة قاسم(أ, ب):\n    طالما ب:\n        أ, ب = ب, أ % ب\n    ارجع أ\nالمتغير ج = 0\nلكل ن في range(1, 450000):\n    ج += قاسم(ن * 7, 5040)\nاطبع ج\n",
     "def g(a, b):\n    while b:\n        a, b = b, a % b\n    return a\nt = 0\nfor n in range(1, 450000):\n    t += g(n * 7, 5040)\nprint(t)\n"),

    ("fib", "calls", "فيبوناتشي بالتكرار الذاتي (ن=28)",
     "دالة فيب(ن):\n    لو ن < 2:\n        ارجع ن\n    ارجع فيب(ن - 1) + فيب(ن - 2)\nاطبع فيب(28)\n",
     "def fib(n):\n    if n < 2:\n        return n\n    return fib(n - 1) + fib(n - 2)\nprint(fib(28))\n"),
    ("hanoi", "calls", "أبراج هانوي (20 قرص)",
     "المتغير حركات = 0\nدالة هانوي(ن, أ, ب, ج):\n    global حركات\n    لو ن == 0:\n        ارجع\n    هانوي(ن - 1, أ, ج, ب)\n    حركات += 1\n    هانوي(ن - 1, ب, أ, ج)\nهانوي(20, 1, 2, 3)\nاطبع حركات\n",
     "moves = 0\ndef h(n, a, b, c):\n    global moves\n    if n == 0:\n        return\n    h(n - 1, a, c, b)\n    moves += 1\n    h(n - 1, b, a, c)\nh(20, 1, 2, 3)\nprint(moves)\n"),
    ("call_loop", "calls", "استدعاء دالة (1.8 مليون مرة)",
     "دالة جمع(أ, ب):\n    ارجع أ + ب\nالمتغير ص = 0\nلكل ن في range(1800000):\n    ص = جمع(ص, ن)\nاطبع ص\n",
     "def add(a, b):\n    return a + b\nx = 0\nfor n in range(1800000):\n    x = add(x, n)\nprint(x)\n"),
    ("closure", "calls", "دوال مختصرة وخرائط (مليون)",
     "المتغير مضاعف = (س) => س * 2\nاطبع sum(map(مضاعف, range(1000000)))\n",
     "d = lambda x: x * 2\nprint(sum(map(d, range(1000000))))\n"),
    ("ackermann", "calls", "دالة أكرمان (3، 6)",
     "دالة أك(م, ن):\n    لو م == 0:\n        ارجع ن + 1\n    لو ن == 0:\n        ارجع أك(م - 1, 1)\n    ارجع أك(م - 1, أك(م, ن - 1))\nاطبع أك(3, 6)\n",
     "def ack(m, n):\n    if m == 0:\n        return n + 1\n    if n == 0:\n        return ack(m - 1, 1)\n    return ack(m - 1, ack(m, n - 1))\nprint(ack(3, 6))\n"),

    ("join_split", "text", "نصوص: ضم وتقسيم (300 ألف)",
     "المتغير أجزاء = []\nالمتغير ن = 0\nطالما ن < 300000:\n    أجزاء.append(\"ع\" + نص(ن))\n    ن += 1\nالمتغير كبير = \",\".join(أجزاء)\nاطبع len(كبير.split(\",\"))\n",
     "p = []\nn = 0\nwhile n < 300000:\n    p.append('ع' + str(n))\n    n += 1\nbig = ','.join(p)\nprint(len(big.split(',')))\n"),
    ("concat", "text", "تجميع نص حرف بحرف (600 ألف)",
     "المتغير ن = \"\"\nلكل ع في range(600000):\n    ن += \"أ\"\nاطبع len(ن)\n",
     "s = ''\nfor i in range(600000):\n    s += 'أ'\nprint(len(s))\n"),
    ("count_chars", "text", "عدّ الحروف في نص طويل (1.8 مليون)",
     "المتغير نصه = \"مرحبا بالعالم \" * 150000\nالمتغير عدد = 0\nلكل ح في نصه:\n    لو ح == \"ا\":\n        عدد += 1\nاطبع عدد\n",
     "t = 'مرحبا بالعالم ' * 150000\nc = 0\nfor ch in t:\n    if ch == 'ا':\n        c += 1\nprint(c)\n"),
    ("format", "text", "تنسيق نصوص f-string (400 ألف)",
     "المتغير ط = 0\nلكل ن في range(400000):\n    ط += len(f\"رقم {ن} من {ن * 2}\")\nاطبع ط\n",
     "t = 0\nfor n in range(400000):\n    t += len(f'رقم {n} من {n * 2}')\nprint(t)\n"),
    ("replace", "text", "استبدال وتحويل حالة (200 ألف)",
     "المتغير ن = 0\nلكل ك في range(200000):\n    ن += len((\"Hello World \" + نص(ك)).replace(\"o\", \"0\").upper())\nاطبع ن\n",
     "n = 0\nfor k in range(200000):\n    n += len(('Hello World ' + str(k)).replace('o', '0').upper())\nprint(n)\n"),

    ("sort", "lists", "بناء قائمة وفرزها (500 ألف)",
     "المتغير ق = []\nالمتغير ن = 0\nطالما ن < 500000:\n    ق.append((ن * 7919) % 100003)\n    ن += 1\nق.sort()\nاطبع ق[0], ق[-1]\n",
     "l = []\nn = 0\nwhile n < 500000:\n    l.append((n * 7919) % 100003)\n    n += 1\nl.sort()\nprint(l[0], l[-1])\n"),
    ("comprehension", "lists", "فهم القوائم: مربعات (مليون)",
     "المتغير م = [ع * ع لكل ع في range(1000000) لو ع % 3 == 0]\nاطبع len(م), م[-1]\n",
     "m = [i * i for i in range(1000000) if i % 3 == 0]\nprint(len(m), m[-1])\n"),
    ("bubble", "lists", "فرز الفقاعات (1500 عنصر)",
     "المتغير ق = [(ع * 7919) % 1009 لكل ع في range(1500)]\nالمتغير حجم = len(ق)\nلكل ن في range(حجم):\n    لكل ي في range(0, حجم - ن - 1):\n        لو ق[ي] > ق[ي + 1]:\n            ق[ي], ق[ي + 1] = ق[ي + 1], ق[ي]\nاطبع ق[0], ق[-1]\n",
     "l = [(i * 7919) % 1009 for i in range(1500)]\nn = len(l)\nfor i in range(n):\n    for j in range(0, n - i - 1):\n        if l[j] > l[j + 1]:\n            l[j], l[j + 1] = l[j + 1], l[j]\nprint(l[0], l[-1])\n"),
    ("bsearch", "lists", "بحث ثنائي (300 ألف عملية)",
     "المتغير ق = list(range(0, 600000, 2))\nالمتغير وجد = 0\nلكل هـ في range(300000):\n    المتغير ل = 0\n    المتغير ر = len(ق) - 1\n    طالما ل <= ر:\n        المتغير و = (ل + ر) // 2\n        لو ق[و] == هـ:\n            وجد += 1\n            break\n        لو ق[و] < هـ:\n            ل = و + 1\n        وإلا:\n            ر = و - 1\nاطبع وجد\n",
     "l = list(range(0, 600000, 2))\nf = 0\nfor t in range(300000):\n    lo = 0\n    hi = len(l) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n        if l[mid] == t:\n            f += 1\n            break\n        if l[mid] < t:\n            lo = mid + 1\n        else:\n            hi = mid - 1\nprint(f)\n"),
    ("matrix", "lists", "ضرب مصفوفات (100 × 100)",
     "المتغير ح = 100\nالمتغير أ = [[(ص * ع) % 7 for ع in range(ح)] for ص in range(ح)]\nالمتغير ب = [[(ص + ع) % 5 for ع in range(ح)] for ص in range(ح)]\nالمتغير ن = [[0] * ح for _ in range(ح)]\nلكل ص في range(ح):\n    لكل ع في range(ح):\n        المتغير ج = 0\n        لكل ك في range(ح):\n            ج += أ[ص][ك] * ب[ك][ع]\n        ن[ص][ع] = ج\nاطبع ن[3][4], ن[ح - 1][ح - 1]\n",
     "s = 100\na = [[(r * c) % 7 for c in range(s)] for r in range(s)]\nb = [[(r + c) % 5 for c in range(s)] for r in range(s)]\nm = [[0] * s for _ in range(s)]\nfor r in range(s):\n    for c in range(s):\n        t = 0\n        for k in range(s):\n            t += a[r][k] * b[k][c]\n        m[r][c] = t\nprint(m[3][4], m[s - 1][s - 1])\n"),

    ("dict", "maps", "قاموس: إدخال وبحث (300 ألف)",
     "المتغير د = {}\nالمتغير ن = 0\nطالما ن < 300000:\n    د[ن] = ن * 2\n    ن += 1\nالمتغير ع = 0\nن = 0\nطالما ن < 300000:\n    ع += د[ن]\n    ن += 1\nاطبع ع\n",
     "d = {}\nn = 0\nwhile n < 300000:\n    d[n] = n * 2\n    n += 1\nt = 0\nn = 0\nwhile n < 300000:\n    t += d[n]\n    n += 1\nprint(t)\n"),
    ("wordfreq", "maps", "تكرار الكلمات في قاموس (600 ألف)",
     "المتغير كلمات = [\"كلمة\" + نص(ع % 500) لكل ع في range(600000)]\nالمتغير تكرار = {}\nلكل ك في كلمات:\n    تكرار[ك] = تكرار.get(ك, 0) + 1\nاطبع len(تكرار), max(تكرار.values())\n",
     "w = ['كلمة' + str(i % 500) for i in range(600000)]\nf = {}\nfor x in w:\n    f[x] = f.get(x, 0) + 1\nprint(len(f), max(f.values()))\n"),
    ("sets", "maps", "المجموعات: تقاطع واتحاد (500 ألف)",
     "المتغير أ = set(range(0, 500000, 2))\nالمتغير ب = set(range(0, 500000, 3))\nاطبع len(أ & ب), len(أ | ب), len(أ - ب)\n",
     "a = set(range(0, 500000, 2))\nb = set(range(0, 500000, 3))\nprint(len(a & b), len(a | b), len(a - b))\n"),

    ("objects", "objects", "إنشاء كائنات (300 ألف)",
     "صنف نقطة:\n    دالة_إنشاء(ذات, س, ص):\n        ذات.س = س\n        ذات.ص = ص\n    دالة مجموع(ذات):\n        ارجع ذات.س + ذات.ص\nالمتغير ك = 0\nلكل ن في range(300000):\n    ك += نقطة(ن, 1).مجموع()\nاطبع ك\n",
     "class P:\n    def __init__(self, x, y):\n        self.x = x\n        self.y = y\n    def total(self):\n        return self.x + self.y\nk = 0\nfor n in range(300000):\n    k += P(n, 1).total()\nprint(k)\n"),
    ("inherit", "objects", "وراثة وطرق (700 ألف استدعاء)",
     "صنف حيوان:\n    دالة_إنشاء(ذات, ق):\n        ذات.ق = ق\n    دالة قوة(ذات):\n        ارجع ذات.ق\nصنف كلب(حيوان):\n    دالة قوة(ذات):\n        ارجع ذات.ق * 2\nالمتغير ك = كلب(3)\nالمتغير م = 0\nلكل ن في range(700000):\n    م += ك.قوة()\nاطبع م\n",
     "class A:\n    def __init__(self, p):\n        self.p = p\n    def power(self):\n        return self.p\nclass D(A):\n    def power(self):\n        return self.p * 2\nk = D(3)\nm = 0\nfor n in range(700000):\n    m += k.power()\nprint(m)\n"),

    ("file_io", "data", "كتابة وقراءة ملف (100 ألف سطر)",
     "استورد os, tempfile\nالمتغير مسار = os.path.join(tempfile.gettempdir(), \"apl_bench_io.txt\")\nمع open(مسار, \"w\", encoding=\"utf-8\") كـ ف:\n    لكل ن في range(100000):\n        ف.write(\"سطر رقم \" + نص(ن) + \"\\n\")\nمع open(مسار, encoding=\"utf-8\") كـ ف:\n    المتغير عدد = len(ف.readlines())\nos.remove(مسار)\nاطبع عدد\n",
     "import os, tempfile\np = os.path.join(tempfile.gettempdir(), 'apl_bench_io.txt')\nwith open(p, 'w', encoding='utf-8') as f:\n    for n in range(100000):\n        f.write('سطر رقم ' + str(n) + '\\n')\nwith open(p, encoding='utf-8') as f:\n    c = len(f.readlines())\nos.remove(p)\nprint(c)\n"),
    ("json", "data", "JSON: تحويل وقراءة (60 ألف عنصر)",
     "استورد json\nالمتغير بيانات = [{\"رقم\": ن, \"اسم\": \"عنصر\" + نص(ن), \"قيم\": [ن, ن + 1]} لكل ن في range(60000)]\nالمتغير نص_ج = json.dumps(بيانات, ensure_ascii=False)\nاطبع len(json.loads(نص_ج))\n",
     "import json\nd = [{'رقم': n, 'اسم': 'عنصر' + str(n), 'قيم': [n, n + 1]} for n in range(60000)]\nt = json.dumps(d, ensure_ascii=False)\nprint(len(json.loads(t)))\n"),
    ("sha", "data", "تشفير SHA-256 (118 ميجا)",
     "استورد hashlib\nالمتغير ب = b\"apl\" * 6000000\nاطبع hashlib.sha256(ب).hexdigest()[:16]\n",
     "import hashlib\nb = b'apl' * 6000000\nprint(hashlib.sha256(b).hexdigest()[:16])\n"),
    ("zlib", "data", "ضغط البيانات (10 ميجا)",
     "استورد zlib\nالمتغير ب = \"بيانات للضغط \".encode(\"utf-8\") * 500000\nاطبع len(zlib.decompress(zlib.compress(ب, 6))) == len(ب)\n",
     "import zlib\nb = 'بيانات للضغط '.encode('utf-8') * 500000\nprint(len(zlib.decompress(zlib.compress(b, 6))) == len(b))\n"),
]

# Seconds the reference machine needs for each test, Python side and APL side
# (start-up included). Measured with tools/calibrate_bench.py.
REFERENCE = {
 "sum_loop": {
  "py": 0.534,
  "apl": 0.6698
},
 "nested": {
  "py": 0.1215,
  "apl": 0.1942
},
 "collatz": {
  "py": 0.6571,
  "apl": 0.7135
},
 "sieve": {
  "py": 0.2018,
  "apl": 0.311
},
 "float_math": {
  "py": 0.1896,
  "apl": 0.2711
},
 "gcd": {
  "py": 0.1484,
  "apl": 0.2309
},
 "fib": {
  "py": 0.0677,
  "apl": 0.1457
},
 "hanoi": {
  "py": 0.227,
  "apl": 0.2992
},
 "call_loop": {
  "py": 0.1917,
  "apl": 0.2782
},
 "closure": {
  "py": 0.0532,
  "apl": 0.1317
},
 "ackermann": {
  "py": 0.015,
  "apl": 0.0919
},
 "join_split": {
  "py": 0.1086,
  "apl": 0.1986
},
 "concat": {
  "py": 0.0637,
  "apl": 0.1332
},
 "count_chars": {
  "py": 0.1215,
  "apl": 0.1985
},
 "format": {
  "py": 0.12,
  "apl": 0.2013
},
 "replace": {
  "py": 0.0669,
  "apl": 0.1465
},
 "sort": {
  "py": 0.1385,
  "apl": 0.2435
},
 "comprehension": {
  "py": 0.0505,
  "apl": 0.1331
},
 "bubble": {
  "py": 0.17,
  "apl": 0.2524
},
 "bsearch": {
  "py": 1.1126,
  "apl": 1.2186
},
 "matrix": {
  "py": 0.1439,
  "apl": 0.226
},
 "dict": {
  "py": 0.0858,
  "apl": 0.1704
},
 "wordfreq": {
  "py": 0.2032,
  "apl": 0.3069
},
 "sets": {
  "py": 0.043,
  "apl": 0.1459
},
 "objects": {
  "py": 0.1047,
  "apl": 0.1856
},
 "inherit": {
  "py": 0.0864,
  "apl": 0.1677
},
 "file_io": {
  "py": 0.0442,
  "apl": 0.1305
},
 "json": {
  "py": 0.1816,
  "apl": 0.3087
},
 "sha": {
  "py": 0.015,
  "apl": 0.0982
},
 "zlib": {
  "py": 0.0672,
  "apl": 0.1442
}
}
REFERENCE_STARTUP = 0.0
