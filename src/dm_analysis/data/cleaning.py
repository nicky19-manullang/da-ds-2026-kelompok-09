#!/usr/bin/env python3
"""Pembersihan data kunjungan DM RSUD Porsea.

Fungsi utama: bersihkan(raw, catat) -> (kunjungan, pasien, banding, ringkas)
dan tulis_laporan(...). Dijalankan lewat `python bersihkan_data.py` di root proyek.

Menghasilkan tabel kunjungan (satu baris per kunjungan valid), tabel pasien unik
(status dan tipe DM dihitung ulang dari kode ICD-10 dan kriteria lab), serta laporan
masalah data beserta penanganannya.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd


def clean_patients(data: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Normalize generic patient-upload headers and reject invalid rows."""
    df = data.copy()
    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
        .str.replace(r"[^a-z0-9]+", "_", regex=True)
        .str.strip("_")
    )

    aliases = {
        "patient_id": "patient_id",
        "visit_date": "visit_date",
        "diagnosis": "diagnosis",
    }
    for alias in aliases:
        if alias not in df.columns:
            possible = next((c for c in df.columns if c.startswith(alias)), None)
            if possible:
                df = df.rename(columns={possible: alias})

    required = ["patient_id", "visit_date", "diagnosis"]
    for column in required:
        if column not in df.columns:
            df[column] = pd.NA

    df["patient_id"] = (
        df["patient_id"].astype("string").str.strip().replace("", pd.NA)
    )
    df["visit_date"] = pd.to_datetime(df["visit_date"], errors="coerce")
    df["diagnosis"] = df["diagnosis"].astype("string").str.strip()

    valid = df["patient_id"].notna() & df["visit_date"].notna() & df["diagnosis"].notna()
    cleaned = df.loc[valid].copy()
    cleaned = cleaned.drop_duplicates().reset_index(drop=True)
    cleaned["visit_date"] = cleaned["visit_date"].dt.strftime("%Y-%m-%d")
    rejected = int(len(df) - len(cleaned))
    return cleaned, rejected

MMOL_KE_MGDL = 18.018
AMBANG_MMOL = 33  # nilai glukosa di bawah ini dianggap mmol/L

# Rentang wajar (min, maks) - di luar rentang menjadi NaN.
# Empat pertama (imt, lingkar_pinggang, tekanan darah) sesuai spesifikasi tim;
# sisanya ditambahkan karena data mentah memuat nilai sentinel (0 / 9999).
RENTANG = {
    "usia": (1, 120),  # usia 0 pada data ini adalah placeholder, lihat laporan
    "imt": (10, 70),
    "lingkar_pinggang": (40, 200),
    "tekanan_sistolik": (60, 260),
    "tekanan_diastolik": (30, 160),
    "berat_badan": (20, 300),
    "tinggi_badan": (100, 220),
    "hba1c": (3, 20),
    "glukosa_darah": (20, 600),  # mg/dL, setelah konversi
    "kolesterol_total": (50, 600),
    "ldl": (20, 400),
    "hdl": (10, 150),
    "trigliserida": (20, 2000),
    "c_peptide": (0, 20),
    "usia_onset": (0, 120),
}
KOLOM_ANGKA = list(RENTANG)

KOLOM_MODUS = [
    "golongan_darah", "rhesus", "riwayat_keluarga_dm", "hipertensi", "dislipidemia",
    "riwayat_prediabetes", "merokok", "aktivitas_fisik", "status_kehamilan",
    "riwayat_dm_gestasional", "riwayat_ketoasidosis", "terapi_insulin",
    "obat_oral_antidiabetik",
]

KOLOM_KUNJUNGAN = [
    "id_kunjungan", "id_pasien", "tanggal_kunjungan", "tahun_kunjungan", "bulan_kunjungan",
    "jenis_layanan", "kode_icd10", "jenis_kelamin", "usia", "kelompok_usia",
    "berat_badan", "tinggi_badan", "imt", "kategori_imt", "lingkar_pinggang",
    "obesitas_sentral", "golongan_darah", "rhesus", "riwayat_keluarga_dm", "hipertensi",
    "dislipidemia", "riwayat_prediabetes", "merokok", "aktivitas_fisik", "status_kehamilan",
    "riwayat_dm_gestasional", "tekanan_sistolik", "tekanan_diastolik", "jenis_tes_glukosa",
    "glukosa_darah", "satuan_glukosa", "hba1c", "kolesterol_total", "ldl", "hdl",
    "trigliserida", "status_dm", "tipe_dm", "tahun_kunjungan_pertama", "usia_onset",
    "riwayat_ketoasidosis", "terapi_insulin", "obat_oral_antidiabetik", "c_peptide",
    "autoantibodi_gad",
]

KOLOM_PASIEN = [
    "id_pasien", "jenis_kelamin", "usia", "kelompok_usia", "berat_badan", "tinggi_badan",
    "imt", "kategori_imt", "lingkar_pinggang", "obesitas_sentral", "golongan_darah", "rhesus",
    "riwayat_keluarga_dm", "hipertensi", "dislipidemia", "riwayat_prediabetes", "merokok",
    "aktivitas_fisik", "status_kehamilan", "riwayat_dm_gestasional", "tekanan_sistolik",
    "tekanan_diastolik", "glukosa_rata", "glukosa_puasa_maks", "glukosa_sewaktu_maks",
    "hba1c_rata", "hba1c_maks", "kolesterol_total", "ldl", "hdl", "trigliserida",
    "usia_onset", "riwayat_ketoasidosis", "terapi_insulin", "obat_oral_antidiabetik",
    "c_peptide", "autoantibodi_gad", "jumlah_kunjungan", "tahun_kunjungan_pertama",
    "ada_kode_dm", "status_dm", "tipe_dm",
]

KOLOM_KELENGKAPAN = [
    "imt", "lingkar_pinggang", "golongan_darah", "riwayat_keluarga_dm", "hipertensi",
    "dislipidemia", "riwayat_prediabetes", "hba1c_rata", "c_peptide",
]

KOLOM_INTEGER_KUNJUNGAN = [
    "tahun_kunjungan", "bulan_kunjungan", "usia", "status_dm", "tahun_kunjungan_pertama",
    "usia_onset", "tekanan_sistolik", "tekanan_diastolik",
]
KOLOM_INTEGER_PASIEN = [
    "usia", "status_dm", "tahun_kunjungan_pertama", "usia_onset", "jumlah_kunjungan",
]


class Catatan:
    """Mengumpulkan masalah yang ditemukan beserta penanganannya untuk laporan."""

    def __init__(self) -> None:
        self.baris: list[tuple[str, int, str]] = []

    def tambah(self, masalah: str, jumlah: int, penanganan: str) -> None:
        if int(jumlah) > 0:
            self.baris.append((masalah, int(jumlah), penanganan))


# ----------------------------------------------------------------- utilitas ----
def modus(s: pd.Series):
    """Nilai paling sering muncul. Jika seri, ambil yang paling baru (data terurut tanggal)."""
    s = s.dropna()
    if s.empty:
        return np.nan
    hitung = s.value_counts()
    teratas = set(hitung[hitung == hitung.max()].index)
    if len(teratas) == 1:
        return next(iter(teratas))
    for nilai in s.iloc[::-1]:
        if nilai in teratas:
            return nilai
    return np.nan


def modus_gad(s: pd.Series):
    """Untuk autoantibodi GAD, utamakan hasil pemeriksaan daripada 'Tidak diperiksa'."""
    diperiksa = s[s != "Tidak diperiksa"].dropna()
    return modus(diperiksa) if not diperiksa.empty else modus(s)


def kelompok_usia(usia: pd.Series) -> pd.Series:
    hasil = pd.cut(
        usia, bins=[-np.inf, 15, 30, 45, 60, np.inf],
        labels=["<15", "15-29", "30-44", "45-59", "60+"], right=False,
    )
    return hasil.astype(object)


def kategori_imt(imt: pd.Series) -> pd.Series:
    """Standar Asia-Pasifik."""
    hasil = pd.cut(
        imt, bins=[0, 18.5, 23, 25, 30, np.inf],
        labels=["Kurus", "Normal", "Berisiko", "Obesitas I", "Obesitas II"], right=False,
    )
    return hasil.astype(object)


def obesitas_sentral(lingkar: pd.Series, jk: pd.Series) -> pd.Series:
    ambang = jk.map({"L": 90, "P": 80})
    hasil = pd.Series(np.nan, index=lingkar.index, dtype=object)
    ada = lingkar.notna() & ambang.notna()
    hasil[ada & (lingkar >= ambang)] = "Ya"
    hasil[ada & (lingkar < ambang)] = "Tidak"
    return hasil


def jadikan_integer(df: pd.DataFrame, kolom: list[str]) -> pd.DataFrame:
    for c in kolom:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").round().astype("Int64")
    return df


# ----------------------------------------------------------------- pipeline ----
def standardisasi_id(seri: pd.Series) -> pd.Series:
    """Ambil angkanya saja lalu format menjadi P00001."""
    angka = seri.astype("string").str.replace(r"\D", "", regex=True)
    hasil = pd.Series(pd.NA, index=seri.index, dtype="string")
    ada = angka.notna() & (angka.str.len() > 0)
    hasil[ada] = "P" + angka[ada].str.zfill(5)
    return hasil


def bersihkan(raw: pd.DataFrame, catat: Catatan):
    df = raw.copy()
    n_mentah = len(df)

    # Rapikan spasi dan string kosong pada semua kolom teks.
    for c in df.columns:
        df[c] = df[c].astype("string").str.strip().replace("", pd.NA)

    # --- 2. Standardisasi ID pasien ------------------------------------------
    id_asli = df["id_pasien"]
    id_baru = standardisasi_id(id_asli)
    tidak_baku = ~raw["id_pasien"].str.fullmatch(r"P\d{5}", na=False)  # termasuk yang hanya berbeda spasi
    catat.tambah(
        "ID pasien tidak baku (spasi, huruf kecil, tanda '-', tanpa pola P#####)",
        tidak_baku.sum(), "Diambil angkanya lalu diformat ulang menjadi P00001.",
    )
    id_unik_mentah = int(raw["id_pasien"].nunique())  # dari data asli, sebelum spasi dirapikan
    df["id_pasien"] = id_baru
    tanpa_id = df["id_pasien"].isna()
    catat.tambah("Baris tanpa ID pasien yang dapat dibaca", tanpa_id.sum(), "Baris dihapus.")
    df = df[~tanpa_id].copy()

    # --- 3. Tanggal ----------------------------------------------------------
    tgl_asli = df["tanggal_kunjungan"]
    bukan_iso = ~tgl_asli.str.fullmatch(r"\d{4}-\d{2}-\d{2}", na=False)
    catat.tambah(
        "Format tanggal campuran (mis. dd/mm/yyyy)", bukan_iso.sum(),
        "Diparse dengan dayfirst=True, format='mixed', lalu disimpan sebagai yyyy-mm-dd.",
    )
    df["tanggal_kunjungan"] = pd.to_datetime(tgl_asli, dayfirst=True, format="mixed", errors="coerce")
    gagal = df["tanggal_kunjungan"].isna()
    catat.tambah("Tanggal kunjungan tidak dapat diparse", gagal.sum(), "Baris dihapus.")
    df = df[~gagal].copy()

    # Rapikan kategori dasar.
    df["jenis_kelamin"] = df["jenis_kelamin"].str.upper()
    salah_jk = df["jenis_kelamin"].notna() & ~df["jenis_kelamin"].isin(["L", "P"])
    catat.tambah("Jenis kelamin di luar L/P", salah_jk.sum(), "Diubah menjadi kosong (NaN).")
    df.loc[salah_jk, "jenis_kelamin"] = pd.NA
    df["jenis_layanan"] = df["jenis_layanan"].str.title()
    df["jenis_tes_glukosa"] = df["jenis_tes_glukosa"].str.capitalize()
    df["kode_icd10"] = df["kode_icd10"].str.upper().str.replace(" ", "", regex=False)

    # --- 8. Golongan darah dan rhesus ---------------------------------------
    gd_asli = df["golongan_darah"]
    gd = gd_asli.str.upper()
    ubah_gd = gd_asli.notna() & (gd_asli != gd)
    catat.tambah("Golongan darah huruf kecil (a, b, ab, o)", ubah_gd.sum(),
                 "Distandarkan menjadi huruf besar (A, B, AB, O).")
    tidak_valid_gd = gd.notna() & ~gd.isin(["A", "B", "AB", "O"])
    catat.tambah("Golongan darah di luar A/B/AB/O", tidak_valid_gd.sum(), "Diubah menjadi NaN.")
    df["golongan_darah"] = gd.where(~tidak_valid_gd, pd.NA)

    rh_asli = df["rhesus"]
    rh = rh_asli.str.lower().map(
        {"positif": "Positif", "+": "Positif", "pos": "Positif",
         "negatif": "Negatif", "-": "Negatif", "neg": "Negatif"}
    )
    ubah_rh = rh_asli.notna() & (rh_asli != rh)
    catat.tambah("Rhesus ditulis '+' / '-'", ubah_rh.sum(), "Distandarkan menjadi Positif / Negatif.")
    df["rhesus"] = rh

    # --- 4. Angka dan satuan glukosa ----------------------------------------
    for c in KOLOM_ANGKA:
        asli = df[c]
        angka = pd.to_numeric(asli, errors="coerce")
        catat.tambah(f"Nilai non-angka pada {c}", (asli.notna() & angka.isna()).sum(),
                     "Diubah menjadi NaN.")
        df[c] = angka.astype(float)

    glu = df["glukosa_darah"]
    satuan = df["satuan_glukosa"].str.lower()
    adalah_mmol = (satuan == "mmol/l") | ((glu > 0) & (glu < AMBANG_MMOL))
    catat.tambah(
        "Glukosa dalam satuan mmol/L", adalah_mmol.sum(),
        f"Dikalikan {MMOL_KE_MGDL} agar seragam dalam mg/dL.",
    )
    df.loc[adalah_mmol, "glukosa_darah"] = (glu[adalah_mmol] * MMOL_KE_MGDL).round(1)
    df["satuan_glukosa"] = np.where(df["glukosa_darah"].notna(), "mg/dL", pd.NA)

    # --- 5. Duplikat kunjungan ----------------------------------------------
    kunci = ["id_pasien", "tanggal_kunjungan", "jenis_layanan"]
    acuan_status = df[["id_pasien", "status_dm", "tipe_dm"]].copy()  # label mentah untuk pembanding
    lengkap = df.drop(columns=["id_kunjungan"]).notna().sum(axis=1)
    urut = df.assign(_lengkap=lengkap).sort_values(["_lengkap", "id_kunjungan"], ascending=[False, True])
    dobel = urut.duplicated(kunci, keep="first")
    catat.tambah(
        "Kunjungan duplikat (pasien + tanggal + layanan sama)", dobel.sum(),
        "Dihapus; dipertahankan baris dengan data paling lengkap.",
    )
    df = urut[~dobel].drop(columns=["_lengkap"])
    df = df.sort_values(["tanggal_kunjungan", "id_kunjungan"]).reset_index(drop=True)

    # --- 6 & 7. Validasi rentang --------------------------------------------
    alasan = {
        "usia": "Usia 0 / di luar 1-120 dianggap placeholder",
    }
    for c, (lo, hi) in RENTANG.items():
        luar = df[c].notna() & ((df[c] < lo) | (df[c] > hi))
        catat.tambah(
            f"{c} di luar rentang wajar ({lo}-{hi})", luar.sum(),
            "Diubah menjadi NaN." + (f" {alasan[c]}." if c in alasan else ""),
        )
        df.loc[luar, c] = np.nan

    # --- 9. Hitung ulang IMT -------------------------------------------------
    perlu = df["imt"].isna() & df["berat_badan"].notna() & df["tinggi_badan"].notna()
    hitung = (df["berat_badan"] / (df["tinggi_badan"] / 100) ** 2).round(1)
    df.loc[perlu, "imt"] = hitung[perlu]
    lo, hi = RENTANG["imt"]
    masih_luar = df["imt"].notna() & ((df["imt"] < lo) | (df["imt"] > hi))
    pulih = int((perlu & df["imt"].notna() & ~masih_luar).sum())
    catat.tambah("IMT kosong (termasuk yang dikosongkan di atas) namun berat dan tinggi badan tersedia", pulih,
                 "Dihitung ulang: IMT = BB / (TB/100)^2.")
    df.loc[masih_luar, "imt"] = np.nan
    catat.tambah("IMT hasil hitung ulang masih di luar rentang", masih_luar.sum(), "Diubah menjadi NaN.")

    # Usia onset tidak boleh lebih besar dari usia.
    onset_salah = df["usia_onset"].notna() & df["usia"].notna() & (df["usia_onset"] > df["usia"])
    catat.tambah("Usia onset DM lebih besar dari usia pasien", onset_salah.sum(),
                 "Usia onset diubah menjadi NaN.")
    df.loc[onset_salah, "usia_onset"] = np.nan

    # --- 10. Kolom turunan ---------------------------------------------------
    df["tahun_kunjungan"] = df["tanggal_kunjungan"].dt.year
    df["bulan_kunjungan"] = df["tanggal_kunjungan"].dt.month
    df["kelompok_usia"] = kelompok_usia(df["usia"])
    df["kategori_imt"] = kategori_imt(df["imt"])
    df["obesitas_sentral"] = obesitas_sentral(df["lingkar_pinggang"], df["jenis_kelamin"])

    # --- 12. Tabel pasien unik ----------------------------------------------
    df = df.sort_values(["id_pasien", "tanggal_kunjungan", "id_kunjungan"]).reset_index(drop=True)
    g = df.groupby("id_pasien", sort=True)

    kolom_rata = ["usia", "berat_badan", "tinggi_badan", "imt", "lingkar_pinggang",
                  "tekanan_sistolik", "tekanan_diastolik", "kolesterol_total", "ldl", "hdl",
                  "trigliserida", "c_peptide"]
    pas = g[kolom_rata].mean()
    pas["jenis_kelamin"] = g["jenis_kelamin"].agg(modus)
    pas["hba1c_rata"] = g["hba1c"].mean()
    pas["hba1c_maks"] = g["hba1c"].max()
    pas["glukosa_rata"] = g["glukosa_darah"].mean()
    pas["glukosa_puasa_maks"] = df[df["jenis_tes_glukosa"] == "Puasa"].groupby("id_pasien")["glukosa_darah"].max()
    pas["glukosa_sewaktu_maks"] = df[df["jenis_tes_glukosa"] == "Sewaktu"].groupby("id_pasien")["glukosa_darah"].max()
    pas["usia_onset"] = g["usia_onset"].min()
    for c in KOLOM_MODUS:
        pas[c] = g[c].agg(modus)
    pas["autoantibodi_gad"] = g["autoantibodi_gad"].agg(modus_gad)
    pas["jumlah_kunjungan"] = g.size()
    pas["tahun_kunjungan_pertama"] = g["tahun_kunjungan"].min()

    pas["usia"] = pas["usia"].round()
    for c in ["berat_badan", "tinggi_badan", "imt", "lingkar_pinggang", "tekanan_sistolik",
              "tekanan_diastolik", "glukosa_rata", "kolesterol_total", "ldl", "hdl", "trigliserida"]:
        pas[c] = pas[c].round(1)
    pas["hba1c_rata"] = pas["hba1c_rata"].round(2)
    pas["c_peptide"] = pas["c_peptide"].round(2)

    pas["kelompok_usia"] = kelompok_usia(pas["usia"])
    pas["kategori_imt"] = kategori_imt(pas["imt"])
    pas["obesitas_sentral"] = obesitas_sentral(pas["lingkar_pinggang"], pas["jenis_kelamin"])

    # --- 13 & 14. Status dan tipe DM ----------------------------------------
    kode = df["kode_icd10"].fillna("")
    df["_kode_dm"] = kode.str.match(r"^(E1[0-4]|O24)")
    df["_tipe_kode"] = np.select(
        [kode.str.startswith("E10"), kode.str.startswith("E11"), kode.str.startswith("O24"),
         kode.str.match(r"^E1[234]")],
        ["Tipe 1", "Tipe 2", "Gestasional", "Tipe lain"], default="",
    )
    df.loc[~df["_kode_dm"], "_tipe_kode"] = pd.NA
    pas["ada_kode_dm_bool"] = df.groupby("id_pasien")["_kode_dm"].max()
    tipe_kode = df[df["_kode_dm"]].groupby("id_pasien")["_tipe_kode"].agg(modus)

    lab = (
        (pas["hba1c_maks"] >= 6.5)
        | (pas["glukosa_puasa_maks"] >= 126)
        | (pas["glukosa_sewaktu_maks"] >= 200)
    )
    dm = pas["ada_kode_dm_bool"].fillna(False).astype(bool) | lab.fillna(False)
    pas["status_dm"] = dm.astype(int)
    pas["ada_kode_dm"] = np.where(pas["ada_kode_dm_bool"].fillna(False), "Ya", "Tidak")
    pas["tipe_dm"] = np.where(
        ~dm, "Non-DM", pas.index.map(tipe_kode).to_series(index=pas.index).fillna("Belum terklasifikasi")
    )
    pas = pas.drop(columns=["ada_kode_dm_bool"])

    # Bandingkan dengan label mentah.
    mentah_status = pd.to_numeric(acuan_status["status_dm"], errors="coerce").groupby(acuan_status["id_pasien"]).max()
    mentah_tipe = acuan_status.groupby("id_pasien")["tipe_dm"].agg(modus)
    banding = pd.DataFrame({
        "status_mentah": mentah_status, "status_hitung": pas["status_dm"],
        "tipe_mentah": mentah_tipe, "tipe_hitung": pas["tipe_dm"],
    }).reindex(pas.index)

    pas = pas.reset_index()[KOLOM_PASIEN]
    pas = jadikan_integer(pas, KOLOM_INTEGER_PASIEN)

    # Sebarkan label DM yang sudah dihitung ulang ke tabel kunjungan.
    peta = pas.set_index("id_pasien")
    df["status_dm"] = df["id_pasien"].map(peta["status_dm"])
    df["tipe_dm"] = df["id_pasien"].map(peta["tipe_dm"])
    df["tahun_kunjungan_pertama"] = df["id_pasien"].map(peta["tahun_kunjungan_pertama"])

    # --- 11. Tabel kunjungan -------------------------------------------------
    kun = df[KOLOM_KUNJUNGAN].copy()
    kun = kun.sort_values(["tanggal_kunjungan", "id_kunjungan"]).reset_index(drop=True)
    kun = jadikan_integer(kun, KOLOM_INTEGER_KUNJUNGAN)
    kun["tanggal_kunjungan"] = kun["tanggal_kunjungan"].dt.strftime("%Y-%m-%d")

    ringkas = {
        "baris_mentah": n_mentah,
        "baris_bersih": len(kun),
        "id_unik_mentah": id_unik_mentah,
        "pasien_unik": len(pas),
    }
    return kun, pas, banding, ringkas


# ------------------------------------------------------------------ laporan ----
def tabel_md(kepala: list[str], baris: list[list]) -> str:
    teks = "| " + " | ".join(kepala) + " |\n| " + " | ".join("---" for _ in kepala) + " |\n"
    for b in baris:
        teks += "| " + " | ".join(str(x) for x in b) + " |\n"
    return teks


def tulis_laporan(path: Path, sumber: Path, kun, pas, banding, ringkas, catat: Catatan) -> None:
    p = ringkas
    dm = int(pas["status_dm"].sum())
    bagian = [
        "# Laporan Pembersihan Data\n",
        f"Dibuat: {date.today().isoformat()}  \nSumber: `{sumber.name}`\n",
        "## Ringkasan\n",
        tabel_md(["Ukuran", "Jumlah"], [
            ["Baris data mentah", f"{p['baris_mentah']:,}"],
            ["Baris data bersih (kunjungan)", f"{p['baris_bersih']:,}"],
            ["Baris dihapus", f"{p['baris_mentah'] - p['baris_bersih']:,}"],
            ["ID pasien mentah (unik)", f"{p['id_unik_mentah']:,}"],
            ["Pasien unik setelah bersih", f"{p['pasien_unik']:,}"],
            ["Pasien DM (status_dm = 1)", f"{dm:,} ({dm / len(pas):.1%})"],
        ]),
        "## Masalah yang ditemukan dan penanganannya\n",
        tabel_md(["No", "Masalah", "Jumlah", "Penanganan"],
                 [[i + 1, m, f"{n:,}", h] for i, (m, n, h) in enumerate(catat.baris)]),
        "## Distribusi tipe DM (pasien)\n",
        tabel_md(["Tipe DM", "Pasien", "Persen"],
                 [[k, f"{v:,}", f"{v / len(pas):.1%}"] for k, v in pas["tipe_dm"].value_counts().items()]),
        "## Pembanding dengan label mentah\n",
        f"Status DM hasil hitung ulang berbeda dari label mentah pada "
        f"**{int((banding['status_mentah'] != banding['status_hitung']).sum())}** pasien.  \n"
        f"Tipe DM berbeda pada **{int((banding['tipe_mentah'] != banding['tipe_hitung']).sum())}** pasien.\n",
        tabel_md(["Tipe mentah", "Tipe hitung ulang", "Pasien"],
                 [[a, b, f"{n:,}"] for (a, b), n in
                  banding.fillna({"tipe_mentah": "(kosong)"}).groupby(["tipe_mentah", "tipe_hitung"]).size().items()]),
        "## Kelengkapan variabel pasien (nilai kosong)\n",
        tabel_md(["Variabel", "Kosong", "Persen kosong"],
                 [[c, f"{int(pas[c].isna().sum()):,}", f"{pas[c].isna().mean():.1%}"]
                  for c in sorted(KOLOM_KELENGKAPAN, key=lambda k: -pas[k].isna().mean())]),
        "## Catatan dan asumsi\n",
        "- Status DM = 1 bila ada kode ICD-10 E10-E14 atau O24 pada salah satu kunjungan, "
        "ATAU HbA1c maks >= 6,5, ATAU glukosa puasa maks >= 126, ATAU glukosa sewaktu maks >= 200 mg/dL.\n"
        "- Tipe DM: E10 = Tipe 1, E11 = Tipe 2, O24 = Gestasional, E12-E14 = Tipe lain. "
        "Bila ada beberapa kode, dipakai yang paling sering (seri: yang terbaru). "
        "Memenuhi kriteria lab tanpa kode DM = Belum terklasifikasi.\n"
        "- Kolom `status_dm` dan `tipe_dm` pada tabel kunjungan diisi dari hasil hitung ulang di tabel pasien.\n"
        "- Variabel numerik pasien memakai rata-rata (HbA1c maks dan glukosa maks memakai nilai tertinggi); "
        "variabel kategorik memakai modus. Hasil autoantibodi GAD mengutamakan hasil pemeriksaan.\n"
        "- Pasien berusia < 15 tahun diberi kelompok usia `<15` agar tidak kosong.\n"
        "- Rentang wajar selain IMT, lingkar pinggang, dan tekanan darah ditambahkan karena data memuat "
        "nilai placeholder (0 dan 9999).\n",
    ]
    path.write_text("\n".join(bagian), encoding="utf-8")