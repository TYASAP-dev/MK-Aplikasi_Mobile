# =====================================================================
#  Image untuk notification_api (Flask + Web Admin) — Materi 8 & 9
#  Dipakai oleh docker-compose.yml (service "api").
#  Rahasia (.env & service-account.json) TIDAK ikut masuk image
#  (lihat .dockerignore); keduanya diberikan saat container berjalan.
# =====================================================================
FROM python:3.12-slim

# Log print() langsung tampil di "docker compose logs", tanpa file .pyc
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    TZ=Asia/Jakarta

WORKDIR /app

# 1. Install library dulu (layer ini di-cache selama requirements.txt tidak berubah)
COPY requirements.txt .
RUN pip install -r requirements.txt

# 2. Baru salin kode aplikasi
COPY . .

EXPOSE 5000
CMD ["python", "app.py"]
