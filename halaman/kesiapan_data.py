import plotly.express as px
import pandas as pd
import streamlit as st

from src.dm_analysis.readiness import (
    MODEL_FEATURES,
    event_per_feature,
    missing_data_summary,
    quality_flag_summary,
    target_overlap,
    y1_by_observation_days,
)
from utils import (
    ResearchDataAccessError,
    angka,
    gaya_dashboard,
    gaya_grafik,
    muat_data_penelitian,
    persen,
)

REFERENCE_PATIENTS = 1024
REFERENCE_VISITS = 5258
MISSING_COLUMNS = [
    "umur_pertama",
    "jk",
    "Y1",
    "Y2",
    "ht",
    "chf",
    "ppok",
    "pjk",
    "jumlah_komorbid",
    "hari_kunjungan",
]


def _status_check(label: str, siap: bool, detail: str) -> dict[str, str]:
    return {
        "Pemeriksaan": label,
        "Status": "Siap" if siap else "Perlu perhatian",
        "Catatan": detail,
    }


def main():
    gaya_dashboard()
    st.title("Kesiapan data penelitian Y1/Y2")
    st.caption("Data berasal dari register satu rumah sakit (RSUD Porsea) dan menunjukkan status riwayat yang tercatat.")
    st.caption(
        "Pemeriksaan kelayakan deskriptif dan kesiapan awal pemodelan dari keluaran "
        "Tahap 05. Angka ini menggambarkan status yang tercatat, bukan diagnosis "
        "atau prediksi kejadian masa depan."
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

    n_pasien = len(pasien)
    n_kunjungan = len(kunjungan)
    tanggal_awal = kunjungan["tgl_masuk"].min().date()
    tanggal_akhir = kunjungan["tgl_masuk"].max().date()
    layanan = (
        kunjungan["layanan"]
        .value_counts()
        .reindex(["RJ", "RI"], fill_value=0)
        .rename_axis("Layanan")
        .reset_index(name="Kunjungan")
    )
    layanan["Persentase"] = layanan["Kunjungan"].map(
        lambda value: 100 * value / n_kunjungan if n_kunjungan else 0
    )

    st.subheader("Cakupan data")
    metrik = st.columns(4)
    metrik[0].metric("Pasien unik", angka(n_pasien))
    metrik[1].metric("Kunjungan", angka(n_kunjungan))
    metrik[2].metric("Periode mulai", tanggal_awal.strftime("%d-%m-%Y"))
    metrik[3].metric("Periode akhir", tanggal_akhir.strftime("%d-%m-%Y"))
    st.caption(
        f"Acuan keluaran Tahap 05: {angka(REFERENCE_PATIENTS)} pasien dan "
        f"{angka(REFERENCE_VISITS)} kunjungan."
    )
    layanan["Persentase"] = layanan["Persentase"].map(lambda value: persen(value))
    st.dataframe(layanan, hide_index=True, use_container_width=True)

    st.subheader("Definisi target dan jumlah kejadian")
    st.markdown(
        "- **Y1:** pernah tercatat memiliki ulkus, neuropati, retinopati, "
        "nefropati, atau CKD.\n"
        "- **Y2:** pernah tercatat menjalani layanan rawat inap (`RI`).\n\n"
        "Keduanya adalah **status riwayat yang tercatat selama periode data**, "
        "bukan kejadian baru atau prediksi masa depan."
    )
    target_cols = st.columns(2)
    for column, label in (("Y1", "Riwayat komplikasi (Y1)"), ("Y2", "Riwayat rawat inap (Y2)")):
        jumlah = int(pasien[column].sum())
        proporsi = 100 * jumlah / n_pasien if n_pasien else 0
        target_cols[0 if column == "Y1" else 1].metric(
            label, f"{angka(jumlah)} ({persen(proporsi)})"
        )

    overlap = target_overlap(pasien).rename(
        index={0: "Y1 = 0", 1: "Y1 = 1"},
        columns={0: "Y2 = 0", 1: "Y2 = 1"},
    )
    st.markdown("**Tabulasi silang Y1 × Y2 (jumlah pasien)**")
    st.dataframe(overlap, use_container_width=True)

    st.subheader("Kecukupan sampel untuk skrining awal")
    epv = event_per_feature(pasien)
    epv["Skrining kasar"] = epv["Kejadian per fitur"].map(
        lambda value: "Perlu perhatian (<10)" if value < 10 else "≥10 (skrining)"
    )
    epv["Kejadian per fitur"] = epv["Kejadian per fitur"].map(
        lambda value: angka(value, 1)
    )
    st.dataframe(epv, hide_index=True, use_container_width=True)
    st.caption(
        f"Perhitungan memakai {len(MODEL_FEATURES)} fitur kandidat: umur, jenis kelamin, "
        "HT, CHF, PPOK, dan PJK. Patokan 10 kejadian per fitur hanyalah skrining kasar, "
        "bukan bukti kecukupan sampel atau jaminan performa model. Pilihan fitur dan "
        "validasi tetap harus ditetapkan sebelum pemodelan."
    )

    st.subheader("Potensi bias lama pengamatan")
    observasi = y1_by_observation_days(pasien)
    observasi_terisi = observasi.loc[observasi["pasien"].gt(0)]
    if observasi_terisi.empty:
        st.info("Data hari kunjungan belum cukup untuk menilai pola pencatatan Y1.")
    else:
        grafik = px.bar(
            observasi_terisi,
            x="Hari kunjungan",
            y="persentase",
            text=observasi_terisi.apply(
                lambda row: (
                    f"{angka(row['komplikasi'])}/{angka(row['pasien'])} "
                    f"({persen(row['persentase'])})"
                ),
                axis=1,
            ),
            labels={
                "Hari kunjungan": "Hari kunjungan unik per pasien",
                "persentase": "Pasien dengan Y1 (%)",
            },
        )
        grafik.update_yaxes(range=[0, 100], ticksuffix="%")
        st.plotly_chart(
            gaya_grafik(grafik, height=380), use_container_width=True
        )
        st.dataframe(
            observasi_terisi.rename(
                columns={
                    "Hari kunjungan": "Kelompok hari kunjungan",
                    "pasien": "Pasien",
                    "komplikasi": "Y1 = 1",
                    "persentase": "Y1 (%)",
                }
            ).assign(**{"Y1 (%)": lambda frame: frame["Y1 (%)"].map(persen)}),
            hide_index=True,
            use_container_width=True,
        )
    st.warning(
        "`hari_kunjungan` dapat menjadi proksi banyaknya kesempatan komplikasi tercatat. "
        "Perbedaan Y1 antar-kelompok tidak membuktikan hubungan kausal; jangan jadikan "
        "variabel ini kontrol utama sebelum desain waktu pengamatan ditinjau."
    )

    st.subheader("Keputusan pemodelan awal")
    keputusan = pd.DataFrame(
        [
            {
                "Komponen": "Fitur X kandidat",
                "Keputusan awal": "Umur, jenis kelamin, HT, CHF, PPOK, PJK",
                "Alasan/catatan": "Daftar sementara untuk diskusi tim dan pembimbing.",
            },
            {
                "Komponen": "Umur dan jenis kelamin",
                "Keputusan awal": "Kandidat penyesuaian",
                "Alasan/catatan": "Pertimbangkan pada analisis tersesuaikan; umur kosong perlu ditangani.",
            },
            {
                "Komponen": "jumlah_komorbid",
                "Keputusan awal": "Model alternatif saja",
                "Alasan/catatan": "Turunan HT/CHF/PPOK/PJK; jangan masukkan bersama empat komponennya.",
            },
            {
                "Komponen": "Komponen Y1 dan CKD",
                "Keputusan awal": "Tidak menjadi X untuk Y1",
                "Alasan/catatan": "Komponen tersebut mendefinisikan target Y1.",
            },
            {
                "Komponen": "Layanan RI dan Y1",
                "Keputusan awal": "Tidak menjadi X untuk Y2 pada model awal",
                "Alasan/catatan": "RI mendefinisikan Y2; urutan waktu Y1 terhadap Y2 belum dipastikan.",
            },
            {
                "Komponen": "hari_kunjungan",
                "Keputusan awal": "Tidak menjadi X utama",
                "Alasan/catatan": "Tinjau sebagai indikator lama/intensitas pengamatan dan analisis sensitivitas.",
            },
        ]
    )
    st.dataframe(keputusan, hide_index=True, use_container_width=True)
    st.caption(
        "Ini keputusan awal untuk mencegah kebocoran target, bukan keputusan klinis final. "
        "Catat perubahan yang disetujui di `docs/keputusan.md`."
    )

    st.subheader("Kualitas dan masalah data")
    missing = missing_data_summary(pasien, MISSING_COLUMNS)
    st.markdown("**Kelengkapan variabel pasien yang relevan**")
    st.dataframe(
        missing.assign(
            **{
                "Persen kosong": lambda frame: frame["Persen kosong"].map(
                    lambda value: persen(value) if pd.notna(value) else "-"
                )
            }
        ),
        hide_index=True,
        use_container_width=True,
    )
    quality_flags = quality_flag_summary(kunjungan)
    st.markdown("**Flag kualitas kunjungan**")
    if quality_flags.empty:
        st.info("Kolom flag kualitas tidak tersedia pada tabel kunjungan.")
    else:
        st.dataframe(quality_flags, hide_index=True, use_container_width=True)
        st.caption(
            "Jumlah baris berflag dan jumlah pasien terdampak ditampilkan terpisah; "
            "satu pasien dapat memiliki beberapa baris berflag."
        )

    n_age_missing = int(pasien["umur_pertama"].isna().sum())
    flagged_id_patients = (
        int(
            kunjungan.loc[
                kunjungan["id_pasien_ragu"].astype("string").str.lower().isin(
                    {"true", "1", "1.0", "ya"}
                ),
                "id_pasien",
            ].nunique()
        )
        if "id_pasien_ragu" in kunjungan
        else 0
    )
    duplicate_rows = (
        int(
            kunjungan["kunjungan_ganda_hari"]
            .astype("string")
            .str.lower()
            .isin({"true", "1", "1.0", "ya"})
            .sum()
        )
        if "kunjungan_ganda_hari" in kunjungan
        else 0
    )

    st.subheader("Status kesiapan")
    checks = [
        _status_check(
            "Tabel Tahap 05 dan skema",
            n_pasien > 0 and n_kunjungan > 0,
            "Loader berhasil memvalidasi tabel pasien dan kunjungan.",
        ),
        _status_check(
            "Jumlah pasien dan kunjungan sesuai acuan",
            n_pasien == REFERENCE_PATIENTS and n_kunjungan == REFERENCE_VISITS,
            f"Acuan {angka(REFERENCE_PATIENTS)} pasien dan {angka(REFERENCE_VISITS)} kunjungan; "
            f"terbaca {angka(n_pasien)} dan {angka(n_kunjungan)}.",
        ),
        _status_check(
            "Data umur",
            n_age_missing == 0,
            f"{angka(n_age_missing)} pasien tidak memiliki umur pertama.",
        ),
        _status_check(
            "ID pasien ragu",
            flagged_id_patients == 0,
            f"{angka(flagged_id_patients)} pasien memiliki sedikitnya satu kunjungan "
            "dengan flag ID ragu.",
        ),
        _status_check(
            "Kunjungan ganda pada tanggal sama",
            duplicate_rows == 0,
            f"{angka(duplicate_rows)} baris kunjungan ditandai memiliki tanggal ganda "
            "untuk pasien/layanan.",
        ),
        _status_check(
            "Lama pengamatan",
            False,
            "Proporsi Y1 perlu dibaca bersama kelompok hari kunjungan; model status riwayat "
            "belum memprediksi kejadian mendatang.",
        ),
    ]
    st.dataframe(pd.DataFrame(checks), hide_index=True, use_container_width=True)
    st.caption(
        "Status ini adalah checklist kesiapan teknis dan perhatian analitik. "
        "Persetujuan definisi target, pemilihan fitur final, dan validasi metode tetap "
        "memerlukan keputusan tim/pembimbing."
    )


main()
