"""Replace the current Supabase warehouse from validated Stage 05 CSV files."""
from __future__ import annotations

import argparse
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from dm_analysis.storage.supabase_client import get_admin_client  # noqa: E402
from etl.load_warehouse import (  # noqa: E402
    DEFAULT_PATIENTS,
    DEFAULT_VISITS,
    _read_inputs,
    load_warehouse,
)

RPC_NAME = "wh_replace_warehouse"
TABLE_ARGUMENTS = {
    "dim_patient": "p_dim_patient",
    "dim_date": "p_dim_date",
    "dim_service": "p_dim_service",
    "dim_diagnosis_profile": "p_dim_diagnosis_profile",
    "fact_visit": "p_fact_visit",
    "fact_patient_outcome": "p_fact_patient_outcome",
}
BOOLEAN_COLUMNS = {
    "dim_patient": {"age_unusual"},
    "dim_diagnosis_profile": {
        "has_ulcer",
        "has_neuropathy",
        "has_retinopathy",
        "has_nephropathy",
        "has_ckd",
        "has_hypertension",
        "has_chf",
        "has_copd",
        "has_cad",
    },
    "fact_patient_outcome": {
        "y1_complication_history",
        "y2_inpatient_history",
        "hypertension",
        "chf",
        "copd",
        "coronary_artery_disease",
    },
}


def _read_table(connection: sqlite3.Connection, table: str) -> list[dict[str, Any]]:
    cursor = connection.execute(f"SELECT * FROM {table}")
    columns = [description[0] for description in cursor.description or ()]
    bool_columns = BOOLEAN_COLUMNS.get(table, set())
    records: list[dict[str, Any]] = []
    for row in cursor.fetchall():
        record = dict(zip(columns, row))
        for column in bool_columns:
            record[column] = bool(record[column])
        records.append(record)
    return records


def build_rpc_payload(database_path: Path) -> dict[str, list[dict[str, Any]]]:
    """Read the validated local warehouse into arguments for the atomic RPC."""
    payload: dict[str, list[dict[str, Any]]] = {}
    with closing(sqlite3.connect(database_path)) as connection:
        for table, argument in TABLE_ARGUMENTS.items():
            payload[argument] = _read_table(connection, table)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Validasi CSV Tahap 05, bentuk warehouse lokal, lalu ganti isi warehouse "
            "Supabase secara atomik."
        )
    )
    parser.add_argument("--patients", type=Path, default=DEFAULT_PATIENTS)
    parser.add_argument("--visits", type=Path, default=DEFAULT_VISITS)
    parser.add_argument(
        "--confirm-authorized-upload",
        action="store_true",
        help="konfirmasi bahwa pengiriman data kesehatan ke Supabase telah diizinkan",
    )
    args = parser.parse_args()

    if not args.confirm_authorized_upload:
        parser.error(
            "Pastikan izin penyimpanan data kesehatan di Supabase telah disetujui, "
            "lalu tambahkan --confirm-authorized-upload."
        )

    patients, visits = _read_inputs(args.patients, args.visits)
    with tempfile.TemporaryDirectory(prefix="diabetes-warehouse-") as directory:
        database_path = Path(directory) / "warehouse.sqlite"
        counts = load_warehouse(patients, visits, database_path)
        payload = build_rpc_payload(database_path)

        response = get_admin_client().rpc(RPC_NAME, payload).execute()

    if not isinstance(response.data, dict) or response.data != counts:
        raise RuntimeError(
            "Jumlah baris warehouse Supabase tidak cocok dengan hasil validasi lokal: "
            f"{response.data}"
        )

    print(
        "Warehouse Supabase berhasil diganti: "
        + ", ".join(f"{name}={count}" for name, count in counts.items())
    )


if __name__ == "__main__":
    main()
