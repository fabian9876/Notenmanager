FROM python:3.12-slim AS builder

WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12-slim

ARG INSTALL_TESSERACT=0
# HTTPS-Mirror, falls Port 80 blockiert ist
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g; s|http://security.debian.org|https://security.debian.org|g' /etc/apt/sources.list.d/*.sources /etc/apt/sources.list 2>/dev/null; \
    apt-get update && apt-get install -y --no-install-recommends \
    poppler-utils \
    $(if [ "$INSTALL_TESSERACT" = "1" ]; then echo "tesseract-ocr tesseract-ocr-deu"; fi) \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 1000 app && useradd -u 1000 -g 1000 -m -s /bin/sh app

COPY --from=builder /install /usr/local

WORKDIR /app
COPY --chown=app:app . .

RUN sed -i 's/\r$//' docker-entrypoint.sh && chmod +x docker-entrypoint.sh

ENV NM_DATA_DIR=/data \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
EXPOSE 6534
VOLUME ["/data"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:6534/api/status', timeout=3)" || exit 1

ENTRYPOINT ["/app/docker-entrypoint.sh"]
