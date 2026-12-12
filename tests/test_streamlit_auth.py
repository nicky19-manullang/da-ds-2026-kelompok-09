from types import SimpleNamespace
from unittest.mock import patch

import streamlit_auth as auth


def test_missing_supabase_config_fails_closed_and_clears_session(monkeypatch):
    monkeypatch.setattr(auth, "load_dotenv", lambda: None)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    state = {
        "supabase_client": object(),
        "user": object(),
        "auth_session": object(),
    }

    with patch.object(auth.st, "session_state", state), patch.object(
        auth.st, "error"
    ) as show_error:
        auth.init_supabase()

        assert auth.require_login() is False

    assert "supabase_client" not in state
    assert "user" not in state
    assert "auth_session" not in state
    show_error.assert_called_once()


def test_supabase_init_preserves_a_valid_login_session(monkeypatch):
    monkeypatch.setattr(auth, "load_dotenv", lambda: None)
    monkeypatch.setenv("SUPABASE_URL", "https://example.invalid")
    monkeypatch.setenv("SUPABASE_KEY", "test-key")
    client = object()
    user = object()
    session = object()
    state = {"user": user, "auth_session": session}
    supabase_module = SimpleNamespace(
        create_client=lambda url, key: client
    )

    with (
        patch.object(auth.st, "session_state", state),
        patch.dict("sys.modules", {"supabase": supabase_module}),
    ):
        auth.init_supabase()

    assert state["supabase_client"] is client
    assert state["user"] is user
    assert state["auth_session"] is session


def test_supabase_init_reads_hosted_secrets_and_backend_setting(monkeypatch):
    monkeypatch.setattr(auth, "load_dotenv", lambda: None)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    client = object()
    state = {}
    secrets = {
        "SUPABASE_URL": "https://example.invalid",
        "SUPABASE_KEY": "hosted-anon-key",
        "RESEARCH_DATA_BACKEND": "supabase",
    }
    supabase_module = SimpleNamespace(create_client=lambda _url, _key: client)

    with (
        patch.object(auth.st, "session_state", state),
        patch.object(auth.st, "secrets", secrets),
        patch.dict("sys.modules", {"supabase": supabase_module}),
    ):
        auth.init_supabase()

    assert state["supabase_client"] is client
    assert state["research_data_backend"] == "supabase"


def test_login_is_allowed_only_with_supabase_client_and_session():
    state = {"supabase_client": object(), "user": {"email": "user@example.test"}}
    sidebar = SimpleNamespace(
        caption=lambda _text: None,
        button=lambda _label: False,
    )

    with (
        patch.object(auth.st, "session_state", state),
        patch.object(auth.st, "sidebar", sidebar),
    ):
        assert auth.require_login() is True
