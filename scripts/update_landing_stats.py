#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""update_landing_stats.py — تحديث أرقام صفحة الهبوط على gh-pages.

المصادر بعد إعادة الهيكلة:
  - المكتبات: data/libraries.json في مستودع APL (فهرس ريبوهات apl-<name>).
  - الأمثلة: ملفات examples/*.apl في مستودع APL-Examples.
يكتب stats.json في فرع gh-pages ويحدّث الأرقام الثابتة في index.html (وصف ميتا،
عدادات data-to، وعنوان قسم المكتبات). تُشغّله workflow Landing stats بعد كل دفع إلى main.

الاستخدام:
    python scripts/update_landing_stats.py <apl_checkout> <examples_checkout> <ghpages_checkout>
"""

import glob
import json
import os
import re
import sys


def main() -> int:
    main_dir, examples_dir, site_dir = sys.argv[1], sys.argv[2], sys.argv[3]

    with open(os.path.join(main_dir, "data", "libraries.json"), encoding="utf-8") as handle:
        catalog = json.load(handle)
    names = [item["name"] for item in catalog]
    n_libs = len(names)

    n_examples = len(glob.glob(os.path.join(examples_dir, "examples", "*.apl")))

    stats = {"libs": n_libs, "libNames": names, "examples": n_examples}
    with open(os.path.join(site_dir, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=1)
        f.write("\n")

    index_path = os.path.join(site_dir, "index.html")
    with open(index_path, encoding="utf-8") as handle:
        lines = handle.read().split("\n")
    for i, line in enumerate(lines):
        if "مكتبة مترجمة بالكامل" in line:
            lines[i] = re.sub(r'data-to="\d+"', f'data-to="{n_libs}"', line)
        elif "مثال جاهز، كلها مختبرة" in line:
            lines[i] = re.sub(r'data-to="\d+"', f'data-to="{n_examples}"', line)
        elif "<em>" in line and "مكتبة بالعربي" in line:
            lines[i] = re.sub(r"<em>\d+</em>", f"<em>{n_libs}</em>", line)
        elif 'name="description"' in line:
            lines[i] = re.sub(r"\d+ مكتبة و\d+ مثالاً", f"{n_libs} مكتبة و{n_examples} مثالاً", line)
    with open(index_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))

    print(f"libs={n_libs} examples={n_examples} libNames={len(names)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
