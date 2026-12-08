"""API untuk APLIKASI FLUTTER.

Semua endpoint di sini wajib header:
    Authorization: Bearer <Firebase ID Token>
dan hanya bisa mengakses data MILIK user yang login ("me").

| Method | Endpoint                               | Fungsi                          |
|--------|----------------------------------------|---------------------------------|
| POST   | /api/me/login                          | daftar / update user saat login |
| GET    | /api/me                                | lihat profil sendiri            |
| PUT    | /api/me                                | ubah profil sendiri             |
| POST   | /api/me/devices                        | daftarkan FCM token HP ini      |
| DELETE | /api/me/devices/<fcm_token>            | hapus FCM token (saat logout)   |
| GET    | /api/me/notifications                  | kotak masuk notifikasi          |
| PATCH  | /api/me/notifications/<id>/read        | tandai satu notifikasi dibaca   |
| PATCH  | /api/me/notifications/read-all         | tandai semua dibaca             |
"""
from flask import Blueprint, g, request
from pymysql.err import IntegrityError

from auth import require_firebase_user
from db import execute, query_all, query_one
from responses import error, ok
from routes.helpers import USER_FIELDS, build_update, clean_notification, clean_user, validate_profile

bp = Blueprint("mobile_api", __name__, url_prefix="/api/me")


def _me() -> dict:
    return clean_user(query_one(f"SELECT {USER_FIELDS} FROM users WHERE id = %s", (g.user["id"],)))


def _need_login_first():
    return error("User belum terdaftar. Panggil POST /api/me/login terlebih dahulu.", 404)


# ---------------------------------------------------------------- PROFIL
@bp.post("/login")
@require_firebase_user
def login():
    """Dipanggil aplikasi setiap kali user berhasil login di Firebase.
    Jika user belum ada di MySQL → INSERT (201). Jika sudah ada → UPDATE (200)."""
    claims = g.firebase
    uid = claims["sub"]
    email = claims.get("email", "")
    name = claims.get("name")
    picture = claims.get("picture")

    if g.user is None:
        execute(
            "INSERT INTO users (firebase_uid, email, name, photo_url, last_login_at) "
            "VALUES (%s, %s, %s, %s, NOW())",
            (uid, email, name, picture),
        )
        status, message = 201, "User baru terdaftar"
    else:
        # Nama/foto dari Firebase hanya dipakai jika di MySQL masih kosong
        execute(
            "UPDATE users SET email = %s, name = COALESCE(name, %s), "
            "photo_url = COALESCE(photo_url, %s), last_login_at = NOW() WHERE firebase_uid = %s",
            (email, name, picture, uid),
        )
        status, message = 200, "Login tercatat"

    user = clean_user(query_one(f"SELECT {USER_FIELDS} FROM users WHERE firebase_uid = %s", (uid,)))
    return ok(user, message, status)


@bp.get("")
@require_firebase_user
def get_profile():
    if g.user is None:
        return _need_login_first()
    return ok(_me())


@bp.put("")
@require_firebase_user
def update_profile():
    if g.user is None:
        return _need_login_first()
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return error("Body harus JSON object", 400)

    data, errors = validate_profile(body)
    if errors:
        return error("Data tidak valid", 422, errors)
    if not data:
        return error("Tidak ada field yang diubah", 400)

    try:
        execute(build_update("users", data, "id = %s"), (*data.values(), g.user["id"]))
    except IntegrityError:
        return error("NIM sudah dipakai user lain", 409, {"nim": "NIM sudah terdaftar"})
    return ok(_me(), "Profil diperbarui")


# ---------------------------------------------------------------- DEVICE
@bp.post("/devices")
@require_firebase_user
def register_device():
    if g.user is None:
        return _need_login_first()
    body = request.get_json(silent=True) or {}
    token = str(body.get("fcm_token", "")).strip()
    if not token:
        return error("fcm_token wajib diisi", 422, {"fcm_token": "wajib diisi"})

    existing = query_one("SELECT id FROM devices WHERE fcm_token = %s", (token,))
    # Token yang sama bisa pindah pemilik (HP yang sama, ganti akun) → user_id ikut diperbarui
    execute(
        "INSERT INTO devices (user_id, fcm_token, platform, device_name) VALUES (%s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE user_id = VALUES(user_id), platform = VALUES(platform), "
        "device_name = VALUES(device_name), last_seen_at = NOW()",
        (g.user["id"], token, body.get("platform", "android"), body.get("device_name")),
    )
    device = query_one("SELECT * FROM devices WHERE fcm_token = %s", (token,))
    if existing:
        return ok(device, "Device diperbarui")
    return ok(device, "Device terdaftar", 201)


@bp.delete("/devices/<path:fcm_token>")
@require_firebase_user
def unregister_device(fcm_token):
    if g.user is None:
        return _need_login_first()
    deleted = execute(
        "DELETE FROM devices WHERE fcm_token = %s AND user_id = %s", (fcm_token, g.user["id"])
    )
    if not deleted:
        return error("Device tidak ditemukan", 404)
    return ok(None, "Device dihapus")


# --------------------------------------------------------- NOTIFIKASI
@bp.get("/notifications")
@require_firebase_user
def my_notifications():
    """Query parameter (opsional):
    ?unread=1   → hanya yang belum dibaca
    ?limit=20&offset=0 → pagination
    """
    if g.user is None:
        return _need_login_first()
    limit = min(request.args.get("limit", 20, type=int), 100)
    offset = max(request.args.get("offset", 0, type=int), 0)
    only_unread = request.args.get("unread") in ("1", "true")

    where = "r.user_id = %s" + (" AND r.is_read = 0" if only_unread else "")
    rows = query_all(
        "SELECT n.id, n.title, n.body, n.image_url, n.data, n.target_type, n.created_at, "
        "r.is_read, r.read_at "
        "FROM notification_recipients r JOIN notifications n ON n.id = r.notification_id "
        f"WHERE {where} ORDER BY n.created_at DESC, n.id DESC LIMIT %s OFFSET %s",
        (g.user["id"], limit, offset),
    )
    unread = query_one(
        "SELECT COUNT(*) AS total FROM notification_recipients WHERE user_id = %s AND is_read = 0",
        (g.user["id"],),
    )["total"]
    return ok([clean_notification(r) for r in rows], unread_count=unread)


@bp.patch("/notifications/<int:notification_id>/read")
@require_firebase_user
def mark_read(notification_id):
    if g.user is None:
        return _need_login_first()
    row = query_one(
        "SELECT is_read FROM notification_recipients WHERE notification_id = %s AND user_id = %s",
        (notification_id, g.user["id"]),
    )
    if row is None:
        return error("Notifikasi tidak ditemukan", 404)
    if not row["is_read"]:
        execute(
            "UPDATE notification_recipients SET is_read = 1, read_at = NOW() "
            "WHERE notification_id = %s AND user_id = %s",
            (notification_id, g.user["id"]),
        )
    return ok({"id": notification_id, "is_read": True}, "Ditandai sudah dibaca")


@bp.patch("/notifications/read-all")
@require_firebase_user
def mark_all_read():
    if g.user is None:
        return _need_login_first()
    changed = execute(
        "UPDATE notification_recipients SET is_read = 1, read_at = NOW() "
        "WHERE user_id = %s AND is_read = 0",
        (g.user["id"],),
    )
    return ok({"updated": changed}, f"{changed} notifikasi ditandai dibaca")
