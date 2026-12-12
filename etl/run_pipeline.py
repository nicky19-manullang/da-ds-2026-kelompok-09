"""Run the local research pipeline stages without bypassing diagnosis review."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGES = {
    1: ROOT / "src" / "01_gabung.py",
    2: ROOT / "src" / "02_bersih.py",
    3: ROOT / "src" / "03_anonim.py",
    4: ROOT / "src" / "04_diagnosis.py",
    5: ROOT / "src" / "05_tabel_pasien.py",
    6: ROOT / "src" / "06_analisis.py",
}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Jalankan ETL Tahap 01-06 dari root repository."
    )
    parser.add_argument("--start", type=int, choices=range(1, 7), default=1)
    parser.add_argument("--through", type=int, choices=range(1, 7), default=3)
    parser.add_argument("--input", type=Path, help="Excel sumber untuk Tahap 01")
    parser.add_argument(
        "--allow-sensitive-processing",
        action="store_true",
        help="wajib untuk memproses data sensitif pada Tahap 01-03",
    )
    args = parser.parse_args()

    if args.start > args.through:
        parser.error("--start harus kurang dari atau sama dengan --through.")
    if args.start <= 3 and not args.allow_sensitive_processing:
        parser.error(
            "Tahap 01-03 memproses data sensitif. Tinjau izin dan jalankan ulang "
            "dengan --allow-sensitive-processing."
        )
    if args.start <= 4 <= args.through:
        mapping = ROOT / "docs" / "pemetaan_diagnosis.csv"
        if not mapping.is_file():
            parser.error(
                "Pemetaan diagnosis belum ada. Buat dan tinjau terlebih dahulu: "
                "python src/04_diagnosis.py --buat-saran"
            )

    for stage in range(args.start, args.through + 1):
        command = [sys.executable, str(STAGES[stage])]
        if stage <= 3:
            command.append("--allow-sensitive-processing")
        if stage == 1 and args.input:
            command.extend(["--input", str(args.input.resolve())])
        print(f"Menjalankan Tahap {stage:02d}: {STAGES[stage].relative_to(ROOT)}")
        subprocess.run(command, cwd=ROOT, check=True)

    if args.through == 3:
        print(
            "Pipeline berhenti setelah anonimisasi. Tinjau pemetaan diagnosis secara "
            "manual sebelum menjalankan Tahap 04-06."
        )


if __name__ == "__main__":
    main()
