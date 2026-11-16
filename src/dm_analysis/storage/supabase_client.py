"""Klien Supabase untuk Dashboard DM RSUD Porsea."""
from __future__ import annotations

import os
from typing import Optional

from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv()


def is_configured() -> bool:
    """True bila SUPABASE_URL dan SUPABASE_KEY terisi."""
    return bool(os.getenv("SUPABASE_URL")) and bool(os.getenv("SUPABASE_KEY"))


def get_client(access_token: Optional[str] = None) -> Client:
    """Buat klien Supabase memakai anon key.

    Jika access_token (JWT user yang sudah login) diberikan, query ke tabel
    akan berjalan sebagai user tersebut sehingga kebijakan RLS berlaku.
    """
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL dan SUPABASE_KEY belum diisi di .env")

    client = create_client(url, key)
    if access_token:
        client.postgrest.auth(access_token)
    return client


def get_admin_client() -> Client:
    """Klien service_role (melewati RLS). Hanya untuk script upload lokal.

    JANGAN dipakai di aplikasi Streamlit dan jangan commit key-nya.
    """
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_KEY")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL dan SUPABASE_SERVICE_KEY belum diisi di .env")
    return create_client(url, key)


def sign_in(email: str, password: str) -> dict:
    """Login email/password. Mengembalikan user_id, email, dan access_token."""
    client = get_client()
    res = client.auth.sign_in_with_password({"email": email, "password": password})
    return {
        "user_id": res.user.id,
        "email": res.user.email,
        "access_token": res.session.access_token,
        "refresh_token": res.session.refresh_token,
    }


def sign_out(access_token: Optional[str] = None) -> None:
    try:
        get_client(access_token).auth.sign_out()
    except Exception:
        pass