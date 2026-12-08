"""Dua cara autentikasi API:

1. @require_api_key        → untuk WEB ADMIN.
   Client mengirim header:  X-API-Key: <kunci dari .env>

2. @require_firebase_user  → untuk APLIKASI FLUTTER.
   Client mengirim header:  Authorization: Bearer <Firebase ID Token>
   Token dibuat Firebase saat user login, lalu DIVERIFIKASI di sini
   (tanda tangan, masa berlaku, dan project-nya), jadi user tidak bisa
   mengaku-ngaku sebagai orang lain.
"""
import hmac
from functools import wraps

from flask import g, request
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

import fcm
from config import Config
from db import query_one
from responses import error

_google_request = google_requests.Request()


def require_api_key(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        key = request.headers.get("X-API-Key", "")
        if not Config.ADMIN_API_KEY:
            return error("ADMIN_API_KEY belum diisi di file .env", 500)
        if not hmac.compare_digest(key, Config.ADMIN_API_KEY):
            return error("API key tidak ada atau salah (header X-API-Key)", 401)
        return view(*args, **kwargs)

    return wrapper


def require_firebase_user(view):
    """Setelah lolos, tersedia:
    g.firebase = isi token (uid, email, name, picture, ...)
    g.user     = baris tabel users (None jika belum pernah POST /api/me/login)
    """

    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return error("Header Authorization: Bearer <token> wajib dikirim", 401)
        token = header.removeprefix("Bearer ").strip()
        try:
            claims = id_token.verify_firebase_token(
                token, _google_request, audience=fcm.get_project_id(), clock_skew_in_seconds=10
            )
        except Exception as e:  # token palsu, kedaluwarsa, atau beda project
            return error(f"Firebase ID token tidak valid: {e}", 401)

        g.firebase = claims
        g.user = query_one("SELECT * FROM users WHERE firebase_uid = %s", (claims["sub"],))
        if g.user is not None and not g.user["is_active"]:
            return error("Akun dinonaktifkan oleh admin", 403)
        return view(*args, **kwargs)

    return wrapper
