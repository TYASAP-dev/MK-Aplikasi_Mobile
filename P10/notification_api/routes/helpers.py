"""Fungsi bantu yang dipakai beberapa route."""
import json
import re

USER_FIELDS = (
    "id, firebase_uid, email, name, nim, prodi, angkatan, phone, photo_url, "
    "role, is_active, last_login_at, created_at, updated_at"
)

PHONE_RE = re.compile(r"^[0-9+\-\s]{8,20}$")
NIM_RE = re.compile(r"^[0-9A-Za-z]{5,20}$")
ROLES = ("mahasiswa", "dosen", "admin")


def clean_user(row: dict | None) -> dict | None:
    if row is None:
        return None
    row = dict(row)
    row["is_active"] = bool(row.get("is_active"))
    return row


def clean_notification(row: dict) -> dict:
    row = dict(row)
    row["data"] = json.loads(row["data"]) if row.get("data") else {}
    if "is_read" in row:
        row["is_read"] = bool(row["is_read"])
    return row


def validate_profile(body: dict, admin: bool = False) -> tuple[dict, dict]:
    """Validasi field profil. Mengembalikan (data_bersih, errors).
    Hanya field yang DIKIRIM yang ikut diubah (partial update)."""
    allowed = ["name", "nim", "prodi", "angkatan", "phone"]
    if admin:
        allowed += ["role", "is_active"]

    data, errors = {}, {}
    for field in allowed:
        if field not in body:
            continue
        value = body[field]
        if isinstance(value, str):
            value = value.strip() or None
        data[field] = value

    if "name" in data and data["name"] is not None and len(data["name"]) > 100:
        errors["name"] = "Nama maksimal 100 karakter"
    if data.get("nim") is not None and not NIM_RE.match(str(data["nim"])):
        errors["nim"] = "NIM 5-20 karakter, hanya huruf/angka"
    if data.get("phone") is not None and not PHONE_RE.match(str(data["phone"])):
        errors["phone"] = "Nomor HP tidak valid"
    if data.get("angkatan") is not None:
        try:
            data["angkatan"] = int(data["angkatan"])
            if not 1990 <= data["angkatan"] <= 2100:
                raise ValueError
        except (TypeError, ValueError):
            errors["angkatan"] = "Angkatan harus tahun, contoh 2024"
    if "role" in data and data["role"] not in ROLES:
        errors["role"] = f"Role harus salah satu dari {', '.join(ROLES)}"
    if "is_active" in data:
        data["is_active"] = 1 if data["is_active"] else 0
    return data, errors


def build_update(table: str, data: dict, where: str) -> str:
    """Buat SQL 'UPDATE table SET a=%s, b=%s WHERE ...' dari dict.
    Nama kolom berasal dari daftar 'allowed' (bukan input user) → aman."""
    sets = ", ".join(f"{col} = %s" for col in data)
    return f"UPDATE {table} SET {sets} WHERE {where}"
