"""Model risiko DM untuk prototipe manual, dilatih dari data simulasi pasien."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


KOLOM_RISIKO = [
    "usia", "pria", "imt", "lingkar_pinggang", "fam", "hiper", "dislip",
    "prediab", "merokok_aktif", "merokok_mantan", "aktivitas_rendah",
    "sistolik", "diastolik", "ldl", "hdl", "trigliserida", "gol_A", "gol_B", "gol_AB",
]
LABEL_RISIKO = {
    "usia": "Usia", "pria": "Laki-laki", "imt": "IMT", "lingkar_pinggang": "Lingkar pinggang",
    "fam": "Riwayat keluarga DM", "hiper": "Hipertensi", "dislip": "Dislipidemia",
    "prediab": "Riwayat prediabetes", "merokok_aktif": "Merokok aktif",
    "merokok_mantan": "Mantan perokok", "aktivitas_rendah": "Aktivitas fisik rendah",
    "sistolik": "Tekanan sistolik", "diastolik": "Tekanan diastolik",
    "ldl": "LDL", "hdl": "HDL", "trigliserida": "Trigliserida",
    "gol_A": "Golongan darah A", "gol_B": "Golongan darah B", "gol_AB": "Golongan darah AB",
}


def _kolom(data: pd.DataFrame, *nama: str) -> pd.Series:
    for item in nama:
        if item in data.columns:
            return data[item]
    return pd.Series(np.nan, index=data.index)


def _numerik(data: pd.DataFrame, *nama: str) -> pd.Series:
    return pd.to_numeric(_kolom(data, *nama), errors="coerce")


def _ya(series: pd.Series) -> pd.Series:
    return series.astype("string").str.strip().str.casefold().isin({"ya", "yes", "1", "true", "positif"}).astype(float)


def fitur_risiko(pasien: pd.DataFrame) -> pd.DataFrame:
    """Bentuk 19 fitur risiko; tidak memakai glukosa, HbA1c, atau label diagnosis."""
    jk = _kolom(pasien, "jenis_kelamin").astype("string").str.strip().str.casefold()
    merokok = _kolom(pasien, "merokok").astype("string").str.strip().str.casefold()
    aktivitas = _kolom(pasien, "aktivitas_fisik").astype("string").str.strip().str.casefold()
    gol = _kolom(pasien, "golongan_darah").astype("string").str.strip().str.upper()
    fitur = pd.DataFrame(index=pasien.index)
    fitur["usia"] = _numerik(pasien, "usia", "umur")
    fitur["pria"] = jk.isin({"l", "laki-laki", "laki laki", "pria", "male"}).astype(float)
    fitur["imt"] = _numerik(pasien, "imt")
    fitur["lingkar_pinggang"] = _numerik(pasien, "lingkar_pinggang")
    fitur["fam"] = _ya(_kolom(pasien, "riwayat_keluarga_dm"))
    fitur["hiper"] = _ya(_kolom(pasien, "hipertensi"))
    fitur["dislip"] = _ya(_kolom(pasien, "dislipidemia"))
    fitur["prediab"] = _ya(_kolom(pasien, "riwayat_prediabetes"))
    fitur["merokok_aktif"] = merokok.isin({"aktif", "active"}).astype(float)
    fitur["merokok_mantan"] = merokok.isin({"mantan", "former"}).astype(float)
    fitur["aktivitas_rendah"] = aktivitas.isin({"rendah", "low"}).astype(float)
    fitur["sistolik"] = _numerik(pasien, "sistolik_rata", "tekanan_sistolik", "sistolik")
    fitur["diastolik"] = _numerik(pasien, "diastolik_rata", "tekanan_diastolik", "diastolik")
    fitur["ldl"] = _numerik(pasien, "ldl_rata", "ldl")
    fitur["hdl"] = _numerik(pasien, "hdl_rata", "hdl")
    fitur["trigliserida"] = _numerik(pasien, "trigliserida_rata", "trigliserida")
    fitur["gol_A"] = gol.eq("A").astype(float)
    fitur["gol_B"] = gol.eq("B").astype(float)
    fitur["gol_AB"] = gol.eq("AB").astype(float)
    return fitur[KOLOM_RISIKO]


def latih_model_risiko(versi: int, pasien: pd.DataFrame) -> dict:
    """Latih regresi logistik baseline pada status DM data simulasi."""
    target = pd.to_numeric(pasien.get("status_dm"), errors="coerce")
    valid = target.isin([0, 1])
    X, y = fitur_risiko(pasien.loc[valid]), target.loc[valid].astype(int)
    if y.nunique() != 2 or y.value_counts().min() < 2:
        raise ValueError("Pelatihan memerlukan contoh yang cukup untuk status DM dan Non-DM.")
    pipe = Pipeline([
        ("imp", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("sc", StandardScaler()),
        ("lr", LogisticRegression(C=1.0, class_weight="balanced", max_iter=3000, random_state=7)),
    ])
    pipe.fit(X, y)
    return {"pipe": pipe, "kolom": KOLOM_RISIKO, "n": int(len(y)), "versi": versi}


def kategori_risiko(prob: float) -> str:
    """Kategori skor prototipe; bukan ambang diagnosis klinis."""
    if prob < 0.25:
        return "Rendah"
    if prob < 0.55:
        return "Sedang"
    return "Tinggi"


def kontribusi(model: dict, X_baris: pd.DataFrame, kelas: int | None = None) -> pd.Series:
    """Kontribusi koefisien logistik per fitur untuk satu baris input."""
    pipe = model["pipe"]
    classes = list(pipe.classes_)
    z = pipe[:-1].transform(X_baris)[0]
    coefficients = pipe[-1].coef_
    if coefficients.shape[0] == 1:
        # Regresi logistik biner menyimpan koefisien untuk kelas positif saja.
        weights = coefficients[0]
        if kelas is not None and kelas in classes and classes.index(kelas) == 0:
            weights = -weights
    else:
        idx = classes.index(kelas) if kelas in classes else len(classes) - 1
        weights = coefficients[idx]
    return pd.Series(z * weights, index=model["kolom"]).sort_values(key=lambda values: values.abs(), ascending=False)
