"""Analisis faktor yang berhubungan dengan Y1 dan Y2 (satu baris per pasien).

Semua fungsi menerima tabel pasien dan kunjungan hasil ``utils.muat_data_penelitian()``
dan tidak membaca atau menulis berkas. Hasil adalah asosiasi pada register satu rumah
sakit, bukan sebab-akibat. Keputusan analisis yang masih diusulkan (populasi rawat jalan,
pengeluaran umur tidak wajar, sensitivitas) dicatat di docs/keputusan.md.
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

KOMORBID = ("ht", "chf", "ppok", "pjk")
FLAG_KOMORBID = {k: f"ada_{k}" for k in KOMORBID}
KOMPONEN_Y1 = ("ada_ulkus", "ada_neuropati", "ada_retinopati", "ada_nefropati", "ada_ckd")
KOMPONEN_TANPA_GINJAL = ("ada_ulkus", "ada_neuropati", "ada_retinopati")
FAKTOR_MODEL = ["jk_P", "umur_per10", "ht", "chf", "ppok", "pjk"]
LABEL_FAKTOR = {
    "jk_P": "Perempuan (vs laki-laki)",
    "umur_per10": "Umur (per +10 tahun)",
    "ht": "Hipertensi (HT)",
    "chf": "Gagal jantung (CHF)",
    "ppok": "PPOK",
    "pjk": "PJK",
    "log2_hari": "Frekuensi kunjungan (per 2x lipat hari kunjungan)",
}
URUT_KELOMPOK_UMUR = ["<40", "40-49", "50-59", "60-69", ">=70"]
AMBANG_KELOMPOK_KECIL = 5  # sementara; ambang final disepakati dengan RS/pembimbing

POP_UTAMA = "utama"
POP_SEMUA = "semua"
LABEL_POPULASI = {
    POP_UTAMA: "Pasien dengan kunjungan rawat jalan (komorbid dari rawat jalan)",
    POP_SEMUA: "Semua pasien (komorbid dari semua kunjungan)",
}
OUTCOME_LABEL = {
    "Y1": "Status riwayat komplikasi (Y1)",
    "Y2": "Status riwayat rawat inap (Y2)",
    "Y1_tanpa_ginjal": "Y1 tanpa nefropati dan CKD",
}

_PASIEN_WAJIB = ["id_pasien", "jk", "umur_pertama", "kelompok_umur_pertama",
                 "umur_tidak_wajar", "Y1", "Y2", *KOMORBID, "hari_kunjungan"]
_KUNJUNGAN_WAJIB = ["id_pasien", "layanan", "tgl_masuk", *KOMPONEN_Y1, *FLAG_KOMORBID.values()]


# ---------------------------------------------------------------- persiapan data
def siapkan_tabel_analisis(pasien: pd.DataFrame, kunjungan: pd.DataFrame) -> pd.DataFrame:
    """Satu baris per pasien: kolom tabel pasien + komponen Y1 + kolom turunan rawat jalan.

    Kolom rawat jalan (``punya_rj``, ``hari_rj``, ``<komorbid>_rj``) dihitung dari tabel
    kunjungan; output Tahap 05 tidak diubah. Komorbid ``_rj`` bernilai kosong (NA), bukan 0,
    untuk pasien tanpa kunjungan rawat jalan.
    """
    kurang_p = [c for c in _PASIEN_WAJIB if c not in pasien.columns]
    kurang_k = [c for c in _KUNJUNGAN_WAJIB if c not in kunjungan.columns]
    if kurang_p or kurang_k:
        rincian = []
        if kurang_p:
            rincian.append("tabel pasien: " + ", ".join(kurang_p))
        if kurang_k:
            rincian.append("tabel kunjungan: " + ", ".join(kurang_k))
        raise ValueError("Kolom wajib analisis faktor tidak tersedia (" + "; ".join(rincian) + ").")

    p = pasien[_PASIEN_WAJIB].copy()
    if p["id_pasien"].duplicated().any():
        raise ValueError("Tabel pasien harus satu baris per id_pasien.")
    k = kunjungan[_KUNJUNGAN_WAJIB].copy()
    k["layanan"] = k["layanan"].astype("string").str.strip().str.upper()
    k["tgl_masuk"] = pd.to_datetime(k["tgl_masuk"], errors="coerce")
    flag_cols = [*KOMPONEN_Y1, *FLAG_KOMORBID.values()]
    for c in flag_cols:
        k[c] = pd.to_numeric(k[c], errors="coerce")
    if k[flag_cols].isna().any().any():
        raise ValueError("Kolom flag diagnosis pada tabel kunjungan berisi nilai kosong.")
    if k["tgl_masuk"].isna().any():
        raise ValueError("Kolom tgl_masuk pada tabel kunjungan berisi nilai kosong.")

    komponen = k.groupby("id_pasien")[list(KOMPONEN_Y1)].max()
    ada_ri = k.groupby("id_pasien")["layanan"].apply(lambda s: bool((s == "RI").any()))
    p = p.join(komponen, on="id_pasien").join(ada_ri.rename("_ada_ri"), on="id_pasien")
    if p[list(KOMPONEN_Y1)].isna().any().any():
        raise ValueError("Ada pasien tanpa kunjungan pada tabel kunjungan.")
    p["Y1"] = pd.to_numeric(p["Y1"], errors="coerce").astype(int)
    p["Y2"] = pd.to_numeric(p["Y2"], errors="coerce").astype(int)
    if (p[list(KOMPONEN_Y1)].max(axis=1).astype(int) != p["Y1"]).any():
        raise ValueError("Y1 pada tabel pasien tidak cocok dengan flag komponen pada tabel kunjungan.")
    if (p["_ada_ri"].astype(int) != p["Y2"]).any():
        raise ValueError("Y2 pada tabel pasien tidak cocok dengan layanan RI pada tabel kunjungan.")
    p = p.drop(columns="_ada_ri")

    rj = k[k["layanan"] == "RJ"].groupby("id_pasien")
    rj_tbl = pd.DataFrame({"hari_rj": rj["tgl_masuk"].agg(lambda s: s.dt.normalize().nunique())})
    for kmb, flag in FLAG_KOMORBID.items():
        rj_tbl[f"{kmb}_rj"] = rj[flag].max()
    p = p.join(rj_tbl, on="id_pasien")
    p["punya_rj"] = p["hari_rj"].notna().astype(int)
    p["hari_rj"] = p["hari_rj"].fillna(0).astype(int)
    for kmb in KOMORBID:
        p[f"{kmb}_rj"] = p[f"{kmb}_rj"].astype("Int64")

    for c in KOMORBID:
        p[c] = pd.to_numeric(p[c], errors="coerce")
    p["umur_pertama"] = pd.to_numeric(p["umur_pertama"], errors="coerce")
    p["umur_tidak_wajar"] = p["umur_tidak_wajar"].astype("string").str.lower().eq("true")
    p["umur_valid"] = (~p["umur_tidak_wajar"]) & p["umur_pertama"].notna()
    p["jk"] = p["jk"].astype("string").str.strip().str.upper()
    p["Y1_tanpa_ginjal"] = p[list(KOMPONEN_TANPA_GINJAL)].max(axis=1).astype(int)
    return p.reset_index(drop=True)


def bangun_populasi(tabel: pd.DataFrame, nama: str) -> pd.DataFrame:
    """Populasi analisis dengan nama kolom baku (ht, chf, ppok, pjk, jk_P, umur_per10, log2_hari)."""
    if nama not in (POP_UTAMA, POP_SEMUA):
        raise ValueError(f"Populasi tidak dikenal: {nama}")
    d = tabel[tabel["umur_valid"]].copy()
    if nama == POP_UTAMA:
        d = d[d["punya_rj"] == 1].copy()
        for kmb in KOMORBID:
            d[kmb] = d[f"{kmb}_rj"].astype(float)
        hari = d["hari_rj"].astype(float)
    else:
        hari = d["hari_kunjungan"].astype(float)
    d["jk_P"] = (d["jk"] == "P").astype(int)
    d["umur_per10"] = d["umur_pertama"] / 10.0
    d["log2_hari"] = np.log2(hari.where(hari > 0))
    return d.reset_index(drop=True)


def ringkasan_populasi(tabel: pd.DataFrame) -> dict:
    """Jumlah pasien yang masuk dan dikeluarkan (dilaporkan di halaman)."""
    utama = bangun_populasi(tabel, POP_UTAMA)
    semua = bangun_populasi(tabel, POP_SEMUA)
    return {
        "n_pasien": int(len(tabel)),
        "n_umur_dikeluarkan": int((~tabel["umur_valid"]).sum()),
        "n_umur_tidak_wajar": int(tabel["umur_tidak_wajar"].sum()),
        "n_umur_kosong": int(tabel["umur_pertama"].isna().sum()),
        "n_tanpa_rj": int((tabel["punya_rj"] == 0).sum()),
        "n_utama": int(len(utama)),
        "n_semua": int(len(semua)),
        "kasus_utama": {y: int(utama[y].sum()) for y in ("Y1", "Y2")},
        "kasus_semua": {y: int(semua[y].sum()) for y in ("Y1", "Y2")},
    }


# ---------------------------------------------------------------- statistik dasar
def _uji_kategori(tabel: pd.DataFrame) -> tuple[float, str]:
    from scipy import stats

    t = tabel.loc[tabel.sum(axis=1) > 0, tabel.sum(axis=0) > 0]
    if t.shape[0] < 2 or t.shape[1] < 2:
        return float("nan"), "tidak dapat diuji"
    _, p, _, exp = stats.chi2_contingency(t.values, correction=False)
    if t.shape == (2, 2) and (exp < 5).any():
        return float(stats.fisher_exact(t.values)[1]), "Fisher exact"
    if (exp < 5).mean() > 0.2:
        return float(p), "Chi-square (sel harapan kecil)"
    return float(p), "Chi-square"


def or_kasar_2x2(kasus_a: int, bukan_a: int, kasus_b: int, bukan_b: int):
    """OR kelompok A vs B (referensi) dengan CI 95% Woolf. Koreksi 0,5 jika ada sel nol."""
    a, b, c, d = kasus_a, bukan_a, kasus_b, bukan_b
    koreksi = min(a, b, c, d) == 0
    if koreksi:
        a, b, c, d = a + 0.5, b + 0.5, c + 0.5, d + 0.5
    if min(a, b, c, d) <= 0:
        return np.nan, np.nan, np.nan, False
    or_ = (a * d) / (b * c)
    se = np.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    return float(or_), float(np.exp(np.log(or_) - 1.96 * se)), float(np.exp(np.log(or_) + 1.96 * se)), koreksi


def regresi_logistik(df: pd.DataFrame, y: str, faktor: list[str], model: str, populasi: str) -> pd.DataFrame:
    """Regresi logistik biner. Kegagalan estimasi dikembalikan sebagai baris berstatus, bukan error."""
    import statsmodels.api as sm
    from statsmodels.tools.sm_exceptions import PerfectSeparationError

    d = df[[y, *faktor]].dropna()
    n, kasus = len(d), int(d[y].sum()) if len(d) else 0
    dasar = {"model": model, "populasi": populasi, "outcome": y, "n": n, "kasus": kasus,
             "epv": round(min(kasus, n - kasus) / len(faktor), 1) if n else np.nan}
    kolom = ["model", "populasi", "outcome", "variabel", "label", "or_", "ci_low", "ci_high",
             "p_value", "n", "kasus", "epv", "status"]

    def gagal(alasan: str) -> pd.DataFrame:
        return pd.DataFrame([{**dasar, "variabel": "-", "label": "-", "or_": np.nan, "ci_low": np.nan,
                              "ci_high": np.nan, "p_value": np.nan, "status": alasan}], columns=kolom)

    if n == 0 or kasus == 0 or kasus == n:
        return gagal("model tidak dapat diestimasi: tidak ada variasi pada hasil")
    tetap = [f for f in faktor if d[f].nunique() < 2]
    if tetap:
        return gagal("model tidak dapat diestimasi: faktor tanpa variasi (" + ", ".join(tetap) + ")")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            hasil = sm.Logit(d[y].astype(float), sm.add_constant(d[faktor].astype(float))).fit(disp=0, maxiter=200)
    except (PerfectSeparationError, np.linalg.LinAlgError, ValueError, Warning) as exc:
        return gagal(f"model tidak dapat diestimasi ({type(exc).__name__})")
    ci = hasil.conf_int()
    catatan = "ok" if dasar["epv"] >= 10 else "EPV < 10: estimasi kurang stabil"
    baris = [{**dasar, "variabel": v, "label": LABEL_FAKTOR.get(v, v), "or_": float(np.exp(hasil.params[v])),
              "ci_low": float(np.exp(ci.loc[v, 0])), "ci_high": float(np.exp(ci.loc[v, 1])),
              "p_value": float(hasil.pvalues[v]), "status": catatan} for v in faktor]
    return pd.DataFrame(baris, columns=kolom)


# ---------------------------------------------------------------- tabel faktor
def tabel_faktor(populasi_df: pd.DataFrame, y: str, adjusted: pd.DataFrame) -> pd.DataFrame:
    """Tabel faktor per kategori: n, kasus, OR kasar, OR disesuaikan, nilai p.

    ``adjusted`` adalah keluaran ``regresi_logistik`` untuk model utama pada populasi yang sama.
    """
    from scipy import stats

    d = populasi_df
    adj = adjusted.set_index("variabel") if "variabel" in adjusted else pd.DataFrame()
    adj = adj[adj.index != "-"] if len(adj) else adj
    baris: list[dict] = []

    def tambah(faktor, kategori, mask, *, referensi=False, or_kasar=(np.nan, np.nan, np.nan, False),
               variabel_adj=None, p=np.nan, uji="-", ringkas=None, kontinu=False):
        sub = d[mask]
        n, kasus = int(len(sub)), int(sub[y].sum())
        a = adj.loc[variabel_adj] if variabel_adj is not None and variabel_adj in adj.index else None
        baris.append({
            "faktor": faktor, "kategori": kategori, "referensi": referensi, "n": n, "kasus": kasus,
            "persen_kasus": 100 * kasus / n if n else np.nan,
            "or_kasar": or_kasar[0], "kasar_low": or_kasar[1], "kasar_high": or_kasar[2],
            "koreksi_sel_nol": bool(or_kasar[3]),
            "or_adj": a["or_"] if a is not None else np.nan,
            "adj_low": a["ci_low"] if a is not None else np.nan,
            "adj_high": a["ci_high"] if a is not None else np.nan,
            "p_adj": a["p_value"] if a is not None else np.nan,
            "p_bivariat": p, "uji": uji, "ringkasan": ringkas or "",
            "sel_kecil": (not kontinu) and (kasus < AMBANG_KELOMPOK_KECIL or (n - kasus) < AMBANG_KELOMPOK_KECIL),
        })

    def or_vs(mask_a, mask_ref):
        a, b = d[mask_a], d[mask_ref]
        return or_kasar_2x2(int(a[y].sum()), int((1 - a[y]).sum()), int(b[y].sum()), int((1 - b[y]).sum()))

    semua = pd.Series(True, index=d.index)

    # jenis kelamin
    p, uji = _uji_kategori(pd.crosstab(d["jk_P"], d[y]))
    tambah("Jenis kelamin", "Laki-laki", d["jk_P"] == 0, referensi=True, p=p, uji=uji)
    tambah("Jenis kelamin", "Perempuan", d["jk_P"] == 1, or_kasar=or_vs(d["jk_P"] == 1, d["jk_P"] == 0),
           variabel_adj="jk_P", p=p, uji=uji)

    # umur kontinu
    g0, g1 = d.loc[d[y] == 0, "umur_pertama"], d.loc[d[y] == 1, "umur_pertama"]
    p_u = float(stats.mannwhitneyu(g0, g1, alternative="two-sided")[1]) if len(g0) and len(g1) else np.nan
    q = lambda s: ("-" if s.empty else f"{s.median():.0f} [{s.quantile(.25):.0f}-{s.quantile(.75):.0f}]")
    or_u = (np.nan,) * 3 + (False,)
    try:
        import statsmodels.api as sm
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            m = sm.Logit(d[y].astype(float), sm.add_constant(d[["umur_per10"]].astype(float))).fit(disp=0)
        ci = m.conf_int()
        or_u = (float(np.exp(m.params["umur_per10"])), float(np.exp(ci.loc["umur_per10", 0])),
                float(np.exp(ci.loc["umur_per10", 1])), False)
    except Exception:  # noqa: BLE001 - kegagalan estimasi dilaporkan sebagai OR kosong
        pass
    tambah("Umur kunjungan pertama", "Per +10 tahun", semua, or_kasar=or_u, variabel_adj="umur_per10",
           p=p_u, uji="Mann-Whitney U", kontinu=True,
           ringkas=f"median [Q1-Q3]: tanpa {q(g0)}; dengan {q(g1)}")

    # kelompok umur (OR kasar terhadap kelompok termuda yang ada; tidak masuk model disesuaikan)
    ada = [g for g in URUT_KELOMPOK_UMUR if (d["kelompok_umur_pertama"] == g).any()]
    if len(ada) >= 2:
        p_k, uji_k = _uji_kategori(pd.crosstab(d["kelompok_umur_pertama"], d[y]))
        ref = ada[0]
        for g in ada:
            m_g = d["kelompok_umur_pertama"] == g
            tambah("Kelompok umur", g, m_g, referensi=(g == ref),
                   or_kasar=or_vs(m_g, d["kelompok_umur_pertama"] == ref) if g != ref else (np.nan,) * 3 + (False,),
                   p=p_k, uji=uji_k)

    # komorbid
    for kmb in KOMORBID:
        p_c, uji_c = _uji_kategori(pd.crosstab(d[kmb], d[y]))
        tambah(LABEL_FAKTOR[kmb], "Tidak", d[kmb] == 0, referensi=True, p=p_c, uji=uji_c)
        tambah(LABEL_FAKTOR[kmb], "Ya", d[kmb] == 1, or_kasar=or_vs(d[kmb] == 1, d[kmb] == 0),
               variabel_adj=kmb, p=p_c, uji=uji_c)
    return pd.DataFrame(baris)


# ---------------------------------------------------------------- analisis lengkap
@dataclass
class HasilAnalisis:
    ringkasan: dict
    tabel: dict = field(default_factory=dict)      # (outcome, populasi) -> DataFrame tabel faktor
    regresi: pd.DataFrame = field(default_factory=pd.DataFrame)


def jalankan_analisis(pasien: pd.DataFrame, kunjungan: pd.DataFrame) -> HasilAnalisis:
    """Analisis Y1 dan Y2 terpisah pada dua populasi, dan model sensitivitas berlabel."""
    tabel_analisis = siapkan_tabel_analisis(pasien, kunjungan)
    hasil = HasilAnalisis(ringkasan=ringkasan_populasi(tabel_analisis))
    semua_reg = []
    for pop in (POP_UTAMA, POP_SEMUA):
        d = bangun_populasi(tabel_analisis, pop)
        for y in ("Y1", "Y2"):
            m1 = regresi_logistik(d, y, FAKTOR_MODEL, "M1 utama", pop)
            hasil.tabel[(y, pop)] = tabel_faktor(d, y, m1)
            semua_reg.append(m1)
            if pop == POP_UTAMA:  # frekuensi kunjungan: hanya sensitivitas bias deteksi
                semua_reg.append(regresi_logistik(d, y, FAKTOR_MODEL + ["log2_hari"],
                                                  "S-frekuensi: M1 + frekuensi kunjungan", pop))
        if pop == POP_UTAMA:
            semua_reg.append(regresi_logistik(d, "Y1_tanpa_ginjal", FAKTOR_MODEL,
                                              "S-Y1: tanpa nefropati dan CKD", pop))
    hasil.regresi = pd.concat(semua_reg, ignore_index=True)
    return hasil