FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    APP_DATABASE=/data/reference.sqlite3

ENV HOME=/home/app
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /data && chown app:app /data && chmod 700 /data

WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt
USER app
# Bake the search model (all-MiniLM-L6-v2, ONNX) into the image so the
# server never downloads it at runtime.
RUN python -c "from chromadb.utils.embedding_functions import DefaultEmbeddingFunction as E; E()(['warm up'])"
COPY --chown=app:app app ./app

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=4)"

CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
