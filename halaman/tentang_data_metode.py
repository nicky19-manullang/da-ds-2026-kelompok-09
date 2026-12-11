import pandas as pd
import streamlit as st

from src.dm_analysis import metode as mt
from utils import angka, gaya_dashboard, muat_data_penelitian

JUDUL = (
    "Analisis Faktor yang Berhubungan dengan Komplikasi dan Rawat Inap pada Pasien "
    "Diabetes Melitus di RSUD Porsea Tahun 2023–2025: Dashboard Analitik dan "
    "Pendekatan Klasifikasi"
)


def main():
    gaya_dashboard()
    st.title("Tentang data dan metode")
    st.caption(
        "Data berasal dari register satu rumah sakit (RSUD Porsea). Semua hasil "
        "menunjukkan status riwayat yang tercatat, bukan sebab-akibat atau prediksi."
    )
    st.markdown(f"**Judul kerja:** {JUDUL}")
    st.caption(
        "Judul, definisi target, dan cakupan penelitian perlu disetujui tim dan "
        "dosen/pembimbing sebelum hasil dibaca sebagai temuan penelitian."
    )

    st.subheader("Sumber, populasi, dan periode")
    try:
        pasien, kunjungan = muat_data_penelitian()
    except FileNotFoundError as exc:
        st.info(
            "Data penelitian Tahap 05 belum tersedia, sehingga angka cakupan tidak dapat "
            "ditampilkan. Jalankan pipeline sampai Tahap 05 untuk menghasilkan "
            "`pasien_bersih.csv` dan `kunjungan_bersih.csv` di `data/processed/`."
        )
        st.caption(str(exc))
    except ValueError as exc:
        st.error(f"Data penelitian belum memenuhi kontrak skema: {exc}")
    else:
        cakupan = mt.cakupan_data(pasien, kunjungan)
        kolom = st.columns(4)
        kolom[0].metric("Pasien unik", angka(cakupan["pasien"]))
        kolom[1].metric("Kunjungan", angka(cakupan["kunjungan"]))
        kolom[2].metric("Periode mulai", cakupan["tanggal_awal"].strftime("%d-%m-%Y"))
        kolom[3].metric("Periode akhir", cakupan["tanggal_akhir"].strftime("%d-%m-%Y"))
        st.caption(
            f"Kunjungan rawat jalan (RJ): {angka(cakupan['kunjungan_rj'])}; "
            f"rawat inap (RI): {angka(cakupan['kunjungan_ri'])}. Populasi adalah pasien "
            "Diabetes Melitus pada register RSUD Porsea yang masuk keluaran Tahap 05."
        )

    st.subheader("Definisi target")
    st.dataframe(pd.DataFrame(mt.TARGET_DEFINITIONS), hide_index=True, use_container_width=True)
    for item in mt.OTHER_DEFINITIONS:
        st.markdown(f"- {item}")

    st.subheader("Faktor yang ditinjau")
    st.dataframe(mt.feature_table(), hide_index=True, use_container_width=True)
    st.caption(
        "Daftar faktor awal untuk diskusi tim dan pembimbing. `jumlah_komorbid` hanya "
        "untuk model alternatif dan tidak dimasukkan bersama keempat komponennya."
    )

    st.subheader("Aturan pemodelan")
    for item in mt.MODEL_RULES:
        st.markdown(f"- {item}")

    st.subheader("Model card")
    st.info(
        "Model card Y1 dan Y2 (fitur, target, pemisahan data, metrik, batasan) belum "
        "tersedia pada halaman ini. Bagian ini diisi setelah halaman model "
        "diintegrasikan dan hasilnya terverifikasi; tidak ada angka performa yang "
        "ditampilkan sebelum itu."
    )

    st.subheader("Keterbatasan")
    for item in mt.LIMITATIONS:
        st.markdown(f"- {item}")


main()
