"""Konten dan ringkasan angka untuk halaman Tentang Data dan Metode."""
from __future__ import annotations

import pandas as pd

from src.dm_analysis.readiness import MODEL_FEATURES

FEATURE_LABELS = {
    "umur_pertama": "Umur pada kunjungan pertama",
    "jk": "Jenis kelamin (L/P)",
    "ht": "Hipertensi (HT)",
    "chf": "Gagal jantung kongestif (CHF)",
    "ppok": "Penyakit paru obstruktif kronik (PPOK)",
    "pjk": "Penyakit jantung koroner (PJK)",
}

TARGET_DEFINITIONS = [
    {
        "Target": "Y1",
        "Nama": "Status riwayat komplikasi",
        "Definisi": "1 jika pasien pernah tercatat memiliki ulkus, neuropati, retinopati, nefropati, atau CKD; selain itu 0.",
    },
    {
        "Target": "Y2",
        "Nama": "Status riwayat rawat inap",
        "Definisi": "1 jika pasien pernah tercatat memiliki layanan RI; selain itu 0.",
    },
]

OTHER_DEFINITIONS = [
    "Komorbid yang dicatat: HT, CHF, PPOK, dan PJK. `jumlah_komorbid` adalah jumlah keempat faktor tersebut; CKD tidak dihitung karena menjadi bagian definisi Y1.",
    "`hari_kunjungan`: jumlah tanggal kunjungan unik per pasien.",
    "Unit analisis tabel pasien: satu baris per pasien. Unit analisis tabel kunjungan: satu baris per kunjungan.",
]

MODEL_RULES = [
    "Model Y1 dan Y2 adalah klasifikasi status riwayat selama periode data, bukan ramalan kejadian masa depan dan bukan alat diagnosis.",
    "Komponen pembentuk Y1 (ulkus, neuropati, retinopati, nefropati, CKD) tidak dipakai sebagai faktor untuk Y1.",
    "Layanan RI dan kolom yang membentuk Y2 tidak dipakai sebagai faktor untuk Y2; Y1 tidak dipakai sebagai faktor Y2 pada model awal.",
    "`hari_kunjungan` tidak menjadi faktor utama sebelum risiko kebocoran dan lama pengamatan ditinjau; hanya boleh dipakai sebagai analisis sensitivitas yang dijelaskan.",
]

LIMITATIONS = [
    "Data berasal dari register satu rumah sakit (RSUD Porsea) sehingga hasil belum tentu berlaku di tempat lain.",
    "Y1 dan Y2 adalah status riwayat yang tercatat, bukan kejadian baru (insidensi) dan bukan prediksi masa depan.",
    "Hasil menunjukkan hubungan (asosiasi), bukan sebab-akibat.",
    "Data agregat satu periode belum memastikan urutan waktu antara komplikasi dan rawat inap.",
    "Pasien dengan lebih banyak kunjungan punya lebih banyak kesempatan komplikasi atau rawat inap tercatat (bias lama pengamatan).",
    "Pemetaan diagnosis Tahap 04 perlu ditinjau orang lain; definisi dan cara penyajian perlu disetujui tim dan pembimbing.",
    "Hasil model bukan validasi klinis.",
]


def feature_table() -> pd.DataFrame:
    """Tabel faktor kandidat model awal, mengikuti readiness.MODEL_FEATURES."""
    return pd.DataFrame(
        {
            "Variabel": MODEL_FEATURES,
            "Keterangan": [FEATURE_LABELS.get(name, name) for name in MODEL_FEATURES],
        }
    )


def cakupan_data(pasien: pd.DataFrame, kunjungan: pd.DataFrame) -> dict:
    """Ringkasan populasi dan periode dari tabel Tahap 05 (agregat saja)."""
    tanggal = pd.to_datetime(kunjungan["tgl_masuk"], errors="coerce")
    layanan = kunjungan["layanan"].astype("string").str.upper()
    return {
        "pasien": int(len(pasien)),
        "kunjungan": int(len(kunjungan)),
        "tanggal_awal": tanggal.min().date(),
        "tanggal_akhir": tanggal.max().date(),
        "kunjungan_rj": int((layanan == "RJ").sum()),
        "kunjungan_ri": int((layanan == "RI").sum()),
    }
