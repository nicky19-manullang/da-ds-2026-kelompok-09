from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"

# Isi dengan kode/label diagnosis yang disahkan oleh tim klinis.
DIAGNOSIS_MAPPING: dict[str, str] = {}
UNCLASSIFIED_LABEL = "Belum diklasifikasikan"
