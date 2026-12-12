"""Ringkasan metodologi dashboard dari kontrak data penelitian."""
from __future__ import annotations

import pandas as pd

from src.dm_analysis.classification_model import FEATURE_LABELS

TARGET_DEFINITIONS = {
    "Y1": (
        "1 bila pasien pernah memiliki flag ulkus, neuropati, retinopati, "
        "nefropati, atau CKD; selain itu 0."
    ),
    "Y2": "1 bila pasien pernah memiliki layanan RI; selain itu 0.",
}

FEATURE_NOTES = {
    "umur_per10": "Umur kunjungan pertama dibagi 10; umur tidak valid menurut pipeline dikeluarkan.",
    "jk_P": "Indikator perempuan; laki-laki menjadi referensi.",
    "ht": "Riwayat hipertensi yang tercatat pada kunjungan rawat jalan.",
    "chf": "Riwayat gagal jantung yang tercatat pada kunjungan rawat jalan.",
    "ppok": "Riwayat PPOK yang tercatat pada kunjungan rawat jalan.",
    "pjk": "Riwayat penyakit jantung koroner yang tercatat pada kunjungan rawat jalan.",
}

OPTIONAL_VISIT_COLUMNS = {
    "poli": "Poli",
    "unit": "Unit",
    "lama_rawat_hari": "Lama rawat (hari)",
    "status_keluar": "Status keluar",
}

UNRESOLVED_DECISIONS = (
    "Dokumentasi mencatat Y1=305 pada keluaran Tahap 05 saat ini, tetapi Y1=323 "
    "pada ringkasan Tahap 05 tanggal 2026-12-07. Rekonstruksi in-memory dengan "
    "mapping lokal yang disetujui mengonfirmasi 305; snapshot historis untuk "
    "menjelaskan 323 belum tersedia. Pastikan sumber periode observasi dan "
    "rekonsiliasi sebelum melaporkan angka final.",
)


def coverage_summary(
    patients: pd.DataFrame, visits: pd.DataFrame
) -> dict[str, int | str | None]:
    """Return aggregate coverage only; never expose patient-level rows."""
    dates = pd.to_datetime(visits["tgl_masuk"], errors="coerce").dropna()
    services = visits["layanan"].astype("string").str.strip().str.upper()
    return {
        "patients": int(len(patients)),
        "visits": int(len(visits)),
        "rj_visits": int(services.eq("RJ").sum()),
        "ri_visits": int(services.eq("RI").sum()),
        "first_date": dates.min().date().isoformat() if not dates.empty else None,
        "last_date": dates.max().date().isoformat() if not dates.empty else None,
    }


def optional_column_summary(
    visits: pd.DataFrame,
) -> pd.DataFrame:
    """Report optional visit-column availability without inspecting its values."""
    return pd.DataFrame(
        [
            {
                "Variabel opsional": label,
                "Kolom": column,
                "Status": "Tersedia" if column in visits.columns else "Tidak tersedia",
            }
            for column, label in OPTIONAL_VISIT_COLUMNS.items()
        ]
    )


def model_feature_summary() -> pd.DataFrame:
    """Return documented model features without reading research records."""
    return pd.DataFrame(
        [
            {
                "Fitur model": FEATURE_LABELS[column],
                "Kolom": column,
                "Definisi operasional": FEATURE_NOTES[column],
            }
            for column in FEATURE_LABELS
        ]
    )
