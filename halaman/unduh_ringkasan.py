import streamlit as st

from src.dm_analysis import ekspor as ex
from utils import gaya_dashboard, muat_data_penelitian


def main():
    gaya_dashboard()
    st.title("Unduh ringkasan agregat")
    st.caption(
        "Hanya tabel agregat tanpa ID pasien dan tanpa baris individual. Data berasal "
        "dari register satu rumah sakit (RSUD Porsea) dan menunjukkan status riwayat "
        "yang tercatat, bukan sebab-akibat atau prediksi."
    )

    try:
        pasien, _ = muat_data_penelitian()
    except FileNotFoundError as exc:
        st.info(
            "Data penelitian Tahap 05 belum tersedia sehingga ringkasan belum dapat dibuat. "
            "Jalankan pipeline sampai Tahap 05 terlebih dahulu."
        )
        st.caption(str(exc))
        return
    except ValueError as exc:
        st.error(f"Data penelitian belum memenuhi kontrak skema: {exc}")
        return

    ringkasan = ex.ringkasan_agregat(pasien)
    st.subheader("Pratinjau")
    st.dataframe(ringkasan, hide_index=True, use_container_width=True)
    st.markdown(
        f"- Kolom `pasien` adalah penyebut tiap kelompok; `y1_n`/`y2_n` adalah jumlah pasien "
        "dengan status riwayat yang tercatat.\n"
        f"- Angka kelompok kecil (di bawah {ex.AMBANG_KELOMPOK_KECIL} pasien pada sel mana pun, "
        "termasuk sisanya) ditulis `disamarkan`.\n"
        "- Seluruh tabel memakai semua pasien; tidak ada filter yang mengubah kohort."
    )
    st.warning(
        f"Ambang penyamaran {ex.AMBANG_KELOMPOK_KECIL} bersifat sementara sampai disepakati "
        "dengan RS/pembimbing. Pastikan aturan berbagi data terpenuhi sebelum menyebarkan berkas."
    )
    st.download_button(
        "Unduh ringkasan (CSV)",
        data=ex.ke_csv(ringkasan),
        file_name="ringkasan_agregat.csv",
        mime="text/csv",
    )


main()
