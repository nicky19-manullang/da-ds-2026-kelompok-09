import plotly.express as px
import streamlit as st

from src.dm_analysis.descriptive import (
    filter_visits_by_service,
    location_visit_counts,
    patient_category_counts,
    patient_profile_summary,
    visits_per_patient,
)
from utils import angka, gaya_dashboard, gaya_grafik, muat_data_penelitian


def _grafik_kategori(data, judul, sumbu):
    fig = px.bar(
        data,
        x="kategori",
        y=sumbu,
        text_auto=True,
        labels={"kategori": judul, sumbu: "Jumlah pasien"},
    )
    return gaya_grafik(fig, height=340)


def _grafik_lokasi(kunjungan, kolom):
    data = location_visit_counts(kunjungan, kolom)
    if data is None:
        st.info(f"Kolom `{kolom}` tidak tersedia pada tabel kunjungan Tahap 05.")
        return
    if data.empty:
        st.info("Tidak ada kunjungan untuk layanan yang dipilih.")
        return
    data = data.loc[data["lokasi"].ne("Tidak diketahui")]
    if data.empty:
        st.info(f"Kolom `{kolom}` tersedia, tetapi tidak memiliki nilai yang dapat ditampilkan.")
        return

    teratas = data.iloc[0]
    st.metric(
        f"{kolom.capitalize()} paling sering dikunjungi",
        f"{teratas['lokasi']} ({angka(teratas['jumlah_kunjungan'])} kunjungan)",
    )
    data = data.head(15)
    fig = px.bar(
        data.sort_values("jumlah_kunjungan"),
        x="jumlah_kunjungan",
        y="lokasi",
        orientation="h",
        text_auto=True,
        labels={"lokasi": kolom.capitalize(), "jumlah_kunjungan": "Kunjungan"},
    )
    st.plotly_chart(gaya_grafik(fig, height=380), use_container_width=True)


def main():
    gaya_dashboard()
    st.title("Profil Pasien Penelitian")
    st.caption(
        "Distribusi demografi dihitung dari tabel pasien (satu baris per pasien). "
        "Tidak ada baris pasien individual yang ditampilkan."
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
        "Layanan untuk ringkasan kunjungan",
        options=layanan,
        default=layanan,
    )
    kunjungan_terpilih = filter_visits_by_service(kunjungan, layanan_terpilih)
    st.caption(
        "Distribusi umur dan jenis kelamin memakai seluruh pasien. Filter layanan hanya "
        "mengubah jumlah kunjungan per pasien serta distribusi poli/unit; pasien tanpa "
        "kunjungan pada layanan terpilih dihitung sebagai 0 kunjungan."
    )

    try:
        summary = patient_profile_summary(pasien, kunjungan_terpilih)
    except ValueError as exc:
        st.error(f"Profil umur tidak dapat dihitung: {exc}")
        return
    st.info(
        f"Catatan umur: {angka(summary['pasien_umur_tidak_wajar'])} pasien ditandai "
        f"memiliki umur tidak wajar dan {angka(summary['pasien_umur_pertama_kosong'])} "
        "pasien tidak memiliki umur pertama. Nilai umur kosong tidak diisi."
    )

    umur = patient_category_counts(
        pasien,
        "kelompok_umur_pertama",
        labels={">=70": "≥70", "TIDAK DIKETAHUI": "Tidak diketahui"},
        order=["<40", "40-49", "50-59", "60-69", "≥70", "Tidak diketahui"],
    )
    jk = patient_category_counts(
        pasien, "jk", labels={"L": "Laki-laki", "P": "Perempuan"}
    )
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Distribusi kelompok umur")
        fig = _grafik_kategori(umur, "Kelompok umur pertama", "jumlah_pasien")
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        st.subheader("Distribusi jenis kelamin")
        fig = _grafik_kategori(jk, "Jenis kelamin", "jumlah_pasien")
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Kunjungan per pasien")
    frekuensi = visits_per_patient(pasien, kunjungan_terpilih)
    st.metric(
        "Pasien dengan tepat 1 kunjungan (layanan terpilih)",
        angka(summary["pasien_sekali_kunjungan"]),
    )
    fig = px.histogram(
        x=frekuensi,
        nbins=max(1, min(int(frekuensi.max()) + 1, 30)) if not frekuensi.empty else 1,
        labels={"x": "Kunjungan pada layanan terpilih", "count": "Jumlah pasien"},
    )
    st.plotly_chart(gaya_grafik(fig, height=340), use_container_width=True)

    st.subheader("Kunjungan per poli dan unit")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Poli**")
        _grafik_lokasi(kunjungan_terpilih, "poli")
    with c2:
        st.markdown("**Unit**")
        _grafik_lokasi(kunjungan_terpilih, "unit")


main()
