"""Ringkasan agregat untuk diunduh, dengan penyamaran kelompok kecil.

Hanya angka agregat dari tabel Tahap 05 yang dikeluarkan: tidak ada id_pasien, nama,
diagnosis mentah, atau baris individual. Ambang penyamaran ``AMBANG_KELOMPOK_KECIL`` bersifat
SEMENTARA; nilai final harus disepakati dengan RS/pembimbing dan dicatat di docs/keputusan.md.
"""
from __future__ import annotations

import pandas as pd

AMBANG_KELOMPOK_KECIL = 5
MARKER = "disamarkan"
OUTPUT_COLUMNS = [
    "tabel",
    "kelompok",
    "pasien",
    "y1_n",
    "y1_persen",
    "y2_n",
    "y2_persen",
]
FORBIDDEN_COLUMNS = {
    "id_pasien",
    "nama_pasien",
    "no_rm",
    "tgl_lahir",
    "tgl_masuk",
    "diagnosa_1",
    "diagnosa_2",
}
KOMORBID = {"ht": "Hipertensi (HT)", "chf": "CHF", "ppok": "PPOK", "pjk": "PJK"}
LABEL_JK = {"L": "Laki-laki", "P": "Perempuan"}


def _kecil(nilai: int, ambang: int) -> bool:
    return 0 < nilai < ambang


def _baris(tabel: str, kelompok: str, subset: pd.DataFrame, ambang: int) -> dict:
    n = int(len(subset))
    baris = {"tabel": tabel, "kelompok": kelompok, "pasien": n}
    for target in ("Y1", "Y2"):
        kunci = target.lower()
        positif = int(subset[target].sum())
        negatif = n - positif
        if _kecil(n, ambang) or _kecil(positif, ambang) or _kecil(negatif, ambang):
            baris[f"{kunci}_n"] = MARKER
            baris[f"{kunci}_persen"] = MARKER
        else:
            baris[f"{kunci}_n"] = positif
            baris[f"{kunci}_persen"] = round(100 * positif / n, 1) if n else None
    return baris


def _samarkan_baris(baris: dict) -> None:
    """Samarkan penyebut beserta seluruh angka turunannya (n dan persen)."""
    baris["pasien"] = MARKER
    for kolom in ("y1_n", "y1_persen", "y2_n", "y2_persen"):
        baris[kolom] = MARKER


def _samarkan_penyebut(rows: list[dict], ambang: int, partisi: bool) -> list[dict]:
    """Samarkan penyebut kecil; pada tabel partisi, samarkan satu pasangan agar tak dapat dihitung balik.

    Angka n dan persen ikut disamarkan, karena n dan persen bersama-sama membuka penyebut.
    """
    kecil = [r for r in rows if isinstance(r["pasien"], int) and _kecil(r["pasien"], ambang)]
    for r in kecil:
        _samarkan_baris(r)
    if partisi and len(kecil) == 1:
        sisa = [r for r in rows if isinstance(r["pasien"], int)]
        if sisa:
            _samarkan_baris(min(sisa, key=lambda r: r["pasien"]))
    return rows


def _tabel(
    nama: str, grup: dict[str, pd.DataFrame], ambang: int, partisi: bool
) -> list[dict]:
    rows = [_baris(nama, label, subset, ambang) for label, subset in grup.items()]
    return _samarkan_penyebut(rows, ambang, partisi)


def ringkasan_agregat(
    pasien: pd.DataFrame, ambang: int = AMBANG_KELOMPOK_KECIL
) -> pd.DataFrame:
    """Ringkasan Y1/Y2 menurut kelompok pasien, tanpa baris individual."""
    if ambang < 1:
        raise ValueError("Ambang penyamaran harus bilangan bulat positif.")
    rows = [_baris("Semua pasien", "Semua pasien", pasien, ambang)]

    jk = {
        LABEL_JK.get(kode, str(kode)): pasien[pasien["jk"] == kode]
        for kode in sorted(pasien["jk"].dropna().unique())
    }
    rows += _tabel("Jenis kelamin", jk, ambang, partisi=True)

    umur = {
        str(kode): pasien[pasien["kelompok_umur_pertama"] == kode]
        for kode in sorted(pasien["kelompok_umur_pertama"].dropna().unique())
    }
    rows += _tabel("Kelompok umur pertama", umur, ambang, partisi=True)

    komorbid = {
        label: pasien[pasien[kolom] == 1]
        for kolom, label in KOMORBID.items()
        if kolom in pasien
    }
    rows += _tabel("Komorbid tercatat", komorbid, ambang, partisi=False)

    hasil = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    assert_tanpa_identitas(hasil)
    return hasil


def assert_tanpa_identitas(frame: pd.DataFrame) -> None:
    """Gagal bila ada kolom identitas atau kolom di luar daftar keluaran."""
    terlarang = FORBIDDEN_COLUMNS & set(frame.columns)
    if terlarang or list(frame.columns) != OUTPUT_COLUMNS:
        raise ValueError(
            "Ringkasan agregat memuat kolom di luar daftar yang diizinkan: "
            + ", ".join(sorted(set(frame.columns) - set(OUTPUT_COLUMNS) | terlarang))
        )


def ke_csv(frame: pd.DataFrame) -> bytes:
    assert_tanpa_identitas(frame)
    return frame.to_csv(index=False).encode("utf-8-sig")
