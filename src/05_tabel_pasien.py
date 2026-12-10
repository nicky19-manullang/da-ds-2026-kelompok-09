"""Tahap 05: bentuk tabel analisis per pasien dari flag kunjungan Tahap 04."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUT_DEFAULT = ROOT / "data" / "interim" / "04_kunjungan_flag.csv"
OUTPUT_DIR = ROOT / "data" / "processed"
PATIENTS_DEFAULT = OUTPUT_DIR / "pasien_bersih.csv"
VISITS_DEFAULT = OUTPUT_DIR / "kunjungan_bersih.csv"
EXPECTED_PATIENTS = 1024

COMPLICATION_FLAGS = [
    "ada_ulkus",
    "ada_neuropati",
    "ada_retinopati",
    "ada_nefropati",
    "ada_ckd",
]
COMORBID_FLAGS = {
    "ht": "ada_ht",
    "chf": "ada_chf",
    "ppok": "ada_ppok",
    "pjk": "ada_pjk",
}
FLAG_COLUMNS = COMPLICATION_FLAGS + list(COMORBID_FLAGS.values())
REQUIRED_COLUMNS = [
    "id_pasien",
    "jk",
    "umur_tahun",
    "umur_tidak_wajar",
    "layanan",
    "tgl_masuk",
    *FLAG_COLUMNS,
]
PATIENT_COLUMNS = [
    "id_pasien",
    "jk",
    "umur_pertama",
    "kelompok_umur_pertama",
    "umur_tidak_wajar",
    "Y1",
    "Y2",
    *COMORBID_FLAGS,
    "jumlah_komorbid",
    "hari_kunjungan",
    # Kolom tambahan (Tahap 05b): komorbid hanya dari kunjungan rawat jalan.
    # Kosong (NA) bila pasien tidak punya kunjungan rawat jalan, bukan 0.
    "punya_rj",
    "hari_rj",
    "ht_rj",
    "chf_rj",
    "ppok_rj",
    "pjk_rj",
    "jumlah_komorbid_rj",
]


def _parse_boolean_column(values: pd.Series, column: str) -> pd.Series:
    normalized = values.astype("string").str.strip().str.lower()
    parsed = normalized.map({"true": True, "false": False, "1": True, "0": False})
    if parsed.isna().any():
        raise ValueError(f"Kolom {column} kosong atau berisi nilai selain True/False.")
    return parsed.astype(bool)


def _parse_binary_column(values: pd.Series, column: str) -> pd.Series:
    parsed = pd.to_numeric(values, errors="coerce")
    if parsed.isna().any() or not parsed.isin([0, 1]).all():
        raise ValueError(f"Kolom {column} harus berisi nilai 0 atau 1 tanpa kosong.")
    return parsed.astype("int8")


def _age_group(age: Any) -> str:
    if pd.isna(age):
        return "TIDAK DIKETAHUI"
    if age < 40:
        return "<40"
    if age < 50:
        return "40-49"
    if age < 60:
        return "50-59"
    if age < 70:
        return "60-69"
    return ">=70"


def aggregate_visits(
    visits: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in visits]
    if missing_columns:
        raise ValueError("Kolom wajib tidak tersedia: " + ", ".join(missing_columns))
    if visits.empty:
        raise ValueError("Input kunjungan kosong.")

    source = visits.copy()
    source["id_pasien"] = source["id_pasien"].astype("string").str.strip()
    if source["id_pasien"].isna().any() or source["id_pasien"].eq("").any():
        raise ValueError("Kolom id_pasien berisi nilai kosong.")

    source["_tanggal_urut"] = pd.to_datetime(source["tgl_masuk"], errors="coerce")
    if source["_tanggal_urut"].isna().any():
        count = int(source["_tanggal_urut"].isna().sum())
        raise ValueError(f"tgl_masuk kosong atau tidak valid pada {count} kunjungan.")

    raw_age = source["umur_tahun"]
    source["_umur_numerik"] = pd.to_numeric(raw_age, errors="coerce")
    invalid_age = (
        raw_age.notna()
        & raw_age.astype("string").str.strip().ne("")
        & source["_umur_numerik"].isna()
    )
    if invalid_age.any():
        raise ValueError("Kolom umur_tahun berisi nilai bukan angka.")
    non_integer_age = source["_umur_numerik"].dropna().mod(1).ne(0)
    if non_integer_age.any():
        raise ValueError("Kolom umur_tahun harus berisi umur dalam tahun bulat.")

    source["jk"] = source["jk"].astype("string").str.strip()
    if source["jk"].isna().any() or source["jk"].eq("").any():
        raise ValueError("Kolom jk berisi nilai kosong.")

    source["_umur_tidak_wajar"] = _parse_boolean_column(
        source["umur_tidak_wajar"], "umur_tidak_wajar"
    )
    source["_layanan_normal"] = source["layanan"].astype("string").str.strip().str.upper()
    if source["_layanan_normal"].isna().any() or source["_layanan_normal"].eq("").any():
        raise ValueError("Kolom layanan berisi nilai kosong.")
    unknown_services = sorted(set(source["_layanan_normal"]) - {"RJ", "RI"})
    if unknown_services:
        raise ValueError("Nilai layanan tidak dikenal: " + ", ".join(unknown_services))

    for column in FLAG_COLUMNS:
        source[column] = _parse_binary_column(source[column], column)

    source["_urutan_input"] = range(len(source))
    ordered = source.sort_values(
        ["id_pasien", "_tanggal_urut", "_urutan_input"], kind="stable"
    )

    patient_rows: list[dict[str, Any]] = []
    for patient_id, group in ordered.groupby("id_pasien", sort=True):
        first_visit = group.iloc[0]
        first_age = first_visit["_umur_numerik"]
        comorbidities = {
            label: int(group[source_column].max())
            for label, source_column in COMORBID_FLAGS.items()
        }
        rj_group = group[group["_layanan_normal"].eq("RJ")]
        has_rj = not rj_group.empty
        comorbidities_rj = {
            f"{label}_rj": (int(rj_group[source_column].max()) if has_rj else pd.NA)
            for label, source_column in COMORBID_FLAGS.items()
        }
        patient_rows.append(
            {
                "id_pasien": patient_id,
                "jk": first_visit["jk"],
                "umur_pertama": first_age,
                "kelompok_umur_pertama": _age_group(first_age),
                "umur_tidak_wajar": bool(group["_umur_tidak_wajar"].any()),
                "Y1": int(group[COMPLICATION_FLAGS].eq(1).any(axis=1).any()),
                "Y2": int(group["_layanan_normal"].eq("RI").any()),
                **comorbidities,
                "jumlah_komorbid": sum(comorbidities.values()),
                "hari_kunjungan": int(
                    group["_tanggal_urut"].dt.normalize().nunique()
                ),
                "punya_rj": int(has_rj),
                "hari_rj": int(rj_group["_tanggal_urut"].dt.normalize().nunique()),
                **comorbidities_rj,
                "jumlah_komorbid_rj": (
                    sum(comorbidities_rj.values()) if has_rj else pd.NA
                ),
            }
        )

    patients = pd.DataFrame(patient_rows, columns=PATIENT_COLUMNS)
    patients["umur_pertama"] = patients["umur_pertama"].astype("Int64")
    for column in [c for c in PATIENT_COLUMNS if c.endswith("_rj") and c not in {"punya_rj", "hari_rj"}]:
        patients[column] = patients[column].astype("Int64")

    visit_patient_columns = [
    column for column in PATIENT_COLUMNS
    if column not in {"id_pasien", "jk"} and not column.endswith("_rj")
    ]
    visit_patient = patients[visit_patient_columns + ["id_pasien"]].rename(
        columns={"umur_tidak_wajar": "umur_tidak_wajar_pasien"}
    )
    clean_visits = visits.copy()
    clean_visits["id_pasien"] = clean_visits["id_pasien"].astype("string").str.strip()
    clean_visits = clean_visits.merge(
        visit_patient,
        on="id_pasien",
        how="left",
        sort=False,
        validate="many_to_one",
    )

    quality = {
        "baris_kunjungan": len(visits),
        "pasien_unik": int(source["id_pasien"].nunique()),
        "umur_tidak_wajar_kunjungan": int(source["_umur_tidak_wajar"].sum()),
        "umur_tidak_wajar_pasien": int(patients["umur_tidak_wajar"].sum()),
        "umur_kunjungan_kosong": int(source["_umur_numerik"].isna().sum()),
        "umur_pertama_kosong": int(patients["umur_pertama"].isna().sum()),
        "jk_kosong": int(source["jk"].isna().sum()),
        "tanggal_kunjungan_kosong": int(source["_tanggal_urut"].isna().sum()),
        "duplikat_tanggal_pasien": int(
            source.duplicated(["id_pasien", "_tanggal_urut"]).sum()
        ),
        "tanggal_pasien_unik": int(
            source[["id_pasien", "_tanggal_urut"]].drop_duplicates().shape[0]
        ),
        "jk_tidak_konsisten": int(
            source.groupby("id_pasien")["jk"].nunique(dropna=True).gt(1).sum()
        ),
        "flag_kosong": 0,
    }
    return patients, clean_visits, quality


def _validate_distinct_paths(input_path: Path, output_paths: list[Path]) -> None:
    normalized = [path.resolve() for path in [input_path, *output_paths]]
    if len(set(normalized)) != len(normalized):
        raise ValueError("Path input dan output harus berbeda satu sama lain.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Tahap 05: tabel analisis per pasien.")
    parser.add_argument("--input", default=str(INPUT_DEFAULT), help="CSV flag kunjungan Tahap 04")
    parser.add_argument("--output-pasien", default=str(PATIENTS_DEFAULT))
    parser.add_argument("--output-kunjungan", default=str(VISITS_DEFAULT))
    parser.add_argument("--expected-patients", type=int, default=EXPECTED_PATIENTS)
    args = parser.parse_args()

    input_path = Path(args.input)
    patients_path = Path(args.output_pasien)
    visits_path = Path(args.output_kunjungan)
    try:
        _validate_distinct_paths(input_path, [patients_path, visits_path])
    except ValueError as exc:
        parser.error(str(exc))
    if not input_path.exists():
        sys.exit(f"Input tidak ditemukan: {input_path}")

    try:
        visits = pd.read_csv(input_path, dtype=str, encoding="utf-8-sig")
        patients, clean_visits, quality = aggregate_visits(visits)
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError, ValueError) as exc:
        sys.exit(f"Tahap 05 gagal; output tidak dibuat: {exc}")

    if len(patients) != args.expected_patients:
        sys.exit(
            f"Jumlah pasien unik {len(patients)}; diharapkan {args.expected_patients}. "
            "Output tidak dibuat."
        )
    if patients["id_pasien"].duplicated().any():
        sys.exit("id_pasien ganda pada tabel pasien; output tidak dibuat.")
    if patients[["Y1", "Y2"]].isna().any().any():
        sys.exit("Y1/Y2 kosong pada tabel pasien; output tidak dibuat.")
    rj_n = int(patients["punya_rj"].sum())
    if rj_n != int(visits.loc[visits["layanan"].str.upper().eq("RJ"), "id_pasien"].nunique()):
        sys.exit("punya_rj tidak cocok dengan pasien rawat jalan; output tidak dibuat.")
    if patients.loc[patients["punya_rj"].eq(0), "ht_rj"].notna().any():
        sys.exit("Komorbid RJ terisi untuk pasien tanpa RJ; output tidak dibuat.")
    if len(clean_visits) != len(visits):
        sys.exit("Jumlah kunjungan berubah; output tidak dibuat.")

    patients_path.parent.mkdir(parents=True, exist_ok=True)
    visits_path.parent.mkdir(parents=True, exist_ok=True)
    patients.to_csv(patients_path, index=False, encoding="utf-8-sig")
    clean_visits.to_csv(visits_path, index=False, encoding="utf-8-sig")

    print(
        f"Lolos: {len(patients)} pasien unik dan {len(clean_visits)} kunjungan. "
        f"Y1=1: {int(patients['Y1'].sum())}; "
        f"Y2=1: {int(patients['Y2'].sum())}; "
        f"umur tidak wajar: {quality['umur_tidak_wajar_pasien']} pasien; "
        f"umur pertama kosong: {quality['umur_pertama_kosong']}; "
        f"punya rawat jalan: {int(patients['punya_rj'].sum())}."
    )
    print(f"Output lokal: {patients_path}, {visits_path}")


if __name__ == "__main__":
    main()