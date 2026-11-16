from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv


def init_supabase():
    load_dotenv()
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY")
    if url and key:
        try:
            from supabase import create_client

            st.session_state["supabase_client"] = create_client(url, key)
        except Exception as exc:
            st.session_state["supabase_init_error"] = str(exc)
    elif "supabase_client" not in st.session_state:
        st.session_state["supabase_init_error"] = "SUPABASE_URL dan SUPABASE_KEY belum diatur pada .env."


def require_login() -> bool:
    client = st.session_state.get("supabase_client")
    if client is None:
        st.sidebar.info("Mode demo lokal aktif")
        return True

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
