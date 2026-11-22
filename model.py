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



# ---------------------------------------------------------------------------
# Klasifikasi tipe DM (Tipe 1 / Tipe 2 / Gestasional)
# ---------------------------------------------------------------------------
from sklearn.metrics import (  # noqa: E402
    balanced_accuracy_score, confusion_matrix, f1_score,
    precision_recall_fscore_support, roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict  # noqa: E402

KELAS_TIPE = ["Gestasional", "Tipe 1", "Tipe 2"]
KOLOM_TIPE = [
    "usia", "usia_onset", "durasi_dm", "imt", "lingkar_pinggang", "pria", "hamil",
    "riw_gest", "keto", "oad", "fam", "hiper", "dislip", "hba1c", "glukosa",
    "c_peptide", "antibodi",
]
LABEL_TIPE = {
    "usia": "Usia saat ini", "usia_onset": "Usia saat pertama didiagnosis",
    "durasi_dm": "Lama menderita DM", "imt": "IMT", "lingkar_pinggang": "Lingkar pinggang",
    "pria": "Jenis kelamin laki-laki", "hamil": "Sedang hamil",
    "riw_gest": "Riwayat DM gestasional", "keto": "Riwayat ketoasidosis",
    "oad": "Memakai obat oral antidiabetik", "fam": "Riwayat keluarga DM",
    "hiper": "Hipertensi", "dislip": "Dislipidemia", "hba1c": "HbA1c rata-rata",
    "glukosa": "Glukosa rata-rata", "c_peptide": "C-peptide",
    "antibodi": "Autoantibodi GAD positif",
}
SATUAN = {
    "usia": "tahun", "usia_onset": "tahun", "durasi_dm": "tahun", "imt": "kg/m²",
    "lingkar_pinggang": "cm", "hba1c": "%", "glukosa": "mg/dL", "c_peptide": "ng/mL",
}


def fitur_tipe(pasien: pd.DataFrame) -> pd.DataFrame:
    """Bentuk 17 fitur klinis. Kode ICD-10, tipe_dm, dan terapi_insulin TIDAK dipakai (anti label leakage)."""
    jk = _kolom(pasien, "jenis_kelamin").astype("string").str.strip().str.casefold()
    pria = jk.isin({"l", "laki-laki", "laki laki", "pria", "male"}).astype(float)
    perempuan = 1.0 - pria
    hamil = _kolom(pasien, "status_kehamilan").astype("string").str.strip().str.casefold().eq("hamil").fillna(False)
    gad = _kolom(pasien, "autoantibodi_gad").astype("string").str.strip().str.casefold()
    usia = _numerik(pasien, "usia", "umur")
    onset = _numerik(pasien, "usia_onset")
    fitur = pd.DataFrame(index=pasien.index)
    fitur["usia"] = usia
    fitur["usia_onset"] = onset
    fitur["durasi_dm"] = (usia - onset).clip(lower=0)
    fitur["imt"] = _numerik(pasien, "imt")
    fitur["lingkar_pinggang"] = _numerik(pasien, "lingkar_pinggang")
    fitur["pria"] = pria
    fitur["hamil"] = (hamil.astype(float) * perempuan)
    fitur["riw_gest"] = _ya(_kolom(pasien, "riwayat_dm_gestasional")) * perempuan
    fitur["keto"] = _ya(_kolom(pasien, "riwayat_ketoasidosis"))
    fitur["oad"] = _ya(_kolom(pasien, "obat_oral_antidiabetik"))
    fitur["fam"] = _ya(_kolom(pasien, "riwayat_keluarga_dm"))
    fitur["hiper"] = _ya(_kolom(pasien, "hipertensi"))
    fitur["dislip"] = _ya(_kolom(pasien, "dislipidemia"))
    fitur["hba1c"] = _numerik(pasien, "hba1c_rata", "hba1c")
    fitur["glukosa"] = _numerik(pasien, "glukosa_rata", "glukosa_rata_mgdl")
    fitur["c_peptide"] = _numerik(pasien, "c_peptide")
    # "Tidak diperiksa" dibiarkan kosong (NaN), bukan dianggap negatif.
    fitur["antibodi"] = np.where(gad.eq("positif"), 1.0, np.where(gad.eq("negatif"), 0.0, np.nan))
    return fitur[KOLOM_TIPE]


def _pipeline_tipe() -> Pipeline:
    return Pipeline([
        ("imp", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("sc", StandardScaler()),
        ("lr", LogisticRegression(C=1.0, class_weight="balanced", max_iter=3000)),
    ])


def latih_model_tipe(versi: int, pasien: pd.DataFrame) -> dict:
    """Latih regresi logistik multinomial untuk tipe DM, dievaluasi dengan CV 5 lipatan (out-of-fold)."""
    dm = pasien[pd.to_numeric(pasien.get("status_dm"), errors="coerce").eq(1)]
    dm = dm[dm["tipe_dm"].isin(KELAS_TIPE)]
    X, y = fitur_tipe(dm), dm["tipe_dm"].astype(str)
    if y.value_counts().reindex(KELAS_TIPE).fillna(0).min() < 5:
        raise ValueError("Setiap tipe DM memerlukan minimal 5 pasien untuk validasi silang 5 lipatan.")

    pipe = _pipeline_tipe().fit(X, y)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=7)
    oof = cross_val_predict(_pipeline_tipe(), X, y, cv=cv, method="predict_proba")
    kelas = list(pipe.classes_)
    pred = np.array(kelas)[oof.argmax(axis=1)]

    prec, rec, f1, sup = precision_recall_fscore_support(y, pred, labels=kelas, zero_division=0)
    auc = [roc_auc_score((y == k).astype(int), oof[:, i]) for i, k in enumerate(kelas)]
    metrik = pd.DataFrame({"Kelas": kelas, "Pasien": sup, "Precision": prec, "Recall": rec, "F1": f1, "AUC": auc})
    cm = pd.DataFrame(confusion_matrix(y, pred, labels=kelas), index=kelas, columns=kelas)
    koef = pd.DataFrame(pipe["lr"].coef_.T, index=KOLOM_TIPE, columns=kelas)
    return {
        "pipe": pipe, "kelas": kelas, "kolom": KOLOM_TIPE, "oof": oof, "metrik": metrik, "cm": cm,
        "f1_makro": float(f1_score(y, pred, average="macro")),
        "akurasi_seimbang": float(balanced_accuracy_score(y, pred)),
        "n": int(len(y)), "koef": koef, "versi": versi,
    }