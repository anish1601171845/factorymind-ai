FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libpq-dev curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# Seed + ingest on first boot, then serve. Idempotent (seed/ingest both
# clear-and-reload), so re-running the container is safe.
CMD sh -c "python -m app.database.seed && python -m app.rag.ingest && uvicorn app.main:app --host 0.0.0.0 --port 8000"
