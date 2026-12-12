import pandas as pd
import streamlit as st

from src.dm_analysis import kualitas as kq
from utils import (
    ResearchDataAccessError,
    angka,
    gaya_dashboard,
    muat_data_penelitian,
    persen,
)


def _format_kelengkapan(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.assign(
        **{
            "Persen kosong": frame["Persen kosong"].map(
                lambda value: persen(value) if pd.notna(value) else "-"
            ),
            "Kosong": frame["Kosong"].map(
                lambda value: angka(value) if pd.notna(value) else "-"
            ),
        }
    )


def main():
    gaya_dashboard()
    st.title("Kualitas data penelitian")
    st.caption(
        "Kelengkapan, flag masalah, dan ringkasan alur pembersihan dari keluaran "
        "Tahap 05 yang sama dengan halaman penelitian lain. Data berasal dari register "
        "satu rumah sakit (RSUD Porsea) dan menunjukkan status riwayat yang tercatat."
    )

    try:
        pasien, kunjungan = muat_data_penelitian()
    except ResearchDataAccessError as exc:
        st.error(f"Gagal mengakses data penelitian: {exc}")
        return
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

    st.subheader("Cakupan tabel")
    kolom = st.columns(3)
    kolom[0].metric("Pasien (tabel pasien)", angka(len(pasien)))
    kolom[1].metric("Kunjungan (tabel kunjungan)", angka(len(kunjungan)))
    kolom[2].metric(
        "Pasien tanpa kunjungan", angka(kq.pasien_tanpa_kunjungan(pasien, kunjungan))
    )

    st.subheader("Kelengkapan tabel pasien")
    st.dataframe(
        _format_kelengkapan(kq.kelengkapan_pasien(pasien)),
        hide_index=True,
        use_container_width=True,
    )
    st.caption(
        "Umur yang kosong tidak menyebabkan pasien dikeluarkan dari analisis. "
        "Kolom berstatus “Kolom tidak tersedia” tidak ada pada berkas yang dimuat."
    )

    st.subheader("Kelengkapan tabel kunjungan")
    st.dataframe(
        _format_kelengkapan(kq.kelengkapan_kunjungan(kunjungan)),
        hide_index=True,
        use_container_width=True,
    )
    st.caption(
        "Kolom poli, unit, lama rawat, dan status keluar bersifat opsional; bila tidak "
        "tersedia, fitur yang bergantung padanya tidak ditampilkan."
    )

    st.subheader("Flag masalah data")
    flag_p = kq.flag_pasien(pasien)
    if flag_p.empty:
        st.info("Kolom flag umur tidak tersedia pada tabel pasien.")
    else:
        st.markdown("**Tingkat pasien**")
        st.dataframe(flag_p, hide_index=True, use_container_width=True)
    flag_k = kq.flag_kunjungan(kunjungan)
    st.markdown("**Tingkat kunjungan**")
    if flag_k.empty:
        st.info("Kolom flag kualitas tidak tersedia pada tabel kunjungan.")
    else:
        st.dataframe(flag_k, hide_index=True, use_container_width=True)
        st.caption(
            f"Penyebut: {angka(len(kunjungan))} baris kunjungan. Jumlah baris berflag dan "
            "pasien terdampak dihitung terpisah karena satu pasien dapat memiliki beberapa "
            "baris berflag. Flag adalah penanda untuk ditinjau, bukan baris yang dibuang."
        )

    st.subheader("Ringkasan alur pembersihan")
    st.dataframe(kq.pipeline_ringkasan(), hide_index=True, use_container_width=True)
    st.caption(
        "Ringkasan menjelaskan fungsi tiap tahap pipeline. Berkas antara dan hasil "
        "pipeline bersifat lokal dan tidak dimasukkan ke Git."
    )


main()
