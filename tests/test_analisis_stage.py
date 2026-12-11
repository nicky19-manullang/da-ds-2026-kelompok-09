"""Tes Tahap 06: persiapan data, uji bivariat dan regresi pada data sintetis."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("statsmodels")
pytest.importorskip("scipy")
SRC = Path(__file__).resolve().parents[1] / "src" / "06_analisis.py"
spec = importlib.util.spec_from_file_location("tahap06", SRC)
t6 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t6)


def _data(n=400, seed=1):
    rng = np.random.default_rng(seed)
    ht = rng.integers(0, 2, n)
    y1 = (rng.random(n) < 0.15 + 0.3 * ht).astype(int)
    pas = pd.DataFrame({
        "id_pasien": [f"P{i}" for i in range(n)], "jk": rng.choice(["L", "P"], n),
        "umur_pertama": rng.integers(30, 80, n), "umur_tidak_wajar": False,
        "Y1": y1, "Y2": (rng.random(n) < 0.2).astype(int), "punya_rj": 1,
        "hari_rj": rng.integers(1, 8, n), "hari_kunjungan": rng.integers(1, 8, n),
    })
    pas["kelompok_umur_pertama"] = pd.cut(pas.umur_pertama, [0, 39, 49, 59, 69, 200],
                                          labels=t6.URUT_UMUR).astype(str)
    for k in t6.KOMORBID:
        v = ht if k == "ht" else rng.integers(0, 2, n)
        pas[k] = v
        pas[f"{k}_rj"] = v
    flag = pd.DataFrame({
        "id_pasien": pas.id_pasien,
        "layanan": pas["Y2"].map({0: "RJ", 1: "RI"}),
    })
    for c in t6.KOMPLIKASI:
        flag[c] = "0"
    flag["ada_ulkus"] = y1.astype(str)
    return pas, flag


def test_siapkan_menolak_y1_tidak_cocok():
    pas, flag = _data()
    flag["ada_ulkus"] = "0"
    with pytest.raises(ValueError):
        t6.siapkan(pas, flag)


def test_siapkan_menolak_y2_tidak_cocok_dengan_layanan_ri():
    pas, flag = _data()
    pas.loc[0, "Y2"] = 1 - pas.loc[0, "Y2"]
    with pytest.raises(ValueError, match="Y2"):
        t6.siapkan(pas, flag)


def test_siapkan_menolak_kunjungan_tanpa_id_pasien_di_tabel_pasien():
    pas, kunjungan = _data()
    kunjungan.loc[0, "id_pasien"] = "P9999"
    with pytest.raises(ValueError, match="tidak ada di pasien_bersih"):
        t6.siapkan(pas, kunjungan)


def test_pasien_umur_tidak_wajar_dikeluarkan():
    pas, flag = _data()
    pas.loc[0, "umur_tidak_wajar"] = True
    pas.loc[1, "umur_pertama"] = np.nan
    df = t6.siapkan(pas, flag)
    assert len(t6.populasi(df)["utama (punya rawat jalan)"]) == len(pas) - 2


def test_regresi_mendeteksi_ht_dan_or_wajar():
    pas, flag = _data()
    df = t6.siapkan(pas, flag)
    biv, reg, ringkas = t6.jalankan(df)
    ht = reg[(reg.model.str.startswith("M1")) & (reg.outcome == "Y1") & (reg.variabel == "ht")].iloc[0]
    assert ht.OR > 1.5 and ht.ci_low < ht.OR < ht.ci_high and ht.p_value < 0.05
    assert ringkas["n_utama"] == len(pas)
    assert {"Y1", "Y2"} <= set(biv.outcome)
    assert set(reg.outcome) == {"Y1", "Y2"}
    assert set(reg.model) == {"M1 disesuaikan umur, jk, komorbid"}
    assert set(reg.populasi) == {"utama (punya rawat jalan)"}
    assert "log2_hari" not in set(reg.variabel)


def test_pasien_tanpa_rj_tidak_masuk_populasi_utama():
    pas, flag = _data()
    pas.loc[:49, "punya_rj"] = 0
    for k in t6.KOMORBID:
        pas.loc[:49, f"{k}_rj"] = np.nan
    pas.loc[:49, "hari_rj"] = 0
    df = t6.siapkan(pas, flag)
    pops = t6.populasi(df)
    assert set(pops) == {"utama (punya rawat jalan)"}
    assert len(pops["utama (punya rawat jalan)"]) == len(pas) - 50