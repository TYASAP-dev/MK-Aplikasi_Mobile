"""Koneksi ke MySQL menggunakan PyMySQL (tanpa ORM, SQL ditulis langsung).

Satu koneksi dibuka per request (disimpan di flask.g) dan ditutup
otomatis setelah request selesai.
"""
import pymysql
from flask import g

from config import Config


def get_db():
    if "db" not in g:
        g.db = pymysql.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_NAME,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,  # hasil query berupa dict
            autocommit=True,
        )
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query_all(sql: str, params=()) -> list[dict]:
    """SELECT banyak baris."""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def query_one(sql: str, params=()) -> dict | None:
    """SELECT satu baris (atau None jika tidak ada)."""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def execute(sql: str, params=()) -> int:
    """INSERT / UPDATE / DELETE.
    Mengembalikan id baru (untuk INSERT) atau jumlah baris yang berubah."""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.lastrowid or cur.rowcount
