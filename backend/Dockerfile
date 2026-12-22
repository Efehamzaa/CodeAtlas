# CodeAtlas API: depoları klonlamak için git gerekir, bu yüzden serverless yerine konteyner olarak çalışır.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000 \
    DATABASE_URL=sqlite:////app/data/codeatlas.db

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Root olmayan kullanıcı: analiz edilen yabancı kod hiçbir zaman çalıştırılmaz ama yine de en az yetkiyle çalış
RUN useradd --create-home --uid 10001 atlas \
    && mkdir -p /app/data \
    && chown -R atlas:atlas /app
USER atlas

EXPOSE 8000
# --proxy-headers: Render/Railway gibi ters vekillerin arkasında gerçek istemci IP'si (hız sınırı için) okunur
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
