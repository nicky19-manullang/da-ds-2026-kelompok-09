from pathlib import Path

import pandas as pd
import pytest

from src.dm_analysis import metode


def test_coverage_summary_returns_aggregates_without_patient_rows():
    patients = pd.DataFrame({"id_pasien": ["SYN-1", "SYN-2"]})
    visits = pd.DataFrame(
        {
            "id_pasien": ["SYN-1", "SYN-2", "SYN-2"],
            "tgl_masuk": ["2024-01-03", "2024-01-05", "2024-01-07"],
            "layanan": ["RJ", "RI", "RJ"],
        }
    )

    result = metode.coverage_summary(patients, visits)

    assert result == {
        "patients": 2,
        "visits": 3,
        "rj_visits": 2,
        "ri_visits": 1,
        "first_date": "2024-01-03",
        "last_date": "2024-01-07",
    }
    assert "id_pasien" not in result


def test_optional_columns_are_reported_by_presence_only():
    visits = pd.DataFrame({"poli": ["RJ"], "tgl_masuk": ["2024-01-03"]})

    summary = metode.optional_column_summary(visits).set_index("Kolom")

    assert summary.loc["poli", "Status"] == "Tersedia"
    assert summary.loc["unit", "Status"] == "Tidak tersedia"


def test_methodology_page_uses_shared_loader_with_synthetic_data(monkeypatch):
    streamlit_testing = pytest.importorskip("streamlit.testing.v1")
    import utils

    patients = pd.DataFrame({"id_pasien": ["SYN-1"]})
    visits = pd.DataFrame(
        {
            "id_pasien": ["SYN-1"],
            "tgl_masuk": ["2024-01-03"],
            "layanan": ["RJ"],
            "poli": ["Umum"],
        }
    )
    monkeypatch.setattr(
        utils, "muat_data_penelitian", lambda: (patients.copy(), visits.copy())
    )
    page = (
        Path(__file__).resolve().parents[1]
        / "halaman"
        / "tentang_data_metode.py"
    )
    app = streamlit_testing.AppTest.from_file(str(page), default_timeout=30).run()

    assert not app.exception
    assert any("Y1=305" in warning.value for warning in app.warning)
    assert any("sumber periode observasi" in warning.value for warning in app.warning)
