# syntax=docker/dockerfile:1

# --- build stage: produce wheels for the package (+ prod extra) and its dependencies ---
FROM python:3.12-slim AS builder
ENV PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --upgrade pip build \
    && pip wheel --wheel-dir /wheels ".[prod]"

# --- runtime stage: slim, non-root, migrates then serves ---
FROM python:3.12-slim AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN groupadd --system app && useradd --system --gid app --home /app app
WORKDIR /app
COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir --no-index --find-links=/wheels "boq-backend[prod]" \
    && rm -rf /wheels
COPY alembic.ini ./
COPY alembic ./alembic
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
# Create the storage dir owned by the non-root user so a mounted named volume
# initializes with writable ownership (otherwise the volume is root-owned).
RUN chmod +x /usr/local/bin/docker-entrypoint.sh \
    && mkdir -p /data/ifc-storage \
    && chown -R app:app /app /data
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status == 200 else 1)"
ENTRYPOINT ["docker-entrypoint.sh"]
