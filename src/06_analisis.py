"""Tahap 06: analisis faktor (bivariat + regresi logistik) per pasien.

Input : data/processed/pasien_bersih.csv (Tahap 05)
        data/processed/kunjungan_bersih.csv (Tahap 05)
Output: data/processed/hasil_bivariat.csv
        data/processed/hasil_regresi.csv
        data/processed/06_analisis_ringkasan.txt

Keputusan analisis:
- Populasi utama = pasien dengan umur valid dan sedikitnya satu kunjungan rawat jalan
  (punya_rj = 1).
- Komorbid utama diambil dari kunjungan rawat jalan (*_rj).
- Pasien dengan umur_tidak_wajar atau umur pertama kosong dikeluarkan; nilai tidak diisi.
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
KUNJUNGAN_DEFAULT = ROOT / "data" / "processed" / "kunjungan_bersih.csv"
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
    "log2_hari": "Frekuensi kunjungan RJ (per 2x lipat hari kunjungan)",
}
MODEL_M1 = "M1 disesuaikan umur, jk, komorbid"
MODEL_S1 = "S1 = M1 + frekuensi kunjungan RJ"
MODEL_S2 = "S2 = Y1 tanpa nefropati dan CKD"
FAKTOR_M1 = ["jk_P", "umur_per10", "ht", "chf", "ppok", "pjk"]
MIN_SEL = 5  # kelompok < 5 pasien ditandai sel_kecil


def siapkan(pasien: pd.DataFrame, kunjungan: pd.DataFrame) -> pd.DataFrame:
    wajib = ["id_pasien", "jk", "umur_pertama", "kelompok_umur_pertama", "umur_tidak_wajar",
             "Y1", "Y2", "punya_rj", "hari_rj", "hari_kunjungan",
             *KOMORBID, *[f"{k}_rj" for k in KOMORBID]]
    hilang = [c for c in wajib if c not in pasien]
    if hilang:
        raise ValueError("Kolom wajib tidak ada di pasien_bersih: " + ", ".join(hilang))
    pasien = pasien.copy()
    pasien["id_pasien"] = pasien["id_pasien"].astype("string").str.strip()
    if pasien["id_pasien"].isna().any() or pasien["id_pasien"].eq("").any():
        raise ValueError("id_pasien kosong di pasien_bersih.")
    if pasien["id_pasien"].duplicated().any():
        raise ValueError("id_pasien ganda di pasien_bersih.")
    wajib_kunjungan = ["id_pasien", "layanan", *KOMPLIKASI]
    hilang_kunjungan = [c for c in wajib_kunjungan if c not in kunjungan]
    if hilang_kunjungan:
        raise ValueError(
            "Kolom wajib tidak ada di kunjungan_bersih: " + ", ".join(hilang_kunjungan)
        )

    df = pasien.copy()
    df["umur_pertama"] = pd.to_numeric(df["umur_pertama"], errors="coerce")
    df["umur_tidak_wajar"] = df["umur_tidak_wajar"].astype(str).str.lower().eq("true")
    for c in ["Y1", "Y2", "punya_rj", "hari_rj", "hari_kunjungan", *KOMORBID,
              *[f"{k}_rj" for k in KOMORBID]]:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    f = kunjungan[wajib_kunjungan].copy()
    f["id_pasien"] = f["id_pasien"].astype("string").str.strip()
    if f["id_pasien"].isna().any() or f["id_pasien"].eq("").any():
        raise ValueError("id_pasien kosong di kunjungan_bersih.")
    f["layanan"] = f["layanan"].astype("string").str.strip().str.upper()
    if f["layanan"].isna().any() or not f["layanan"].isin(["RJ", "RI"]).all():
        raise ValueError("layanan di kunjungan_bersih harus berisi RJ atau RI.")
    orphan_ids = set(f["id_pasien"]) - set(df["id_pasien"])
    if orphan_ids:
        raise ValueError("Ada id_pasien di kunjungan_bersih yang tidak ada di pasien_bersih.")
    for c in KOMPLIKASI:
        f[c] = pd.to_numeric(f[c], errors="coerce")
    if f[KOMPLIKASI].isna().any().any() or not f[KOMPLIKASI].isin([0, 1]).all().all():
        raise ValueError("Flag komplikasi di kunjungan_bersih harus berisi nilai 0 atau 1.")
    per_pasien = f.groupby("id_pasien")[KOMPLIKASI].max()
    df = df.merge(per_pasien, left_on="id_pasien", right_index=True, how="left", validate="one_to_one")
    if df[KOMPLIKASI].isna().any().any():
        raise ValueError("Ada pasien tanpa flag komplikasi di kunjungan_bersih.")
    df["Y1"] = pd.to_numeric(df["Y1"], errors="coerce")
    df["Y2"] = pd.to_numeric(df["Y2"], errors="coerce")
    if df[["Y1", "Y2"]].isna().any().any() or not df[["Y1", "Y2"]].isin([0, 1]).all().all():
        raise ValueError("Y1 dan Y2 di pasien_bersih harus berisi nilai 0 atau 1.")
    if (df[KOMPLIKASI].max(axis=1).astype(int) != df["Y1"].astype(int)).any():
        raise ValueError("Y1 di pasien_bersih tidak cocok dengan flag komplikasi kunjungan.")
    ri_per_pasien = f.groupby("id_pasien")["layanan"].apply(lambda values: values.eq("RI").any())
    if (ri_per_pasien.reindex(df["id_pasien"]).astype(int).to_numpy() != df["Y2"].astype(int).to_numpy()).any():
        raise ValueError("Y2 di pasien_bersih tidak cocok dengan layanan RI di kunjungan_bersih.")
    df["jk_P"] = df["jk"].astype(str).str.upper().str.startswith("P").astype(int)
    df["umur_per10"] = df["umur_pertama"] / 10.0
    return df


def populasi(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    layak = df[(~df["umur_tidak_wajar"]) & df["umur_pertama"].notna()]
    return {
        "utama (punya rawat jalan)": layak[layak["punya_rj"] == 1].copy(),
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


def bivariat(df: pd.DataFrame, y: str, nama_pop: str, komorbid_sfx: str) -> list[dict]:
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

    # Numerik: umur pada kunjungan pertama.
    a, b = y0["umur_pertama"].dropna(), y1["umur_pertama"].dropna()
    p = float(stats.mannwhitneyu(a, b, alternative="two-sided")[1]) if len(a) and len(b) else float("nan")
    tambah("Umur kunjungan pertama (tahun)", "median [Q1-Q3]", len(a), len(b), p,
           "Mann-Whitney U", _ringkas(a), _ringkas(b))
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
    biv: list[dict] = []
    reg: list[dict] = []

    for y in ["Y1", "Y2"]:
        biv += bivariat(utama, y, "utama (punya rawat jalan)", "_rj")

    m1 = FAKTOR_M1
    # Pada populasi utama, komorbid = versi rawat jalan (*_rj). Kolom komorbid semua
    # kunjungan dibuang dulu agar tidak ada nama kolom ganda setelah diganti nama.
    u2 = utama.drop(columns=KOMORBID).rename(columns={f"{k}_rj": k for k in KOMORBID})

    for y in ("Y1", "Y2"):
        reg += logit(u2, y, m1, MODEL_M1, "utama (punya rawat jalan)")

    s1 = u2.copy()
    if s1["hari_rj"].le(0).any():
        raise ValueError("hari_rj harus positif pada kohor utama untuk model S1.")
    s1["log2_hari"] = np.log2(s1["hari_rj"])
    for y in ("Y1", "Y2"):
        reg += logit(
            s1,
            y,
            [*m1, "log2_hari"],
            MODEL_S1,
            "utama (punya rawat jalan)",
            "frekuensi kunjungan dipakai sebagai pengontrol bias deteksi",
        )

    s2 = u2.copy()
    s2["Y1_tanpa_ginjal"] = s2[
        ["ada_ulkus", "ada_neuropati", "ada_retinopati"]
    ].max(axis=1).astype(int)
    reg += logit(
        s2,
        "Y1_tanpa_ginjal",
        m1,
        MODEL_S2,
        "utama (punya rawat jalan)",
        "sensitivitas: komplikasi = ulkus/neuropati/retinopati",
    )

    ringkas = {
        "n_awal": len(df),
        "dikeluarkan_umur": int((df["umur_tidak_wajar"] | df["umur_pertama"].isna()).sum()),
        "umur_kosong": int(df["umur_pertama"].isna().sum()),
        "umur_tidak_wajar": int(df["umur_tidak_wajar"].sum()),
        "umur_kosong_dan_tidak_wajar": int(
            (df["umur_pertama"].isna() & df["umur_tidak_wajar"]).sum()
        ),
        "n_umur_valid": int(
            ((~df["umur_tidak_wajar"]) & df["umur_pertama"].notna()).sum()
        ),
        "n_tanpa_rj": int(df["punya_rj"].eq(0).sum()),
        "n_tanpa_rj_umur_valid": int(
            (
                (~df["umur_tidak_wajar"])
                & df["umur_pertama"].notna()
                & df["punya_rj"].eq(0)
            ).sum()
        ),
        "n_umur_invalid_tanpa_rj": int(
            (
                (df["umur_tidak_wajar"] | df["umur_pertama"].isna())
                & df["punya_rj"].eq(0)
            ).sum()
        ),
        "n_utama": len(utama),
        "y1_utama": int(utama["Y1"].sum()),
        "y2_utama": int(utama["Y2"].sum()),
        "n_s1": len(s1),
        "s1_y1": int(s1["Y1"].sum()),
        "s1_y2": int(s1["Y2"].sum()),
        "y1_tanpa_ginjal": int(s2["Y1_tanpa_ginjal"].sum()),
    }
    return pd.DataFrame(biv), pd.DataFrame(reg), ringkas


def main() -> None:
    ap = argparse.ArgumentParser(description="Tahap 06: analisis faktor.")
    ap.add_argument("--pasien", default=str(PASIEN_DEFAULT))
    ap.add_argument("--kunjungan", default=str(KUNJUNGAN_DEFAULT))
    ap.add_argument("--out-dir", default=str(OUT_DIR))
    ap.add_argument("--expected-patients", type=int, default=1024)
    a = ap.parse_args()
    for p in (a.pasien, a.kunjungan):
        if not Path(p).exists():
            sys.exit(f"Input tidak ditemukan: {p}")
    try:
        pasien = pd.read_csv(
            a.pasien, dtype={"id_pasien": "string"}, encoding="utf-8-sig"
        )
        kunjungan = pd.read_csv(
            a.kunjungan, dtype={"id_pasien": "string"}, encoding="utf-8-sig"
        )
        df = siapkan(pasien, kunjungan)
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
        f"Pasien awal: {r['n_awal']}",
        f"Umur kosong: {r['umur_kosong']}; tidak wajar: {r['umur_tidak_wajar']}; "
        f"keduanya: {r['umur_kosong_dan_tidak_wajar']}; umur valid: {r['n_umur_valid']}",
        f"Tanpa RJ: {r['n_tanpa_rj']}; di antaranya umur valid: "
        f"{r['n_tanpa_rj_umur_valid']}; umur tidak valid sekaligus tanpa RJ: "
        f"{r['n_umur_invalid_tanpa_rj']}",
        f"Populasi utama (umur valid + RJ): {r['n_utama']} pasien; "
        f"Y1={r['y1_utama']}; Y2={r['y2_utama']}",
        f"Sensitivitas S1 (M1 + frekuensi RJ): {r['n_s1']} pasien; "
        f"Y1={r['s1_y1']}; Y2={r['s1_y2']}",
        f"Sensitivitas S2 (Y1 tanpa nefropati/CKD): {r['n_utama']} pasien; Y1={r['y1_tanpa_ginjal']}",
        f"Baris bivariat: {len(biv)}; baris regresi: {len(reg)}",
        "Catatan: hasil adalah asosiasi, bukan sebab-akibat.",
    ]
    (out / "06_analisis_ringkasan.txt").write_text("\n".join(teks) + "\n", encoding="utf-8")
    print("\n".join(teks))


if __name__ == "__main__":
    main()