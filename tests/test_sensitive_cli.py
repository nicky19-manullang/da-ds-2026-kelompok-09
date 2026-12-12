import importlib.util
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("filename", "argv"),
    [
        ("01_gabung.py", ["01_gabung.py", "--input", "missing.xlsx"]),
        ("02_bersih.py", ["02_bersih.py", "--input", "missing.csv"]),
        ("03_anonim.py", ["03_anonim.py", "--input", "missing.csv"]),
    ],
)
def test_direct_sensitive_stage_requires_confirmation(monkeypatch, filename, argv):
    module = _load_module(f"stage_{filename[:2]}", ROOT / "src" / filename)
    monkeypatch.setattr(sys, "argv", argv)

    with pytest.raises(SystemExit) as error:
        module.main()

    assert error.value.code == 2


def test_pipeline_requires_confirmation_before_launching_stage(monkeypatch):
    pipeline = _load_module("research_pipeline", ROOT / "etl" / "run_pipeline.py")
    monkeypatch.setattr(sys, "argv", ["run_pipeline.py", "--through", "3"])
    monkeypatch.setattr(
        pipeline.subprocess,
        "run",
        lambda *_args, **_kwargs: pytest.fail("A stage must not run without confirmation."),
    )

    with pytest.raises(SystemExit) as error:
        pipeline.main()

    assert error.value.code == 2


def test_pipeline_passes_confirmation_to_each_sensitive_stage(monkeypatch):
    pipeline = _load_module("research_pipeline_confirmed", ROOT / "etl" / "run_pipeline.py")
    commands = []
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_pipeline.py",
            "--input",
            "source.xlsx",
            "--through",
            "3",
            "--allow-sensitive-processing",
        ],
    )
    monkeypatch.setattr(
        pipeline.subprocess,
        "run",
        lambda command, **_kwargs: commands.append(command),
    )

    pipeline.main()

    assert len(commands) == 3
    assert all("--allow-sensitive-processing" in command for command in commands)


def test_legacy_upload_requires_confirmation_before_admin_client(monkeypatch):
    uploader = _load_module(
        "legacy_csv_uploader", ROOT / "scripts" / "upload_csv_to_supabase.py"
    )
    monkeypatch.setattr(sys, "argv", ["upload_csv_to_supabase.py"])
    called = False

    def admin_client():
        nonlocal called
        called = True
        raise AssertionError("Admin client must not be created without confirmation.")

    monkeypatch.setattr(uploader, "get_admin_client", admin_client)

    with pytest.raises(SystemExit) as error:
        uploader.main()

    assert error.value.code == 2
    assert called is False
