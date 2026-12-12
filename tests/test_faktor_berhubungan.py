"""Tes analisis faktor Y1/Y2 dengan data sintetis (tanpa data pasien)."""
import numpy as np
import pandas as pd
import pytest

pytest.importorskip("statsmodels")
pytest.importorskip("scipy")

from src.dm_analysis import faktor as f  # noqa: E402

from pathlib import Path  # noqa: E402

st_testing = pytest.importorskip("streamlit.testing.v1")
pytest.importorskip("plotly")
import utils  # noqa: E402
AppTest = st_testing.AppTest


FLAGS = [*f.KOMPONEN_Y1, *f.FLAG_KOMORBID.values()]


def _kunjungan(baris):
    """baris: (id, layanan, tanggal, [flag aktif])"""
    data = []
    for pid, layanan, tgl, aktif in baris:
        r = {"id_pasien": pid, "layanan": layanan, "tgl_masuk": tgl, **{c: 0 for c in FLAGS}}
        r.update({c: 1 for c in aktif})
        data.append(r)
    return pd.DataFrame(data)


def _kelompok(umur):
    for batas, nama in ((40, "<40"), (50, "40-49"), (60, "50-59"), (70, "60-69")):
        if umur < batas:
            return nama
    return ">=70"


def _rakit_pasien(kun, info):
    """Bangun tabel pasien yang konsisten dengan tabel kunjungan (seperti Tahap 05)."""
    baris = []
    for pid, (jk, umur) in info.items():
        k = kun[kun["id_pasien"] == pid]
        r = {"id_pasien": pid, "jk": jk, "umur_pertama": umur, "kelompok_umur_pertama": _kelompok(umur),
             "umur_tidak_wajar": False,
             "Y1": int(k[list(f.KOMPONEN_Y1)].max().max()), "Y2": int((k["layanan"] == "RI").any()),
             "hari_kunjungan": int(pd.to_datetime(k["tgl_masuk"]).dt.normalize().nunique())}
        for kmb, flag in f.FLAG_KOMORBID.items():
            r[kmb] = int(k[flag].max())
        r["jumlah_komorbid"] = sum(r[c] for c in f.KOMORBID)
        baris.append(r)
    return pd.DataFrame(baris)


def _buat_data(n=500, seed=0, efek_ht=1.2):
    rng = np.random.default_rng(seed)
    kun, info = [], {}
    for i in range(n):
        pid = f"P{i:04d}"
        umur = int(rng.integers(30, 85))
        info[pid] = (rng.choice(["L", "P"]), umur)
        kmb = {k: rng.random() < p for k, p in zip(f.KOMORBID, (.45, .12, .06, .07))}
        komplikasi = rng.random() < 1 / (1 + np.exp(-(-1.2 + efek_ht * kmb["ht"] + .02 * (umur - 55))))
        punya_rj = rng.random() < .9
        n_rj = int(rng.integers(1, 6)) if punya_rj else 0
        n_ri = 1 if (not punya_rj or rng.random() < .15) else 0
        layanan = ["RJ"] * n_rj + ["RI"] * n_ri
        tgl = pd.Timestamp("2023-01-01") + pd.to_timedelta(rng.integers(0, 1000, len(layanan)), unit="D")
        visit_flags = [set() for _ in layanan]
        for j, lay in enumerate(layanan):
            for k, ada in kmb.items():
                if ada and rng.random() < (.8 if lay == "RJ" else .3):
                    visit_flags[j].add(f.FLAG_KOMORBID[k])
        if komplikasi:
            visit_flags[int(rng.integers(0, len(layanan)))].add(str(rng.choice(f.KOMPONEN_Y1)))
        for j, lay in enumerate(layanan):
            kun.append((pid, lay, tgl[j], sorted(visit_flags[j])))
    kun = _kunjungan(kun)
    return _rakit_pasien(kun, info), kun


# ------------------------------------------------------------------ persiapan data
def test_kolom_rawat_jalan_dihitung_dari_kunjungan_dan_na_tanpa_rj():
    kun = _kunjungan([
        ("A", "RJ", "2023-01-01", []),
        ("A", "RI", "2023-02-01", ["ada_ht"]),           # HT hanya tercatat saat rawat inap
        ("B", "RI", "2023-03-01", ["ada_ht"]),           # tanpa rawat jalan
        ("C", "RJ", "2023-04-01", ["ada_ht"]),
        ("C", "RJ", "2023-04-01", []),                    # tanggal sama = 1 hari
        ("C", "RJ", "2023-05-01", []),
    ])
    pasien = _rakit_pasien(kun, {"A": ("L", 50), "B": ("P", 60), "C": ("L", 45)})
    t = f.siapkan_tabel_analisis(pasien, kun).set_index("id_pasien")
    assert t.loc["A", "ht"] == 1 and t.loc["A", "ht_rj"] == 0
    assert t.loc["A", "punya_rj"] == 1 and t.loc["A", "hari_rj"] == 1
    assert t.loc["B", "punya_rj"] == 0 and t.loc["B", "hari_rj"] == 0
    assert pd.isna(t.loc["B", "ht_rj"]) and pd.isna(t.loc["B", "pjk_rj"])
    assert t.loc["C", "ht_rj"] == 1 and t.loc["C", "hari_rj"] == 2


def test_kolom_wajib_hilang_memberi_pesan_jelas():
    pasien, kun = _buat_data(30)
    with pytest.raises(ValueError, match="ada_ht"):
        f.siapkan_tabel_analisis(pasien, kun.drop(columns="ada_ht"))
    with pytest.raises(ValueError, match="hari_kunjungan"):
        f.siapkan_tabel_analisis(pasien.drop(columns="hari_kunjungan"), kun)


def test_y1_atau_y2_tidak_cocok_dengan_kunjungan_ditolak():
    pasien, kun = _buat_data(60)
    salah = pasien.copy()
    salah.loc[0, "Y1"] = 1 - salah.loc[0, "Y1"]
    with pytest.raises(ValueError, match="Y1"):
        f.siapkan_tabel_analisis(salah, kun)
    salah = pasien.copy()
    salah.loc[0, "Y2"] = 1 - salah.loc[0, "Y2"]
    with pytest.raises(ValueError, match="Y2"):
        f.siapkan_tabel_analisis(salah, kun)


def test_umur_tidak_wajar_dan_kosong_dikeluarkan_dan_dilaporkan():
    pasien, kun = _buat_data(100)
    pasien.loc[0, "umur_tidak_wajar"] = True
    pasien.loc[1, "umur_pertama"] = np.nan
    t = f.siapkan_tabel_analisis(pasien, kun)
    r = f.ringkasan_populasi(t)
    assert r["n_umur_dikeluarkan"] == 2 and r["n_pasien"] == 100
    assert r["n_utama"] <= 98


def test_populasi_utama_hanya_pasien_dengan_rj_dan_memakai_komorbid_rj():
    pasien, kun = _buat_data(300, seed=2)
    t = f.siapkan_tabel_analisis(pasien, kun)
    utama = f.bangun_populasi(t, f.POP_UTAMA)
    assert (utama["punya_rj"] == 1).all()
    assert not utama[list(f.KOMORBID)].isna().any().any()
    asli = t[t["punya_rj"] == 1].set_index("id_pasien")
    assert (utama.set_index("id_pasien")["ht"] == asli.loc[utama["id_pasien"], "ht_rj"].astype(float)).all()


# ------------------------------------------------------------------ statistik
def test_or_kasar_sesuai_perhitungan_manual():
    or_, lo, hi, koreksi = f.or_kasar_2x2(30, 70, 10, 90)  # OR = (30*90)/(70*10)
    assert or_ == pytest.approx(2700 / 700)
    se = np.sqrt(1 / 30 + 1 / 70 + 1 / 10 + 1 / 90)
    assert lo == pytest.approx(np.exp(np.log(2700 / 700) - 1.96 * se))
    assert hi == pytest.approx(np.exp(np.log(2700 / 700) + 1.96 * se))
    assert not koreksi


def test_or_kasar_sel_nol_memakai_koreksi_dan_ditandai():
    or_, lo, hi, koreksi = f.or_kasar_2x2(5, 95, 0, 100)
    assert koreksi and np.isfinite(or_) and lo < or_ < hi


def test_regresi_menangkap_efek_ht_dengan_ci_dan_kasus():
    pasien, kun = _buat_data(900, seed=1, efek_ht=1.4)
    d = f.bangun_populasi(f.siapkan_tabel_analisis(pasien, kun), f.POP_UTAMA)
    r = f.regresi_logistik(d, "Y1", f.FAKTOR_MODEL, "M1 utama", f.POP_UTAMA).set_index("variabel")
    assert r.loc["ht", "or_"] > 2 and r.loc["ht", "ci_low"] > 1 and r.loc["ht", "p_value"] < 0.05
    assert r.loc["ht", "ci_low"] < r.loc["ht", "or_"] < r.loc["ht", "ci_high"]
    assert r.loc["ht", "kasus"] == int(d["Y1"].sum()) and r.loc["ht", "n"] == len(d)


def test_kegagalan_estimasi_dilaporkan_bukan_error():
    d = pd.DataFrame({"Y1": [0] * 40 + [1] * 40, "jk_P": [0] * 40 + [1] * 40,
                      "umur_per10": np.random.default_rng(0).normal(6, 1, 80),
                      "ht": 0, "chf": 0, "ppok": 0, "pjk": 0})
    r = f.regresi_logistik(d, "Y1", f.FAKTOR_MODEL, "M1", f.POP_UTAMA)
    assert len(r) == 1 and r["or_"].isna().all() and "tidak dapat diestimasi" in r["status"].iloc[0]


def test_tabel_faktor_kasus_dan_penyebut_konsisten():
    pasien, kun = _buat_data(600, seed=3)
    d = f.bangun_populasi(f.siapkan_tabel_analisis(pasien, kun), f.POP_UTAMA)
    m1 = f.regresi_logistik(d, "Y2", f.FAKTOR_MODEL, "M1", f.POP_UTAMA)
    t = f.tabel_faktor(d, "Y2", m1)
    for faktor in ("Jenis kelamin", "Kelompok umur", "Hipertensi (HT)"):
        sub = t[t["faktor"] == faktor]
        assert sub["n"].sum() == len(d) and sub["kasus"].sum() == int(d["Y2"].sum())
    ya = t[(t["faktor"] == "Hipertensi (HT)") & (t["kategori"] == "Ya")].iloc[0]
    assert ya["or_adj"] == pytest.approx(m1.set_index("variabel").loc["ht", "or_"])
    assert ya["persen_kasus"] == pytest.approx(100 * ya["kasus"] / ya["n"])
    assert np.isfinite(ya["p_kasar"])
    assert ya["p_adj"] == pytest.approx(m1.set_index("variabel").loc["ht", "p_value"])
    umur = t[t["faktor"] == "Umur kunjungan pertama"].iloc[0]
    assert np.isfinite(umur["p_kasar"])
    assert umur["uji"] == "Mann-Whitney U"
    assert t.loc[t["referensi"], ["or_kasar", "or_adj"]].isna().all().all()


def test_kelompok_kecil_ditandai():
    pasien, kun = _buat_data(400, seed=4)
    d = f.bangun_populasi(f.siapkan_tabel_analisis(pasien, kun), f.POP_UTAMA)
    d.loc[d["pjk"] == 1, "Y2"] = 0
    d.loc[d.index[d["pjk"] == 1][:2], "Y2"] = 1  # hanya 2 kasus pada kelompok PJK
    t = f.tabel_faktor(d, "Y2", f.regresi_logistik(d, "Y2", f.FAKTOR_MODEL, "M1", f.POP_UTAMA))
    assert t[(t["faktor"] == "PJK") & (t["kategori"] == "Ya")]["sel_kecil"].iloc[0]


# ------------------------------------------------------------------ analisis lengkap
def test_jalankan_analisis_hanya_menghasilkan_model_utama():
    pasien, kun = _buat_data(700, seed=5)
    h = f.jalankan_analisis(pasien, kun)
    assert set(h.tabel) == {(y, f.POP_UTAMA) for y in ("Y1", "Y2")}
    assert h.ringkasan["n_pasien"] == 700
    assert set(h.regresi["model"]) == {"M1 utama"}
    assert set(h.regresi["populasi"]) == {f.POP_UTAMA}
    assert set(h.regresi["outcome"]) == {"Y1", "Y2"}
    assert not any(v.startswith("ada_") for v in h.regresi["variabel"])
    with pytest.raises(ValueError, match="Populasi tidak dikenal"):
        f.bangun_populasi(f.siapkan_tabel_analisis(pasien, kun), "semua")


# ------------------------------------------------------------------ halaman
HALAMAN = Path(__file__).resolve().parents[1] / "halaman" / "faktor_berhubungan_penelitian.py"


def _jalankan_halaman(monkeypatch, pasien, kunjungan, timeout=90):
    monkeypatch.setattr(utils, "muat_data_penelitian", lambda: (pasien.copy(), kunjungan.copy()))
    return AppTest.from_file(str(HALAMAN), default_timeout=timeout).run()


def test_halaman_jalan_dan_pilihan_target_bisa_diganti(monkeypatch):
    pasien, kun = _buat_data(500, seed=7)
    at = _jalankan_halaman(monkeypatch, pasien, kun)
    assert not at.exception
    assert len(at.tabs) == 3 and len(at.metric) == 3
    assert {"p bivariat", "p OR kasar", "p M1 (disesuaikan)"} <= set(
        at.dataframe[0].value.columns
    )
    for key in ("tabel_y", "forest_y"):
        nilai = "Y2"
        at.radio(key=key).set_value(nilai).run()
        assert not at.exception, key


def test_pesan_jelas_jika_data_belum_ada(monkeypatch):
    def hilang():
        raise FileNotFoundError("data/processed/pasien_bersih.csv")

    monkeypatch.setattr(utils, "muat_data_penelitian", hilang)
    at = AppTest.from_file(str(HALAMAN), default_timeout=30).run()
    assert not at.exception and any("belum tersedia" in i.value for i in at.info)


def test_pesan_jelas_jika_kolom_flag_hilang(monkeypatch):
    pasien, kun = _buat_data(80, seed=8)
    at = _jalankan_halaman(monkeypatch, pasien, kun.drop(columns="ada_chf"))
    assert not at.exception and any("ada_chf" in e.value for e in at.error)