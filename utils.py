from __future__ import annotations

import os
from pathlib import Path
import math
import numpy as np

import pandas as pd
import streamlit as st
import httpx
from postgrest.exceptions import APIError

DATA_DIR = Path(__file__).resolve().parent / "data"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
RESEARCH_PATIENTS_PATH = PROCESSED_DATA_DIR / "pasien_bersih.csv"
RESEARCH_VISITS_PATH = PROCESSED_DATA_DIR / "kunjungan_bersih.csv"
RESEARCH_PATIENT_REQUIRED_COLUMNS = [
    "id_pasien",
    "jk",
    "umur_pertama",
    "kelompok_umur_pertama",
    "umur_tidak_wajar",
    "Y1",
    "Y2",
    "ht",
    "chf",
    "ppok",
    "pjk",
    "jumlah_komorbid",
    "hari_kunjungan",
]
RESEARCH_VISIT_REQUIRED_COLUMNS = ["id_pasien", "layanan", "tgl_masuk"]
WARNA = {"DM": "#E4572E", "Non-DM": "#2E86AB"}
WARNA_TIPE = {
    "Tipe 2": "#E4572E", "Tipe 1": "#F2A541", "Gestasional": "#8E6BBF",
    "Tipe lain": "#6C757D", "Belum terklasifikasi": "#ADB5BD", "Non-DM": "#2E86AB",
}
URUTAN_TIPE = ["Tipe 2", "Tipe 1", "Gestasional", "Tipe lain", "Belum terklasifikasi"]
URUTAN_USIA = ["15-29", "30-44", "45-59", "60+"]
URUTAN_IMT = ["Kurus", "Normal", "Berisiko", "Obesitas I", "Obesitas II"]
LABEL_JK = {"L": "Laki-laki", "P": "Perempuan"}
TAHUN = [2023, 2024, 2025]
MANUAL_HISTORY_COLUMNS = [
    "nama_pasien", "usia", "jenis_kelamin", "imt", "lingkar_pinggang",
    "riwayat_keluarga_dm", "hipertensi", "dislipidemia", "riwayat_prediabetes",
    "merokok", "aktivitas_fisik", "sistolik_rata", "diastolik_rata",
    "ldl_rata", "hdl_rata", "trigliserida_rata", "golongan_darah",
]


class ResearchDataAccessError(RuntimeError):
    """Raised when the configured research-data backend cannot be reached."""


def angka(x, desimal=0):
    try:
        if x is None or pd.isna(x) or not math.isfinite(float(x)):
            return "-"
        return f"{float(x):,.{desimal}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError, OverflowError):
        return "-"


def persen(x, desimal=1):
    formatted = angka(x, desimal)
    return f"{formatted}%" if formatted != "-" else "-"


def banner():
    st.warning("Dataset yang digunakan masih berupa simulasi (dummy), bukan data pasien RSUD Porsea yang sebenarnya.")


def gaya_dashboard():
    st.markdown(
        """
        <style>
        [data-testid="stMainBlockContainer"] {max-width: 1440px; padding-top: 1.6rem; padding-bottom: 3rem;}
        [data-testid="stMetric"] {background: #F7F8FA; border: 1px solid #E6E9EF; padding: 14px 16px; border-radius: 12px;}
        [data-testid="stPlotlyChart"] {border: 1px solid #E6E9EF; border-radius: 12px; padding: 6px; background: #FFFFFF;}
        h1 {letter-spacing: -0.025em;}
        </style>
        """,
        unsafe_allow_html=True,
    )


def gaya_grafik(fig, height=360):
    """Tema Plotly bersama agar grafik mudah dibaca dan konsisten."""
    fig.update_layout(
        template="plotly_white", height=height, font={"family": "Arial, sans-serif", "size": 12, "color": "#262730"},
        paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF",
        margin={"l": 12, "r": 16, "t": 48, "b": 12},
        hoverlabel={"bgcolor": "#262730", "font": {"color": "#FFFFFF"}},
    )
    fig.update_xaxes(showline=True, linecolor="#D6DAE1", ticks="outside", gridcolor="#EEF0F4", zerolinecolor="#D6DAE1")
    fig.update_yaxes(showline=True, linecolor="#D6DAE1", ticks="outside", gridcolor="#EEF0F4", zerolinecolor="#D6DAE1")
    return fig


def _path(name: str) -> Path:
    return DATA_DIR / name


def versi_data() -> int:
    path = _path("dm_pasien_bersih.csv")
    return int(path.stat().st_mtime) if path.exists() else 0


@st.cache_data(show_spinner="Memuat data pasien dan kunjungan...")
def muat_data(_versi: int | None = None):
    pasien_path, kunjungan_path = _path("dm_pasien_bersih.csv"), _path("dm_kunjungan_bersih.csv")
    if not pasien_path.exists() and not kunjungan_path.exists():
        return _buat_data_demo()
    if not pasien_path.exists() or not kunjungan_path.exists():
        missing = [p.name for p in (pasien_path, kunjungan_path) if not p.exists()]
        raise FileNotFoundError("Data belum lengkap: " + ", ".join(missing))
    pasien = pd.read_csv(pasien_path)
    kunjungan = pd.read_csv(kunjungan_path)
    if "status_dm" not in pasien or "jenis_kelamin" not in pasien:
        raise ValueError("dm_pasien_bersih.csv harus memiliki kolom status_dm dan jenis_kelamin.")
    pasien["status"] = pasien["status_dm"].map({1: "DM", 0: "Non-DM", "1": "DM", "0": "Non-DM"})
    pasien["jenis_kelamin_label"] = pasien["jenis_kelamin"].astype("string").str.upper().map(LABEL_JK)
    if "tanggal_kunjungan" not in kunjungan:
        raise ValueError("dm_kunjungan_bersih.csv harus memiliki kolom tanggal_kunjungan.")
    kunjungan["tanggal_kunjungan"] = pd.to_datetime(kunjungan["tanggal_kunjungan"], errors="coerce")
    return pasien, kunjungan


def muat_data_penelitian(
    pasien_path: str | Path = RESEARCH_PATIENTS_PATH,
    kunjungan_path: str | Path = RESEARCH_VISITS_PATH,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load validated Stage 05 data from the configured local or Supabase source."""
    backend = (
        os.getenv("RESEARCH_DATA_BACKEND")
        or st.session_state.get("research_data_backend")
        or "local"
    ).strip().lower()
    if backend == "supabase":
        client = st.session_state.get("supabase_client")
        session = st.session_state.get("auth_session")
        access_token = getattr(session, "access_token", None)
        if access_token is None and isinstance(session, dict):
            access_token = session.get("access_token")
        if client is None or not access_token:
            raise ResearchDataAccessError(
                "Sesi Supabase aktif tidak tersedia untuk membaca warehouse."
            )
        client.postgrest.auth(access_token)
        from src.dm_analysis.storage.research_warehouse import load_research_data

        try:
            pasien, kunjungan = load_research_data(client)
        except (APIError, httpx.HTTPError) as exc:
            raise ResearchDataAccessError(
                f"Gagal membaca warehouse Supabase: {exc}"
            ) from exc
    elif backend == "local":
        pasien_path = Path(pasien_path)
        kunjungan_path = Path(kunjungan_path)
        missing_files = [
            str(path) for path in (pasien_path, kunjungan_path) if not path.is_file()
        ]
        if missing_files:
            raise FileNotFoundError(
                "Data penelitian Tahap 05 belum lengkap: " + ", ".join(missing_files)
            )

        try:
            pasien = pd.read_csv(pasien_path, dtype={"id_pasien": "string"})
            kunjungan = pd.read_csv(kunjungan_path, dtype={"id_pasien": "string"})
        except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as exc:
            raise ValueError(f"Gagal membaca data penelitian Tahap 05: {exc}") from exc
    else:
        raise ValueError(
            "RESEARCH_DATA_BACKEND harus bernilai 'local' atau 'supabase'."
        )

    missing_patient_columns = [
        column
        for column in RESEARCH_PATIENT_REQUIRED_COLUMNS
        if column not in pasien.columns
    ]
    missing_visit_columns = [
        column
        for column in RESEARCH_VISIT_REQUIRED_COLUMNS
        if column not in kunjungan.columns
    ]
    if missing_patient_columns or missing_visit_columns:
        details = []
        if missing_patient_columns:
            details.append(
                "tabel pasien: " + ", ".join(missing_patient_columns)
            )
        if missing_visit_columns:
            details.append(
                "tabel kunjungan: " + ", ".join(missing_visit_columns)
            )
        raise ValueError("Kolom wajib data penelitian tidak tersedia (" + "; ".join(details) + ").")
    if pasien.empty or kunjungan.empty:
        raise ValueError("Tabel pasien dan kunjungan penelitian tidak boleh kosong.")

    pasien["id_pasien"] = pasien["id_pasien"].astype("string").str.strip()
    kunjungan["id_pasien"] = kunjungan["id_pasien"].astype("string").str.strip()
    if pasien["id_pasien"].isna().any() or pasien["id_pasien"].eq("").any():
        raise ValueError("Tabel pasien memiliki id_pasien kosong.")
    if pasien["id_pasien"].duplicated().any():
        raise ValueError("Tabel pasien harus memiliki satu baris per id_pasien.")
    if kunjungan["id_pasien"].isna().any() or kunjungan["id_pasien"].eq("").any():
        raise ValueError("Tabel kunjungan memiliki id_pasien kosong.")

    for column in ("Y1", "Y2"):
        parsed = pd.to_numeric(pasien[column], errors="coerce")
        if parsed.isna().any() or not parsed.isin([0, 1]).all():
            raise ValueError(f"Kolom {column} harus berisi nilai 0 atau 1 tanpa kosong.")
        pasien[column] = parsed.astype("int8")

    pasien["jk"] = pasien["jk"].astype("string").str.strip().str.upper()
    if pasien["jk"].isna().any() or pasien["jk"].eq("").any():
        raise ValueError("Kolom jk pada tabel pasien berisi nilai kosong.")
    invalid_gender = sorted(set(pasien["jk"].dropna()) - {"L", "P"})
    if invalid_gender:
        raise ValueError("Kolom jk hanya boleh berisi L atau P: " + ", ".join(invalid_gender))

    kunjungan["layanan"] = kunjungan["layanan"].astype("string").str.strip().str.upper()
    invalid_services = sorted(set(kunjungan["layanan"].dropna()) - {"RJ", "RI"})
    if kunjungan["layanan"].isna().any() or kunjungan["layanan"].eq("").any():
        raise ValueError("Kolom layanan pada tabel kunjungan berisi nilai kosong.")
    if invalid_services:
        raise ValueError("Kolom layanan hanya boleh berisi RJ atau RI: " + ", ".join(invalid_services))

    kunjungan["tgl_masuk"] = pd.to_datetime(kunjungan["tgl_masuk"], errors="coerce")
    invalid_dates = int(kunjungan["tgl_masuk"].isna().sum())
    if invalid_dates:
        raise ValueError(
            f"Kolom tgl_masuk kosong atau tidak valid pada {invalid_dates} kunjungan."
        )

    patient_ids = set(pasien["id_pasien"])
    orphan_visits = ~kunjungan["id_pasien"].isin(patient_ids)
    if orphan_visits.any():
        raise ValueError(
            f"Terdapat {int(orphan_visits.sum())} kunjungan dengan id_pasien "
            "yang tidak ada pada tabel pasien."
        )

    return pasien, kunjungan


def _buat_data_demo():
    """Data deterministik sintetis untuk mencoba dashboard tanpa data eksternal."""
    rng = np.random.default_rng(2025)
    n = 240
    ids = [f"DEMO-{i:04d}" for i in range(1, n + 1)]
    sex = rng.choice(["L", "P"], n)
    age = rng.integers(18, 81, n)
    status = rng.choice(["DM", "Non-DM"], n, p=[0.42, 0.58])
    types = np.where(status == "DM", rng.choice(URUTAN_TIPE, n, p=[.70, .12, .03, .07, .08]), "Non-DM")
    patients = pd.DataFrame({
        "id_pasien": ids, "jenis_kelamin": sex, "usia": age,
        "kelompok_usia": pd.cut(age, [14, 29, 44, 59, 120], labels=URUTAN_USIA).astype(str),
        "status_dm": np.where(status == "DM", 1, 0), "status": status,
        "jenis_kelamin_label": pd.Series(sex).map(LABEL_JK).values,
        "kategori_imt": rng.choice(URUTAN_IMT, n, p=[.06, .26, .22, .30, .16]),
        "hba1c": np.where(status == "DM", rng.normal(7.5, 1.3, n), rng.normal(5.5, .5, n)).round(1),
        "riwayat_keluarga_dm": rng.choice(["Ya", "Tidak", None], n, p=[.34, .54, .12]),
        "tipe_dm": types,
    })
    visit_rows = []
    for i, patient_id in enumerate(ids):
        count = int(rng.integers(1, 7 if status[i] == "DM" else 4))
        for _ in range(count):
            year = int(rng.choice(TAHUN))
            month = int(rng.integers(1, 13))
            day = int(rng.integers(1, 28))
            visit_rows.append((patient_id, pd.Timestamp(year=year, month=month, day=day)))
    visits = pd.DataFrame(visit_rows, columns=["id_pasien", "tanggal_kunjungan"])
    return patients, visits


@st.cache_data(show_spinner=False)
def muat_mentah():
    path = _path("raw") / "dummy_dm_porsea_v2.csv"
    if not path.exists():
        path = _path("dummy_dm_porsea_v2.csv")
    if not path.exists():
        raise FileNotFoundError(f"Data belum tersedia: {path.name}")
    return pd.read_csv(path)


@st.cache_data(show_spinner=False)
def muat_laporan():
    path = _path("laporan_pembersihan.md")
    return path.read_text(encoding="utf-8") if path.exists() else "Laporan pembersihan belum tersedia."


def filter_sidebar(pasien, kunjungan):
    st.sidebar.subheader("Filter analisis")
    tahun_tersedia = sorted(kunjungan["tanggal_kunjungan"].dropna().dt.year.unique().tolist())
    tahun_pilih = st.sidebar.multiselect("Tahun kunjungan", options=tahun_tersedia or TAHUN, default=tahun_tersedia or TAHUN)
    jk_col = "jenis_kelamin_label" if "jenis_kelamin_label" in pasien else "jenis_kelamin"
    jk_options = sorted(pasien[jk_col].dropna().unique().tolist())
    jk_pilih = st.sidebar.multiselect("Jenis kelamin", jk_options, default=jk_options)
    usia_col = "kelompok_usia" if "kelompok_usia" in pasien else ("kelompok_umur" if "kelompok_umur" in pasien else None)
    usia_options = [u for u in URUTAN_USIA if usia_col and u in set(pasien[usia_col].dropna())]
    if usia_col:
        usia_options += [u for u in sorted(pasien[usia_col].dropna().unique()) if u not in usia_options]
    usia_pilih = st.sidebar.multiselect("Kelompok usia", usia_options, default=usia_options)
    st.sidebar.caption("Filter tahun diterapkan ke kunjungan; pasien dihitung unik jika memiliki kunjungan pada pilihan aktif.")

    k = kunjungan.copy()
    if tahun_pilih:
        k = k[k["tanggal_kunjungan"].dt.year.isin(tahun_pilih)]
    else:
        k = k.iloc[0:0]
    patient_key = "id_pasien" if "id_pasien" in pasien else "patient_id"
    visit_key = "id_pasien" if "id_pasien" in k else "patient_id"
    ids = set(k[visit_key].dropna()) if visit_key in k else set()
    p = pasien[pasien[patient_key].isin(ids)] if patient_key in pasien else pasien.iloc[0:0]
    if jk_pilih:
        p = p[p[jk_col].isin(jk_pilih)]
    else:
        p = p.iloc[0:0]
    if usia_col:
        if usia_pilih:
            p = p[p[usia_col].isin(usia_pilih)]
        else:
            p = p.iloc[0:0]
    active_ids = set(p[patient_key].dropna()) if patient_key in p else set()
    if visit_key in k:
        k = k[k[visit_key].isin(active_ids)]
    return p, k


def _user_client():
    client = st.session_state.get("supabase_client")
    user = st.session_state.get("user")
    if client is None or user is None:
        raise RuntimeError("Silakan masuk untuk menggunakan riwayat deteksi manual.")
    user_id = getattr(user, "id", None) or (user.get("id") if isinstance(user, dict) else None)
    if not user_id:
        raise RuntimeError("Identitas user tidak tersedia pada session.")
    return client, user_id


def simpan_deteksi_manual(data, probabilitas_dm, kategori_risiko, hasil_model):
    client, _ = _user_client()
    payload = {
        "input_data": {col: data.get(col) for col in MANUAL_HISTORY_COLUMNS},
        "probabilitas_dm": float(probabilitas_dm),
        "kategori_risiko": str(kategori_risiko),
        "hasil_model": str(hasil_model),
    }
    return client.table("manual_detections").insert(payload).execute()


def muat_riwayat_deteksi_manual():
    client, user_id = _user_client()
    return (
        client.table("manual_detections")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(100)
        .execute()
    )


def hapus_riwayat_deteksi_manual():
    client, user_id = _user_client()
    return client.table("manual_detections").delete().eq("user_id", user_id).execute()
