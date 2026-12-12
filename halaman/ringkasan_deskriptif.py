from __future__ import annotations

import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import streamlit as st

from src.dm_analysis.descriptive import (
    dashboard_summary,
    filter_visits_by_service,
    service_visit_counts,
)
from utils import (
    LABEL_JK,
    ResearchDataAccessError,
    angka,
    gaya_dashboard,
    gaya_grafik,
    muat_data_penelitian,
    persen,
)


_URUTAN_KELOMPOK_UMUR = [
    "<40",
    "40-49",
    "50-59",
    "60-69",
    ">=70",
    "TIDAK DIKETAHUI",
]


def filter_ringkasan(
    pasien: pd.DataFrame,
    kunjungan: pd.DataFrame,
    tahun_terpilih: list[int],
    jk_terpilih: list[str],
    umur_terpilih: list[str],
    layanan_terpilih: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    kunjungan_tahun = kunjungan.loc[
        kunjungan["tgl_masuk"].dt.year.isin(tahun_terpilih)
    ].copy()
    id_pasien_tahun = kunjungan_tahun["id_pasien"].dropna().unique()
    pasien_terpilih = pasien.loc[
        pasien["id_pasien"].isin(id_pasien_tahun)
        & pasien["jk"].isin(jk_terpilih)
        & pasien["kelompok_umur_pertama"].isin(umur_terpilih)
    ].copy()

    id_pasien_terpilih = pasien_terpilih["id_pasien"]
    kunjungan_terpilih = kunjungan_tahun.loc[
        kunjungan_tahun["id_pasien"].isin(id_pasien_terpilih)
    ]
    return pasien_terpilih, filter_visits_by_service(
        kunjungan_terpilih, layanan_terpilih
    )


def hitung_kpi(
    pasien: pd.DataFrame, kunjungan: pd.DataFrame
) -> dict[str, object]:
    summary = dashboard_summary(pasien, kunjungan)
    if pasien.empty:
        hari_per_pasien = pd.Series(dtype="int64")
    else:
        tanggal_unik = (
            kunjungan.assign(_tanggal=kunjungan["tgl_masuk"].dt.normalize())
            .groupby("id_pasien")["_tanggal"]
            .nunique()
        )
        hari_per_pasien = (
            pasien["id_pasien"]
            .map(tanggal_unik)
            .fillna(0)
            .astype("int64")
        )

    pasien_satu_hari = int(hari_per_pasien.eq(1).sum())
    jumlah_pasien = len(pasien)
    jumlah_ri = int(kunjungan["layanan"].eq("RI").sum())
    return {
        **summary,
        "median_hari_kunjungan": (
            float(hari_per_pasien.median()) if not hari_per_pasien.empty else 0.0
        ),
        "pasien_satu_hari": pasien_satu_hari,
        "persentase_pasien_satu_hari": (
            100 * pasien_satu_hari / jumlah_pasien if jumlah_pasien else 0.0
        ),
        "kunjungan_ri": jumlah_ri,
        "proporsi_kunjungan_ri": (
            100 * jumlah_ri / len(kunjungan) if not kunjungan.empty else 0.0
        ),
    }


def rentang_periode(kunjungan: pd.DataFrame) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    if kunjungan.empty:
        return None, None
    tanggal = pd.to_datetime(kunjungan["tgl_masuk"], errors="coerce").dropna()
    if tanggal.empty:
        return None, None
    return tanggal.min(), tanggal.max()


def nilai_agregat_ditampilkan(nilai: int) -> bool:
    return int(nilai) >= 5


def tabel_silang_y1_y2(pasien: pd.DataFrame) -> pd.DataFrame:
    columns = ["kategori", "jumlah_pasien", "persentase"]
    categories = [
        ("Y1 dan Y2", 1, 1),
        ("Y1 saja", 1, 0),
        ("Y2 saja", 0, 1),
        ("Tidak keduanya", 0, 0),
    ]
    total = len(pasien)
    rows = []
    for label, y1, y2 in categories:
        count = int((pasien["Y1"].eq(y1) & pasien["Y2"].eq(y2)).sum())
        visible = nilai_agregat_ditampilkan(count)
        rows.append(
            {
                "kategori": label,
                "jumlah_pasien": angka(count) if visible else "Disembunyikan (n<5)",
                "persentase": (
                    persen(100 * count / total)
                    if visible and total
                    else "Disembunyikan (n<5)"
                ),
            }
        )
    return pd.DataFrame(rows, columns=columns)


def agregasi_target_tahun_pertama(
    pasien: pd.DataFrame, kunjungan: pd.DataFrame
) -> pd.DataFrame:
    columns = ["tahun_pertama", "target", "jumlah", "persentase", "label"]
    if pasien.empty or kunjungan.empty:
        return pd.DataFrame(columns=columns)
    first_year = (
        kunjungan.groupby("id_pasien")["tgl_masuk"]
        .min()
        .dt.year.rename("tahun_pertama")
    )
    cohort = pasien.join(first_year, on="id_pasien").dropna(subset=["tahun_pertama"])
    if cohort.empty:
        return pd.DataFrame(columns=columns)
    cohort["tahun_pertama"] = cohort["tahun_pertama"].astype(int)

    rows = []
    for year, group in cohort.groupby("tahun_pertama", sort=True):
        for target in ("Y1", "Y2"):
            count = int(group[target].sum())
            total = len(group)
            visible = nilai_agregat_ditampilkan(count)
            rows.append(
                {
                    "tahun_pertama": int(year),
                    "target": target,
                    "jumlah": count if visible else None,
                    "persentase": 100 * count / total if visible and total else None,
                    "label": (
                        f"{angka(count)} ({persen(100 * count / total)})"
                        if visible and total
                        else "Disembunyikan (n<5)"
                    ),
                }
            )
    return pd.DataFrame(rows, columns=columns)


def temuan_awal(
    pasien: pd.DataFrame,
    kunjungan_kohor: pd.DataFrame,
    kunjungan_metrik: pd.DataFrame,
) -> list[str]:
    findings = []
    start, end = rentang_periode(kunjungan_kohor)
    if start is not None and end is not None:
        findings.append(
            f"Kohor memuat {angka(len(pasien))} pasien dan "
            f"{angka(len(kunjungan_kohor))} kunjungan pada periode "
            f"{start:%d-%m-%Y} s.d. {end:%d-%m-%Y}."
        )
    else:
        findings.append(
            f"Kohor memuat {angka(len(pasien))} pasien; tanggal kunjungan tersedia belum cukup."
        )

    service_counts = kunjungan_kohor["layanan"].value_counts()
    if not kunjungan_kohor.empty and not service_counts.empty:
        if service_counts.lt(5).any():
            findings.append(
                "Proporsi RJ/RI tidak ditampilkan karena ada kategori layanan dengan n<5."
            )
        else:
            total_visits = len(kunjungan_kohor)
            rj = int(service_counts.get("RJ", 0))
            ri = int(service_counts.get("RI", 0))
            findings.append(
                f"Dari {angka(total_visits)} kunjungan dalam kohor, "
                f"{persen(100 * rj / total_visits)} tercatat sebagai RJ dan "
                f"{persen(100 * ri / total_visits)} sebagai RI."
            )

    if not pasien.empty:
        all_days = (
            kunjungan_kohor.assign(
                _tanggal=kunjungan_kohor["tgl_masuk"].dt.normalize()
            )
            .groupby("id_pasien")["_tanggal"]
            .nunique()
        )
        days_per_patient = pasien["id_pasien"].map(all_days).fillna(0)
        one_day = int(days_per_patient.eq(1).sum())
        if nilai_agregat_ditampilkan(one_day):
            findings.append(
                f"{persen(100 * one_day / len(pasien))} pasien dalam kohor "
                "tercatat berkunjung pada tepat satu hari."
            )
        else:
            findings.append(
                "Proporsi pasien dengan satu hari kunjungan disembunyikan (n<5)."
            )

        for target in ("Y1", "Y2"):
            count = int(pasien[target].sum())
            if nilai_agregat_ditampilkan(count):
                findings.append(
                    f"{persen(100 * count / len(pasien))} pasien memiliki "
                    f"{target} yang tercatat sebagai status riwayat sepanjang periode."
                )
            else:
                findings.append(f"Ringkasan {target} disembunyikan (n<5).")

    if kunjungan_metrik.empty:
        findings.append("Tidak ada kunjungan yang sesuai dengan filter layanan.")
    return findings[:5]


def agregasi_tahunan(
    kunjungan_kohor: pd.DataFrame,
    kunjungan_metrik: pd.DataFrame,
) -> pd.DataFrame:
    columns = ["tahun", "pasien_unik", "jumlah_kunjungan"]
    if kunjungan_kohor.empty:
        return pd.DataFrame(columns=columns)

    cohort = kunjungan_kohor.assign(tahun=kunjungan_kohor["tgl_masuk"].dt.year)
    visits = kunjungan_metrik.assign(tahun=kunjungan_metrik["tgl_masuk"].dt.year)
    patients_per_year = cohort.groupby("tahun")["id_pasien"].nunique()
    visits_per_year = visits.groupby("tahun").size()
    years = patients_per_year.index.union(visits_per_year.index).sort_values()
    result = pd.DataFrame(
        {
            "tahun": years.astype(int),
            "pasien_unik": patients_per_year.reindex(years, fill_value=0).astype(int).values,
            "jumlah_kunjungan": visits_per_year.reindex(years, fill_value=0).astype(int).values,
        }
    )
    return result.reset_index(drop=True)


def agregasi_bulanan(
    kunjungan_kohor: pd.DataFrame,
    kunjungan_metrik: pd.DataFrame,
) -> pd.DataFrame:
    columns = ["bulan", "pasien_unik", "RJ", "RI"]
    if kunjungan_kohor.empty:
        return pd.DataFrame(columns=columns)

    cohort = kunjungan_kohor.assign(
        bulan=kunjungan_kohor["tgl_masuk"].dt.to_period("M").dt.to_timestamp()
    )
    visits = kunjungan_metrik.assign(
        bulan=kunjungan_metrik["tgl_masuk"].dt.to_period("M").dt.to_timestamp()
    )
    months = pd.date_range(cohort["bulan"].min(), cohort["bulan"].max(), freq="MS")
    patient_counts = cohort.groupby("bulan")["id_pasien"].nunique().reindex(months, fill_value=0)
    visit_counts = (
        visits.groupby(["bulan", "layanan"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=months, columns=["RJ", "RI"], fill_value=0)
    )
    return pd.DataFrame(
        {
            "bulan": months,
            "pasien_unik": patient_counts.astype(int).values,
            "RJ": visit_counts["RJ"].astype(int).values,
            "RI": visit_counts["RI"].astype(int).values,
        }
    )


def pola_perubahan_2025(kunjungan: pd.DataFrame) -> bool:
    monthly = agregasi_bulanan(kunjungan, kunjungan)
    year_2025 = monthly.loc[monthly["bulan"].dt.year.eq(2025)].copy()
    if year_2025.empty:
        return False

    totals = year_2025.set_index(year_2025["bulan"].dt.month)["RJ"] + year_2025.set_index(
        year_2025["bulan"].dt.month
    )["RI"]
    required_months = set(range(2, 13))
    if not required_months.issubset(set(totals.index)):
        return False
    visit_pattern = (
        totals.loc[2] <= 100
        and totals.loc[3] <= 60
        and totals.loc[6] <= 100
        and totals.loc[7:12].ge(200).all()
    )
    if not visit_pattern:
        return False

    code_columns = [column for column in kunjungan if column.startswith("icd10_")]
    if not code_columns:
        return False
    codes = (
        kunjungan[code_columns]
        .astype("string")
        .apply(lambda column: column.str.strip().str.upper())
    )
    has_e10 = codes.eq("E10.0").any(axis=1)
    e10_months = (
        kunjungan.loc[has_e10, "tgl_masuk"]
        .dt.to_period("M")
        .astype("string")
    )
    e10_2025 = sorted(month for month in e10_months.unique() if month.startswith("2025-"))
    expected_months = [f"2025-{month:02d}" for month in range(4, 13)]
    return e10_2025 == expected_months


def _gaya_grafik_tema(fig: go.Figure, height: int) -> go.Figure:
    fig = gaya_grafik(fig, height=height)
    if st.get_option("theme.base") == "dark":
        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="#0E1117",
            plot_bgcolor="#0E1117",
            font={"color": "#FAFAFA"},
        )
    return fig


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
    except ResearchDataAccessError as exc:
        st.error(f"Gagal mengakses data penelitian: {exc}")
        return
    except FileNotFoundError as exc:
        st.info(f"Data penelitian Tahap 05 belum tersedia: {exc}")
        return
    except ValueError as exc:
        st.error(f"Data penelitian belum memenuhi kontrak skema: {exc}")
        return

    tahun_opsi = sorted(
        int(tahun)
        for tahun in kunjungan["tgl_masuk"].dt.year.dropna().unique()
    )
    jk_opsi = sorted(pasien["jk"].dropna().unique().tolist())
    umur_tersedia = set(
        pasien["kelompok_umur_pertama"].dropna().astype(str).unique()
    )
    umur_opsi = [
        umur
        for umur in _URUTAN_KELOMPOK_UMUR
        if umur in umur_tersedia
    ] + sorted(umur_tersedia - set(_URUTAN_KELOMPOK_UMUR))
    layanan = sorted(kunjungan["layanan"].dropna().unique().tolist())

    st.sidebar.subheader("Filter ringkasan")
    tahun_terpilih = st.sidebar.multiselect(
        "Tahun kunjungan",
        options=tahun_opsi,
        default=tahun_opsi,
    )
    jk_terpilih = st.sidebar.multiselect(
        "Jenis kelamin",
        options=jk_opsi,
        default=jk_opsi,
        format_func=lambda value: LABEL_JK.get(value, value),
    )
    umur_terpilih = st.sidebar.multiselect(
        "Kelompok usia saat kunjungan pertama",
        options=umur_opsi,
        default=umur_opsi,
        format_func=lambda value: {
            ">=70": "≥70",
            "TIDAK DIKETAHUI": "Tidak diketahui",
        }.get(value, value),
    )
    layanan_terpilih = st.sidebar.multiselect(
        "Layanan untuk metrik kunjungan",
        options=layanan,
        default=layanan,
    )

    pasien_terpilih, kunjungan_terpilih = filter_ringkasan(
        pasien,
        kunjungan,
        tahun_terpilih,
        jk_terpilih,
        umur_terpilih,
        layanan_terpilih,
    )
    id_pasien_terpilih = set(pasien_terpilih["id_pasien"])
    kunjungan_kohor = kunjungan.loc[
        kunjungan["tgl_masuk"].dt.year.isin(tahun_terpilih)
        & kunjungan["id_pasien"].isin(id_pasien_terpilih)
    ].copy()
    st.markdown(
        "**Semantik filter:** tahun memilih kunjungan pada tahun tersebut dan "
        "pasien yang memiliki sedikitnya satu kunjungan pada tahun terpilih. "
        "Jenis kelamin dan kelompok usia menyaring pasien beserta kunjungan "
        "miliknya. Layanan hanya menyaring metrik kunjungan. Y1 dan Y2 tetap "
        "status riwayat sepanjang periode data untuk pasien yang lolos filter "
        "tahun, jenis kelamin, dan usia."
    )

    summary = hitung_kpi(pasien_terpilih, kunjungan_terpilih)
    metrik = st.columns(4)
    metrik[0].metric("Pasien unik", angka(summary["pasien_unik"]))
    metrik[1].metric(
        "Kunjungan (layanan terpilih)", angka(summary["kunjungan"])
    )
    metrik[2].metric(
        "Y1 — status riwayat yang tercatat",
        (
            f"{angka(summary['Y1']['jumlah'])} "
            f"({persen(summary['Y1']['persentase'])})"
            if nilai_agregat_ditampilkan(summary["Y1"]["jumlah"])
            else "Disembunyikan (n<5)"
        ),
    )
    metrik[3].metric(
        "Y2 — status riwayat yang tercatat",
        (
            f"{angka(summary['Y2']['jumlah'])} "
            f"({persen(summary['Y2']['persentase'])})"
            if nilai_agregat_ditampilkan(summary["Y2"]["jumlah"])
            else "Disembunyikan (n<5)"
        ),
    )
    metrik_lanjutan = st.columns(3)
    metrik_lanjutan[0].metric(
        "Median hari kunjungan per pasien",
        f"{angka(summary['median_hari_kunjungan'], 1)} hari",
        delta=f"n={angka(summary['pasien_unik'])} pasien",
    )
    metrik_lanjutan[1].metric(
        "Pasien yang hanya datang 1 hari",
        (
            persen(summary["persentase_pasien_satu_hari"])
            if nilai_agregat_ditampilkan(summary["pasien_satu_hari"])
            else "Disembunyikan (n<5)"
        ),
        delta=(
            f"{angka(summary['pasien_satu_hari'])} pasien"
            if nilai_agregat_ditampilkan(summary["pasien_satu_hari"])
            else None
        ),
    )
    metrik_lanjutan[2].metric(
        "Proporsi kunjungan RI",
        (
            persen(summary["proporsi_kunjungan_ri"])
            if nilai_agregat_ditampilkan(summary["kunjungan_ri"])
            else "Disembunyikan (n<5)"
        ),
        delta=(
            f"{angka(summary['kunjungan_ri'])} dari "
            f"{angka(summary['kunjungan'])} kunjungan"
            if nilai_agregat_ditampilkan(summary["kunjungan_ri"])
            else None
        ),
    )

    awal, akhir = rentang_periode(kunjungan)
    if awal is None or akhir is None:
        periode = "tanggal tidak tersedia"
    else:
        periode = f"{awal:%d-%m-%Y} s.d. {akhir:%d-%m-%Y}"
    jumlah_rj_semua = int(kunjungan["layanan"].eq("RJ").sum())
    jumlah_ri_semua = int(kunjungan["layanan"].eq("RI").sum())
    st.markdown(
        f"**Cakupan seluruh data:** {periode} · "
        f"RJ {angka(jumlah_rj_semua)} kunjungan · "
        f"RI {angka(jumlah_ri_semua)} kunjungan. "
        "Persentase Y1/Y2 menggunakan pasien unik yang lolos filter sebagai penyebut."
    )
    st.info(
        "Pasien yang lebih sering datang memiliki lebih banyak kesempatan "
        "untuk memiliki komplikasi atau rawat inap yang tercatat (bias lama pengamatan)."
    )

    if pasien_terpilih.empty:
        st.info("Tidak ada pasien yang sesuai dengan filter yang dipilih.")
        return

    tahunan = agregasi_tahunan(kunjungan_kohor, kunjungan_terpilih)
    st.subheader("Tren tahunan: pasien unik dan kunjungan")
    if tahunan.empty:
        st.info("Tidak ada data tahunan untuk filter yang dipilih.")
    else:
        st.caption(
            f"Unit analisis: pasien unik dan kunjungan "
            f"(n={angka(len(pasien_terpilih))} pasien; "
            f"{angka(len(kunjungan_terpilih))} kunjungan terpilih). "
            "Jumlah pasien per tahun tidak dipengaruhi filter layanan. "
            "Nilai agregat dengan n<5 disembunyikan."
        )
        fig_tahunan = go.Figure()
        fig_tahunan.add_bar(
            x=tahunan["tahun"],
            y=[
                value if nilai_agregat_ditampilkan(value) else None
                for value in tahunan["pasien_unik"]
            ],
            name="Pasien unik (pasien)",
            text=[
                angka(value) if nilai_agregat_ditampilkan(value) else ""
                for value in tahunan["pasien_unik"]
            ],
            textposition="outside",
            marker_color="#7A5195",
            hovertemplate="Tahun %{x}<br>Pasien unik: %{y:,}<extra></extra>",
        )
        fig_tahunan.add_bar(
            x=tahunan["tahun"],
            y=[
                value if nilai_agregat_ditampilkan(value) else None
                for value in tahunan["jumlah_kunjungan"]
            ],
            name="Kunjungan (kunjungan)",
            text=[
                angka(value) if nilai_agregat_ditampilkan(value) else ""
                for value in tahunan["jumlah_kunjungan"]
            ],
            textposition="outside",
            marker_color="#2E86AB",
            hovertemplate="Tahun %{x}<br>Kunjungan: %{y:,}<extra></extra>",
        )
        fig_tahunan.update_layout(
            barmode="group",
            title="Pasien unik (pasien) dan kunjungan (kunjungan) per tahun",
            xaxis_title="Tahun",
            yaxis_title="Jumlah",
            yaxis={"rangemode": "tozero"},
            legend_title_text="Unit analisis",
        )
        st.plotly_chart(
            _gaya_grafik_tema(fig_tahunan, height=400),
            use_container_width=True,
        )

    tren = agregasi_bulanan(kunjungan_kohor, kunjungan_terpilih)
    st.subheader("Tren kunjungan per bulan")
    if tren.empty:
        st.info("Tidak ada kunjungan untuk layanan yang dipilih.")
    else:
        st.caption(
            f"Unit analisis: kunjungan RJ/RI (n={angka(len(kunjungan_terpilih))} "
            f"kunjungan terpilih) dan pasien unik per bulan "
            f"(n={angka(len(pasien_terpilih))} pasien dalam kohor). "
            "Garis pasien unik menggunakan semua layanan; filter layanan hanya "
            "mengubah jumlah kunjungan RJ/RI. Nilai bulanan dengan n<5 "
            "disembunyikan."
        )
        fig_bulanan = go.Figure()
        for service, color in (("RJ", "#E4572E"), ("RI", "#2E86AB")):
            if service in layanan_terpilih:
                fig_bulanan.add_scatter(
                    x=tren["bulan"],
                    y=[
                        value if nilai_agregat_ditampilkan(value) else None
                        for value in tren[service]
                    ],
                    mode="lines+markers",
                    name=f"Kunjungan {service} (kunjungan)",
                    line={"color": color, "width": 2.5},
                    hovertemplate=(
                        "%{x|%B %Y}<br>"
                        f"Kunjungan {service}: "
                        "%{y:,}<extra></extra>"
                    ),
                )
        fig_bulanan.add_scatter(
            x=tren["bulan"],
            y=[
                value if nilai_agregat_ditampilkan(value) else None
                for value in tren["pasien_unik"]
            ],
            mode="lines+markers",
            name="Pasien unik (pasien)",
            line={"color": "#7A5195", "width": 2.5, "dash": "dot"},
            hovertemplate="%{x|%B %Y}<br>Pasien unik: %{y:,}<extra></extra>",
        )
        for year in sorted(tren["bulan"].dt.year.unique())[1:]:
            fig_bulanan.add_vline(
                x=pd.Timestamp(year=int(year), month=1, day=1),
                line_dash="dash",
                line_color="#7B8794",
                opacity=0.7,
            )
        fig_bulanan.update_layout(
            title="Tren bulanan: kunjungan dan pasien unik",
            xaxis_title="Bulan",
            yaxis_title="Jumlah",
            yaxis={"rangemode": "tozero"},
            legend_title_text="Unit analisis",
        )
        st.plotly_chart(
            _gaya_grafik_tema(fig_bulanan, height=400),
            use_container_width=True,
        )
        if pola_perubahan_2025(kunjungan_kohor):
            st.warning(
                "Pola jumlah kunjungan pada 2025 berubah; kemungkinan terkait "
                "perubahan pencatatan (perlu konfirmasi RS). Perubahan jumlah "
                "kunjungan tidak menunjukkan perubahan insidensi DM."
            )

    st.subheader("Kunjungan Rawat Jalan (RJ) dan Rawat Inap (RI)")
    distribusi_layanan = service_visit_counts(kunjungan_kohor)
    if distribusi_layanan.empty:
        st.info("Tidak ada kunjungan untuk filter yang dipilih.")
    elif distribusi_layanan["jumlah_kunjungan"].lt(5).any():
        st.info(
            "Distribusi layanan disembunyikan karena setidaknya satu kategori "
            "memiliki n<5."
        )
    else:
        st.caption(
            f"Unit analisis grafik: kunjungan (n={angka(len(kunjungan_kohor))}). "
            f"Persentase menggunakan seluruh kunjungan pada kohor ini "
            f"(RJ + RI = n={angka(len(kunjungan_kohor))}); filter layanan tidak "
            "diterapkan agar kedua layanan tetap dapat dibandingkan."
        )
        distribusi_layanan["persentase"] = (
            100
            * distribusi_layanan["jumlah_kunjungan"]
            / len(kunjungan_kohor)
        )
        distribusi_layanan["label"] = distribusi_layanan.apply(
            lambda row: (
                f"{angka(row['jumlah_kunjungan'])} "
                f"({persen(row['persentase'])})"
            ),
            axis=1,
        )
        fig = px.bar(
            distribusi_layanan,
            x="layanan",
            y="jumlah_kunjungan",
            text="label",
            labels={"layanan": "Layanan", "jumlah_kunjungan": "Kunjungan"},
            color="layanan",
            color_discrete_map={"RJ": "#E4572E", "RI": "#2E86AB"},
            custom_data=["persentase"],
        )
        fig.update_traces(
            hovertemplate=(
                "Layanan %{x}<br>Kunjungan: %{y:,}"
                "<br>Proporsi: %{customdata[0]:.1f}%<extra></extra>"
            )
        )
        fig.update_layout(
            title="Jumlah dan proporsi kunjungan RJ vs RI",
            xaxis_title="Layanan",
            yaxis_title="Kunjungan (kunjungan)",
            showlegend=False,
        )
        st.plotly_chart(
            _gaya_grafik_tema(fig, height=340),
            use_container_width=True,
        )
        st.caption(
            "Jumlah kunjungan RI berbeda dari jumlah pasien yang pernah RI "
            "(Y2): satu pasien dapat memiliki lebih dari satu kunjungan RI."
        )

    st.subheader("Ringkasan status riwayat Y1 dan Y2")
    st.caption(
        "Unit analisis: pasien (n="
        f"{angka(len(pasien_terpilih))}). Y1 dan Y2 merupakan status riwayat "
        "yang tercatat sepanjang periode data, bukan insidensi."
    )
    silang = tabel_silang_y1_y2(pasien_terpilih)
    st.dataframe(silang, hide_index=True, use_container_width=True)

    target_tahun = agregasi_target_tahun_pertama(
        pasien_terpilih,
        kunjungan,
    )
    st.subheader("Y1 dan Y2 menurut tahun kunjungan pertama")
    st.caption(
        "Unit analisis: pasien; persentase dihitung dalam setiap kelompok "
        "tahun kunjungan pertama. Nilai target dengan n<5 disembunyikan. "
        "Status Y1/Y2 tetap mencakup catatan sepanjang periode data."
    )
    plot_target = target_tahun.dropna(subset=["persentase"])
    if plot_target.empty:
        st.info("Tidak ada kelompok tahun dengan nilai target yang dapat ditampilkan.")
    else:
        fig_target = px.bar(
            plot_target,
            x="tahun_pertama",
            y="persentase",
            color="target",
            barmode="group",
            text="label",
            custom_data=["jumlah"],
            color_discrete_map={"Y1": "#E4572E", "Y2": "#7A5195"},
            labels={
                "tahun_pertama": "Tahun kunjungan pertama",
                "persentase": "Pasien (%)",
                "target": "Status riwayat",
            },
        )
        fig_target.update_traces(
            hovertemplate=(
                "Tahun pertama %{x}<br>Status %{fullData.name}"
                "<br>Pasien: %{customdata[0]:.0f}"
                "<br>Proporsi dalam kelompok: %{y:.1f}%<extra></extra>"
            )
        )
        fig_target.update_layout(
            title="Pasien (%) dengan status riwayat Y1/Y2 menurut tahun pertama",
            xaxis_title="Tahun kunjungan pertama (tahun)",
            yaxis_title="Pasien (%)",
            yaxis={"rangemode": "tozero"},
            legend_title_text="Status riwayat",
        )
        st.plotly_chart(
            _gaya_grafik_tema(fig_target, height=400),
            use_container_width=True,
        )

    st.subheader("Temuan awal dari data terpilih")
    for finding in temuan_awal(
        pasien_terpilih,
        kunjungan_kohor,
        kunjungan_terpilih,
    ):
        st.markdown(f"- {finding}")

    with st.expander("Catatan keterbatasan"):
        st.markdown(
            "- Data berasal dari register satu rumah sakit; hasil tidak otomatis "
            "dapat digeneralisasi ke populasi lain.\n"
            "- Data tidak mencakup pasien non-DM dan tidak menyediakan data "
            "laboratorium.\n"
            "- Y1 dan Y2 menunjukkan riwayat yang pernah tercatat, bukan "
            "insidensi atau hubungan sebab-akibat.\n"
            "- Kelengkapan dan pola pencatatan diagnosis dapat berbeda antar "
            "layanan maupun periode.\n"
            "- Pemetaan diagnosis masih ditinjau; pola yang terlihat perlu "
            "dikonfirmasi sebelum ditafsirkan sebagai perubahan klinis."
        )


if __name__ == "__main__":
    main()
