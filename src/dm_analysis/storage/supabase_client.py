import os

from dotenv import load_dotenv
from supabase import Client, create_client


def get_supabase_client() -> Client:
    """Membuat client Supabase; belum melakukan operasi baca/tulis data."""
    load_dotenv()
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL dan SUPABASE_KEY harus diatur di environment.")
    return create_client(url, key)
