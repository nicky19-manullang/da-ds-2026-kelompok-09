"""Akses data Supabase: kunjungan, pasien, dan riwayat deteksi manual.

Semua fungsi menerima `client` (hasil get_client) supaya mudah diuji dan
mengikuti RLS user yang sedang login.
"""
from __future__ import annotations

from typing import Any, Iterable

import pandas as pd
from supabase import Client

PAGE_SIZE = 1000  # batas baris per request PostgREST (default Supabase)

# Kolom inti tabel; kolom CSV lain disimpan di kolom jsonb `extra`.
PASIEN_COLUMNS = ["patient_id", "jenis_kelamin", "umur", "status_dm", "tipe_dm"]
KUNJUNGAN_COLUMNS = [
    "patient_id", "visit_date", "diagnosis", "kode_icd10",
    "hba1c", "gdp", "gds", "tipe_dm",
]


# ---------------------------------------------------------------- helper ----
def _fetch_all(client: Client, table: str, order_by: str) -> pd.DataFrame:
    """Ambil semua baris dengan paginasi (limit 1000 per request)."""
    rows: list[dict[str, Any]] = []
    start = 0
    while True:
        res = (
            client.table(table)
            .select("*")
            .order(order_by)
            .range(start, start + PAGE_SIZE - 1)
            .execute()
        )
        batch = res.data or []
        rows.extend(batch)
        if len(batch) < PAGE_SIZE:
            break
        start += PAGE_SIZE
    return pd.DataFrame(rows)


def _expand_extra(df: pd.DataFrame) -> pd.DataFrame:
    """Ratakan kolom jsonb `extra` menjadi kolom biasa."""
    if df.empty or "extra" not in df.columns:
        return df
    extra = pd.json_normalize(df["extra"].apply(lambda v: v or {}))
    out = pd.concat([df.drop(columns=["extra"]).reset_index(drop=True), extra], axis=1)
    return out.loc[:, ~out.columns.duplicated()]


def _clean_value(v: Any) -> Any:
    """Ubah NaN/NaT/numpy ke tipe Python yang aman untuk JSON."""
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(v, "item"):  # numpy scalar
        return v.item()
    if isinstance(v, (pd.Timestamp,)):
        return v.date().isoformat()
    return v


def _to_records(df: pd.DataFrame, core_columns: Iterable[str]) -> list[dict[str, Any]]:
    """Pisahkan kolom inti dan sisanya (-> extra) lalu jadikan list dict."""
    core = [c for c in core_columns if c in df.columns]
    other = [c for c in df.columns if c not in core]
    records = []
    for _, row in df.iterrows():
        rec = {c: _clean_value(row[c]) for c in core}
        rec["extra"] = {c: _clean_value(row[c]) for c in other if _clean_value(row[c]) is not None}
        records.append(rec)
    return records


def _batched_insert(client: Client, table: str, records: list[dict], batch: int = 500,
                    upsert_on: str | None = None) -> int:
    total = 0
    for i in range(0, len(records), batch):
        chunk = records[i:i + batch]
        q = client.table(table)
        if upsert_on:
            q.upsert(chunk, on_conflict=upsert_on).execute()
        else:
            q.insert(chunk).execute()
        total += len(chunk)
    return total


# ------------------------------------------------------- data klinis (baca) ----
def load_kunjungan(client: Client) -> pd.DataFrame:
    df = _expand_extra(_fetch_all(client, "dm_kunjungan", "id"))
    if "visit_date" in df.columns:
        df["visit_date"] = pd.to_datetime(df["visit_date"], errors="coerce")
    return df


def load_pasien(client: Client) -> pd.DataFrame:
    return _expand_extra(_fetch_all(client, "dm_pasien", "patient_id"))


# ----------------------------------------------- data klinis (tulis, admin) ----
def upload_pasien(admin_client: Client, df: pd.DataFrame) -> int:
    """Upsert pasien berdasarkan patient_id. Pakai klien service_role."""
    return _batched_insert(
        admin_client, "dm_pasien", _to_records(df, PASIEN_COLUMNS), upsert_on="patient_id"
    )


def upload_kunjungan(admin_client: Client, df: pd.DataFrame, replace: bool = False) -> int:
    """Insert kunjungan. replace=True mengosongkan tabel dulu (hindari duplikat)."""
    if replace:
        admin_client.table("dm_kunjungan").delete().neq("id", -1).execute()
    return _batched_insert(admin_client, "dm_kunjungan", _to_records(df, KUNJUNGAN_COLUMNS))


# ------------------------------------------------- riwayat deteksi manual ----
def save_manual_detection(
    client: Client,
    input_data: dict[str, Any],
    probabilitas_dm: float,
    kategori_risiko: str,
    hasil_model: str,
) -> None:
    """Simpan satu hasil deteksi manual. user_id diisi otomatis oleh auth.uid()."""
    client.table("manual_detections").insert(
        {
            "input_data": {k: _clean_value(v) for k, v in input_data.items()},
            "probabilitas_dm": float(probabilitas_dm),
            "kategori_risiko": kategori_risiko,
            "hasil_model": hasil_model,
        }
    ).execute()


def load_manual_history(client: Client, limit: int = 200) -> pd.DataFrame:
    """Riwayat deteksi milik user login (RLS), terbaru di atas, input diratakan."""
    res = (
        client.table("manual_detections")
        .select("*")
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    df = pd.DataFrame(res.data or [])
    if df.empty:
        return df
    inputs = pd.json_normalize(df["input_data"].apply(lambda v: v or {}))
    out = pd.concat([df.drop(columns=["input_data"]).reset_index(drop=True), inputs], axis=1)
    out["created_at"] = pd.to_datetime(out["created_at"], errors="coerce")
    return out


def delete_manual_detection(client: Client, detection_id: int) -> None:
    client.table("manual_detections").delete().eq("id", detection_id).execute()