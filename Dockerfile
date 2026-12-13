FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# The app runs as an ordinary user, never as root (V1).
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app

COPY app ./app
COPY static ./static
# Reference data lives OUTSIDE /app/data, which is the SQLite volume mount (it would hide these files).
COPY data ./reference_data

# /app/data is the SQLite volume: a NEW named volume takes this owner. A volume made by an older, root-running image is
# re-owned once by the `data-perms` service in docker-compose.yml before the app starts.
RUN mkdir -p /app/data && chown -R app:app /app/data

# The public URL opens on the story page (static/landing.html); the product is at /app.
# Set LANDING_AT_ROOT=false to make / open the product directly.
ENV LANDING_AT_ROOT=true

USER app

EXPOSE 8000

# `docker ps` shows (healthy) once the API answers; python is already in the image (the slim image has no curl).
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import os, sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT', '8000'), timeout=4).status == 200 else 1)"]

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
