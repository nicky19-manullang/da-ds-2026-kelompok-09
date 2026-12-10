import streamlit as st

from utils import gaya_dashboard, muat_data_penelitian


def main():
    gaya_dashboard()
    st.title("Kesiapan data penelitian Y1/Y2")
    st.caption(
        "Pemeriksaan keluaran Tahap 05 untuk analisis status riwayat komplikasi "
        "dan rawat inap. Halaman ini tidak menggunakan data simulasi."
    )

    try:
        pasien, kunjungan = muat_data_penelitian()
    except FileNotFoundError as exc:
        st.info(
            "Data penelitian Tahap 05 belum tersedia. Jalankan pipeline sampai "
            "Tahap 05 dan pastikan `pasien_bersih.csv` serta `kunjungan_bersih.csv` "
            "ada di `data/processed/`."
        )
        st.caption(str(exc))
        return
    except ValueError as exc:
        st.error(f"Data penelitian belum memenuhi kontrak skema: {exc}")
        return

    metrik = st.columns(4)
    metrik[0].metric("Pasien unik", f"{len(pasien):,}")
    metrik[1].metric("Kunjungan", f"{len(kunjungan):,}")
    metrik[2].metric("Riwayat komplikasi (Y1)", f"{int(pasien['Y1'].sum()):,}")
    metrik[3].metric("Riwayat rawat inap (Y2)", f"{int(pasien['Y2'].sum()):,}")

    tanggal_awal = kunjungan["tgl_masuk"].min().date()
    tanggal_akhir = kunjungan["tgl_masuk"].max().date()
    distribusi_layanan = kunjungan["layanan"].value_counts()
    layanan = ", ".join(
        f"{kode}: {jumlah:,}" for kode, jumlah in distribusi_layanan.items()
    )
    st.success("Tabel pasien dan kunjungan lolos pemeriksaan kontrak dasar.")
    st.write(f"**Rentang tanggal kunjungan:** {tanggal_awal} sampai {tanggal_akhir}")
    st.write(f"**Kunjungan per layanan:** {layanan}")
    st.caption(
        "Y1 dan Y2 menunjukkan status riwayat yang tercatat selama periode data, "
        "bukan prediksi kejadian masa depan atau diagnosis."
    )


main()
