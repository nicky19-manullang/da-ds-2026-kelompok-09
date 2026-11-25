from __future__ import annotations

from pathlib import Path
import math
import numpy as np

import pandas as pd
import streamlit as st

DATA_DIR = Path(__file__).resolve().parent / "data"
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
    jk_col = "jenis_kelamin_label" if "jenis_kelamin_label" in pasien else "jenis_kelamin"
    jk_options = sorted(pasien[jk_col].dropna().unique().tolist())
    usia_col = "kelompok_usia" if "kelompok_usia" in pasien else ("kelompok_umur" if "kelompok_umur" in pasien else None)
    usia_options = [u for u in URUTAN_USIA if usia_col and u in set(pasien[usia_col].dropna())]
    if usia_col:
        usia_options += [u for u in sorted(pasien[usia_col].dropna().unique()) if u not in usia_options]

    with st.sidebar.form("filter_analisis_form", border=False):
        tahun_pilih = st.multiselect(
            "Tahun kunjungan", options=tahun_tersedia or TAHUN,
            key="analisis_filter_tahun", placeholder="Semua tahun",
        )
        jk_pilih = st.multiselect(
            "Jenis kelamin", jk_options,
            key="analisis_filter_jk", placeholder="Semua jenis kelamin",
        )
        usia_pilih = st.multiselect(
            "Kelompok usia", usia_options,
            key="analisis_filter_usia", placeholder="Semua kelompok usia",
        )
        st.form_submit_button("Terapkan filter", type="primary", use_container_width=True)
    st.sidebar.caption("Pilih kategori lalu tekan Terapkan. Kosong berarti semua.")

    k = kunjungan.copy()
    if tahun_pilih:
        k = k[k["tanggal_kunjungan"].dt.year.isin(tahun_pilih)]
    patient_key = "id_pasien" if "id_pasien" in pasien else "patient_id"
    visit_key = "id_pasien" if "id_pasien" in k else "patient_id"
    ids = set(k[visit_key].dropna()) if visit_key in k else set()
    p = pasien[pasien[patient_key].isin(ids)] if patient_key in pasien else pasien.iloc[0:0]
    if jk_pilih:
        p = p[p[jk_col].isin(jk_pilih)]
    if usia_col and usia_pilih:
        p = p[p[usia_col].isin(usia_pilih)]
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
