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
    "umur_per10": "Umur kunjungan pertama dibagi 10; hanya umur 18–100 yang masuk kohor model.",
    "jk_P": "Indikator perempuan; laki-laki menjadi referensi.",
    "ht": "Riwayat hipertensi tercatat.",
    "chf": "Riwayat gagal jantung tercatat.",
    "ppok": "Riwayat PPOK tercatat.",
    "pjk": "Riwayat penyakit jantung koroner tercatat.",
}

OPTIONAL_VISIT_COLUMNS = {
    "poli": "Poli",
    "unit": "Unit",
    "lama_rawat_hari": "Lama rawat (hari)",
    "status_keluar": "Status keluar",
}

UNRESOLVED_DECISIONS = (
    "Dokumentasi mencatat Y1=305 pada keluaran Tahap 05 saat ini, tetapi Y1=323 "
    "pada laporan pembersihan lama. Angka ini perlu direkonsiliasi sebelum dipakai "
    "sebagai hasil final.",
    "Populasi analisis faktor (kunjungan RJ dan umur valid) masih sementara. "
    "Kohor model (umur 18–100, jenis kelamin valid, dan empat flag komorbid biner) "
    "berbeda dan juga belum disahkan.",
    "Urutan waktu antara pencatatan faktor dan outcome belum ditetapkan. Y1/Y2 "
    "menunjukkan status riwayat dalam periode data, bukan kejadian setelah waktu "
    "prediksi; hasil model tidak boleh ditafsirkan sebagai risiko masa depan.",
    "Definisi skenario analisis sensitivitas belum disetujui; skenario tersebut "
    "tidak dihitung atau diasumsikan di halaman ini.",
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
