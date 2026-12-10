"""Tes Tahap 05b: kolom punya_rj / komorbid rawat jalan."""
import importlib.util
from pathlib import Path

import pandas as pd
import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "05_tabel_pasien.py"
spec = importlib.util.spec_from_file_location("tahap05", SRC)
tahap05 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tahap05)

FLAGS = ["ada_ulkus", "ada_neuropati", "ada_retinopati", "ada_nefropati", "ada_ckd",
         "ada_ht", "ada_chf", "ada_ppok", "ada_pjk"]


def _kunjungan(rows):
    data = []
    for pid, layanan, tgl, flags in rows:
        r = {"id_pasien": pid, "jk": "L", "umur_tahun": "55", "umur_tidak_wajar": "False",
             "layanan": layanan, "tgl_masuk": tgl, **{f: "0" for f in FLAGS}}
        r.update({f: "1" for f in flags})
        data.append(r)
    return pd.DataFrame(data)


def test_komorbid_rj_hanya_dari_rawat_jalan_dan_na_bila_tanpa_rj():
    v = _kunjungan([
        ("A", "RJ", "2023-01-01", []),
        ("A", "RI", "2023-02-01", ["ada_ht"]),        # HT hanya tercatat di RI
        ("B", "RI", "2023-03-01", ["ada_ht"]),        # tanpa rawat jalan
        ("C", "RJ", "2023-04-01", ["ada_ht"]),
        ("C", "RJ", "2023-04-01", []),                 # hari sama -> 1 hari
        ("C", "RJ", "2023-05-01", []),
    ])
    pasien, _, _ = tahap05.aggregate_visits(v)
    p = pasien.set_index("id_pasien")
    assert p.loc["A", "ht"] == 1 and p.loc["A", "ht_rj"] == 0      # kolom lama tidak berubah
    assert p.loc["A", "punya_rj"] == 1 and p.loc["A", "hari_rj"] == 1
    assert p.loc["B", "punya_rj"] == 0 and p.loc["B", "hari_rj"] == 0
    assert pd.isna(p.loc["B", "ht_rj"]) and pd.isna(p.loc["B", "jumlah_komorbid_rj"])
    assert p.loc["C", "ht_rj"] == 1 and p.loc["C", "hari_rj"] == 2
    assert p.loc["A", "Y2"] == 1 and p.loc["B", "Y2"] == 1 and p.loc["C", "Y2"] == 0


def test_kolom_lama_tetap_ada_dan_urutannya_tidak_berubah():
    lama = ["id_pasien", "jk", "umur_pertama", "kelompok_umur_pertama", "umur_tidak_wajar",
            "Y1", "Y2", "ht", "chf", "ppok", "pjk", "jumlah_komorbid", "hari_kunjungan"]
    assert tahap05.PATIENT_COLUMNS[: len(lama)] == lama
    baru = ["punya_rj", "hari_rj", "ht_rj", "chf_rj", "ppok_rj", "pjk_rj", "jumlah_komorbid_rj"]
    assert tahap05.PATIENT_COLUMNS[len(lama):] == baru


def test_jumlah_pasien_dan_kunjungan_tidak_berubah():
    v = _kunjungan([("A", "RJ", "2023-01-01", []), ("B", "RI", "2023-01-02", [])])
    pasien, kunj, _ = tahap05.aggregate_visits(v)
    assert len(pasien) == 2 and len(kunj) == 2