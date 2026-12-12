"""
01_gabung.py - Tahap 01: muat dan gabungkan 6 sheet Excel menjadi satu tabel.

Apa yang dilakukan skrip ini:
  1. Membaca semua sheet "Rawat Jalan <tahun>" dan "Rawat Inap <tahun>".
  2. Menyeragamkan nama kolom (misal "NO RM" dan "No. RM" -> "no_rm").
  3. Menambah kolom penanda: sheet_asal, layanan (RJ/RI), tahun_sheet, baris_excel.
  4. Menggabungkan semua sheet dan membuang kolom yang kosong 100%.
  5. Menyimpan hasil ke data/interim/01_gabung.csv dan mencetak ringkasan.

Yang TIDAK dilakukan di tahap ini (dikerjakan tahap berikutnya):
  - Membuang duplikat dan baris kosong, merapikan typo   -> tahap 02
  - Menghapus nama dan mengganti No RM dengan ID samaran -> tahap 03

PERINGATAN: output tahap ini MASIH berisi nama pasien dan tanggal lahir.
Jangan di-commit ke Git dan jangan dibagikan. Hanya untuk pemegang data raw.

Cara pakai (dari folder dm-porsea):
    python src/01_gabung.py
    python src/01_gabung.py --input data/raw/FILE.xlsx --output data/interim/01_gabung.csv
"""

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

# --------------------------------------------------------------------------
# Pengaturan
# --------------------------------------------------------------------------

INPUT_DEFAULT = "data/raw/PASIEN_DM_RAWAT_INAP_DAN_RAWAT_JALAN_2023-2025.xlsx"
OUTPUT_DEFAULT = "data/interim/01_gabung.csv"

# Pola nama sheet: "Rawat Jalan 2023" -> layanan RJ, tahun 2023
POLA_SHEET = re.compile(r"^Rawat (Jalan|Inap) (\d{4})$", re.IGNORECASE)
KODE_LAYANAN = {"jalan": "RJ", "inap": "RI"}

# Pemetaan nama kolom (sudah dinormalisasi: huruf besar, spasi tunggal)
# ke nama baku. Kolom DIAGNOSA n / ICD 10 n / KASUS n ditangani terpisah.
PEMETAAN_KOLOM = {
    "NO RM": "no_rm",
    "NAMA PASIEN": "nama_pasien",
    "TGL LAHIR": "tgl_lahir",
    "UMUR": "umur",
    "UMUR (TAHUN)": "umur",
    "UMUR.1": "umur_teks",  # hanya ada di Rawat Jalan 2025, isi teks "75 tahun 5 bulan 3 hari"
    "JK": "jk",
    "UNIT": "unit",
    "POLI": "poli",
    "PENGUNJUNG": "pengunjung",
    "TGL KUNJUNGAN": "tgl_masuk",  # rawat jalan: tanggal kunjungan
    "TGL MASUK": "tgl_masuk",  # rawat inap: tanggal masuk
    "JAM MASUK": "jam_masuk",
    "TGL KELUAR": "tgl_keluar",
    "JAM KELUAR": "jam_keluar",
    "JAM MENINGGAL": "jam_meninggal",
    "HR": "hr",
    "LR": "lr",
    "TINDAKAN": "tindakan",
    "TINDAKAN 2": "tindakan_2",  # kolom "TINDAKAN " (dengan spasi) di rawat jalan
    "ICD 9": "icd9",
    "PENYEBAB KECELAKAAN": "penyebab_kecelakaan",
    "DOKTER DPJP": "dokter_dpjp",
    "KET 1": "ket_1",
    "KET 2": "ket_2",
}

POLA_KOLOM_BERNOMOR = re.compile(r"^(DIAGNOSA|ICD 10|KASUS) (\d)$")
AWALAN_BERNOMOR = {"DIAGNOSA": "diagnosa", "ICD 10": "icd10", "KASUS": "kasus"}

KOLOM_PENANDA = ["sheet_asal", "layanan", "tahun_sheet", "baris_excel"]


def urutan_kolom_baku():
    """Urutan kolom di file hasil (kolom yang tidak ada akan dilewati)."""
    urutan = KOLOM_PENANDA + [
        "no_rm", "nama_pasien", "tgl_lahir", "umur", "umur_teks", "jk",
        "unit", "poli", "pengunjung",
        "tgl_masuk", "jam_masuk", "tgl_keluar", "jam_keluar", "jam_meninggal",
        "hr", "lr",
    ]
    for n in range(1, 8):
        urutan += [f"diagnosa_{n}", f"icd10_{n}", f"kasus_{n}"]
    urutan += [
        "tindakan", "tindakan_2", "icd9", "penyebab_kecelakaan",
        "dokter_dpjp", "ket_1", "ket_2",
    ]
    return urutan


# --------------------------------------------------------------------------
# Fungsi bantu
# --------------------------------------------------------------------------

def normalisasi_nama(nama):
    """Rapikan nama kolom mentah: spasi ganda dihapus, huruf besar semua."""
    n = re.sub(r"\s+", " ", str(nama)).strip().upper()
    return n.replace("NO. RM", "NO RM")


def nama_baku(nama_normal):
    """Ubah nama kolom yang sudah dinormalisasi menjadi nama baku."""
    if nama_normal in PEMETAAN_KOLOM:
        return PEMETAAN_KOLOM[nama_normal]
    cocok = POLA_KOLOM_BERNOMOR.match(nama_normal)
    if cocok:
        return f"{AWALAN_BERNOMOR[cocok.group(1)]}_{cocok.group(2)}"
    return None


def seragamkan_kolom(df, nama_sheet, peringatan):
    """Ganti nama kolom satu sheet ke nama baku."""
    ternormalisasi = []
    terlihat = {}
    for kolom in df.columns:
        n = normalisasi_nama(kolom)
        # Dua kolom bernama sama setelah dirapikan (mis. "TINDAKAN" dan
        # "TINDAKAN " dengan spasi): yang kedua diberi akhiran " 2".
        terlihat[n] = terlihat.get(n, 0) + 1
        if terlihat[n] > 1:
            n = f"{n} {terlihat[n]}"
        ternormalisasi.append(n)

    nama_baru = []
    for asli, n in zip(df.columns, ternormalisasi):
        baku = nama_baku(n)
        if baku is None:
            # Kolom tidak dikenal: dipertahankan, tapi dicatat agar tim tahu.
            baku = re.sub(r"[^a-z0-9]+", "_", n.lower()).strip("_")
            peringatan.append(f"[{nama_sheet}] kolom tidak dikenal '{asli}' -> dipertahankan sebagai '{baku}'")
        nama_baru.append(baku)

    if len(set(nama_baru)) != len(nama_baru):
        ganda = sorted({n for n in nama_baru if nama_baru.count(n) > 1})
        raise ValueError(f"[{nama_sheet}] nama kolom bentrok setelah diseragamkan: {ganda}")

    df = df.copy()
    df.columns = nama_baru
    return df


# --------------------------------------------------------------------------
# Proses utama
# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="Tahap 01: gabungkan sheet Excel.")
    ap.add_argument("--input", default=INPUT_DEFAULT, help="path file Excel asli")
    ap.add_argument("--output", default=OUTPUT_DEFAULT, help="path CSV hasil")
    ap.add_argument(
        "--allow-sensitive-processing",
        action="store_true",
        help="konfirmasi bahwa pemrosesan file sumber sensitif telah diizinkan",
    )
    args = ap.parse_args()
    if not args.allow_sensitive_processing:
        ap.error(
            "Tahap 01 dapat memproses data sensitif. Setelah izin dikonfirmasi, "
            "tambahkan --allow-sensitive-processing."
        )

    path_in = Path(args.input)
    path_out = Path(args.output)
    if not path_in.exists():
        sys.exit(f"File tidak ditemukan: {path_in}")

    xl = pd.ExcelFile(path_in)
    peringatan = []
    potongan = []
    baris_per_sheet = {}

    for nama_sheet in xl.sheet_names:
        cocok = POLA_SHEET.match(nama_sheet.strip())
        if not cocok:
            peringatan.append(f"Sheet '{nama_sheet}' dilewati (nama tidak sesuai pola 'Rawat Jalan/Inap <tahun>')")
            continue

        layanan = KODE_LAYANAN[cocok.group(1).lower()]
        tahun = int(cocok.group(2))

        df = pd.read_excel(xl, sheet_name=nama_sheet)
        baris_per_sheet[nama_sheet] = len(df)

        df = seragamkan_kolom(df, nama_sheet, peringatan)
        # baris_excel: nomor baris di file Excel asli (baris 1 = header),
        # dipakai untuk melacak balik jika ada data yang janggal.
        df.insert(0, "baris_excel", df.index + 2)
        df.insert(0, "tahun_sheet", tahun)
        df.insert(0, "layanan", layanan)
        df.insert(0, "sheet_asal", nama_sheet)
        potongan.append(df)

    if not potongan:
        sys.exit("Tidak ada sheet yang cocok. Periksa nama sheet pada file.")

    gabung = pd.concat(potongan, ignore_index=True, sort=False)

    # Cek: jumlah baris gabungan harus sama dengan jumlah baris semua sheet.
    total_sheet = sum(baris_per_sheet.values())
    assert len(gabung) == total_sheet, (
        f"Jumlah baris tidak cocok: gabungan {len(gabung)} vs total sheet {total_sheet}"
    )

    # Buang kolom yang kosong 100% di seluruh data gabungan.
    kolom_kosong = [c for c in gabung.columns if gabung[c].isna().all()]
    gabung = gabung.drop(columns=kolom_kosong)

    # Susun urutan kolom: yang dikenal dulu sesuai urutan baku, sisanya di belakang.
    baku = [c for c in urutan_kolom_baku() if c in gabung.columns]
    sisa = [c for c in gabung.columns if c not in baku]
    gabung = gabung[baku + sisa]

    path_out.parent.mkdir(parents=True, exist_ok=True)
    gabung.to_csv(path_out, index=False, encoding="utf-8-sig")

    # ----- Ringkasan -----
    baris = []
    baris.append("RINGKASAN TAHAP 01 - GABUNG SHEET")
    baris.append(f"File input : {path_in}")
    baris.append(f"File output: {path_out}")
    baris.append("")
    baris.append("Baris per sheet:")
    for s, n in baris_per_sheet.items():
        baris.append(f"  {s:<20} {n:>6}")
    baris.append(f"  {'TOTAL':<20} {total_sheet:>6}")
    baris.append(f"Baris hasil gabungan : {len(gabung)}  (harus sama dengan total di atas)")
    baris.append(f"Jumlah kolom hasil   : {gabung.shape[1]}")
    baris.append("")
    baris.append("Baris per layanan:")
    for layanan, n in gabung["layanan"].value_counts().items():
        baris.append(f"  {layanan}: {n}")
    baris.append("")
    baris.append(f"Kolom dibuang karena kosong 100% ({len(kolom_kosong)}): {', '.join(kolom_kosong) or '-'}")
    if peringatan:
        baris.append("")
        baris.append("PERINGATAN:")
        baris.extend(f"  - {p}" for p in peringatan)
    ringkasan = "\n".join(baris)
    print(ringkasan)

    path_ringkasan = path_out.with_name("01_gabung_ringkasan.txt")
    path_ringkasan.write_text(ringkasan + "\n", encoding="utf-8")
    print(f"\nRingkasan disimpan di {path_ringkasan}")


if __name__ == "__main__":
    main()