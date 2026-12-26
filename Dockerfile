FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock README.md ./
COPY src ./src

RUN uv sync --frozen --no-dev --no-editable

RUN mkdir -p /app/data/audio

EXPOSE 7860

CMD ["sh", "-c", ".venv/bin/uvicorn toneops.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
