import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import plotly.express as px
import streamlit as st

from utils import angka, banner, muat_data, muat_laporan, muat_mentah, versi_data

KOLOM_KELENGKAPAN = [
    "c_peptide",
    "hba1c_rata",
    "riwayat_keluarga_dm",
    "riwayat_prediabetes",
    "lingkar_pinggang",
    "golongan_darah",
    "dislipidemia",
    "imt",
    "hipertensi",
]


def main():
    banner()
    st.title("Kualitas Data")
    st.caption(
        "Ringkasan kondisi data sebelum dan sesudah pembersihan untuk membantu "
        "menilai kelayakan analisis."
    )

    versi = versi_data()
    if not versi:
        st.info("Data bersih belum tersedia. Jalankan proses pembersihan data terlebih dahulu.")
        return

    try:
        mentah = muat_mentah()
        pasien, kunjungan = muat_data(versi)
    except (FileNotFoundError, ValueError, OSError) as exc:
        st.info(f"Data untuk evaluasi kualitas belum siap: {exc}")
        return

    if "id_pasien" not in mentah:
        st.error("Kolom id_pasien tidak ditemukan pada data mentah.")
        return

    metrik = st.columns(4)
    metrik[0].metric("Baris mentah", angka(len(mentah)))
    metrik[1].metric("Baris bersih", angka(len(kunjungan)))
    metrik[2].metric("ID mentah", angka(mentah["id_pasien"].nunique()))
    metrik[3].metric("Pasien unik", angka(pasien["id_pasien"].nunique()))

    kolom_tersedia = [kolom for kolom in KOLOM_KELENGKAPAN if kolom in pasien]
    if kolom_tersedia:
        kelengkapan = (
            pasien[kolom_tersedia]
            .isna()
            .mean()
            .mul(100)
            .rename("Persentase kosong")
            .rename_axis("Variabel")
            .reset_index()
            .sort_values("Persentase kosong", ascending=False)
        )

        st.subheader("Persentase nilai kosong per variabel")
        st.caption(
            "Grafik ini menunjukkan seberapa banyak data yang kosong pada tiap variabel. "
            "Variabel dengan nilai kosong tinggi membatasi kemampuan analisis dan memerlukan imputasi."
        )
        
        fig = px.bar(
            kelengkapan,
            x="Persentase kosong",
            y="Variabel",
            orientation="h",
            text="Persentase kosong",
            range_x=[0, 100],
        )
        
        # Perbaikan: Sorot variabel yang kritis (> 50% kosong) dan beri ruang lebih untuk label
        fig.update_traces(
            texttemplate="%{x:.1f}%",
            textposition="outside",
            cliponaxis=False,
            # Variabel dengan kekosongan > 50% diberi warna merah tua, sisanya oranye
            marker_color=[
                "#B22222" if v > 50 else "#E4572E" 
                for v in kelengkapan["Persentase kosong"]
            ],
        )
        
        fig.update_layout(
            xaxis_title="Nilai kosong (%)",
            yaxis_title=None,
            showlegend=False,
            margin=dict(l=20, r=75, t=20, b=20), # r diperlebar agar teks 100% tidak terpotong
            height=400, # Menjaga proporsi grafik agar tidak terlalu gepeng
        )
        
        # Perbaikan: Tambahkan garis referensi batas kritis 50%
        fig.add_vline(
            x=50, 
            line_dash="dash", 
            line_color="gray", 
            line_width=1,
            annotation_text="Ambang batas 50%", 
            annotation_position="top right",
            annotation_font_size=10
        )
        
        fig.update_yaxes(autorange="reversed")
        
        # Gunakan use_container_width agar responsif di layar kecil
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Tidak ada variabel kualitas data yang tersedia pada data pasien.")

    st.info("Catatan: Nilai kosong yang tinggi membatasi analisis. Model statistik memerlukan penanganan khusus (imputasi) untuk variabel-variabel tersebut.")

    st.subheader("Laporan pembersihan")
    st.markdown(muat_laporan())


main()