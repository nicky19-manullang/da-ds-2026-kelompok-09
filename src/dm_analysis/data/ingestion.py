from pathlib import Path
from typing import IO

import pandas as pd


def load_data(source: str | Path | IO[bytes], filename: str | None = None) -> pd.DataFrame:
    """Membaca CSV/Excel berdasarkan ekstensi nama berkas."""
    name = filename or str(source)
    suffix = Path(name).suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(source)
    if suffix == ".xlsx":
        return pd.read_excel(source)
    raise ValueError("Format berkas tidak didukung. Gunakan CSV atau Excel (.xlsx).")
