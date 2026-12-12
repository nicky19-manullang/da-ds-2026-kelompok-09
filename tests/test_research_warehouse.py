from types import SimpleNamespace

import pandas as pd
import pytest

from src.dm_analysis.storage.research_warehouse import load_research_data
import utils


class _Query:
    def __init__(self, rows):
        self.rows = rows
        self.start = 0
        self.end = 999

    def select(self, _columns):
        return self

    def order(self, _column):
        return self

    def range(self, start, end):
        self.start, self.end = start, end
        return self

    def execute(self):
        return SimpleNamespace(data=self.rows[self.start : self.end + 1])


class _Client:
    def __init__(self, tables):
        self.tables = tables
        self.postgrest = SimpleNamespace(auth=lambda _token: None)

    def table(self, name):
        return _Query(self.tables[name])


def _warehouse_tables():
    flags = {
        "has_ulcer": True,
        "has_neuropathy": False,
        "has_retinopathy": False,
        "has_nephropathy": False,
        "has_ckd": False,
        "has_hypertension": True,
        "has_chf": False,
        "has_copd": False,
        "has_cad": True,
    }
    return {
        "wh_dim_patient": [
            {
                "patient_key": 1,
                "patient_id": "P0001",
                "gender": "P",
                "age_first": 55,
                "age_group": "50-59",
                "age_unusual": False,
            }
        ],
        "wh_fact_patient_outcome": [
            {
                "patient_key": 1,
                "y1_complication_history": True,
                "y2_inpatient_history": False,
                "hypertension": True,
                "chf": False,
                "copd": False,
                "coronary_artery_disease": True,
                "comorbidity_count": 2,
                "unique_visit_days": 1,
            }
        ],
        "wh_fact_visit": [
            {
                "visit_key": 1,
                "patient_key": 1,
                "date_key": 20240101,
                "service_key": 1,
                "diagnosis_profile_key": 1,
                "length_of_stay_days": None,
            }
        ],
        "wh_dim_date": [{"date_key": 20240101, "full_date": "2024-01-01"}],
        "wh_dim_service": [
            {"service_key": 1, "service_code": "RJ", "unit": "IRJ", "clinic": "DALAM"}
        ],
        "wh_dim_diagnosis_profile": [
            {"diagnosis_profile_key": 1, **flags}
        ],
    }


def test_reconstructs_stage05_tables_from_warehouse():
    patients, visits = load_research_data(_Client(_warehouse_tables()))

    assert patients.loc[0, "id_pasien"] == "P0001"
    assert patients.loc[0, "Y1"] == 1
    assert patients.loc[0, "ht"] == 1
    assert visits.loc[0, "id_pasien"] == "P0001"
    assert visits.loc[0, "layanan"] == "RJ"
    assert visits.loc[0, "ada_ulkus"] == 1
    assert pd.Timestamp(visits.loc[0, "tgl_masuk"]) == pd.Timestamp("2024-01-01")


def test_rejects_empty_or_incomplete_warehouse_table():
    tables = _warehouse_tables()
    tables["wh_fact_visit"] = []

    with pytest.raises(ValueError, match="wh_fact_visit"):
        load_research_data(_Client(tables))


def test_configured_remote_backend_uses_authenticated_client(monkeypatch):
    client = _Client(_warehouse_tables())
    monkeypatch.setenv("RESEARCH_DATA_BACKEND", "supabase")
    monkeypatch.setattr(
        utils.st,
        "session_state",
        {
            "supabase_client": client,
            "auth_session": SimpleNamespace(access_token="user-jwt"),
        },
    )

    patients, visits = utils.muat_data_penelitian()

    assert patients.loc[0, "id_pasien"] == "P0001"
    assert visits.loc[0, "layanan"] == "RJ"


def test_remote_backend_fails_closed_without_login_token(monkeypatch):
    monkeypatch.setenv("RESEARCH_DATA_BACKEND", "supabase")
    monkeypatch.setattr(utils.st, "session_state", {"supabase_client": _Client({})})

    with pytest.raises(utils.ResearchDataAccessError, match="Sesi Supabase aktif"):
        utils.muat_data_penelitian()
