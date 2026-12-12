"""
03_anonim.py - Tahap 03: anonimisasi. Tinjau aturan berbagi sebelum membagikan hasil.

Masukan : data/interim/02_bersih.csv
Keluaran: data/interim/03_anon.csv                 
          data/interim/03_peta_id_PRIBADI.csv      
          data/interim/03_peta_dpjp_PRIBADI.csv    
          data/interim/03_anon_ringkasan.txt

Yang dilakukan:
  1. Membuang kolom identitas langsung: nama_pasien, no_rm, tgl_lahir.
  2. Membuang kolom umur yang masih memungkinkan tanggal lahir dihitung balik:
       - umur_teks    ("75 tahun 5 bulan 3 hari" + tanggal kunjungan = tanggal lahir persis)
       - umur_sumber  (umur desimal dari RS)
       - umur_hitung  (umur desimal 2 angka; bersama tgl_masuk menyempit ke +-2 hari)
     Yang dipertahankan hanya umur_tahun (bilangan bulat).
  3. Mengganti nama dokter DPJP dengan kode (DPJP_01, DPJP_02, ...).
  4. Memeriksa bahwa tidak ada sisa teks bersamaran ('*') dan jumlah baris/pasien tidak berubah.
  5. Menyimpan peta id_pasien -> identitas asli samaran HANYA di file *_PRIBADI.csv,
     supaya pemegang data raw bisa menelusuri balik (misal menanyakan ke RS).

id_pasien dibuat di tahap 02 dan sudah berurutan menurut kunjungan pertama, jadi tidak
membawa informasi identitas.

Cara pakai (dari folder induk proyek):
    python src/03_anonim.py --allow-sensitive-processing
"""

import argparse
import os
import sys
from pathlib import Path

import pandas as pd

INPUT_DEFAULT = "data/interim/02_bersih.csv"
OUTPUT_DEFAULT = "data/interim/03_anon.csv"

KOLOM_IDENTITAS = ["nama_pasien", "no_rm", "tgl_lahir"]
KOLOM_UMUR_BOCOR = ["umur_teks", "umur_sumber", "umur_hitung"]
KOLOM_WAJIB = ["id_pasien", *KOLOM_IDENTITAS]


def main():
    ap = argparse.ArgumentParser(description="Tahap 03: anonimisasi.")
    ap.add_argument("--input", default=INPUT_DEFAULT)
    ap.add_argument("--output", default=OUTPUT_DEFAULT)
    ap.add_argument(
        "--allow-sensitive-processing",
        action="store_true",
        help="konfirmasi bahwa input berisi data sensitif dan pemrosesannya telah diizinkan",
    )
    args = ap.parse_args()
    if not args.allow_sensitive_processing:
        ap.error(
            "Tahap 03 membaca data sumber dan membuat peta identitas pribadi. "
            "Setelah izin dikonfirmasi, tambahkan --allow-sensitive-processing."
        )

    path_in, path_out = Path(args.input), Path(args.output)
    if not path_in.exists():
        sys.exit(f"File tidak ditemukan: {path_in}. Jalankan 02_bersih.py dulu.")

    path_peta_id = path_out.with_name("03_peta_id_PRIBADI.csv")
    path_peta_dpjp = path_out.with_name("03_peta_dpjp_PRIBADI.csv")
    path_ringkasan = path_out.with_name("03_anon_ringkasan.txt")
    keluaran = [path_out, path_peta_id, path_peta_dpjp, path_ringkasan]

    def path_normal(path):
        return os.path.normcase(str(path.resolve()))

    if any(path_normal(path_in) == path_normal(path) for path in keluaran):
        sys.exit("Output tahap 03 tidak boleh menimpa file input atau file pemetaan pribadi.")
    if len({path_normal(path) for path in keluaran}) != len(keluaran):
        sys.exit("Nama output tahap 03 bertabrakan dengan file pemetaan/ringkasan.")
    if not path_out.name.startswith("03_"):
        sys.exit("Nama output tahap 03 harus diawali '03_' agar tidak menimpa hasil tahap lain.")

    df = pd.read_csv(path_in, dtype=str, encoding="utf-8-sig")
    if df.empty:
        sys.exit("Input tahap 02 kosong; file tahap 03 tidak dibuat.")
    kolom_hilang = [c for c in KOLOM_WAJIB if c not in df.columns]
    if kolom_hilang:
        sys.exit("Kolom wajib tahap 02 tidak tersedia: " + ", ".join(kolom_hilang))
    id_pasien = df["id_pasien"].astype("string").str.strip()
    if id_pasien.isna().any() or id_pasien.eq("").any():
        sys.exit("Kolom id_pasien berisi nilai kosong; file tahap 03 tidak dibuat.")

    n_baris, n_pasien = len(df), df["id_pasien"].nunique()

    # --- peta pribadi (identitas asli samaran) ------------------------------------
    peta_id = (
        df[["id_pasien", "no_rm", "nama_pasien", "tgl_lahir"]]
        .drop_duplicates()
        .sort_values("id_pasien")
    )

    # --- kode dokter DPJP --------------------------------------------------------
    peta_dpjp = pd.DataFrame(columns=["kode_dpjp", "nama_dpjp"])
    if "dokter_dpjp" in df.columns:
        nama_dokter = sorted(df["dokter_dpjp"].dropna().unique())
        kode = {nama: f"DPJP_{i + 1:02d}" for i, nama in enumerate(nama_dokter)}
        peta_dpjp = pd.DataFrame({"kode_dpjp": list(kode.values()), "nama_dpjp": list(kode.keys())})
        df["dokter_dpjp"] = df["dokter_dpjp"].map(kode)

    # --- buang kolom identitas dan kolom umur yang bocor -----------------------------
    dibuang = [c for c in KOLOM_IDENTITAS + KOLOM_UMUR_BOCOR if c in df.columns]
    df = df.drop(columns=dibuang)

    # --- pemeriksaan keamanan -----------------------------------------------------------
    masalah = []
    if len(df) != n_baris:
        masalah.append("jumlah baris berubah")
    if df["id_pasien"].nunique() != n_pasien:
        masalah.append("jumlah pasien berubah")
    for c in KOLOM_IDENTITAS + KOLOM_UMUR_BOCOR:
        if c in df.columns:
            masalah.append(f"kolom terlarang masih ada: {c}")
    for c in df.columns:
        if df[c].astype(str).str.contains(r"\*", na=False).any():
            masalah.append(f"kolom '{c}' masih mengandung teks bersamaran '*'")
    if masalah:
        sys.exit("ANONIMISASI GAGAL, file tidak ditulis:\n  - " + "\n  - ".join(masalah))

    # --- simpan ---------------------------------------------------------------------------------
    path_out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path_out, index=False, encoding="utf-8-sig")
    peta_id.to_csv(path_peta_id, index=False, encoding="utf-8-sig")
    peta_dpjp.to_csv(path_peta_dpjp, index=False, encoding="utf-8-sig")

    baris = [
        "RINGKASAN TAHAP 03 - ANONIMISASI",
        f"Baris        : {n_baris} -> {len(df)}",
        f"Pasien unik  : {n_pasien} -> {df['id_pasien'].nunique()}",
        f"Kolom        : {len(df.columns)}",
        f"Kolom dibuang: {', '.join(dibuang)}",
        f"Dokter DPJP diberi kode: {len(peta_dpjp)}",
        "Pemeriksaan teknis: kolom identitas/umur dibuang, tidak ada '*' -> LOLOS",
        "",
        f"Output anonim (tinjau aturan berbagi sebelum dibagikan): {path_out}",
        f"JANGAN dibagikan: {path_out.with_name('03_peta_id_PRIBADI.csv')}",
        f"JANGAN dibagikan: {path_out.with_name('03_peta_dpjp_PRIBADI.csv')}",
    ]
    teks = "\n".join(baris)
    print(teks)
    path_ringkasan.write_text(teks + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()