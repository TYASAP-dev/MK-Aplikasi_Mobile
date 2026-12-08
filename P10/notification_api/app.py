"""
Notification API + Web Admin — Materi 8 & 9
=============================================
Satu aplikasi Flask yang melayani DUA client:
  • Web Admin (browser)  → halaman  /, /users, /devices, /history
                           data via /api/...    (header X-API-Key)
  • Aplikasi Flutter     → data via /api/me/... (header Authorization: Bearer <Firebase ID Token>)

Persiapan:
  1. Jalankan MySQL (Laragon) lalu import schema.sql (dan seed.sql jika mau data contoh)
  2. Salin .env.example menjadi .env, isi ADMIN_API_KEY
  3. pip install -r requirements.txt
Jalankan:
  python app.py      → buka http://localhost:5000
"""
import os
import socket
from datetime import date, datetime
from decimal import Decimal

from flask import Flask, request
from flask.json.provider import DefaultJSONProvider
from pymysql.err import OperationalError
from werkzeug.exceptions import HTTPException

from config import Config
from db import close_db
from responses import error, ok
from routes import admin_api, mobile_api, web


class JSONProvider(DefaultJSONProvider):
    """Tanggal dikirim dalam format ISO 8601 (2026-11-30T09:15:00),
    format yang mudah dibaca DateTime.parse() di Dart/Flutter."""

    def default(self, o):
        if isinstance(o, (datetime, date)):
            return o.isoformat()
        if isinstance(o, Decimal):
            return int(o) if o == o.to_integral_value() else float(o)
        return super().default(o)


app = Flask(__name__)
app.json = JSONProvider(app)
app.json.ensure_ascii = False
app.teardown_appcontext(close_db)

app.register_blueprint(mobile_api.bp)
app.register_blueprint(admin_api.bp)
app.register_blueprint(web.bp)


@app.get("/api/health")
def health():
    """Endpoint paling sederhana untuk cek apakah server hidup (tanpa auth)."""
    return ok({"status": "up", "server_time": datetime.now()}, "Server berjalan")


# ------------------------------------------------------------------
# Error handler: request ke /api/... SELALU dibalas JSON, bukan HTML
# ------------------------------------------------------------------
HTTP_MESSAGES = {
    400: "Request tidak valid",
    404: "Endpoint tidak ditemukan. Periksa URL-nya.",
    405: "Method HTTP tidak diizinkan untuk endpoint ini",
}


@app.errorhandler(HTTPException)
def handle_http_error(e: HTTPException):
    if request.path.startswith("/api/"):
        return error(HTTP_MESSAGES.get(e.code, e.name), e.code)
    return e


@app.errorhandler(OperationalError)
def handle_db_error(e: OperationalError):
    return error(f"Gagal terhubung ke database MySQL: {e.args[-1]}", 503)


@app.errorhandler(Exception)
def handle_unexpected(e: Exception):
    app.logger.exception(e)
    if request.path.startswith("/api/"):
        return error(f"Terjadi kesalahan di server: {e}", 500)
    return "Terjadi kesalahan di server. Lihat log di terminal.", 500


def _local_ip() -> str:
    """Cari IP laptop di jaringan WiFi (untuk diakses dari HP)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


if __name__ == "__main__":
    # Di dalam Docker, IP yang terdeteksi adalah IP container (172.x),
    # bukan IP laptop — jadi tampilkan petunjuk saja.
    in_docker = os.path.exists("/.dockerenv")
    lan_ip = "IP-LAPTOP (cek: ipconfig)" if in_docker else _local_ip()
    print("=" * 60)
    print(" Notification API + Web Admin" + ("  [Docker]" if in_docker else ""))
    print(f"  Web admin      : http://localhost:{Config.PORT}")
    print(f"  Dari emulator  : http://10.0.2.2:{Config.PORT}/api")
    print(f"  Dari HP (WiFi) : http://{lan_ip}:{Config.PORT}/api")
    print("=" * 60)
    app.run(host=Config.HOST, port=Config.PORT, debug=True)
