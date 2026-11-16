from pathlib import Path
import sys

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from dm_analysis.classification import classify_diabetes  # noqa: E402
from dm_analysis.config import PROCESSED_DIR, RAW_DIR  # noqa: E402
from dm_analysis.data.cleaning import clean_patients  # noqa: E402
from dm_analysis.data.ingestion import load_data  # noqa: E402


st.set_page_config(page_title="Analisis Diabetes Mellitus", layout="wide")
st.title("Analisis Diabetes Mellitus — RSUD Porsea")
st.caption("Kerangka analisis data pasien 2023–2025. Gunakan data yang telah dianonimkan.")

uploaded_file = st.sidebar.file_uploader(
    "Pilih data CSV atau Excel",
    type=["csv", "xlsx"],
    help="Unggah hanya data yang penggunaannya telah diotorisasi dan dianonimkan.",
)

local_files = sorted(
    [*RAW_DIR.glob("*.csv"), *RAW_DIR.glob("*.xlsx")],
    key=lambda path: path.name.lower(),
)
selected_name = st.sidebar.selectbox(
    "Atau pilih berkas di data/raw",
    options=[""] + [path.name for path in local_files],
)

try:
    if uploaded_file is not None:
        raw_df = load_data(uploaded_file, uploaded_file.name)
    elif selected_name:
        raw_df = load_data(RAW_DIR / selected_name)
    else:
        st.info(
            "Belum ada data. Pilih CSV/Excel yang sudah dianonimkan, "
            "atau letakkan berkas di folder data/raw."
        )
        st.stop()

    clean_df, rejected_count = clean_patients(raw_df)
    clean_df = classify_diabetes(clean_df)

    st.success(f"Data siap dianalisis. {rejected_count} baris tidak lolos validasi awal.")
    if clean_df.empty:
        st.warning("Tidak ada baris valid. Periksa kolom wajib dan format tanggal.")
        st.stop()

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    clean_df.to_csv(PROCESSED_DIR / "patients_clean.csv", index=False)

    total_visits, unique_patients = st.columns(2)
    total_visits.metric("Jumlah kunjungan", f"{len(clean_df):,}")
    unique_patients.metric("Pasien unik (ID samaran)", f"{clean_df['patient_id'].nunique():,}")

    st.subheader("Distribusi kategori diagnosis DM")
    counts = clean_df["dm_type"].value_counts()
    st.bar_chart(counts)

    st.subheader("Data hasil pemrosesan")
    st.dataframe(clean_df, use_container_width=True, hide_index=True)
    st.download_button(
        "Unduh CSV hasil bersih",
        data=clean_df.to_csv(index=False).encode("utf-8"),
        file_name="patients_clean.csv",
        mime="text/csv",
    )
except (ValueError, OSError) as exc:
    st.error(f"Data tidak dapat diproses: {exc}")
