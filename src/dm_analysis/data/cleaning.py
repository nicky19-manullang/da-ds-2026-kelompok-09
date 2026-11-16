import pandas as pd

REQUIRED_COLUMNS = {"patient_id", "visit_date", "diagnosis"}


def clean_patients(data: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Menormalkan header, memvalidasi kolom wajib, dan membuang baris tidak valid."""
    cleaned = data.copy()
    cleaned.columns = [
        str(column).strip().lower().replace(" ", "_") for column in cleaned.columns
    ]

    missing_columns = REQUIRED_COLUMNS.difference(cleaned.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Kolom wajib tidak ditemukan: {missing}")

    cleaned["patient_id"] = cleaned["patient_id"].astype("string").str.strip()
    cleaned["diagnosis"] = cleaned["diagnosis"].astype("string").str.strip()
    cleaned["visit_date"] = pd.to_datetime(cleaned["visit_date"], errors="coerce")

    valid_rows = (
        cleaned["patient_id"].notna()
        & cleaned["patient_id"].ne("")
        & cleaned["diagnosis"].notna()
        & cleaned["diagnosis"].ne("")
        & cleaned["visit_date"].notna()
    )
    rejected_count = int((~valid_rows).sum())
    cleaned = cleaned.loc[valid_rows].drop_duplicates().reset_index(drop=True)
    return cleaned, rejected_count
