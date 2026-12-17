FROM python:3.13-slim-bookworm AS central
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/tradehum/src
WORKDIR /opt/tradehum
COPY web/requirements.txt web/requirements.txt
RUN pip install --no-cache-dir -r web/requirements.txt Telethon==1.44.0
COPY web web
COPY src src
COPY deploy/central.py deploy/central.py
RUN useradd --system --user-group --home-dir /opt/tradehum tradehum \
    && mkdir -p data web/data \
    && chown tradehum:tradehum data web/data \
    && install -d -m 0700 -o tradehum -g tradehum data/product_platform data/product_platform/account_runtime data/product_platform/account_runtime/configs \
    && WEB_SECRET_KEY=build-only-static-collection-no-runtime-use python web/manage.py collectstatic --noinput --verbosity 0
USER tradehum
CMD ["python", "deploy/central.py", "web"]

FROM central AS browser-tests
USER root
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/test-browsers
RUN python -m playwright install --with-deps --only-shell chromium \
    && rm -rf /var/lib/apt/lists/*
USER tradehum
