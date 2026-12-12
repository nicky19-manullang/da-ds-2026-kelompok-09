"""Upload CSV bersih ke Supabase (sekali jalan, dari komputer lokal).

Pemakaian:
    python scripts/upload_csv_to_supabase.py --confirm-authorized-upload
    python scripts/upload_csv_to_supabase.py --kunjungan data/dm_kunjungan_bersih.csv \
        --pasien data/dm_pasien_bersih.csv --replace --confirm-authorized-upload

Butuh SUPABASE_URL dan SUPABASE_SERVICE_KEY di .env (service_role key,
JANGAN di-commit dan JANGAN dipakai di app Streamlit).
Script ini hanya untuk tabel legacy `dm_*`, bukan warehouse penelitian `wh_*`.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dm_analysis.storage.repository import upload_kunjungan, upload_pasien  # noqa: E402
from dm_analysis.storage.supabase_client import get_admin_client  # noqa: E402


def read_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    return df


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--kunjungan", default=str(ROOT / "data" / "dm_kunjungan_bersih.csv"))
    p.add_argument("--pasien", default=str(ROOT / "data" / "dm_pasien_bersih.csv"))
    p.add_argument("--replace", action="store_true",
                   help="kosongkan dm_kunjungan sebelum upload (hindari duplikat)")
    p.add_argument(
        "--confirm-authorized-upload",
        action="store_true",
        help="konfirmasi bahwa upload ke tabel legacy telah diizinkan",
    )
    args = p.parse_args()
    if not args.confirm_authorized_upload:
        p.error(
            "Upload memakai service_role dan menulis tabel legacy. Setelah "
            "otorisasi serta tabel tujuan dipastikan, tambahkan "
            "--confirm-authorized-upload."
        )

    client = get_admin_client()

    pasien_path = Path(args.pasien)
    if pasien_path.exists():
        n = upload_pasien(client, read_csv(pasien_path))
        print(f"dm_pasien: {n} baris di-upsert")
    else:
        print(f"Lewati pasien, file tidak ada: {pasien_path}")

    kunjungan_path = Path(args.kunjungan)
    if kunjungan_path.exists():
        n = upload_kunjungan(client, read_csv(kunjungan_path), replace=args.replace)
        print(f"dm_kunjungan: {n} baris di-insert")
    else:
        print(f"Lewati kunjungan, file tidak ada: {kunjungan_path}")


if __name__ == "__main__":
    main()