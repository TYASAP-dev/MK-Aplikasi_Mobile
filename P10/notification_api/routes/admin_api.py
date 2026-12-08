"""API untuk WEB ADMIN (juga bisa dicoba dari Postman).

Semua endpoint di sini wajib header:  X-API-Key: <ADMIN_API_KEY dari .env>

| Method | Endpoint                    | Fungsi                                      |
|--------|-----------------------------|---------------------------------------------|
| GET    | /api/stats                  | ringkasan jumlah data                       |
| GET    | /api/users                  | daftar user (?search=&prodi=&role=&angkatan=)|
| GET    | /api/users/<id>             | detail user + device + statistik            |
| PUT    | /api/users/<id>             | ubah data user (termasuk role & is_active)  |
| DELETE | /api/users/<id>             | hapus user                                  |
| GET    | /api/prodi                  | daftar prodi yang ada (untuk dropdown)      |
| GET    | /api/devices                | daftar device + pemiliknya                  |
| DELETE | /api/devices/<id>           | hapus device                                |
| GET    | /api/notifications          | riwayat notifikasi + jumlah sudah dibaca    |
| GET    | /api/notifications/<id>     | detail + daftar penerima & status baca      |
| POST   | /api/notifications          | KIRIM notifikasi (FCM) + simpan ke database |
"""
import json

from flask import Blueprint, request
from pymysql.err import IntegrityError

import fcm
from auth import require_api_key
from db import execute, query_all, query_one
from responses import error, ok
from routes.helpers import USER_FIELDS, build_update, clean_notification, clean_user, validate_profile

bp = Blueprint("admin_api", __name__, url_prefix="/api")


@bp.before_request
@require_api_key
def _check_api_key():
    """Dijalankan sebelum SETIAP endpoint di blueprint ini.
    Jika API key salah, respons 401 langsung dikembalikan."""
    return None


# ----------------------------------------------------------------- STATS
@bp.get("/stats")
def stats():
    row = query_one(
        "SELECT "
        " (SELECT COUNT(*) FROM users) AS users, "
        " (SELECT COUNT(*) FROM devices) AS devices, "
        " (SELECT COUNT(*) FROM notifications) AS notifications, "
        " (SELECT COUNT(*) FROM notification_recipients WHERE is_read = 0) AS unread"
    )
    return ok(row)


# ----------------------------------------------------------------- USERS
@bp.get("/users")
def list_users():
    """Contoh query parameter:
    /api/users?search=budi
    /api/users?prodi=Teknik%20Informatika&angkatan=2023&role=mahasiswa
    """
    where, params = ["1=1"], []
    search = request.args.get("search", "").strip()
    if search:
        where.append("(u.name LIKE %s OR u.email LIKE %s OR u.nim LIKE %s)")
        params += [f"%{search}%"] * 3
    for field in ("prodi", "role", "angkatan"):
        value = request.args.get(field, "").strip()
        if value:
            where.append(f"u.{field} = %s")
            params.append(value)

    rows = query_all(
        f"SELECT {', '.join('u.' + f.strip() for f in USER_FIELDS.split(','))}, "
        "COUNT(d.id) AS device_count "
        "FROM users u LEFT JOIN devices d ON d.user_id = u.id "
        f"WHERE {' AND '.join(where)} GROUP BY u.id ORDER BY u.name IS NULL, u.name, u.email",
        params,
    )
    return ok([clean_user(r) for r in rows], total=len(rows))


@bp.get("/users/<int:user_id>")
def get_user(user_id):
    user = clean_user(query_one(f"SELECT {USER_FIELDS} FROM users WHERE id = %s", (user_id,)))
    if user is None:
        return error("User tidak ditemukan", 404)
    user["devices"] = query_all(
        "SELECT id, platform, device_name, created_at, last_seen_at, "
        "CONCAT(LEFT(fcm_token, 20), '...') AS fcm_token_short "
        "FROM devices WHERE user_id = %s ORDER BY last_seen_at DESC",
        (user_id,),
    )
    user["notification_stats"] = query_one(
        "SELECT COUNT(*) AS received, COALESCE(SUM(is_read), 0) AS read_count "
        "FROM notification_recipients WHERE user_id = %s",
        (user_id,),
    )
    return ok(user)


@bp.put("/users/<int:user_id>")
def update_user(user_id):
    if query_one("SELECT id FROM users WHERE id = %s", (user_id,)) is None:
        return error("User tidak ditemukan", 404)
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return error("Body harus JSON object", 400)
    data, errors = validate_profile(body, admin=True)
    if errors:
        return error("Data tidak valid", 422, errors)
    if not data:
        return error("Tidak ada field yang diubah", 400)
    try:
        execute(build_update("users", data, "id = %s"), (*data.values(), user_id))
    except IntegrityError:
        return error("NIM sudah dipakai user lain", 409, {"nim": "NIM sudah terdaftar"})
    return get_user(user_id)


@bp.delete("/users/<int:user_id>")
def delete_user(user_id):
    if not execute("DELETE FROM users WHERE id = %s", (user_id,)):
        return error("User tidak ditemukan", 404)
    return ok(None, "User dihapus (beserta device & kotak masuknya)")


@bp.get("/prodi")
def list_prodi():
    rows = query_all(
        "SELECT prodi, COUNT(*) AS total FROM users WHERE prodi IS NOT NULL "
        "GROUP BY prodi ORDER BY prodi"
    )
    return ok(rows)


# --------------------------------------------------------------- DEVICES
@bp.get("/devices")
def list_devices():
    rows = query_all(
        "SELECT d.id, d.platform, d.device_name, d.created_at, d.last_seen_at, "
        "CONCAT(LEFT(d.fcm_token, 20), '...') AS fcm_token_short, "
        "u.id AS user_id, u.name AS user_name, u.email AS user_email "
        "FROM devices d JOIN users u ON u.id = d.user_id ORDER BY d.last_seen_at DESC"
    )
    return ok(rows, total=len(rows))


@bp.delete("/devices/<int:device_id>")
def delete_device(device_id):
    if not execute("DELETE FROM devices WHERE id = %s", (device_id,)):
        return error("Device tidak ditemukan", 404)
    return ok(None, "Device dihapus")


# --------------------------------------------------------- NOTIFICATIONS
@bp.get("/notifications")
def list_notifications():
    limit = min(request.args.get("limit", 50, type=int), 200)
    rows = query_all(
        "SELECT n.*, COUNT(r.id) AS recipient_count, COALESCE(SUM(r.is_read), 0) AS read_count "
        "FROM notifications n LEFT JOIN notification_recipients r ON r.notification_id = n.id "
        "GROUP BY n.id ORDER BY n.created_at DESC, n.id DESC LIMIT %s",
        (limit,),
    )
    for r in rows:
        r.pop("fcm_response", None)  # terlalu panjang untuk daftar
    return ok([clean_notification(r) for r in rows])


@bp.get("/notifications/<int:notification_id>")
def get_notification(notification_id):
    row = query_one("SELECT * FROM notifications WHERE id = %s", (notification_id,))
    if row is None:
        return error("Notifikasi tidak ditemukan", 404)
    notif = clean_notification(row)
    notif["fcm_response"] = json.loads(row["fcm_response"]) if row["fcm_response"] else None
    notif["recipients"] = query_all(
        "SELECT u.id AS user_id, u.name, u.email, u.nim, r.is_read, r.read_at "
        "FROM notification_recipients r JOIN users u ON u.id = r.user_id "
        "WHERE r.notification_id = %s ORDER BY r.is_read DESC, u.name",
        (notification_id,),
    )
    for rec in notif["recipients"]:
        rec["is_read"] = bool(rec["is_read"])
    return ok(notif)


@bp.post("/notifications")
def send_notification():
    """Body JSON:
    {
      "target_type": "user" | "all" | "topic",
      "user_id": 1,            ← wajib jika target_type = "user"
      "topic": "kelas",        ← wajib jika target_type = "topic"
      "title": "Judul",
      "body": "Isi pesan",
      "image": "https://...",  ← opsional
      "data": {"kategori": "pengumuman"}   ← opsional
    }
    """
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return error("Body harus JSON object", 400)

    # 1. VALIDASI
    target_type = body.get("target_type")
    title = str(body.get("title", "")).strip()
    text = str(body.get("body", "")).strip()
    image = str(body.get("image") or "").strip() or None
    data = body.get("data") or {}

    errors = {}
    if target_type not in ("user", "all", "topic"):
        errors["target_type"] = "Harus 'user', 'all', atau 'topic'"
    if not title:
        errors["title"] = "Judul wajib diisi"
    if not text:
        errors["body"] = "Isi pesan wajib diisi"
    if not isinstance(data, dict):
        errors["data"] = "data harus JSON object"
    if target_type == "topic" and not str(body.get("topic", "")).strip():
        errors["topic"] = "Nama topic wajib diisi"
    if target_type == "user" and not isinstance(body.get("user_id"), int):
        errors["user_id"] = "user_id (angka) wajib diisi"
    if errors:
        return error("Data tidak valid", 422, errors)

    # 2. TENTUKAN PENERIMA (untuk kotak masuk di database)
    if target_type == "user":
        user = query_one("SELECT id, email FROM users WHERE id = %s", (body["user_id"],))
        if user is None:
            return error("User tujuan tidak ditemukan", 404)
        recipients, target = [user["id"]], user["email"]
    else:
        # "all" dan "topic": semua user aktif dianggap penerima,
        # karena aplikasi otomatis subscribe ke topic "kelas".
        recipients = [r["id"] for r in query_all("SELECT id FROM users WHERE is_active = 1")]
        target = body["topic"].strip() if target_type == "topic" else None

    # 3. SIMPAN NOTIFIKASI + PENERIMA
    notif_id = execute(
        "INSERT INTO notifications (target_type, target, title, body, image_url, data) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (target_type, target, title, text, image, json.dumps(data, ensure_ascii=False)),
    )
    for uid in recipients:
        execute(
            "INSERT INTO notification_recipients (notification_id, user_id) VALUES (%s, %s)",
            (notif_id, uid),
        )

    # 4. KIRIM KE FCM
    # notification_id ikut dikirim agar aplikasi bisa menandai "sudah dibaca"
    payload_data = {**data, "notification_id": notif_id}
    results, sent, failed = [], 0, 0
    try:
        if target_type == "topic":
            status, resp = fcm.send(fcm.build_message("topic", target, title, text, image, payload_data))
            results.append({"topic": target, "status": status, "response": resp})
            sent, failed = (1, 0) if status == 200 else (0, 1)
        else:
            placeholders = ", ".join(["%s"] * len(recipients)) or "NULL"
            devices = query_all(
                f"SELECT d.id, d.fcm_token, u.email FROM devices d JOIN users u ON u.id = d.user_id "
                f"WHERE d.user_id IN ({placeholders})",
                recipients,
            )
            for dev in devices:
                msg = fcm.build_message("token", dev["fcm_token"], title, text, image, payload_data)
                status, resp = fcm.send(msg)
                result = {"device_id": dev["id"], "email": dev["email"], "status": status}
                if status == 200:
                    sent += 1
                else:
                    failed += 1
                    result["response"] = resp
                    if fcm.is_token_dead(status, resp):
                        execute("DELETE FROM devices WHERE id = %s", (dev["id"],))
                        result["note"] = "Token tidak berlaku → device dihapus otomatis"
                results.append(result)
    except Exception as e:  # service account hilang, internet mati, dst.
        results.append({"error": str(e)})
        failed += 1

    # 5. SIMPAN HASIL PENGIRIMAN
    execute(
        "UPDATE notifications SET sent_count = %s, failed_count = %s, fcm_response = %s WHERE id = %s",
        (sent, failed, json.dumps(results, ensure_ascii=False), notif_id),
    )

    return ok(
        {
            "id": notif_id,
            "recipient_count": len(recipients),
            "sent_count": sent,
            "failed_count": failed,
            "results": results,
        },
        "Notifikasi disimpan & dikirim" if failed == 0 else "Notifikasi disimpan, sebagian gagal dikirim",
        201,
    )
