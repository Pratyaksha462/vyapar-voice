FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY static ./static
# Reference data lives OUTSIDE /app/data, which is the SQLite volume mount (it would hide these files).
COPY data ./reference_data

RUN mkdir -p /app/data

# The public URL opens on the story page (static/landing.html); the product is at /app.
# Set LANDING_AT_ROOT=false to make / open the product directly.
ENV LANDING_AT_ROOT=true

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
