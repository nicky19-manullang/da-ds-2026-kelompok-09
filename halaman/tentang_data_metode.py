import streamlit as st

from src.dm_analysis import metode
from utils import ResearchDataAccessError, angka, gaya_dashboard, muat_data_penelitian


def main() -> None:
    gaya_dashboard()
    st.title("Tentang Data dan Metode")
    st.caption(
        "Sumber analisis adalah keluaran lokal Tahap 05 melalui loader penelitian "
        "bersama. Halaman ini hanya menampilkan ringkasan agregat dan ketersediaan kolom."
    )

    try:
        pasien, kunjungan = muat_data_penelitian()
    except ResearchDataAccessError as exc:
        st.error(f"Gagal mengakses data penelitian: {exc}")
        return
    except FileNotFoundError as exc:
        st.info(f"Data penelitian Tahap 05 belum tersedia: {exc}")
        return
    except ValueError as exc:
        st.error(f"Data penelitian belum memenuhi kontrak skema: {exc}")
        return

    coverage = metode.coverage_summary(pasien, kunjungan)
    date_range = (
        f"{coverage['first_date']} – {coverage['last_date']}"
        if coverage["first_date"] and coverage["last_date"]
        else "Tidak tersedia"
    )
    metrics = st.columns(4)
    metrics[0].metric("Pasien", angka(coverage["patients"]))
    metrics[1].metric("Kunjungan", angka(coverage["visits"]))
    metrics[2].metric("Kunjungan RJ", angka(coverage["rj_visits"]))
    metrics[3].metric("Kunjungan RI", angka(coverage["ri_visits"]))
    st.caption(f"Rentang tanggal kunjungan: {date_range}.")

    st.subheader("Sumber dan unit analisis")
    st.markdown(
        """
- Data berasal dari tabel pasien dan kunjungan keluaran Tahap 05; halaman tidak
  memakai data demo atau fallback ketika file penelitian tidak tersedia.
- Tabel pasien berisi satu baris per pasien; tabel kunjungan berisi catatan
  kunjungan. Filter layanan tidak mengubah definisi target pada tabel pasien.
- Loader memvalidasi skema dan relasi ID sebelum halaman memakai data.
"""
    )

    st.subheader("Definisi outcome")
    st.table(
        [
            {"Outcome": target, "Definisi": definition}
            for target, definition in metode.TARGET_DEFINITIONS.items()
        ]
    )
    st.info(
        "Y1 dan Y2 adalah status riwayat yang tercatat selama periode data. "
        "Keduanya bukan kejadian baru, diagnosis, atau prediksi kejadian masa depan."
    )

    st.subheader("Populasi analisis yang disetujui")
    st.markdown(
        """
- **Utama:** satu baris per pasien dengan umur valid menurut pipeline dan sedikitnya
  satu kunjungan rawat jalan (RJ). Pasien dengan umur tidak valid atau tanpa RJ
  tidak masuk kohor utama.
- **Sensitivitas:** pasien dengan umur, jenis kelamin, dan fitur komorbid valid
  tanpa mensyaratkan kunjungan RJ; hasil dilaporkan terpisah dari kohor utama.
- Y1/Y2 tetap dihitung dari seluruh periode data. Status ini tidak menetapkan
  urutan waktu prediktor terhadap outcome.
"""
    )

    st.subheader("Fitur model klasifikasi")
    st.dataframe(
        metode.model_feature_summary(),
        hide_index=True,
        use_container_width=True,
    )
    st.caption(
        "Pada model utama, HT/CHF/PPOK/PJK diambil dari kunjungan RJ. Sensitivitas "
        "menggunakan riwayat komorbiditas seluruh kunjungan. ID pasien, layanan RI, "
        "hari kunjungan, target lain, dan flag pembentuk Y1 tidak digunakan sebagai fitur."
    )

    st.subheader("Rancangan evaluasi model")
    st.markdown(
        """
- Unit pemisahan adalah pasien: satu baris per pasien, dengan holdout terstratifikasi
  75/25 dan seed tetap.
- Tuning parameter memakai validasi silang terstratifikasi pada data train saja;
  holdout tidak digunakan untuk memilih model atau parameter.
- Regresi logistik, Random Forest, dan Extra Trees memakai pembobotan kelas untuk
  membantu menangani ketidakseimbangan outcome. Ambang klasifikasi tetap 0,50.
- Hasil model bersifat eksploratif dan mengklasifikasikan status retrospektif yang
  tercatat, bukan prediksi prospektif. Skor berbobot kelas belum dikalibrasi untuk
  ditafsirkan sebagai probabilitas risiko.
"""
    )

    st.subheader("Ketersediaan variabel opsional")
    st.dataframe(
        metode.optional_column_summary(kunjungan),
        hide_index=True,
        use_container_width=True,
    )
    st.caption(
        "Status menunjukkan keberadaan kolom saja, bukan kelengkapan atau validitas nilainya."
    )

    st.subheader("Validasi yang masih menunggu")
    for decision in metode.UNRESOLVED_DECISIONS:
        st.warning(decision)


main()
