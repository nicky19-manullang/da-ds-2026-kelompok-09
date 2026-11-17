#!/usr/bin/env python3
"""bersihkan_data.py - menjalankan pipeline pembersihan data DM RSUD Porsea.

Logika pembersihan ada di src/dm_analysis/data/cleaning.py. Script ini hanya membaca
CSV mentah, memanggil pipeline, lalu menyimpan output.

Output:
    data/dm_kunjungan_bersih.csv   (satu baris per kunjungan valid)
    data/dm_pasien_bersih.csv      (satu baris per pasien unik)
    data/laporan_pembersihan.md    (laporan masalah dan penanganannya)

Cara pakai (dari root proyek):
    python bersihkan_data.py
    python bersihkan_data.py --input data/raw/dummy_dm_porsea_v2.csv --output-dir data/processed

Input dicari otomatis di data/raw/dummy_dm_porsea_v2.csv lalu data/dummy_dm_porsea_v2.csv.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR / "src"))

from dm_analysis.data.cleaning import Catatan, bersihkan, tulis_laporan  # noqa: E402

DATA_DIR = BASE_DIR / "data"
NAMA_FILE_MENTAH = "dummy_dm_porsea_v2.csv"


def cari_input(arg: str | None) -> Path:
    if arg:
        return Path(arg)
    for kandidat in (DATA_DIR / "raw" / NAMA_FILE_MENTAH, DATA_DIR / NAMA_FILE_MENTAH):
        if kandidat.exists():
            return kandidat
    sys.exit(f"File mentah tidak ditemukan. Taruh {NAMA_FILE_MENTAH} di data/raw/ atau data/, "
             f"atau pakai --input.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Pipeline pembersihan data DM RSUD Porsea")
    ap.add_argument("--input", help=f"path {NAMA_FILE_MENTAH} (default: cari otomatis)")
    ap.add_argument("--output-dir", default=str(DATA_DIR), help="folder output (default: data/)")
    args = ap.parse_args()

    sumber = cari_input(args.input)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)

    print(f"Membaca {sumber}")
    raw = pd.read_csv(sumber, dtype=str, keep_default_na=True, encoding="utf-8-sig")

    catat = Catatan()
    kun, pas, banding, ringkas = bersihkan(raw, catat)

    kun.to_csv(out / "dm_kunjungan_bersih.csv", index=False, encoding="utf-8")
    pas.to_csv(out / "dm_pasien_bersih.csv", index=False, encoding="utf-8")
    tulis_laporan(out / "laporan_pembersihan.md", sumber, kun, pas, banding, ringkas, catat)

    print(f"Baris mentah       : {ringkas['baris_mentah']:,}")
    print(f"Kunjungan bersih   : {ringkas['baris_bersih']:,}")
    print(f"ID mentah (unik)   : {ringkas['id_unik_mentah']:,}")
    print(f"Pasien unik        : {ringkas['pasien_unik']:,}")
    print(f"Pasien DM          : {int(pas['status_dm'].sum()):,}")
    print(f"Output di          : {out}")


if __name__ == "__main__":
    main()