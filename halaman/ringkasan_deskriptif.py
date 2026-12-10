import plotly.express as px
import streamlit as st

from src.dm_analysis.descriptive import (
    dashboard_summary,
    filter_visits_by_service,
    monthly_visit_counts,
    service_visit_counts,
)
from utils import angka, gaya_dashboard, gaya_grafik, muat_data_penelitian, persen


def main():
    gaya_dashboard()
    st.title("Ringkasan Deskriptif")
    st.caption(
        "Ringkasan pasien dan beban layanan dari keluaran Tahap 05. "
        "Y1 dan Y2 adalah status riwayat yang tercatat, bukan insidensi "
        "atau prediksi kejadian masa depan."
    )

    try:
        pasien, kunjungan = muat_data_penelitian()
    except FileNotFoundError as exc:
        st.info(f"Data penelitian Tahap 05 belum tersedia: {exc}")
        return
    except ValueError as exc:
        st.error(f"Data penelitian belum memenuhi kontrak skema: {exc}")
        return

    layanan = sorted(kunjungan["layanan"].dropna().unique().tolist())
    layanan_terpilih = st.sidebar.multiselect(
        "Layanan untuk metrik kunjungan",
        options=layanan,
        default=layanan,
        help=(
            "Pilihan ini hanya mengubah jumlah dan tren kunjungan. "
            "Jumlah pasien serta status Y1/Y2 tetap dihitung dari seluruh tabel pasien."
        ),
    )
    kunjungan_terpilih = filter_visits_by_service(kunjungan, layanan_terpilih)
    st.caption(
        "Filter layanan hanya memengaruhi jumlah dan tren kunjungan terpilih. "
        "Pasien unik serta jumlah/persentase Y1 dan Y2 tetap memakai seluruh pasien "
        "dalam periode data; Y2 tetap berarti status riwayat rawat inap yang tercatat."
    )

    summary = dashboard_summary(pasien, kunjungan_terpilih)
    metrik = st.columns(4)
    metrik[0].metric("Pasien unik", angka(summary["pasien_unik"]))
    metrik[1].metric(
        "Kunjungan (layanan terpilih)", angka(summary["kunjungan"])
    )
    metrik[2].metric(
        "Y1 — status riwayat yang tercatat",
        f"{angka(summary['Y1']['jumlah'])} "
        f"({persen(summary['Y1']['persentase'])})",
    )
    metrik[3].metric(
        "Y2 — status riwayat yang tercatat",
        f"{angka(summary['Y2']['jumlah'])} "
        f"({persen(summary['Y2']['persentase'])})",
    )
    st.caption("Persentase Y1/Y2 menggunakan seluruh pasien unik sebagai penyebut.")

    tren = monthly_visit_counts(kunjungan_terpilih)
    st.subheader("Tren kunjungan per bulan")
    if tren.empty:
        st.info("Tidak ada kunjungan untuk layanan yang dipilih.")
    else:
        fig = px.line(
            tren,
            x="bulan",
            y="jumlah_kunjungan",
            markers=True,
            labels={"bulan": "Bulan", "jumlah_kunjungan": "Kunjungan"},
        )
        st.plotly_chart(gaya_grafik(fig, height=380), use_container_width=True)

    st.subheader("Kunjungan Rawat Jalan (RJ) dan Rawat Inap (RI)")
    distribusi_layanan = service_visit_counts(kunjungan)
    if distribusi_layanan.empty:
        st.info("Data layanan kunjungan tidak tersedia.")
    else:
        st.caption("Perbandingan ini menggunakan seluruh kunjungan dan tidak terpengaruh filter layanan di atas.")
        fig = px.bar(
            distribusi_layanan,
            x="layanan",
            y="jumlah_kunjungan",
            text_auto=True,
            labels={"layanan": "Layanan", "jumlah_kunjungan": "Kunjungan"},
        )
        st.plotly_chart(gaya_grafik(fig, height=340), use_container_width=True)


main()
