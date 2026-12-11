"""Aggregations for the Stage 05 descriptive dashboard."""
from __future__ import annotations

from typing import TypedDict

import pandas as pd


class FlagSummary(TypedDict):
    jumlah: int
    persentase: float
    total: int


class DashboardSummary(TypedDict):
    pasien_unik: int
    kunjungan: int
    Y1: FlagSummary
    Y2: FlagSummary


class ProfileSummary(TypedDict):
    pasien_sekali_kunjungan: int
    pasien_umur_tidak_wajar: int
    pasien_umur_pertama_kosong: int


def filter_visits_by_service(
    visits: pd.DataFrame, selected_services: list[str] | None
) -> pd.DataFrame:
    if selected_services is None:
        return visits.copy()
    return visits.loc[visits["layanan"].isin(selected_services)].copy()


def _binary_flags(values: pd.Series, column: str) -> pd.Series:
    normalized = values.astype("string").str.strip().str.lower()
    parsed = normalized.map(
        {
            "1": 1,
            "1.0": 1,
            "true": 1,
            "0": 0,
            "0.0": 0,
            "false": 0,
        }
    )
    if parsed.isna().any():
        raise ValueError(f"Kolom {column} harus berisi flag 0/1 atau True/False.")
    return parsed.astype("int8")


def patient_flag_summary(
    patients: pd.DataFrame, column: str
) -> FlagSummary | None:
    if column not in patients.columns:
        return None
    flags = _binary_flags(patients[column], column)
    denominator = len(patients)
    count = int(flags.sum())
    return {
        "jumlah": count,
        "persentase": 100 * count / denominator if denominator else 0.0,
        "total": denominator,
    }


def dashboard_summary(
    patients: pd.DataFrame, visits: pd.DataFrame
) -> DashboardSummary:
    y1 = patient_flag_summary(patients, "Y1")
    y2 = patient_flag_summary(patients, "Y2")
    if y1 is None or y2 is None:
        raise ValueError("Kolom Y1 dan Y2 wajib tersedia pada tabel pasien.")
    return {
        "pasien_unik": int(patients["id_pasien"].nunique()),
        "kunjungan": len(visits),
        "Y1": y1,
        "Y2": y2,
    }


def visit_history_summary(
    patients: pd.DataFrame, visits: pd.DataFrame, column: str
) -> FlagSummary | None:
    if column not in visits.columns:
        return None
    flags = _binary_flags(visits[column], column)
    history = visits.assign(_flag=flags).groupby("id_pasien")["_flag"].max()
    patient_flags = history.reindex(patients["id_pasien"], fill_value=0)
    denominator = len(patients)
    count = int(patient_flags.sum())
    return {
        "jumlah": count,
        "persentase": 100 * count / denominator if denominator else 0.0,
        "total": denominator,
    }


def monthly_visit_counts(visits: pd.DataFrame) -> pd.DataFrame:
    if visits.empty:
        return pd.DataFrame(columns=["bulan", "jumlah_kunjungan"])
    months = visits["tgl_masuk"].dt.to_period("M").dt.to_timestamp()
    return (
        months.value_counts()
        .sort_index()
        .rename_axis("bulan")
        .reset_index(name="jumlah_kunjungan")
    )


def service_visit_counts(visits: pd.DataFrame) -> pd.DataFrame:
    return (
        visits["layanan"]
        .value_counts()
        .sort_index()
        .rename_axis("layanan")
        .reset_index(name="jumlah_kunjungan")
    )


def patient_category_counts(
    patients: pd.DataFrame,
    column: str,
    labels: dict[str, str] | None = None,
    order: list[str] | None = None,
) -> pd.DataFrame:
    categories = patients[column].astype("string").fillna("Tidak diketahui")
    if labels:
        categories = categories.replace(labels)
    result = categories.value_counts().rename_axis("kategori").reset_index(name="jumlah_pasien")
    if order:
        category_order = {category: index for index, category in enumerate(order)}
        result["_urutan"] = result["kategori"].map(category_order).fillna(len(order))
        result = result.sort_values("_urutan").drop(columns="_urutan").reset_index(drop=True)
    return result


def visits_per_patient(patients: pd.DataFrame, visits: pd.DataFrame) -> pd.Series:
    counts = visits.groupby("id_pasien").size()
    return (
        patients["id_pasien"]
        .map(counts)
        .fillna(0)
        .astype("int64")
        .rename("jumlah_kunjungan")
        .reset_index(drop=True)
    )


def patient_profile_summary(
    patients: pd.DataFrame, visits: pd.DataFrame
) -> ProfileSummary:
    age_flag = patient_flag_summary(patients, "umur_tidak_wajar")
    if age_flag is None:
        raise ValueError("Kolom umur_tidak_wajar wajib tersedia pada tabel pasien.")
    visit_counts = visits_per_patient(patients, visits)
    return {
        "pasien_sekali_kunjungan": int(visit_counts.eq(1).sum()),
        "pasien_umur_tidak_wajar": age_flag["jumlah"],
        "pasien_umur_pertama_kosong": int(patients["umur_pertama"].isna().sum()),
    }


def location_visit_counts(
    visits: pd.DataFrame, column: str
) -> pd.DataFrame | None:
    if column not in visits.columns:
        return None
    locations = (
        visits[column]
        .astype("string")
        .str.strip()
        .replace("", pd.NA)
        .fillna("Tidak diketahui")
    )
    return (
        locations.value_counts()
        .rename_axis("lokasi")
        .reset_index(name="jumlah_kunjungan")
    )


def profile_visit_counts(visits: pd.DataFrame, column: str) -> pd.DataFrame | None:
    """Count visits by location, retaining missing values and adding row percentages."""
    counts = location_visit_counts(visits, column)
    if counts is None:
        return None
    total = int(counts["jumlah_kunjungan"].sum())
    counts["persentase"] = (
        100 * counts["jumlah_kunjungan"] / total if total else 0.0
    )
    return counts
