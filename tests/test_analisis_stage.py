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
    ht = reg[(reg.model == t6.MODEL_M1) & (reg.outcome == "Y1") & (reg.variabel == "ht")].iloc[0]
    assert ht.OR > 1.5 and ht.ci_low < ht.OR < ht.ci_high and ht.p_value < 0.05
    assert ringkas["n_utama"] == len(pas)
    assert ringkas["n_s1"] == len(pas)
    assert ringkas["s1_y1"] == int(pas["Y1"].sum())
    assert ringkas["s1_y2"] == int(pas["Y2"].sum())
    assert {"Y1", "Y2"} <= set(biv.outcome)
    assert set(reg.outcome) == {"Y1", "Y2", "Y1_tanpa_ginjal"}
    assert set(reg.model) == {t6.MODEL_M1, t6.MODEL_S1, t6.MODEL_S2}
    assert set(reg.populasi) == {"utama (punya rawat jalan)"}
    assert "log2_hari" in set(reg.loc[reg.model == t6.MODEL_S1, "variabel"])
    assert "log2_hari" not in set(reg.loc[reg.model != t6.MODEL_S1, "variabel"])
    s2 = reg[reg.model == t6.MODEL_S2]
    assert len(s2) == len(t6.FAKTOR_M1)
    assert (s2.n == ringkas["n_utama"]).all()
    assert (s2.n_kejadian == ringkas["y1_tanpa_ginjal"]).all()
    assert ringkas["y1_tanpa_ginjal"] == int(
        df.loc[~df.umur_tidak_wajar & df.umur_pertama.notna() & df.punya_rj.eq(1),
               ["ada_ulkus", "ada_neuropati", "ada_retinopati"]]
        .max(axis=1)
        .sum()
    )


def test_cohort_flow_counts_overlapping_age_and_no_rj_exclusions_once():
    pas, visits = _data(10)
    no_rj_ids = pas.loc[[0, 1], "id_pasien"].tolist()
    pas.loc[0, "umur_tidak_wajar"] = True
    for patient_id in no_rj_ids:
        index = pas.index[pas["id_pasien"].eq(patient_id)][0]
        pas.loc[index, "punya_rj"] = 0
        pas.loc[index, "hari_rj"] = 0
        pas.loc[index, [f"{factor}_rj" for factor in t6.KOMORBID]] = np.nan
        pas.loc[index, "Y2"] = 1
        visits.loc[visits["id_pasien"].eq(patient_id), "layanan"] = "RI"

    summary = t6.jalankan(t6.siapkan(pas, visits))[2]

    assert summary["n_awal"] == 10
    assert summary["umur_tidak_wajar"] == 1
    assert summary["umur_kosong"] == 0
    assert summary["n_umur_valid"] == 9
    assert summary["n_tanpa_rj"] == 2
    assert summary["n_tanpa_rj_umur_valid"] == 1
    assert summary["n_umur_invalid_tanpa_rj"] == 1
    assert summary["n_utama"] == 8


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


def test_s1_menolak_hari_rj_nol():
    pas, flag = _data()
    pas.loc[0, "hari_rj"] = 0
    df = t6.siapkan(pas, flag)
    with pytest.raises(ValueError, match="hari_rj harus positif"):
        t6.jalankan(df)
