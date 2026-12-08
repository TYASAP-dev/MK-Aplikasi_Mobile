"""Pengiriman pesan ke Firebase Cloud Messaging (HTTP v1).

Sama seperti notification_sender (materi 7):
  1. Service account → Access Token OAuth 2.0 (dibantu library google-auth)
  2. POST https://fcm.googleapis.com/v1/projects/{project_id}/messages:send
"""
import json

import requests
from google.auth.transport.requests import Request
from google.oauth2 import service_account

from config import Config

FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
CHANNEL_ID = "high_importance_channel"  # harus sama dengan aplikasi Flutter

_credentials = None  # disimpan agar access token dipakai ulang selama masih berlaku


def _get_credentials():
    global _credentials
    if _credentials is None:
        if not Config.SERVICE_ACCOUNT_FILE.exists():
            raise RuntimeError(
                "File service-account.json tidak ditemukan. Taruh di folder notification_api/ "
                "atau notification_sender/, atau isi SERVICE_ACCOUNT_FILE di .env"
            )
        _credentials = service_account.Credentials.from_service_account_file(
            str(Config.SERVICE_ACCOUNT_FILE), scopes=[FCM_SCOPE]
        )
    return _credentials


def get_project_id() -> str:
    return _get_credentials().project_id


def _get_access_token() -> str:
    creds = _get_credentials()
    if not creds.valid:  # belum ada token / sudah kedaluwarsa
        creds.refresh(Request())
    return creds.token


def build_message(target_key: str, target_value: str, title: str, body: str,
                  image: str | None = None, data: dict | None = None) -> dict:
    """target_key = "token" atau "topic"."""
    message = {
        target_key: target_value,
        "notification": {"title": title, "body": body},
        "android": {"priority": "high", "notification": {"channel_id": CHANNEL_ID}},
    }
    if image:
        message["notification"]["image"] = image
    if data:
        # FCM mewajibkan semua nilai di "data" berupa STRING
        message["data"] = {str(k): str(v) for k, v in data.items()}
    return message


def send(message: dict) -> tuple[int, dict]:
    """Kirim satu pesan. Mengembalikan (status_code, isi_respons)."""
    resp = requests.post(
        f"https://fcm.googleapis.com/v1/projects/{get_project_id()}/messages:send",
        headers={
            "Authorization": f"Bearer {_get_access_token()}",
            "Content-Type": "application/json; charset=utf-8",
        },
        data=json.dumps({"message": message}),
        timeout=30,
    )
    try:
        body = resp.json()
    except ValueError:
        body = {"raw": resp.text}
    return resp.status_code, body


def is_token_dead(status: int, body: dict) -> bool:
    """True jika token sudah tidak berlaku (app di-uninstall / token diganti)."""
    if status == 404:
        return True
    text = json.dumps(body)
    # 400 karena format token salah juga berarti token tidak bisa dipakai
    return "UNREGISTERED" in text or "not a valid FCM registration token" in text
