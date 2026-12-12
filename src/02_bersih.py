"""
02_bersih.py - Tahap 02: pembersihan dasar data kunjungan DM RSUD Porsea.

Masukan : data/interim/01_gabung.csv   (hasil tahap 01)
Keluaran: data/interim/02_bersih.csv
          data/interim/02_bersih_dibuang.csv     (daftar baris yang dibuang + alasan)
          data/interim/02_bersih_ringkasan.txt   (laporan perubahan, imputasi, asumsi)

Isi pembersihan:
  1. Buang baris kosong total.
  2. Rapikan teks (spasi, huruf besar, karakter nyasar) dan seragamkan kategori
     (JK, poli, unit, status keluar).
  3. Ubah tanggal ke YYYY-MM-DD dan jam ke HH:MM. Nilai tidak valid -> kosong (dicatat).
  4. Buat ID pasien gabungan (id_pasien). LIHAT CATATAN DI BAWAH.
  5. Isi nilai kosong HANYA bila ada dasar yang kuat (dicatat sebagai flag *_diisi).
  6. Hitung ulang umur dari tanggal lahir dan tanggal kunjungan.
  7. Buang duplikat persis (setelah dirapikan).

CATATAN PENTING TENTANG IDENTITAS PASIEN
  Kolom no_rm dan nama_pasien dari rumah sakit SUDAH disamarkan sebagian
  (contoh pola: "40**34" dan "AB**CD"). Satu no_rm samaran dipakai bersama oleh
  beberapa orang berbeda, jadi jumlah no_rm unik BUKAN jumlah pasien.
  Karena itu id_pasien dibentuk dari gabungan:
     (no_rm samaran + tanggal lahir + jenis kelamin)  ATAU
     (nama samaran  + tanggal lahir + jenis kelamin)
  Dua baris dianggap orang yang sama bila salah satu kombinasi itu cocok.

Tidak ada nilai yang diisi "asal". Tiap pengisian ditandai kolom flag dan dihitung di ringkasan.

Cara pakai (dari folder induk proyek):
    python src/02_bersih.py --allow-sensitive-processing
"""

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

INPUT_DEFAULT = "data/interim/01_gabung.csv"
OUTPUT_DEFAULT = "data/interim/02_bersih.csv"

# --------------------------------------------------------------------------
# Aturan pemetaan kategori. Semua yang bersifat ASUMSI diberi tanda (ASUMSI)
# dan dicetak di ringkasan agar bisa dikonfirmasi tim/rumah sakit.
# --------------------------------------------------------------------------

PEMETAAN_POLI = {
    "POLI DALAM": "POLI PENYAKIT DALAM",
    "POLI SYARAF": "POLI SARAF",
    "IGD - INSTALASI GAWAT DARURAT": "IGD",
    "KARDIOVASKULAR": "POLI JANTUNG",  # (ASUMSI) poli kardiovaskular = poli jantung
}

PEMETAAN_UNIT = {
    "IRNA 3": "IRNA III",
}

PEMETAAN_TUJUAN_KONSUL = {
    "DALAM": "PENYAKIT DALAM",
    "SYARAF": "SARAF",
    "KARDIOVASKULAR": "JANTUNG",  # (ASUMSI)
    "OBGYN": "KANDUNGAN",  # (ASUMSI)
}

ASUMSI = [
    "ket_1 'PBJ' dan 'Pulang' dianggap sama (pulang berobat jalan) -> status_keluar = PULANG",
    "ket_1 'RUJUK' tanpa tujuan TIDAK ditebak (bisa rujuk ke RS lain atau rujuk balik ke FKTP) -> RUJUK (TUJUAN TIDAK DIKETAHUI)",
    "poli 'KARDIOVASKULAR' disamakan dengan 'POLI JANTUNG'",
    "tujuan konsul 'OBGYN' disamakan dengan 'KANDUNGAN', 'SYARAF' dengan 'SARAF', 'DALAM' dengan 'PENYAKIT DALAM'",
    "umur dihitung pada tanggal kunjungan/masuk (kolom umur sumber memakai tanggal acuan lain)",
]

POLA_NO_RM = re.compile(r"^\d{2}\*\*\d{2}$")
KOLOM_KASUS = [f"kasus_{n}" for n in range(1, 8)]


# --------------------------------------------------------------------------
# Fungsi bantu
# --------------------------------------------------------------------------

def rapikan_teks(s):
    """Hapus spasi berlebih dan karakter ` ; teks kosong menjadi NaN."""
    s = s.astype("string")
    s = s.str.replace("`", "", regex=False)
    s = s.str.replace(r"\s+", " ", regex=True).str.strip()
    return s.where(s.str.len() > 0)


def parse_tanggal(s):
    """'2023-05-01' atau '2023-05-01 00:00:00' -> Timestamp; selain itu NaT."""
    return pd.to_datetime(s.str[:10], format="%Y-%m-%d", errors="coerce")


def parse_jam(s):
    """'13:40:00' / '11:45' -> 'HH:MM'. Tidak valid -> NaN. Mengembalikan (hasil, jumlah_tidak_valid)."""
    m = s.str.extract(r"^(\d{1,2}):(\d{2})(?::\d{2})?$")
    jam = pd.to_numeric(m[0], errors="coerce")
    menit = pd.to_numeric(m[1], errors="coerce")
    ok = jam.between(0, 23) & menit.between(0, 59)
    hasil = (jam.astype("Int64").astype("string").str.zfill(2) + ":" + menit.astype("Int64").astype("string").str.zfill(2))
    hasil = hasil.where(ok)
    tidak_valid = int((s.notna() & ~ok).sum())
    return hasil, tidak_valid


def parse_ket(nilai):
    """Pecah ket_1 menjadi (status_keluar, tujuan). Mengembalikan (status, tujuan)."""
    if pd.isna(nilai):
        return (np.nan, np.nan)
    t = str(nilai).upper().strip()
    if t in ("PBJ", "PULANG"):
        return ("PULANG", np.nan)
    if t == "EXITUS":
        return ("EXITUS", np.nan)
    if t == "PAPS":
        return ("PAPS", np.nan)
    if t.startswith("IRNA") or t == "RUJUK RAWAT INAP":
        return ("RAWAT INAP", np.nan)
    if t == "RUJUK":
        # "RUJUK" saja bisa berarti rujuk ke RS lain ATAU rujuk balik ke FKTP (PRB JKN).
        # Tidak ditebak: dijadikan kategori tersendiri.
        return ("RUJUK (TUJUAN TIDAK DIKETAHUI)", np.nan)
    if t.startswith("KE RUMAH SAKIT LAIN") or t.startswith("RUJUK"):
        tujuan = re.sub(r"^RUJUK( RS)?", "", t).strip()
        return ("RUJUK RS", tujuan if tujuan else np.nan)
    if t.startswith("KONSUL"):
        tujuan = re.sub(r"^KONSUL( KE POLI)?", "", t).strip()
        tujuan = re.sub(r"^POLI ", "", tujuan).strip()
        tujuan = PEMETAAN_TUJUAN_KONSUL.get(tujuan, tujuan)
        return ("KONSUL", tujuan if tujuan else np.nan)
    return ("LAINNYA", t)


class UnionFind:
    """Struktur sederhana untuk menggabungkan baris yang diyakini orang yang sama."""

    def __init__(self, n):
        self.p = list(range(n))

    def cari(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def gabung(self, a, b):
        ra, rb = self.cari(a), self.cari(b)
        if ra != rb:
            self.p[rb] = ra


def hubungkan_berdasarkan_kunci(uf, kunci):
    """Baris dengan kunci sama (dan kunci tidak kosong) digabung ke satu orang."""
    pertama = {}
    for i, k in enumerate(kunci):
        if pd.isna(k):
            continue
        if k in pertama:
            uf.gabung(i, pertama[k])
        else:
            pertama[k] = i


# --------------------------------------------------------------------------
# Proses utama
# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="Tahap 02: pembersihan dasar.")
    ap.add_argument("--input", default=INPUT_DEFAULT)
    ap.add_argument("--output", default=OUTPUT_DEFAULT)
    ap.add_argument(
        "--allow-sensitive-processing",
        action="store_true",
        help="konfirmasi bahwa pemrosesan file sumber sensitif telah diizinkan",
    )
    args = ap.parse_args()
    if not args.allow_sensitive_processing:
        ap.error(
            "Tahap 02 dapat memproses data sensitif. Setelah izin dikonfirmasi, "
            "tambahkan --allow-sensitive-processing."
        )

    path_in, path_out = Path(args.input), Path(args.output)
    if not path_in.exists():
        sys.exit(f"File tidak ditemukan: {path_in}. Jalankan 01_gabung.py dulu.")

    df = pd.read_csv(path_in, dtype=str)
    log = {}  # catatan angka untuk ringkasan
    log["baris_masuk"] = len(df)
    dibuang = []  # (sheet_asal, baris_excel, alasan, acuan)

    # 1. Rapikan semua teks ----------------------------------------------------
    for c in df.columns:
        df[c] = rapikan_teks(df[c])

    # 2. Buang baris kosong total ------------------------------------------------
    kosong = df[["no_rm", "nama_pasien", "tgl_lahir", "jk", "diagnosa_1"]].isna().all(axis=1)
    for _, r in df[kosong].iterrows():
        dibuang.append((r["sheet_asal"], r["baris_excel"], "baris kosong", ""))
    df = df[~kosong].reset_index(drop=True)
    log["baris_kosong_dibuang"] = int(kosong.sum())

    # 3. Seragamkan kategori ----------------------------------------------------
    df["jk"] = df["jk"].str.upper()
    log["jk_tidak_valid"] = int((df["jk"].notna() & ~df["jk"].isin(["L", "P"])).sum())
    df.loc[~df["jk"].isin(["L", "P"]), "jk"] = np.nan

    for c in ["poli", "unit", "pengunjung"]:
        df[c] = df[c].str.upper()
    log["poli_diubah"] = int(df["poli"].isin(PEMETAAN_POLI).sum())
    log["unit_diubah"] = int(df["unit"].isin(PEMETAAN_UNIT).sum())
    df["poli"] = df["poli"].replace(PEMETAAN_POLI)
    df["unit"] = df["unit"].replace(PEMETAAN_UNIT)

    # kasus_n hanya boleh LAMA / BARU (nilai lain, misal 'HT STII', menjadi kosong)
    tidak_valid = 0
    for c in KOLOM_KASUS:
        if c in df.columns:
            df[c] = df[c].str.upper()
            salah = df[c].notna() & ~df[c].isin(["LAMA", "BARU"])
            tidak_valid += int(salah.sum())
            df.loc[salah, c] = np.nan
    log["kasus_tidak_valid"] = tidak_valid

    # teks diagnosis dan kode ICD
    for c in df.columns:
        if c.startswith("diagnosa_") or c.startswith("icd10_") or c in ("tindakan", "dokter_dpjp"):
            df[c] = df[c].str.upper()

    # ket_1 -> status_keluar + tujuan
    df["ket_1_asli"] = df["ket_1"]
    peta = {v: parse_ket(v) for v in df["ket_1"].dropna().unique()}
    df["status_keluar"] = df["ket_1"].map(lambda v: peta[v][0] if pd.notna(v) else np.nan)
    df["tujuan_keluar"] = df["ket_1"].map(lambda v: peta[v][1] if pd.notna(v) else np.nan)
    df = df.drop(columns=["ket_1"])
    log["status_lainnya"] = sorted({v[1] for v in peta.values() if v[0] == "LAINNYA"})

    # 4. Tanggal dan jam -----------------------------------------------------------
    for c in ["tgl_lahir", "tgl_masuk", "tgl_keluar"]:
        asal = df[c].notna()
        df[c] = parse_tanggal(df[c])
        log[f"{c}_tidak_terbaca"] = int((asal & df[c].isna()).sum())
    for c in ["jam_masuk", "jam_keluar", "jam_meninggal"]:
        if c in df.columns:
            df[c], n = parse_jam(df[c])
            log[f"{c}_tidak_valid"] = n

    # 5. no_rm dan nama -----------------------------------------------------------
    df["no_rm"] = df["no_rm"].where(df["no_rm"].str.match(POLA_NO_RM, na=False))
    log["no_rm_tidak_valid"] = int(df["no_rm"].isna().sum())
    df["nama_norm"] = (
        df["nama_pasien"].str.upper().str.replace(r"[^A-Z* ]", "", regex=True)
        .str.replace(r"\s+", " ", regex=True).str.strip()
    )

    # 6. Isi tgl_lahir kosong dari kunjungan lain milik orang yang sama -----------------
    #    Dasar: (no_rm, nama, jk) sama dan semua tanggal lahir yang ada hanya satu nilai.
    df["tgl_lahir_diisi"] = False
    grup = df.groupby(["no_rm", "nama_norm", "jk"], dropna=False)["tgl_lahir"]
    unik = grup.transform("nunique")
    kandidat = grup.transform("first")
    isi = df["tgl_lahir"].isna() & (unik == 1) & df["no_rm"].notna()
    df.loc[isi, "tgl_lahir"] = kandidat[isi]
    df.loc[isi, "tgl_lahir_diisi"] = True
    log["tgl_lahir_diisi"] = int(isi.sum())
    log["tgl_lahir_masih_kosong"] = int(df["tgl_lahir"].isna().sum())

    # 7. id_pasien gabungan -----------------------------------------------------------
    n = len(df)
    uf = UnionFind(n)
    tl = df["tgl_lahir"].dt.strftime("%Y-%m-%d")
    k_rm = df["no_rm"] + "|" + tl + "|" + df["jk"]
    k_nama = df["nama_norm"] + "|" + tl + "|" + df["jk"]
    k_tanpa_lahir = df["no_rm"] + "|" + df["nama_norm"] + "|" + df["jk"]
    k_tanpa_lahir = k_tanpa_lahir.where(df["tgl_lahir"].isna())
    for k in (k_rm, k_nama, k_tanpa_lahir):
        hubungkan_berdasarkan_kunci(uf, k.tolist())
    akar = pd.Series([uf.cari(i) for i in range(n)])
    # urutkan ID menurut kunjungan pertama supaya stabil dan tidak membocorkan identitas
    awal = df.groupby(akar)["tgl_masuk"].transform("min")
    urutan = pd.DataFrame({"akar": akar, "awal": awal, "i": range(n)}).sort_values(["awal", "i"])
    peta_id = {a: f"P{j + 1:04d}" for j, a in enumerate(urutan["akar"].drop_duplicates())}
    df["id_pasien"] = akar.map(peta_id)
    df["id_pasien_ragu"] = df["no_rm"].isna() | df["tgl_lahir"].isna()
    log["pasien_unik_no_rm_samaran"] = int(df["no_rm"].nunique())
    log["pasien_unik_id_gabungan"] = int(df["id_pasien"].nunique())
    log["baris_id_ragu"] = int(df["id_pasien_ragu"].sum())

    # 8. Umur ------------------------------------------------------------------------------
    df = df.rename(columns={"umur": "umur_sumber"})
    df["umur_sumber"] = pd.to_numeric(df["umur_sumber"], errors="coerce")
    df["umur_hitung"] = ((df["tgl_masuk"] - df["tgl_lahir"]).dt.days / 365.25).round(2)
    selisih = (df["umur_sumber"] - df["umur_hitung"])
    offset_sheet = selisih.groupby(df["sheet_asal"]).transform("median")
    log["selisih_umur_median"] = round(float(selisih.median()), 2)
    # imputasi umur hanya bila tanggal lahir tidak ada tetapi umur sumber ada
    df["umur_diisi"] = False
    perlu = df["umur_hitung"].isna() & df["umur_sumber"].notna()
    df.loc[perlu, "umur_hitung"] = (df["umur_sumber"] - offset_sheet).round(2)[perlu]
    df.loc[perlu, "umur_diisi"] = True
    log["umur_diisi"] = int(perlu.sum())
    df["umur_tahun"] = np.floor(df["umur_hitung"]).astype("Int64")
    df["umur_tidak_wajar"] = (df["umur_hitung"] < 18) | (df["umur_hitung"] > 100)
    log["umur_tidak_wajar"] = int(df["umur_tidak_wajar"].sum())
    log["umur_kosong"] = int(df["umur_hitung"].isna().sum())

    # 9. Rawat inap: lama rawat -----------------------------------------------------------
    ri = df["layanan"] == "RI"
    df["lama_rawat_hari"] = (df["tgl_keluar"] - df["tgl_masuk"]).dt.days.where(ri)
    lr = pd.to_numeric(df["lr"], errors="coerce")
    hr = pd.to_numeric(df["hr"], errors="coerce")
    df["lr"], df["hr"] = lr, hr
    df["lr_tidak_cocok"] = ri & lr.notna() & df["lama_rawat_hari"].notna() & (lr != df["lama_rawat_hari"])
    df["hr_tidak_cocok"] = ri & hr.notna() & df["lama_rawat_hari"].notna() & (hr != df["lama_rawat_hari"] + 1)
    log["ri_keluar_sebelum_masuk"] = int((ri & (df["lama_rawat_hari"] < 0)).sum())
    log["lr_tidak_cocok"] = int(df["lr_tidak_cocok"].sum())
    log["hr_tidak_cocok"] = int(df["hr_tidak_cocok"].sum())
    log["tahun_beda_sheet"] = int((df["tgl_masuk"].dt.year != df["tahun_sheet"].astype(float)).sum())

    # 10. Duplikat persis (setelah dirapikan) ------------------------------------------------------
    abaikan = {"sheet_asal", "baris_excel", "tahun_sheet"}
    subset = [c for c in df.columns if c not in abaikan]
    nomor = df.groupby(subset, dropna=False, sort=False).ngroup()
    pertama = df.groupby(nomor)["baris_excel"].transform("first")
    pertama_sheet = df.groupby(nomor)["sheet_asal"].transform("first")
    dup = df.duplicated(subset=subset, keep="first")
    for i in df.index[dup]:
        dibuang.append((df.at[i, "sheet_asal"], df.at[i, "baris_excel"], "duplikat persis",
                        f"{pertama_sheet[i]} baris {pertama[i]}"))
    df = df[~dup].reset_index(drop=True)
    log["duplikat_dibuang"] = int(dup.sum())

    # kunjungan ganda pada hari yang sama (tidak dibuang, hanya ditandai)
    df["kunjungan_ganda_hari"] = df.duplicated(["id_pasien", "layanan", "tgl_masuk"], keep=False)
    log["kunjungan_ganda_hari"] = int(df["kunjungan_ganda_hari"].sum())
    log["baris_keluar"] = len(df)

    # 11. Susun kolom dan simpan --------------------------------------------------------------------------
    df = df.drop(columns=["nama_norm"])
    depan = [
        "sheet_asal", "layanan", "tahun_sheet", "baris_excel", "id_pasien", "id_pasien_ragu",
        "no_rm", "nama_pasien", "tgl_lahir", "tgl_lahir_diisi", "jk",
        "umur_sumber", "umur_hitung", "umur_tahun", "umur_diisi", "umur_tidak_wajar",
        "poli", "unit", "pengunjung", "tgl_masuk", "jam_masuk", "tgl_keluar", "jam_keluar", "jam_meninggal",
        "hr", "lr", "lama_rawat_hari", "hr_tidak_cocok", "lr_tidak_cocok", "kunjungan_ganda_hari",
        "status_keluar", "tujuan_keluar", "ket_1_asli",
    ]
    depan = [c for c in depan if c in df.columns]
    df = df[depan + [c for c in df.columns if c not in depan]]
    for c in ["tgl_lahir", "tgl_masuk", "tgl_keluar"]:
        df[c] = df[c].dt.strftime("%Y-%m-%d")

    path_out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path_out, index=False, encoding="utf-8-sig")
    pd.DataFrame(dibuang, columns=["sheet_asal", "baris_excel", "alasan", "acuan"]).to_csv(
        path_out.with_name("02_bersih_dibuang.csv"), index=False, encoding="utf-8-sig")

    # 12. Ringkasan ---------------------------------------------------------------------------------------------
    b = []
    b.append("RINGKASAN TAHAP 02 - PEMBERSIHAN DASAR")
    b.append(f"Baris masuk : {log['baris_masuk']}")
    b.append(f"Baris keluar: {log['baris_keluar']}  (dibuang: {log['baris_kosong_dibuang']} kosong + {log['duplikat_dibuang']} duplikat)")
    b.append("")
    b.append("Per layanan:  " + ", ".join(f"{k}={v}" for k, v in df["layanan"].value_counts().items()))
    b.append("")
    b.append("IDENTITAS PASIEN")
    b.append(f"  no_rm samaran unik (BUKAN jumlah pasien) : {log['pasien_unik_no_rm_samaran']}")
    b.append(f"  pasien unik menurut id_pasien gabungan   : {log['pasien_unik_id_gabungan']}")
    b.append(f"  baris dengan id ragu (no_rm/tgl lahir kosong): {log['baris_id_ragu']}")
    b.append(f"  no_rm tidak valid (dikosongkan)          : {log['no_rm_tidak_valid']}")
    b.append("")
    b.append("PEMBERSIHAN KATEGORI")
    b.append(f"  jk tidak valid -> kosong        : {log['jk_tidak_valid']}")
    b.append(f"  poli diseragamkan               : {log['poli_diubah']}")
    b.append(f"  unit diseragamkan               : {log['unit_diubah']}")
    b.append(f"  kasus_n tidak valid -> kosong   : {log['kasus_tidak_valid']}")
    b.append(f"  ket_1 tidak dikenal (LAINNYA)   : {log['status_lainnya'] or 'tidak ada'}")
    b.append("  status_keluar: " + ", ".join(f"{k}={v}" for k, v in df["status_keluar"].value_counts(dropna=False).items()))
    b.append("")
    b.append("TANGGAL / JAM TIDAK TERBACA (dikosongkan)")
    for k in ["tgl_lahir", "tgl_masuk", "tgl_keluar"]:
        b.append(f"  {k}: {log[k + '_tidak_terbaca']}")
    for k in ["jam_masuk", "jam_keluar", "jam_meninggal"]:
        if f"{k}_tidak_valid" in log:
            b.append(f"  {k}: {log[k + '_tidak_valid']}")
    b.append("")
    b.append("PENGISIAN NILAI KOSONG (imputasi) - semua ditandai kolom flag")
    b.append(f"  tgl_lahir diisi dari kunjungan lain orang yang sama : {log['tgl_lahir_diisi']}  (flag: tgl_lahir_diisi)")
    b.append(f"  tgl_lahir masih kosong                               : {log['tgl_lahir_masih_kosong']}")
    b.append(f"  umur diisi dari umur sumber (dikoreksi median sheet) : {log['umur_diisi']}  (flag: umur_diisi)")
    b.append(f"  umur masih kosong                                    : {log['umur_kosong']}")
    b.append("  TIDAK diisi (dibiarkan kosong): jam masuk/keluar, kode ICD-10, tgl_keluar rawat jalan,")
    b.append("  poli/unit yang memang tidak berlaku untuk layanan tersebut.")
    b.append("")
    b.append("PEMERIKSAAN KONSISTENSI (ditandai, tidak diubah)")
    b.append(f"  selisih median umur sumber vs umur hitung : {log['selisih_umur_median']} tahun")
    b.append(f"  umur tidak wajar (<18 atau >100)          : {log['umur_tidak_wajar']}  (flag: umur_tidak_wajar)")
    b.append(f"  RI keluar sebelum masuk                   : {log['ri_keluar_sebelum_masuk']}")
    b.append(f"  RI lr tidak cocok dengan selisih tanggal  : {log['lr_tidak_cocok']}  (flag: lr_tidak_cocok)")
    b.append(f"  RI hr tidak cocok dengan selisih+1        : {log['hr_tidak_cocok']}  (flag: hr_tidak_cocok)")
    b.append(f"  tahun tgl_masuk berbeda dari tahun sheet  : {log['tahun_beda_sheet']}")
    b.append(f"  baris kunjungan ganda di hari yang sama   : {log['kunjungan_ganda_hari']}  (flag: kunjungan_ganda_hari)")
    b.append("")
    b.append("ASUMSI YANG DIPAKAI:")
    b.extend(f"  - {a}" for a in ASUMSI)
    teks = "\n".join(b)
    print(teks)
    path_out.with_name("02_bersih_ringkasan.txt").write_text(teks + "\n", encoding="utf-8")
    print(f"\nHasil disimpan di {path_out}")


if __name__ == "__main__":
    main()