from __future__ import annotations

import os

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError
from dotenv import load_dotenv


def _setting(name: str) -> str | None:
    value = os.getenv(name)
    if value:
        return value
    try:
        return st.secrets.get(name)
    except StreamlitSecretNotFoundError:
        return None


def init_supabase():
    load_dotenv()
    url, key = _setting("SUPABASE_URL"), _setting("SUPABASE_KEY")
    backend = _setting("RESEARCH_DATA_BACKEND") or "local"
    st.session_state.pop("supabase_client", None)
    st.session_state.pop("supabase_init_error", None)
    st.session_state["research_data_backend"] = backend.strip().lower()

    if not url or not key:
        st.session_state.pop("user", None)
        st.session_state.pop("auth_session", None)
        st.session_state["supabase_init_error"] = (
            "SUPABASE_URL dan SUPABASE_KEY belum diatur."
        )
        return

    from supabase import create_client

    st.session_state["supabase_client"] = create_client(url, key)


def require_login() -> bool:
    client = st.session_state.get("supabase_client")
    if client is None:
        reason = st.session_state.get(
            "supabase_init_error", "Klien Supabase tidak tersedia."
        )
        st.error(f"Dashboard terkunci karena autentikasi Supabase gagal: {reason}")
        return False

    if st.session_state.get("user"):
        user = st.session_state["user"]
        email = getattr(user, "email", None) or (user.get("email") if isinstance(user, dict) else "")
        st.sidebar.caption(f"Masuk sebagai {email or 'pengguna'}")
        if st.sidebar.button("Keluar"):
            try:
                client.auth.sign_out()
            finally:
                st.session_state.pop("user", None)
                st.session_state.pop("auth_session", None)
                st.rerun()
        return True

    st.title("Masuk ke Dashboard DM")
    st.caption("Akun dashboard harus dibuat oleh admin RSUD Porsea.")
    with st.form("login_form"):
        email = st.text_input("Email")
        password = st.text_input("Kata sandi", type="password")
        submitted = st.form_submit_button("Masuk", type="primary")
    if submitted:
        try:
            response = client.auth.sign_in_with_password({"email": email.strip(), "password": password})
            st.session_state["auth_session"] = response.session
            st.session_state["user"] = response.user
            st.rerun()
        except Exception as exc:
            message = str(exc)
            st.error("Email atau kata sandi tidak sesuai." if "invalid" in message.lower() or "credentials" in message.lower() else f"Login gagal: {message}")
    return False
