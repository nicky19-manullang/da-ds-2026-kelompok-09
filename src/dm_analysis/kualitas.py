"""Ringkasan kualitas data untuk halaman Kualitas Data penelitian Y1/Y2."""
from __future__ import annotations

import pandas as pd

from src.dm_analysis.readiness import missing_data_summary, quality_flag_summary

PATIENT_COLUMNS = [
    "jk",
    "umur_pertama",
    "kelompok_umur_pertama",
    "Y1",
    "Y2",
    "ht",
    "chf",
    "ppok",
    "pjk",
    "jumlah_komorbid",
    "hari_kunjungan",
]
VISIT_REQUIRED_COLUMNS = ["id_pasien", "layanan", "tgl_masuk"]
VISIT_OPTIONAL_COLUMNS = ["poli", "unit", "lama_rawat_hari", "status_keluar"]

# Ringkasan alur pipeline. Teks mengikuti docstring skrip src/01-05 dan docs/keputusan.md;
# tidak berisi angka karena angka per tahap bersifat lokal (data/interim/).
PIPELINE_STAGES = [
    {
        "Tahap": "01 Gabung",
        "Keluaran": "data/interim/01_gabung.csv",
        "Ringkasan": "Menggabungkan sheet Rawat Jalan dan Rawat Inap, menyeragamkan nama kolom, menambah penanda layanan RJ/RI.",
    },
    {
        "Tahap": "02 Bersih",
        "Keluaran": "data/interim/02_bersih.csv",
        "Ringkasan": "Merapikan teks dan tanggal, membentuk ID pasien gabungan, menghitung ulang umur, membuang duplikat persis, memberi flag masalah data.",
    },
    {
        "Tahap": "03 Anonim",
        "Keluaran": "data/interim/03_anon.csv",
        "Ringkasan": "Membuang identitas langsung (nama, no. RM, tanggal lahir) dan mengganti nama DPJP dengan kode.",
    },
    {
        "Tahap": "04 Diagnosis",
        "Keluaran": "data/interim/04_kunjungan_flag.csv",
        "Ringkasan": "Memetakan teks diagnosis ke flag komplikasi dan komorbid per kunjungan; pemetaan perlu ditinjau orang lain.",
    },
    {
        "Tahap": "05 Tabel pasien",
        "Keluaran": "data/processed/pasien_bersih.csv, data/processed/kunjungan_bersih.csv",
        "Ringkasan": "Membentuk satu baris per pasien dengan Y1, Y2, HT, CHF, PPOK, PJK, jumlah_komorbid, dan hari_kunjungan.",
    },
]


def _count_flag(values: pd.Series) -> int:
    normalized = values.astype("string").str.strip().str.lower()
    return int(normalized.isin({"true", "1", "1.0", "ya"}).sum())


def kelengkapan_pasien(pasien: pd.DataFrame) -> pd.DataFrame:
    """Kelengkapan variabel tabel pasien, lengkap dengan penyebut (jumlah pasien)."""
    result = missing_data_summary(pasien, PATIENT_COLUMNS)
    result.insert(1, "Penyebut", len(pasien))
    return result


def kelengkapan_kunjungan(kunjungan: pd.DataFrame) -> pd.DataFrame:
    """Kelengkapan kolom wajib dan opsional tabel kunjungan, lengkap dengan penyebut."""
    result = missing_data_summary(
        kunjungan, VISIT_REQUIRED_COLUMNS + VISIT_OPTIONAL_COLUMNS
    )
    result.insert(1, "Penyebut", len(kunjungan))
    return result


def flag_pasien(pasien: pd.DataFrame) -> pd.DataFrame:
    """Jumlah pasien dengan umur tidak wajar pada sedikitnya satu kunjungan."""
    if "umur_tidak_wajar" not in pasien:
        return pd.DataFrame(columns=["Masalah", "Pasien terdampak", "Penyebut"])
    return pd.DataFrame(
        [
            {
                "Masalah": "Umur tidak wajar (<18 atau >100 tahun)",
                "Pasien terdampak": _count_flag(pasien["umur_tidak_wajar"]),
                "Penyebut": len(pasien),
            }
        ]
    )


def flag_kunjungan(kunjungan: pd.DataFrame) -> pd.DataFrame:
    """Flag masalah per kunjungan; satu pasien dapat memiliki beberapa baris berflag."""
    return quality_flag_summary(kunjungan)


def pasien_tanpa_kunjungan(pasien: pd.DataFrame, kunjungan: pd.DataFrame) -> int:
    """Jumlah pasien pada tabel pasien yang tidak punya baris di tabel kunjungan."""
    return int((~pasien["id_pasien"].isin(set(kunjungan["id_pasien"]))).sum())


def pipeline_ringkasan() -> pd.DataFrame:
    return pd.DataFrame(PIPELINE_STAGES)
