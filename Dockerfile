# APL بدون تثبيت: docker run --rm -v "$PWD":/work ghcr.io/ammarbasha2011/apl شغل hello.apl
# اللغة مبنية على مكتبة Python القياسية بس، فالصورة فيها Python والمفسّر ومفيش حاجة تانية.
FROM python:3.11-slim

ENV PYTHONIOENCODING=utf-8 \
    PYTHONUTF8=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LANG=C.UTF-8 \
    APL_HOME=/home/apl/.apl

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
