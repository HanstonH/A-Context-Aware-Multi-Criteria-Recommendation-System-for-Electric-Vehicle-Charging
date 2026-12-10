# Built from the repo root (see railway.json) so it can include database/ev_charging.db.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /srv

COPY backend/requirements.txt backend/requirements.txt
# Exact versions with hashes (generated from requirements.in), so every build is identical.
RUN pip install --require-hashes -r backend/requirements.txt

COPY backend/ backend/
COPY database/ev_charging.db database/ev_charging.db

RUN useradd --create-home app && chown -R app /srv
USER app

# For plain Docker runs; Railway uses healthcheckPath in railway.json instead.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\", \"8000\")}/api/health', timeout=4)" || exit 1

# gunicorn.conf.py binds to Railway's $PORT.
CMD ["gunicorn", "-c", "backend/gunicorn.conf.py", "backend.server:app"]
