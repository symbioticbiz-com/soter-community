FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    LOGOS_API_HOST=0.0.0.0 \
    LOGOS_API_PORT=8000

WORKDIR /app

RUN addgroup --system logos && adduser --system --ingroup logos logos

COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN pip install --no-cache-dir ".[api]"

USER logos

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/v1/health', timeout=2)" || exit 1

CMD ["uvicorn", "logos.api:app", "--host", "0.0.0.0", "--port", "8000"]
