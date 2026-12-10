"""Tahap 06: analisis faktor (bivariat + regresi logistik) per pasien.

Input : data/processed/pasien_bersih.csv  (Tahap 05, termasuk kolom *_rj)
        data/interim/04_kunjungan_flag.csv (untuk Y1 tanpa nefropati/CKD)
Output: data/processed/hasil_bivariat.csv
        data/processed/hasil_regresi.csv
        data/processed/06_analisis_ringkasan.txt

Keputusan analisis (semua dilaporkan, tidak ada pengisian nilai kosong):
- Populasi utama = pasien yang punya kunjungan rawat jalan (punya_rj = 1), karena
  komorbid pasien rawat inap yang tidak pernah rawat jalan tercatat jauh lebih sedikit
  (bias pencatatan). Komorbid yang dipakai = komorbid dari kunjungan rawat jalan (*_rj).
- Pasien dengan umur_tidak_wajar (< 18 tahun) atau umur pertama kosong dikeluarkan
  dari analisis (bukan diisi).
- Hasil = asosiasi, bukan sebab-akibat.
"""
from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PASIEN_DEFAULT = ROOT / "data" / "processed" / "pasien_bersih.csv"
FLAG_DEFAULT = ROOT / "data" / "interim" / "04_kunjungan_flag.csv"
OUT_DIR = ROOT / "data" / "processed"

KOMPLIKASI = ["ada_ulkus", "ada_neuropati", "ada_retinopati", "ada_nefropati", "ada_ckd"]
KOMORBID = ["ht", "chf", "ppok", "pjk"]
URUT_UMUR = ["<40", "40-49", "50-59", "60-69", ">=70"]
LABEL = {
    "jk_P": "Perempuan (vs laki-laki)",
    "umur_per10": "Umur (per +10 tahun)",
    "ht": "Hipertensi",
    "chf": "Gagal jantung (CHF)",
    "ppok": "PPOK",
    "pjk": "Penyakit jantung koroner (PJK)",
    "log2_hari": "Frekuensi kunjungan (per 2x lipat hari kunjungan)",
}
MIN_SEL = 5  # kelompok < 5 pasien ditandai sel_kecil


def siapkan(pasien: pd.DataFrame, flag: pd.DataFrame) -> pd.DataFrame:
    wajib = ["id_pasien", "jk", "umur_pertama", "kelompok_umur_pertama", "umur_tidak_wajar",
             "Y1", "Y2", "punya_rj", "hari_rj", "hari_kunjungan",
             *KOMORBID, *[f"{k}_rj" for k in KOMORBID]]
    hilang = [c for c in wajib if c not in pasien]
    if hilang:
        raise ValueError("Kolom wajib tidak ada di pasien_bersih: " + ", ".join(hilang))
    if pasien["id_pasien"].duplicated().any():
        raise ValueError("id_pasien ganda di pasien_bersih.")

    df = pasien.copy()
    df["umur_pertama"] = pd.to_numeric(df["umur_pertama"], errors="coerce")
    df["umur_tidak_wajar"] = df["umur_tidak_wajar"].astype(str).str.lower().eq("true")
    for c in ["Y1", "Y2", "punya_rj", "hari_rj", "hari_kunjungan", *KOMORBID,
              *[f"{k}_rj" for k in KOMORBID]]:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    f = flag[["id_pasien", *KOMPLIKASI]].copy()
    for c in KOMPLIKASI:
        f[c] = pd.to_numeric(f[c], errors="coerce")
    per_pasien = f.groupby("id_pasien")[KOMPLIKASI].max()
    df = df.merge(per_pasien, left_on="id_pasien", right_index=True, how="left", validate="one_to_one")
    if df[KOMPLIKASI].isna().any().any():
        raise ValueError("Ada pasien tanpa flag komplikasi pada file 04.")
    if (df[KOMPLIKASI].max(axis=1).astype(int) != df["Y1"].astype(int)).any():
        raise ValueError("Y1 di pasien_bersih tidak cocok dengan flag komplikasi 04.")
    df["Y1_tanpa_ginjal"] = df[["ada_ulkus", "ada_neuropati", "ada_retinopati"]].max(axis=1).astype(int)
    df["jk_P"] = df["jk"].astype(str).str.upper().str.startswith("P").astype(int)
    df["umur_per10"] = df["umur_pertama"] / 10.0
    df["log2_hari"] = np.log2(df["hari_rj"].where(df["hari_rj"] > 0))
    df["log2_hari_semua"] = np.log2(df["hari_kunjungan"].where(df["hari_kunjungan"] > 0))
    return df


def populasi(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    layak = df[(~df["umur_tidak_wajar"]) & df["umur_pertama"].notna()]
    return {
        "utama (punya rawat jalan)": layak[layak["punya_rj"] == 1].copy(),
        "semua pasien": layak.copy(),
    }


# ---------------------------------------------------------------- bivariat
def _uji_kategori(tabel: pd.DataFrame) -> tuple[float, str]:
    from scipy import stats

    t = tabel.loc[:, tabel.sum(axis=0) > 0]
    t = t.loc[t.sum(axis=1) > 0]
    if t.shape[0] < 2 or t.shape[1] < 2:
        return float("nan"), "tidak dapat diuji"
    chi2, p, _, exp = stats.chi2_contingency(t.values, correction=False)
    if t.shape == (2, 2) and (exp < 5).any():
        return float(stats.fisher_exact(t.values)[1]), "Fisher exact"
    if (exp < 5).mean() > 0.2:
        return float(p), "Chi-square (peringatan: sel harapan kecil)"
    return float(p), "Chi-square"


def _ringkas(x: pd.Series) -> str:
    x = x.dropna()
    if x.empty:
        return ""
    q1, med, q3 = x.quantile([0.25, 0.5, 0.75])
    return f"{med:.1f} [{q1:.1f}-{q3:.1f}]"


def bivariat(df: pd.DataFrame, y: str, nama_pop: str, komorbid_sfx: str, hari_col: str) -> list[dict]:
    from scipy import stats

    baris: list[dict] = []
    y0, y1 = df[df[y] == 0], df[df[y] == 1]

    def tambah(faktor, kategori, n0, n1, p, uji, ring0="", ring1=""):
        baris.append({
            "outcome": y, "populasi": nama_pop, "faktor": faktor, "kategori": kategori,
            "n_y0": n0, "n_y1": n1,
            "pct_y0": round(100 * n0 / max(len(y0), 1), 1) if not ring0 else "",
            "pct_y1": round(100 * n1 / max(len(y1), 1), 1) if not ring1 else "",
            "ringkasan_y0": ring0, "ringkasan_y1": ring1,
            "p_value": p, "uji": uji,
            "sel_kecil": bool((0 < n0 < MIN_SEL) or (0 < n1 < MIN_SEL)) if not ring0 else False,
        })

    # kategori: jk, kelompok umur, komorbid
    tabel_jk = pd.crosstab(df["jk"], df[y])
    p, uji = _uji_kategori(tabel_jk)
    for lv in tabel_jk.index:
        tambah("Jenis kelamin", str(lv), int(tabel_jk.loc[lv].get(0, 0)), int(tabel_jk.loc[lv].get(1, 0)), p, uji)

    tabel_um = pd.crosstab(df["kelompok_umur_pertama"], df[y]).reindex(URUT_UMUR).fillna(0).astype(int)
    p, uji = _uji_kategori(tabel_um)
    for lv in URUT_UMUR:
        tambah("Kelompok umur (kunjungan pertama)", lv, int(tabel_um.loc[lv].get(0, 0)),
               int(tabel_um.loc[lv].get(1, 0)), p, uji)

    for k in KOMORBID:
        col = f"{k}{komorbid_sfx}"
        d = df[df[col].notna()]
        tabel = pd.crosstab(d[col].astype(int), d[y]).reindex([0, 1]).fillna(0).astype(int)
        p, uji = _uji_kategori(tabel)
        tambah(LABEL[k], "Ya", int(tabel.loc[1].get(0, 0)), int(tabel.loc[1].get(1, 0)), p, uji)

    # numerik: umur, hari kunjungan
    for nama, col in [("Umur kunjungan pertama (tahun)", "umur_pertama"),
                      ("Jumlah hari kunjungan", hari_col)]:
        a, b = y0[col].dropna(), y1[col].dropna()
        p = float(stats.mannwhitneyu(a, b, alternative="two-sided")[1]) if len(a) and len(b) else float("nan")
        tambah(nama, "median [Q1-Q3]", len(a), len(b), p, "Mann-Whitney U", _ringkas(a), _ringkas(b))
    return baris


# ---------------------------------------------------------------- regresi
def logit(df: pd.DataFrame, y: str, xs: list[str], model: str, nama_pop: str, catatan: str = "") -> list[dict]:
    import statsmodels.api as sm
    from statsmodels.tools.sm_exceptions import PerfectSeparationError

    d = df[[y, *xs]].dropna()
    n, kej = len(d), int(d[y].sum())
    dasar = {"outcome": y, "model": model, "populasi": nama_pop, "n": n, "n_kejadian": kej,
             "epv": round(min(kej, n - kej) / len(xs), 1), "catatan": catatan}
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            hasil = sm.Logit(d[y].astype(float), sm.add_constant(d[xs].astype(float))).fit(disp=0, maxiter=200)
    except (PerfectSeparationError, np.linalg.LinAlgError, Warning) as exc:
        return [{**dasar, "variabel": "-", "label": "-", "OR": np.nan, "ci_low": np.nan, "ci_high": np.nan,
                 "p_value": np.nan, "catatan": f"model gagal: {type(exc).__name__}"}]
    ci = hasil.conf_int()
    out = []
    for v in xs:
        out.append({**dasar, "variabel": v, "label": LABEL.get(v, v),
                    "OR": float(np.exp(hasil.params[v])), "ci_low": float(np.exp(ci.loc[v, 0])),
                    "ci_high": float(np.exp(ci.loc[v, 1])), "p_value": float(hasil.pvalues[v])})
    return out


def jalankan(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    pops = populasi(df)
    utama = pops["utama (punya rawat jalan)"]
    semua = pops["semua pasien"]
    biv: list[dict] = []
    reg: list[dict] = []

    for y in ["Y1", "Y2"]:
        biv += bivariat(utama, y, "utama (punya rawat jalan)", "_rj", "hari_rj")
    biv += bivariat(semua, "Y1", "sensitivitas: semua pasien (komorbid semua kunjungan)", "", "hari_kunjungan")

    m1 = ["jk_P", "umur_per10", "ht", "chf", "ppok", "pjk"]
    # Pada populasi utama, komorbid = versi rawat jalan (*_rj). Kolom komorbid semua
    # kunjungan dibuang dulu agar tidak ada nama kolom ganda setelah diganti nama.
    u2 = utama.drop(columns=KOMORBID).rename(columns={f"{k}_rj": k for k in KOMORBID})

    for y, judul in [("Y1", "Y1 komplikasi"), ("Y2", "Y2 rawat inap")]:
        reg += logit(u2, y, m1, "M1 disesuaikan umur, jk, komorbid", "utama (punya rawat jalan)")
        reg += logit(u2, y, m1 + ["log2_hari"], "M2 = M1 + frekuensi kunjungan RJ", "utama (punya rawat jalan)",
                     "frekuensi kunjungan dipakai sebagai pengontrol (bias deteksi), bukan untuk ditafsirkan")
    reg += logit(u2, "Y1_tanpa_ginjal", m1, "S1 Y1 tanpa nefropati dan CKD", "utama (punya rawat jalan)",
                 "sensitivitas: komplikasi = ulkus/neuropati/retinopati")
    s = semua.copy()
    s["log2_hari"] = semua["log2_hari_semua"]
    reg += logit(s, "Y1", m1, "S2 Y1 semua pasien (komorbid semua kunjungan)", "semua pasien",
                 "sensitivitas: rentan bias pencatatan pasien RI tanpa RJ")

    ringkas = {
        "n_awal": len(df),
        "dikeluarkan_umur": int((df["umur_tidak_wajar"] | df["umur_pertama"].isna()).sum()),
        "n_semua": len(semua),
        "n_utama": len(utama),
        "y1_utama": int(utama["Y1"].sum()),
        "y2_utama": int(utama["Y2"].sum()),
    }
    return pd.DataFrame(biv), pd.DataFrame(reg), ringkas


def main() -> None:
    ap = argparse.ArgumentParser(description="Tahap 06: analisis faktor.")
    ap.add_argument("--pasien", default=str(PASIEN_DEFAULT))
    ap.add_argument("--flag", default=str(FLAG_DEFAULT))
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    ap.add_argument("--expected-patients", type=int, default=1024)
    a = ap.parse_args()
    for p in (a.pasien, a.flag):
        if not Path(p).exists():
            sys.exit(f"Input tidak ditemukan: {p}")
    try:
        pasien = pd.read_csv(a.pasien, encoding="utf-8-sig")
        flag = pd.read_csv(a.flag, dtype=str, encoding="utf-8-sig")
        df = siapkan(pasien, flag)
        if len(df) != a.expected_patients:
            sys.exit(f"Jumlah pasien {len(df)}; diharapkan {a.expected_patients}. Output tidak dibuat.")
        biv, reg, r = jalankan(df)
    except (ValueError, KeyError) as exc:
        sys.exit(f"Tahap 06 gagal; output tidak dibuat: {exc}")

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    biv.to_csv(out / "hasil_bivariat.csv", index=False, encoding="utf-8-sig")
    reg.to_csv(out / "hasil_regresi.csv", index=False, encoding="utf-8-sig")
    teks = [
        "RINGKASAN TAHAP 06",
        f"Pasien awal: {r['n_awal']}; dikeluarkan (umur tidak wajar/kosong): {r['dikeluarkan_umur']}",
        f"Populasi utama (punya rawat jalan): {r['n_utama']} pasien; Y1={r['y1_utama']}; Y2={r['y2_utama']}",
        f"Sensitivitas semua pasien: {r['n_semua']}",
        f"Baris bivariat: {len(biv)}; baris regresi: {len(reg)}",
        "Catatan: hasil adalah asosiasi, bukan sebab-akibat.",
    ]
    (out / "06_analisis_ringkasan.txt").write_text("\n".join(teks) + "\n", encoding="utf-8")
    print("\n".join(teks))


if __name__ == "__main__":
    main()