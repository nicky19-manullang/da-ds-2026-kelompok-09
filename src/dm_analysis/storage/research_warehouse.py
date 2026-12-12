"""Load the research dashboard tables from the Supabase dimensional warehouse."""
from __future__ import annotations

from typing import Any

import pandas as pd
from supabase import Client

PAGE_SIZE = 1000
VISIT_FLAGS = {
    "has_ulcer": "ada_ulkus",
    "has_neuropathy": "ada_neuropati",
    "has_retinopathy": "ada_retinopati",
    "has_nephropathy": "ada_nefropati",
    "has_ckd": "ada_ckd",
    "has_hypertension": "ada_ht",
    "has_chf": "ada_chf",
    "has_copd": "ada_ppok",
    "has_cad": "ada_pjk",
}


def _fetch_all(client: Client, table: str, order_by: str) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    start = 0
    while True:
        response = (
            client.table(table)
            .select("*")
            .order(order_by)
            .range(start, start + PAGE_SIZE - 1)
            .execute()
        )
        batch = response.data or []
        rows.extend(batch)
        if len(batch) < PAGE_SIZE:
            break
        start += PAGE_SIZE
    return pd.DataFrame(rows)


def load_research_data(client: Client) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Reconstruct Stage 05-shaped patient and visit tables from warehouse facts."""
    patients = _fetch_all(client, "wh_dim_patient", "patient_key")
    outcomes = _fetch_all(client, "wh_fact_patient_outcome", "patient_key")
    visits = _fetch_all(client, "wh_fact_visit", "visit_key")
    dates = _fetch_all(client, "wh_dim_date", "date_key")
    services = _fetch_all(client, "wh_dim_service", "service_key")
    profiles = _fetch_all(
        client, "wh_dim_diagnosis_profile", "diagnosis_profile_key"
    )

    required = {
        "wh_dim_patient": (patients, {"patient_key", "patient_id", "gender", "age_first", "age_group", "age_unusual"}),
        "wh_fact_patient_outcome": (
            outcomes,
            {
                "patient_key",
                "y1_complication_history",
                "y2_inpatient_history",
                "hypertension",
                "chf",
                "copd",
                "coronary_artery_disease",
                "comorbidity_count",
                "unique_visit_days",
            },
        ),
        "wh_fact_visit": (
            visits,
            {"visit_key", "patient_key", "date_key", "service_key", "diagnosis_profile_key", "length_of_stay_days"},
        ),
        "wh_dim_date": (dates, {"date_key", "full_date"}),
        "wh_dim_service": (services, {"service_key", "service_code", "unit", "clinic"}),
        "wh_dim_diagnosis_profile": (
            profiles,
            {"diagnosis_profile_key", *VISIT_FLAGS},
        ),
    }
    for table, (frame, columns) in required.items():
        missing = columns - set(frame.columns)
        if frame.empty or missing:
            details = ", ".join(sorted(missing)) if missing else "tabel kosong"
            raise ValueError(f"Warehouse {table} tidak lengkap: {details}.")

    patient_outcomes = patients.merge(
        outcomes, on="patient_key", how="left", validate="one_to_one"
    )
    if patient_outcomes["y1_complication_history"].isna().any():
        raise ValueError("Ada pasien warehouse tanpa baris outcome.")
    patient_columns = {
        "patient_id": "id_pasien",
        "gender": "jk",
        "age_first": "umur_pertama",
        "age_group": "kelompok_umur_pertama",
        "age_unusual": "umur_tidak_wajar",
        "y1_complication_history": "Y1",
        "y2_inpatient_history": "Y2",
        "hypertension": "ht",
        "chf": "chf",
        "copd": "ppok",
        "coronary_artery_disease": "pjk",
        "comorbidity_count": "jumlah_komorbid",
        "unique_visit_days": "hari_kunjungan",
    }
    patients_out = patient_outcomes.rename(columns=patient_columns)[
        list(patient_columns.values())
    ].copy()
    for column in ("Y1", "Y2", "ht", "chf", "ppok", "pjk"):
        patients_out[column] = patients_out[column].astype("int8")

    patient_ids = patients[["patient_key", "patient_id"]]
    visit_rows = (
        visits.merge(patient_ids, on="patient_key", how="left", validate="many_to_one")
        .merge(
            dates[["date_key", "full_date"]],
            on="date_key",
            how="left",
            validate="many_to_one",
        )
        .merge(
            services[["service_key", "service_code", "unit", "clinic"]],
            on="service_key",
            how="left",
            validate="many_to_one",
        )
        .merge(
            profiles[["diagnosis_profile_key", *VISIT_FLAGS]],
            on="diagnosis_profile_key",
            how="left",
            validate="many_to_one",
        )
    )
    if visit_rows[["patient_id", "full_date", "service_code"]].isna().any().any():
        raise ValueError("Fakta kunjungan memiliki relasi warehouse yang yatim.")

    visit_columns = {
        "patient_id": "id_pasien",
        "service_code": "layanan",
        "full_date": "tgl_masuk",
        "unit": "unit",
        "clinic": "poli",
        "length_of_stay_days": "lama_rawat_hari",
        **VISIT_FLAGS,
    }
    visits_out = visit_rows.rename(columns=visit_columns)[
        list(visit_columns.values())
    ].copy()
    for column in VISIT_FLAGS.values():
        visits_out[column] = visits_out[column].astype("int8")

    return patients_out, visits_out
