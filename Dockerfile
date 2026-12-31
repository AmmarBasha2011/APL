# APL بدون تثبيت:
#   docker build -t apl . && docker run --rm -v "$PWD":/work apl شغل hello.apl
# الصورة العامة ghcr.io/ammarbasha2011/apl بتتنشر بتشغيل يدوي بأمر صاحب المشروع، ولسه مش منشورة.
# اللغة مبنية على مكتبة Python القياسية بس، فالصورة فيها Python والمفسّر ومفيش حاجة تانية.
FROM python:3.11-slim

ENV PYTHONIOENCODING=utf-8 \
    PYTHONUTF8=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LANG=C.UTF-8 \
    APL_HOME=/home/apl/.apl

# تحديث حزم الـbase اللي فيها ثغرات قابلة للإصلاح (grype --only-fixed):
# libc6/libc-bin 2.41-12+deb13u5 → +deb13u6 و openssl 3.5.9 → 3.5.10.
# من غير السطر ده البوابة بتفضل حمراء على نفس الحزم في كل بناء.
# مفيش تثبيت لحزم بايثون هنا بقصد: test_dockerfile بيتأكد إن الصورة مفيهاش أي
# تثبيت بالـpip، واللغة قائمة على المكتبة القياسية بس. حزم python (wheel/pip/
# setuptools) بتتسجل في code scanning ومش بتوقف البوابة.
# setuptools اللي جاي مع ensurepip جوّاه نسخة قديمة من wheel (0.45.1) فيها
# ثغرة مسار (GHSA-8rrh-rw8j-w5fx)، ودي الحزمة الوحيدة اللي بتوصل للمستخدمين
# فعلاً. اللغة قايمة على المكتبة القياسية، فمفيش حاجة في الصورة محتاجة
# setuptools: بنشيلها بدل ما نرقّيها، عشان الصورة تفضل من غير أي تثبيت pip.
# passwd وlogin اتضافوا هنا لأن CVE-2026-150246 اتصلح في 1:4.17.5-0+deb13u1.
# libsqlite3-0 اتسمّت هنا وإحنا عارفين إن مفيش إصلاح لسه: CVE-2026-159452
# (heap overflow في FTS5) اتصلح في SQLite 3.55.0 وديبِان ١٣ لسه على 3.46.1.
# الحزمة موجودة في الصورة أصلًا كاعتماد على libpython3.11-stdlib، بس حزمة مش
# مسمّاة في السطر ده مش مضمون إنها تاخد الترقية أول ما تنزل، والتنبيه يرجع تاني.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libc6 libc-bin openssl libssl3t64 passwd login libsqlite3-0 \
    && rm -rf /var/lib/apt/lists/* \
    && pip uninstall -y setuptools

RUN useradd --create-home --uid 1000 apl
WORKDIR /opt/apl
COPY apl.py ./
COPY core ./core
COPY data ./data
COPY assets/icons ./assets/icons
RUN printf '#!/bin/sh\nexec python /opt/apl/apl.py "$@"\n' > /usr/local/bin/apl \
    && chmod +x /usr/local/bin/apl \
    && ln -s /usr/local/bin/apl /usr/local/bin/عمار

USER apl
WORKDIR /work
ENTRYPOINT ["apl"]
CMD ["نسخة"]
