"""Format respons JSON yang SERAGAM untuk semua endpoint.

Berhasil: {"success": true,  "message": "...", "data": ...}
Gagal   : {"success": false, "message": "...", "errors": {...}}
"""
from flask import jsonify


def ok(data=None, message: str = "OK", status: int = 200, **extra):
    body = {"success": True, "message": message, "data": data}
    body.update(extra)
    return jsonify(body), status


def error(message: str, status: int = 400, errors: dict | None = None):
    body = {"success": False, "message": message}
    if errors:
        body["errors"] = errors
    return jsonify(body), status
