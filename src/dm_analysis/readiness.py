from __future__ import annotations

import pandas as pd

MODEL_FEATURES = [
    "umur_pertama",
    "jk",
    "ht",
    "chf",
    "ppok",
    "pjk",
]

OBSERVATION_GROUPS = ["1", "2", "3-4", "5-9", "10+"]


def target_overlap(patients: pd.DataFrame) -> pd.DataFrame:
    """Return patient counts in each Y1/Y2 combination."""
    return (
        pd.crosstab(patients["Y1"], patients["Y2"])
        .reindex(index=[0, 1], columns=[0, 1], fill_value=0)
        .rename_axis(index="Y1", columns="Y2")
    )


def target_summary(patients: pd.DataFrame) -> pd.DataFrame:
    """Summarize target counts and percentages using all patients as denominator."""
    patient_count = len(patients)
    rows = []
    for target in ("Y1", "Y2"):
        positive_count = int(pd.to_numeric(patients[target], errors="raise").sum())
        rows.append(
            {
                "Target": target,
                "Kejadian positif": positive_count,
                "N pasien": patient_count,
                "Persentase": (
                    100 * positive_count / patient_count if patient_count else 0
                ),
            }
        )
    return pd.DataFrame(rows)


def event_per_feature(
    patients: pd.DataFrame, feature_count: int = len(MODEL_FEATURES)
) -> pd.DataFrame:
    """Calculate a rough positive-event-per-candidate-feature screening measure."""
    if feature_count < 1:
        raise ValueError("Jumlah fitur kandidat harus lebih besar dari nol.")

    rows = []
    for target in ("Y1", "Y2"):
        events = int(pd.to_numeric(patients[target], errors="raise").sum())
        rows.append(
            {
                "Target": target,
                "Kejadian positif": events,
                "Fitur kandidat": feature_count,
                "Kejadian per fitur": events / feature_count,
            }
        )
    return pd.DataFrame(rows)


def y1_by_observation_days(patients: pd.DataFrame) -> pd.DataFrame:
    """Summarize recorded Y1 by the number of unique observed visit days."""
    days = pd.to_numeric(patients["hari_kunjungan"], errors="coerce")
    y1 = pd.to_numeric(patients["Y1"], errors="coerce")
    valid = days.notna() & days.ge(1) & y1.isin([0, 1])
    groups = pd.cut(
        days.loc[valid],
        bins=[0, 1, 2, 4, 9, float("inf")],
        labels=OBSERVATION_GROUPS,
        right=True,
        ordered=True,
    )
    data = pd.DataFrame({"kelompok": groups, "Y1": y1.loc[valid]})
    summary = (
        data.groupby("kelompok", observed=False)["Y1"]
        .agg(pasien="size", komplikasi="sum", proporsi="mean")
        .reindex(OBSERVATION_GROUPS)
        .fillna({"pasien": 0, "komplikasi": 0, "proporsi": 0})
        .reset_index()
        .rename(columns={"kelompok": "Hari kunjungan"})
    )
    summary["persentase"] = summary["proporsi"] * 100
    return summary.drop(columns="proporsi").astype(
        {"pasien": "int64", "komplikasi": "int64"}
    )


def missing_data_summary(
    patients: pd.DataFrame, columns: list[str]
) -> pd.DataFrame:
    """Summarize missing counts and percentages for available patient columns."""
    rows = []
    for column in columns:
        if column not in patients:
            rows.append(
                {
                    "Variabel": column,
                    "N pasien": None,
                    "Kosong": None,
                    "Persen kosong": None,
                    "Status": "Kolom tidak tersedia",
                }
            )
            continue
        values = patients[column]
        missing = values.isna()
        if pd.api.types.is_string_dtype(values.dtype) or values.dtype == object:
            missing = missing | values.astype("string").str.strip().eq("")
        count = int(missing.sum())
        rows.append(
            {
                "Variabel": column,
                "N pasien": len(patients),
                "Kosong": count,
                "Persen kosong": 100 * count / len(patients) if len(patients) else 0,
                "Status": "Perlu perhatian" if count else "Lengkap",
            }
        )
    return pd.DataFrame(rows)


def quality_flag_summary(visits: pd.DataFrame) -> pd.DataFrame:
    """Count flagged visit rows and distinct affected patients for available flags."""
    flag_labels = {
        "umur_tidak_wajar_pasien": "Umur tidak wajar",
        "id_pasien_ragu": "ID pasien ragu",
        "kunjungan_ganda_hari": "Kunjungan ganda pada hari yang sama",
        "hr_tidak_cocok": "Lama rawat HR tidak cocok",
        "lr_tidak_cocok": "Lama rawat LR tidak cocok",
    }
    rows = []
    for column, label in flag_labels.items():
        if column not in visits:
            continue
        values = visits[column].astype("string").str.strip().str.lower()
        flagged = values.isin({"true", "1", "1.0", "ya"})
        rows.append(
            {
                "Masalah": label,
                "Baris kunjungan": int(flagged.sum()),
                "Pasien terdampak": int(visits.loc[flagged, "id_pasien"].nunique()),
            }
        )
    return pd.DataFrame(rows, columns=["Masalah", "Baris kunjungan", "Pasien terdampak"])
