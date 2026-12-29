Last updated: 2026-12-29

# جرد فحوص الأمان المجدولة

كل مستودع عنده `security.yml` بجدولة أسبوعية، وآخر نتيجة جدولة ليه وحالة الـworkflow.
الجرد ده هو المصدر: بيتم إعادة توليده في الفحص الليلي بدل ما مستودع جديد يظهر من غير ما نعرف.

المصدر: بحث الكود في GitHub عن `schedule` جوه `.github/workflows` على حساب `AmmarBasha2011`،
وبعدها آخر تشغيل بـ`event=schedule` وحالة الـworkflow لكل مستودع. آخر توليد: 2026-12-28.

الإجمالي: **110** مستودع، **101** أخضر على الجدولة، **9** أحمر، وكلهم `active`.

تشغيل الاثنين 28 ديسمبر (اتعمل 13:38–13:42 UTC) قفل حساب الـ7 اللي كانوا أحمر: خمسة منهم
(`APL`، `apl-crypto_ext`، `apl-datadeep`، `apl-pydantic`، `apl-stdfull`) بقوا أخضر، و`apl-inex`
و`apl-ywp` كانوا لسه أحمر في التشغيل ده، واتصلحوا بعديه في 2026-12-28 (السطر اتسجل في
`audit-ignored.txt` والـpush على main أخضر)، والجدولة الجاية بتأكد. وسبعة مستودعات بقت أحمر، كلهم بنفس السبب:
`pip-audit` لقى `CVE-2026-137940` (GHSA-rr9w-vmjp-9cg9) في `pillow 13.0.0`، وده آخر إصدار
على PyPI، فمفيش نسخة فيها الإصلاح لسه. الشرط `pillow>=13.0.0` هياخد الإصلاح أول ما ينزل. السبعة دول لسه محتاجين
كمان تعديل في خطوة `pip-audit` في `security.yml` عشان تقرا `audit-ignored.txt` (زي apl-inex وapl-ywp)، والتوكن
الحالي مالوش صلاحية `workflow` فالتعديل ده مستني.

| المستودع | آخر نتيجة جدولة | التاريخ | الحالة |
| --- | --- | --- | --- |
| `AmmarBasha2011/APL` | success | 2026-12-28 | أخضر، اتأكد في تشغيل 28 ديسمبر بعد أحمر 21 ديسمبر |
| `AmmarBasha2011/APL-Docs` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/APL-Examples` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-acp` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-advanced` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-aiohttp` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-archive` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-argparse` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-astropy_ext` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-asyncio` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-base64` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-black` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-bokeh_ext` | failure | 2026-12-28 | أحمر، pillow CVE-2026-137940، مفيش إصدار فيه الإصلاح لسه |
| `AmmarBasha2011/apl-botdeep` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-cachetools` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-cdp_use` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-celery` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-collections` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-configparser` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-crypto_ext` | success | 2026-12-28 | أخضر، اتأكد في تشغيل 28 ديسمبر بعد أحمر 21 ديسمبر |
| `AmmarBasha2011/apl-csv` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-cv2_ext` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-dataclasses` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-datadeep` | success | 2026-12-28 | أخضر، اتأكد في تشغيل 28 ديسمبر بعد أحمر 21 ديسمبر |
| `AmmarBasha2011/apl-datafiles` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-datetime` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-decimal` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-devtools` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-docutils_ext` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-enum` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-faker` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-fastapi` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-flask` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-fractions` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-functools` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-getpass` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-hashlib` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-humanize` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-idlelib` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-ijd` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-inex` | failure | 2026-12-28 | اتصلح 2026-12-28 (السطر في audit-ignored.txt والـpush على main أخضر) — الجدولة الجاية بتأكد |
| `AmmarBasha2011/apl-itertools` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-json` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-lightgbm` | failure | 2026-12-28 | أحمر، pillow CVE-2026-137940، مفيش إصدار فيه الإصلاح لسه |
| `AmmarBasha2011/apl-logging` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-math` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-matplotlib_ext` | failure | 2026-12-28 | أحمر، pillow CVE-2026-137940، مفيش إصدار فيه الإصلاح لسه |
| `AmmarBasha2011/apl-mediadeep` | failure | 2026-12-28 | أحمر، pillow CVE-2026-137940، مفيش إصدار فيه الإصلاح لسه |
| `AmmarBasha2011/apl-more_itertools` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-mypy` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-net` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-nltk_ext` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-numdeep` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-numpy` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-openai` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-openpyxl_ext` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-operator` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-optuna` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-os` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-pandas_ext` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-pathlib` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-pkgs_ext1` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-pkgs_ext2` | failure | 2026-12-28 | أحمر، pillow CVE-2026-137940، مفيش إصدار فيه الإصلاح لسه |
| `AmmarBasha2011/apl-plotly_ext` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-polars` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-pprint` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-pydantic` | success | 2026-12-28 | أخضر، اتأكد في تشغيل 28 ديسمبر بعد أحمر 21 ديسمبر |
| `AmmarBasha2011/apl-pygdeep` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-random` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-re` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-redis` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-requests` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-scipy` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-secauth` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-secdeep` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-secrets` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-shutil` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-sortedcontainers` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-spacy` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-sphinx_ext` | failure | 2026-12-28 | أحمر، pillow CVE-2026-137940، مفيش إصدار فيه الإصلاح لسه |
| `AmmarBasha2011/apl-sqlalchemy_ext` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-sqlite3` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-statistics` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-statsmodels_ext` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-stdfull` | success | 2026-12-28 | أخضر، اتأكد في تشغيل 28 ديسمبر بعد أحمر 21 ديسمبر |
| `AmmarBasha2011/apl-stdlib_ext` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-storedeep` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-string` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-subprocess` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-sympy_ext` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-syslib` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-taskdeep` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-telegram` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-tenacity` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-textdata` | failure | 2026-12-28 | أحمر، pillow CVE-2026-137940، مفيش إصدار فيه الإصلاح لسه |
| `AmmarBasha2011/apl-textual` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-textwrap` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-threading` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-twisted_ext` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-utildeep` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-utiltools` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-uuid` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-web` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-webdeep` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-weblibs` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-webserver` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-xgboost` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-xml` | success | 2026-12-28 | أخضر |
| `AmmarBasha2011/apl-ywp` | failure | 2026-12-28 | اتصلح 2026-12-28 (السطر في audit-ignored.txt والـpush على main أخضر) — الجدولة الجاية بتأكد |
| `AmmarBasha2011/apl-zoneinfo` | success | 2026-12-28 | أخضر |

## إعادة التوليد

1. بحث الكود: `q=schedule user:AmmarBasha2011 path:.github/workflows` (كل الصفحات).
2. لكل مستودع فيه `security.yml`: `GET /repos/{owner}/{repo}/actions/workflows/security.yml` للحالة،
   و`.../runs?event=schedule&per_page=1` لآخر نتيجة جدولة.
3. أي مستودع مش `success` أو حالته مش `active` يتحط في الجدول بحالته ويتفتح له بند في تقرير الفحص الليلي.
   الـworkflow اللي GitHub بيوقفه بـ`disabled_inactivity` بيترجع بـ`PUT .../actions/workflows/{id}/enable`.

الفحوص التانية المجدولة (codeql وغيره) مش في الجدول ده.

