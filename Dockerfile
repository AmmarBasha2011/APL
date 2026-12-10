# APL بدون تثبيت: docker run --rm -v "$PWD":/work ghcr.io/ammarbasha2011/apl شغل hello.apl
# اللغة مبنية على مكتبة Python القياسية بس، فالصورة فيها Python والمفسّر ومفيش حاجة تانية.
FROM python:3.11-slim

ENV PYTHONIOENCODING=utf-8 \
    PYTHONUTF8=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LANG=C.UTF-8 \
    APL_HOME=/home/apl/.apl

# تحديث حزم الـbase اللي فيها ثغرات قابلة للإصلاح (grype --only-fixed):
# libc6/libc-bin 2.41-12+deb13u5 → +deb13u6، وwheel 0.45.1 → 0.46.2.
# من غير السطرين دول البوابة بتفضل حمراء على نفس الحزم في كل بناء.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libc6 libc-bin openssl libssl3t64 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -U "wheel>=0.46.2" "pip>=26.2.0" "setuptools>=84.1.0"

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
