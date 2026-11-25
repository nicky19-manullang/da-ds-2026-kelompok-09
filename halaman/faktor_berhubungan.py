import pandas as pd
import plotly.express as px
import streamlit as st

from utils import WARNA, angka, banner, filter_sidebar, gaya_dashboard, gaya_grafik, muat_data, versi_data


FAKTOR = {
    "Kelompok usia": "kelompok_usia",
    "Jenis kelamin": "jenis_kelamin_label",
    "Kategori IMT": "kategori_imt",
    "Riwayat keluarga DM": "riwayat_keluarga_dm",
    "Hipertensi": "hipertensi",
    "Dislipidemia": "dislipidemia",
    "Merokok": "merokok",
    "Aktivitas fisik": "aktivitas_fisik",
    "Obesitas sentral": "obesitas_sentral",
    "Riwayat prediabetes": "riwayat_prediabetes",
}


def ringkas_faktor(pasien: pd.DataFrame, kolom: str) -> pd.DataFrame:
    """Hitung jumlah dan proporsi pasien pada tiap kategori faktor."""
    data = pasien[["status", kolom]].copy()
    data[kolom] = data[kolom].astype("string").fillna("Tidak tercatat")
    data = data[data[kolom].str.strip().ne("")]
    ringkasan = (
        data.groupby(["status", kolom], dropna=False)
        .size()
        .rename("Pasien")
        .reset_index()
    )
    ringkasan["Proporsi"] = ringkasan["Pasien"] / ringkasan.groupby("status")["Pasien"].transform("sum") * 100
    return ringkasan


def _nilai_faktor(nilai: pd.Series) -> pd.Series:
    return (
        nilai.astype("string")
        .fillna("Tidak tercatat")
        .str.strip()
        .replace("", "Tidak tercatat")
    )


def terapkan_filter_faktor(
    pasien: pd.DataFrame,
    pilihan_status: list[str],
    pilihan_faktor: dict[str, list[str]],
) -> pd.DataFrame:
    """Terapkan filter gabungan status dan kategori faktor pada pasien."""
    hasil = pasien[pasien["status"].isin(pilihan_status)]
    for kolom, nilai_pilih in pilihan_faktor.items():
        nilai = _nilai_faktor(hasil[kolom])
        semua_nilai = set(_nilai_faktor(pasien[kolom]).unique())
        if set(nilai_pilih) != semua_nilai:
            hasil = hasil[nilai.isin(nilai_pilih)]
    return hasil


def main():
    gaya_dashboard()
    banner()
    st.title("Faktor yang berhubungan dengan status Diabetes Mellitus")
    st.caption(
        "Analisis deskriptif pasien berdasarkan faktor yang tercatat. "
        "Perbedaan proporsi bukan bukti hubungan sebab-akibat."
    )

    try:
        pasien, kunjungan = muat_data(versi_data())
    except (FileNotFoundError, ValueError, OSError) as exc:
        st.info(f"Data simulasi belum siap: {exc}. Letakkan CSV bersih yang sesuai skema di folder data.")
        return

    pasien, _ = filter_sidebar(pasien, kunjungan)
    faktor_tersedia = {
        label: kolom for label, kolom in FAKTOR.items() if kolom in pasien.columns
    }
    if "status" not in pasien.columns or not faktor_tersedia:
        st.warning("Kolom status atau kolom faktor yang dibutuhkan belum tersedia pada data.")
        return

    with st.expander("Filter faktor (opsional)", expanded=False):
        st.caption(
            "Filter dari faktor yang berbeda digabungkan (AND). "
            "Beberapa kategori dalam satu faktor digabungkan (OR)."
        )
        status_options = sorted(pasien["status"].dropna().astype(str).unique())
        status_pilih = st.multiselect(
            "Status diabetes",
            options=status_options,
            default=status_options,
            key="faktor_status_filter",
        )
        pilihan_faktor = {}
        kolom_filter = st.columns(2)
        for indeks, (label, kolom) in enumerate(faktor_tersedia.items()):
            options = sorted(_nilai_faktor(pasien[kolom]).unique().tolist())
            with kolom_filter[indeks % 2]:
                pilihan_faktor[kolom] = st.multiselect(
                    label,
                    options=options,
                    default=options,
                    key=f"faktor_filter_{kolom}",
                )

    pasien_terpilih = terapkan_filter_faktor(pasien, status_pilih, pilihan_faktor)

    st.subheader("Ringkasan data terpilih")
    metrik = st.columns(3)
    metrik[0].metric("Pasien dianalisis", angka(len(pasien_terpilih)))
    metrik[1].metric("Pasien DM", angka((pasien_terpilih["status"] == "DM").sum()))
    metrik[2].metric("Faktor tersedia", angka(len(faktor_tersedia)))

    pilihan = st.selectbox("Faktor untuk ditampilkan", list(faktor_tersedia))
    kolom = faktor_tersedia[pilihan]
    ringkasan = ringkas_faktor(pasien_terpilih, kolom)
    if ringkasan.empty:
        st.info("Tidak ada pasien yang sesuai dengan filter yang dipilih.")
        return

    st.subheader(f"Distribusi {pilihan}")
    fig = px.bar(
        ringkasan, x="Proporsi", y=kolom, color="status", orientation="h", barmode="group",
        text=ringkasan["Proporsi"].map(lambda value: f"{value:.1f}%"),
        color_discrete_map=WARNA,
        labels={kolom: pilihan, "Proporsi": "Proporsi dalam status (%)", "status": "Status"},
    )
    fig.update_layout(xaxis_ticksuffix="%", legend_title_text="Status", title=f"Proporsi kategori: {pilihan}")
    fig = gaya_grafik(fig, height=max(360, 44 * len(ringkasan) + 100))
    st.plotly_chart(fig, use_container_width=True)

    tabel = ringkasan.copy()
    tabel["Proporsi"] = tabel["Proporsi"].map(lambda nilai: f"{nilai:.1f}%")
    tabel = tabel.rename(columns={kolom: pilihan})
    st.dataframe(
        tabel[["status", pilihan, "Pasien", "Proporsi"]].sort_values(["status", "Pasien"], ascending=[True, False]),
        hide_index=True,
        use_container_width=True,
    )
    dominan = ringkasan.loc[ringkasan.groupby("status")["Proporsi"].idxmax()]
    cerita = " ".join(
        f"Pada kelompok **{row['status']}**, kategori yang paling banyak tercatat adalah **{row[kolom]}** ({row['Proporsi']:.1f}%)."
        for _, row in dominan.iterrows()
    )
    st.markdown(f"**Cara membaca hasil:** {cerita}")
    st.caption("Proporsi dihitung di dalam masing-masing status DM dan Non-DM setelah filter diterapkan.")


if __name__ == "__main__":
    main()
