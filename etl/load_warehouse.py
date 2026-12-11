"""Load the reviewed Stage 05 tables into the local SQLite dimensional warehouse."""
from __future__ import annotations

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATIENTS = ROOT / "data" / "processed" / "pasien_bersih.csv"
DEFAULT_VISITS = ROOT / "data" / "processed" / "kunjungan_bersih.csv"
DEFAULT_DATABASE = ROOT / "data" / "processed" / "warehouse.sqlite"
SCHEMA_PATH = ROOT / "warehouse" / "schema.sql"

PATIENT_COLUMNS = [
    "id_pasien", "jk", "umur_pertama", "kelompok_umur_pertama",
    "umur_tidak_wajar", "Y1", "Y2", "ht", "chf", "ppok", "pjk",
    "jumlah_komorbid", "hari_kunjungan",
]
VISIT_COLUMNS = ["id_pasien", "layanan", "tgl_masuk"]
FLAG_COLUMNS = [
    "ada_ulkus", "ada_neuropati", "ada_retinopati", "ada_nefropati",
    "ada_ckd", "ada_ht", "ada_chf", "ada_ppok", "ada_pjk",
]
COMPLICATION_COLUMNS = [
    "ada_ulkus", "ada_neuropati", "ada_retinopati", "ada_nefropati", "ada_ckd",
]
FLAG_LABELS = {
    "ada_ulkus": "ulkus",
    "ada_neuropati": "neuropati",
    "ada_retinopati": "retinopati",
    "ada_nefropati": "nefropati",
    "ada_ckd": "ckd",
    "ada_ht": "hipertensi",
    "ada_chf": "chf",
    "ada_ppok": "ppok",
    "ada_pjk": "pjk",
}
OUTCOME_COLUMNS = ["Y1", "Y2", "ht", "chf", "ppok", "pjk"]


def _require_columns(frame: pd.DataFrame, required: list[str], table: str) -> None:
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"Kolom wajib tabel {table} tidak tersedia: {', '.join(missing)}")


def _binary(series: pd.Series, column: str) -> pd.Series:
    normalized = series.astype("string").str.strip().str.lower()
    parsed = normalized.map({
        "1": 1, "1.0": 1, "true": 1,
        "0": 0, "0.0": 0, "false": 0,
    })
    if parsed.isna().any():
        raise ValueError(f"{column} wajib berisi nilai biner 0/1 atau True/False.")
    return parsed.astype("int64")


def _text_or_empty(value: Any) -> str:
    return "" if pd.isna(value) else str(value).strip()


def _optional_number(value: Any) -> int | float | None:
    if pd.isna(value) or str(value).strip() == "":
        return None
    return float(value)


def _read_inputs(patients_path: Path, visits_path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    for path in (patients_path, visits_path):
        if not path.is_file():
            raise FileNotFoundError(f"File input warehouse tidak ditemukan: {path}")
    patients = pd.read_csv(patients_path, dtype=str, encoding="utf-8-sig")
    visits = pd.read_csv(visits_path, dtype=str, encoding="utf-8-sig")
    return patients, visits


def _validate(patients: pd.DataFrame, visits: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    _require_columns(patients, PATIENT_COLUMNS, "pasien")
    _require_columns(visits, VISIT_COLUMNS + FLAG_COLUMNS, "kunjungan")
    if patients.empty or visits.empty:
        raise ValueError("Tabel pasien dan kunjungan tidak boleh kosong.")

    patients = patients.copy()
    visits = visits.copy()
    for frame, table in ((patients, "pasien"), (visits, "kunjungan")):
        frame["id_pasien"] = frame["id_pasien"].astype("string").str.strip()
        if frame["id_pasien"].isna().any() or frame["id_pasien"].eq("").any():
            raise ValueError(f"id_pasien kosong pada tabel {table}.")

    if patients["id_pasien"].duplicated().any():
        raise ValueError("id_pasien harus unik pada tabel pasien.")

    for column in OUTCOME_COLUMNS:
        patients[column] = _binary(patients[column], column)
    unusual = patients["umur_tidak_wajar"].astype("string").str.strip().str.lower()
    patients["umur_tidak_wajar"] = _binary(unusual, "umur_tidak_wajar")

    orphan_ids = set(visits["id_pasien"]) - set(patients["id_pasien"])
    if orphan_ids:
        raise ValueError(
            f"Ada {len(orphan_ids)} id_pasien kunjungan yang tidak ada pada tabel pasien."
        )
    patients_without_visits = set(patients["id_pasien"]) - set(visits["id_pasien"])
    if patients_without_visits:
        raise ValueError(
            f"Ada {len(patients_without_visits)} pasien tanpa kunjungan pada tabel kunjungan."
        )

    for column in FLAG_COLUMNS:
        visits[column] = _binary(visits[column], column)
    for column in ("Y1", "Y2"):
        if column in visits.columns:
            visits[column] = _binary(visits[column], column)
            expected = patients.set_index("id_pasien")[column]
            actual = visits[["id_pasien", column]].join(
                expected.rename("_expected"), on="id_pasien"
            )
            if actual[column].ne(actual["_expected"]).any():
                raise ValueError(f"{column} pada kunjungan tidak cocok dengan tabel pasien.")

    visits["layanan"] = visits["layanan"].astype("string").str.strip().str.upper()
    if visits["layanan"].isna().any() or visits["layanan"].eq("").any():
        raise ValueError("layanan kosong pada tabel kunjungan.")
    unknown_services = sorted(set(visits["layanan"]) - {"RJ", "RI"})
    if unknown_services:
        raise ValueError("Kode layanan tidak dikenal: " + ", ".join(unknown_services))

    patient_index = patients.set_index("id_pasien")
    y1_from_visits = (
        visits.groupby("id_pasien")[COMPLICATION_COLUMNS]
        .max()
        .max(axis=1)
        .reindex(patient_index.index)
    )
    if not y1_from_visits.astype("int64").rename("Y1").equals(patient_index["Y1"]):
        raise ValueError("Y1 pada tabel pasien tidak cocok dengan flag komplikasi kunjungan.")

    y2_from_visits = (
        visits.assign(_is_ri=visits["layanan"].eq("RI").astype("int64"))
        .groupby("id_pasien")["_is_ri"]
        .max()
        .reindex(patient_index.index)
    )
    if not y2_from_visits.astype("int64").rename("Y2").equals(patient_index["Y2"]):
        raise ValueError("Y2 pada tabel pasien tidak cocok dengan layanan RI.")

    visits["_date"] = pd.to_datetime(visits["tgl_masuk"], errors="coerce")
    if visits["_date"].isna().any():
        raise ValueError("tgl_masuk kosong atau tidak valid pada tabel kunjungan.")
    visits["_date"] = visits["_date"].dt.normalize()
    return patients, visits


def load_warehouse(
    patients: pd.DataFrame, visits: pd.DataFrame, database_path: Path
) -> dict[str, int]:
    """Validate Stage 05 frames and atomically replace warehouse contents."""
    patients, visits = _validate(patients, visits)
    database_path.parent.mkdir(parents=True, exist_ok=True)

    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        connection.execute("BEGIN IMMEDIATE")
        try:
            for table in (
                "fact_visit", "fact_patient_outcome", "dim_patient", "dim_date",
                "dim_service", "dim_diagnosis_profile",
            ):
                connection.execute(f"DELETE FROM {table}")

            patient_keys: dict[str, int] = {}
            for _, row in patients.iterrows():
                patient_id = row["id_pasien"]
                cursor = connection.execute(
                    """INSERT INTO dim_patient
                       (patient_id, gender, age_first, age_group, age_unusual)
                       VALUES (?, ?, ?, ?, ?)""",
                    (
                        patient_id,
                        _text_or_empty(row["jk"]) or None,
                        _optional_number(row["umur_pertama"]),
                        _text_or_empty(row["kelompok_umur_pertama"]) or None,
                        int(row["umur_tidak_wajar"]),
                    ),
                )
                patient_keys[patient_id] = int(cursor.lastrowid)

                connection.execute(
                    """INSERT INTO fact_patient_outcome
                       (patient_key, y1_complication_history, y2_inpatient_history,
                        hypertension, chf, copd, coronary_artery_disease,
                        comorbidity_count, unique_visit_days)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        patient_keys[patient_id],
                        *[int(row[column]) for column in OUTCOME_COLUMNS],
                        int(float(row["jumlah_komorbid"])),
                        int(float(row["hari_kunjungan"])),
                    ),
                )

            date_keys: dict[str, int] = {}
            unique_dates = sorted(visits["_date"].drop_duplicates())
            for timestamp in unique_dates:
                date_value = timestamp.date()
                date_text = date_value.isoformat()
                date_key = int(date_value.strftime("%Y%m%d"))
                connection.execute(
                    """INSERT INTO dim_date
                       (date_key, full_date, year, month, quarter, day_of_month, iso_weekday)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        date_key, date_text, date_value.year, date_value.month,
                        (date_value.month - 1) // 3 + 1, date_value.day,
                        date_value.isoweekday(),
                    ),
                )
                date_keys[date_text] = date_key

            service_tuples = sorted({
                (
                    _text_or_empty(row["layanan"]).upper(),
                    _text_or_empty(row.get("unit")),
                    _text_or_empty(row.get("poli")),
                )
                for _, row in visits.iterrows()
            })
            service_keys: dict[tuple[str, str, str], int] = {}
            for service_code, unit, clinic in service_tuples:
                cursor = connection.execute(
                    """INSERT INTO dim_service (service_code, unit, clinic)
                       VALUES (?, ?, ?)""",
                    (service_code, unit, clinic),
                )
                service_keys[(service_code, unit, clinic)] = int(cursor.lastrowid)

            profiles: dict[tuple[int, ...], int] = {}
            for _, row in visits.iterrows():
                profile = tuple(int(row[column]) for column in FLAG_COLUMNS)
                if profile not in profiles:
                    labels = [
                        FLAG_LABELS[column]
                        for column, flag in zip(FLAG_COLUMNS, profile)
                        if flag
                    ]
                    profile_code = "".join(str(flag) for flag in profile)
                    cursor = connection.execute(
                        """INSERT INTO dim_diagnosis_profile
                           (profile_code, profile_label, has_ulcer, has_neuropathy,
                            has_retinopathy, has_nephropathy, has_ckd,
                            has_hypertension, has_chf, has_copd, has_cad)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            profile_code, ";".join(labels) if labels else "tanpa flag",
                            *profile,
                        ),
                    )
                    profiles[profile] = int(cursor.lastrowid)

            for index, (_, row) in enumerate(visits.iterrows(), start=1):
                profile = tuple(int(row[column]) for column in FLAG_COLUMNS)
                date_text = row["_date"].date().isoformat()
                service = (
                    _text_or_empty(row["layanan"]).upper(),
                    _text_or_empty(row.get("unit")),
                    _text_or_empty(row.get("poli")),
                )
                stay = _optional_number(row.get("lama_rawat_hari"))
                connection.execute(
                    """INSERT INTO fact_visit
                       (source_row_number, patient_key, date_key, service_key,
                        diagnosis_profile_key, visit_count, length_of_stay_days)
                       VALUES (?, ?, ?, ?, ?, 1, ?)""",
                    (
                        index,
                        patient_keys[row["id_pasien"]],
                        date_keys[date_text],
                        service_keys[service],
                        profiles[profile],
                        stay,
                    ),
                )

            connection.commit()
        except Exception:
            connection.rollback()
            raise

    return {
        "patients": len(patients),
        "visits": len(visits),
        "dates": len(date_keys),
        "services": len(service_keys),
        "diagnosis_profiles": len(profiles),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Muat tabel Tahap 05 ke warehouse dimensional SQLite lokal."
    )
    parser.add_argument("--patients", type=Path, default=DEFAULT_PATIENTS)
    parser.add_argument("--visits", type=Path, default=DEFAULT_VISITS)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    args = parser.parse_args()

    patients, visits = _read_inputs(args.patients, args.visits)
    counts = load_warehouse(patients, visits, args.database)
    print(
        "Warehouse berhasil dimuat: "
        + ", ".join(f"{name}={count}" for name, count in counts.items())
        + f". Database lokal: {args.database}"
    )


if __name__ == "__main__":
    main()
