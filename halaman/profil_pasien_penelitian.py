from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from src.dm_analysis.descriptive import (
    filter_visits_by_service,
    patient_category_counts,
    profile_visit_counts,
    visits_per_patient,
)
from utils import (
    ResearchDataAccessError,
    angka,
    gaya_dashboard,
    gaya_grafik,
    muat_data_penelitian,
    persen,
)

AGE_ORDER = ["<40", "40-49", "50-59", "60-69", ">=70", "TIDAK DIKETAHUI"]
AGE_LABELS = {">=70": "≥70", "TIDAK DIKETAHUI": "Tidak diketahui"}


def _format_p(value: float) -> str:
    if pd.isna(value):
        return "—"
    return "<0,001" if value < 0.001 else f"{value:.3f}".replace(".", ",")


def _age_summary(patients: pd.DataFrame) -> dict[str, float | int]:
    ages = pd.to_numeric(patients["umur_pertama"], errors="coerce").dropna()
    if ages.empty:
        return {"n": 0, "median": np.nan, "q1": np.nan, "q3": np.nan, "min": np.nan, "max": np.nan}
    return {
        "n": len(ages), "median": float(ages.median()),
        "q1": float(ages.quantile(.25)), "q3": float(ages.quantile(.75)),
        "min": float(ages.min()), "max": float(ages.max()),
    }


def _profile_table(patients: pd.DataFrame) -> pd.DataFrame:
    """Descriptive profile by recorded Y1/Y2; tests compare distributions across groups."""
    from scipy import stats

    rows: list[dict] = []

    def add_numeric(label: str, column: str) -> None:
        values = pd.to_numeric(patients[column], errors="coerce")
        groups = [values.loc[patients[target].eq(0)].dropna() for target in ("Y1", "Y2")]
        # One comparison per target is emitted by the caller below.
        for target in ("Y1", "Y2"):
            g0 = values.loc[patients[target].eq(0)].dropna()
            g1 = values.loc[patients[target].eq(1)].dropna()
            p = stats.mannwhitneyu(g0, g1, alternative="two-sided").pvalue if len(g0) and len(g1) else np.nan
            rows.append({
                "Variabel": label, "Target": target,
                "Kategori": "Median (IQR)",
                "Tanpa status (n)": f"{g0.median():.1f} ({g0.quantile(.25):.1f}–{g0.quantile(.75):.1f}); n={len(g0)}" if len(g0) else "—",
                "Dengan status (n)": f"{g1.median():.1f} ({g1.quantile(.25):.1f}–{g1.quantile(.75):.1f}); n={len(g1)}" if len(g1) else "—",
                "Nilai p": _format_p(p), "Uji": "Mann–Whitney U",
            })

    def add_categorical(label: str, column: str, labels: dict | None = None) -> None:
        category = patients[column].astype("string").fillna("Tidak diketahui")
        if labels:
            category = category.replace(labels)
        for target in ("Y1", "Y2"):
            table = pd.crosstab(category, patients[target]).reindex(columns=[0, 1], fill_value=0)
            if table.shape[0] > 1 and (table.sum(axis=0) > 0).all():
                chi2, p, _, expected = stats.chi2_contingency(table.to_numpy(), correction=False)
                if table.shape == (2, 2) and (expected < 5).any():
                    p = stats.fisher_exact(table.to_numpy())[1]
                    test = "Fisher exact"
                else:
                    test = "Chi-square"
            else:
                p, test = np.nan, "Tidak dapat diuji"
            total = len(category)
            for level, counts in table.iterrows():
                n0, n1 = int(counts.get(0, 0)), int(counts.get(1, 0))
                rows.append({
                    "Variabel": label, "Target": target, "Kategori": str(level),
                    "Tanpa status (n)": f"{n0} ({100*n0/max(int(patients[target].eq(0).sum()),1):.1f}%)",
                    "Dengan status (n)": f"{n1} ({100*n1/max(int(patients[target].eq(1).sum()),1):.1f}%)",
                    "Nilai p": _format_p(p), "Uji": test,
                })

    add_numeric("Umur saat kunjungan pertama (tahun)", "umur_pertama")
    add_categorical("Jenis kelamin", "jk", {"L": "Laki-laki", "P": "Perempuan"})
    add_categorical("Kelompok umur pertama", "kelompok_umur_pertama", AGE_LABELS)
    return pd.DataFrame(rows)


def _bar_categories(data: pd.DataFrame, title: str, total: int):
    data = data.copy()
    data["persen"] = 100 * data["jumlah_pasien"] / total if total else 0
    data["label"] = data.apply(lambda row: f"{angka(row['jumlah_pasien'])} ({persen(row['persen'])})", axis=1)
    fig = px.bar(data, x="kategori", y="jumlah_pasien", text="label", title=title,
                 labels={"kategori": "Kategori", "jumlah_pasien": "Jumlah pasien"})
    fig.update_traces(textposition="outside", cliponaxis=False)
    return gaya_grafik(fig, height=360)


def _location_chart(visits: pd.DataFrame, column: str) -> None:
    data = profile_visit_counts(visits, column)
    if data is None:
        st.info(f"Kolom `{column}` tidak tersedia pada data Tahap 05.")
        return
    if data.empty:
        st.info("Tidak ada kunjungan pada filter yang dipilih.")
        return
    data = data.copy()
    if len(data) > 5:
        rest = data.iloc[5:]["jumlah_kunjungan"].sum()
        data = pd.concat([data.iloc[:5], pd.DataFrame([{
            "lokasi": "Lainnya", "jumlah_kunjungan": rest,
            "persentase": 100 * rest / max(int(data["jumlah_kunjungan"].sum()), 1),
        }])], ignore_index=True)
    data["label"] = data.apply(lambda row: f"{angka(row['jumlah_kunjungan'])} ({persen(row['persentase'])})", axis=1)
    fig = px.bar(data.sort_values("jumlah_kunjungan"), x="jumlah_kunjungan", y="lokasi",
                 orientation="h", text="label", labels={"lokasi": column.capitalize(), "jumlah_kunjungan": "Jumlah kunjungan"})
    fig.update_traces(textposition="outside", cliponaxis=False)
    st.plotly_chart(gaya_grafik(fig, height=max(340, 48 * len(data))), use_container_width=True)


def main():
    gaya_dashboard()
    st.title("Profil Pasien Penelitian")
    st.caption("Data berasal dari register satu rumah sakit (RSUD Porsea) dan menunjukkan status riwayat yang tercatat.")
    st.caption("Demografi memakai satu baris per pasien; kunjungan dan lokasi memakai baris kunjungan. Y1/Y2 adalah status riwayat tercatat, bukan sebab-akibat.")
    try:
        pasien, kunjungan = muat_data_penelitian()
    except ResearchDataAccessError as exc:
        st.error(f"Gagal mengakses data penelitian: {exc}")
        return
    except FileNotFoundError as exc:
        st.info(f"Data penelitian Tahap 05 belum tersedia: {exc}")
        return
    except ValueError as exc:
        st.error(f"Data penelitian belum memenuhi skema: {exc}")
        return

    years = sorted(kunjungan["tgl_masuk"].dt.year.dropna().unique().tolist())
    genders = sorted(pasien["jk"].dropna().astype(str).unique().tolist())
    age_groups = [x for x in AGE_ORDER if x in set(pasien["kelompok_umur_pertama"].astype(str))]
    services = sorted(kunjungan["layanan"].dropna().unique().tolist())
    year_sel = st.sidebar.multiselect("Tahun kunjungan", years, default=years)
    gender_sel = st.sidebar.multiselect("Jenis kelamin", genders, default=genders,
                                        format_func=lambda x: {"L": "Laki-laki", "P": "Perempuan"}.get(x, x))
    age_sel = st.sidebar.multiselect("Kelompok umur pertama", age_groups, default=age_groups,
                                     format_func=lambda x: AGE_LABELS.get(x, x))
    service_sel = st.sidebar.multiselect("Layanan untuk metrik kunjungan", services, default=services)

    # Demographic cohort follows the same years/gender/age choices as Ringkasan.
    visits_year = kunjungan.loc[kunjungan["tgl_masuk"].dt.year.isin(year_sel)].copy()
    cohort_ids = visits_year["id_pasien"].unique()
    cohort = pasien.loc[pasien["id_pasien"].isin(cohort_ids)
                        & pasien["jk"].isin(gender_sel)
                        & pasien["kelompok_umur_pertama"].isin(age_sel)].copy()
    selected_visits = filter_visits_by_service(visits_year.loc[visits_year["id_pasien"].isin(cohort["id_pasien"])], service_sel)
    st.caption(f"Kohor demografi: {angka(len(cohort))} pasien. Filter tahun memilih pasien yang memiliki kunjungan pada tahun tersebut; filter layanan hanya mengubah metrik kunjungan dan lokasi.")

    st.subheader("Ringkasan umur")
    age = _age_summary(cohort)
    a, b, c = st.columns(3)
    a.metric("Median umur pertama", "—" if pd.isna(age["median"]) else f"{age['median']:.1f} tahun")
    b.metric("IQR (Q1–Q3)", "—" if pd.isna(age["q1"]) else f"{age['q1']:.1f}–{age['q3']:.1f} tahun")
    c.metric("Rentang umur", "—" if pd.isna(age["min"]) else f"{age['min']:.0f}–{age['max']:.0f} tahun")
    st.caption(f"Umur tersedia untuk {angka(age['n'])} dari {angka(len(cohort))} pasien; umur kosong tidak diimputasi.")
    if age["n"]:
        fig = px.histogram(pd.to_numeric(cohort["umur_pertama"], errors="coerce").dropna(), x="umur_pertama", nbins=20,
                           labels={"umur_pertama": "Umur saat kunjungan pertama (tahun)", "count": "Jumlah pasien"}, title="Sebaran umur pasien")
        fig.update_layout(yaxis_title="Jumlah pasien")
        st.plotly_chart(gaya_grafik(fig, height=360), use_container_width=True)

    st.subheader("Karakteristik pasien menurut status Y1 dan Y2")
    if cohort.empty:
        st.info("Tidak ada pasien pada filter yang dipilih.")
    else:
        table = _profile_table(cohort)
        st.dataframe(table, hide_index=True, use_container_width=True)
        st.caption("Numerik ditampilkan sebagai median (IQR) dan dibandingkan dengan Mann–Whitney U. Kategori ditampilkan sebagai n (%) dari kelompok tanpa/dengan status; p-value dari Chi-square atau Fisher exact bila tabel 2×2 memiliki frekuensi harapan kecil.")

    st.subheader("Distribusi demografi")
    c1, c2 = st.columns(2)
    with c1:
        age_counts = patient_category_counts(cohort, "kelompok_umur_pertama", AGE_LABELS, [AGE_LABELS.get(x, x) for x in AGE_ORDER])
        st.plotly_chart(_bar_categories(age_counts, "Pasien menurut kelompok umur pertama", len(cohort)), use_container_width=True)
    with c2:
        gender_counts = patient_category_counts(cohort, "jk", {"L": "Laki-laki", "P": "Perempuan"})
        st.plotly_chart(_bar_categories(gender_counts, "Pasien menurut jenis kelamin", len(cohort)), use_container_width=True)
    cross = pd.crosstab(cohort["kelompok_umur_pertama"].replace(AGE_LABELS), cohort["jk"].replace({"L": "Laki-laki", "P": "Perempuan"}))
    if not cross.empty:
        st.markdown("**Kelompok umur × jenis kelamin (jumlah pasien)**")
        st.dataframe(cross, use_container_width=True)

    st.subheader("Kunjungan per pasien")
    frequency = visits_per_patient(cohort, selected_visits)
    bins = pd.cut(frequency, bins=[-1, 1, 2, 4, 9, np.inf], labels=["1", "2", "3–4", "5–9", "10+"], ordered=True)
    freq_table = bins.value_counts(sort=False).rename_axis("Jumlah hari/kunjungan terpilih").reset_index(name="Jumlah pasien")
    freq_table["Persentase"] = 100 * freq_table["Jumlah pasien"] / len(cohort) if len(cohort) else 0
    freq_table["Jumlah pasien"] = freq_table["Jumlah pasien"].map(angka)
    freq_table["Persentase"] = freq_table["Persentase"].map(persen)
    st.dataframe(freq_table, hide_index=True, use_container_width=True)
    one_visit = int(frequency.eq(1).sum())
    st.metric("Pasien dengan tepat 1 baris kunjungan pada filter layanan", f"{angka(one_visit)} ({persen(100*one_visit/len(cohort) if len(cohort) else 0)})")
    st.caption("Tabel mengelompokkan jumlah baris kunjungan. Pasien dengan beberapa kunjungan pada tanggal yang sama dapat memiliki jumlah baris berbeda dari `hari_kunjungan` (tanggal unik).")

    st.subheader("Poli dan unit")
    st.caption("Distribusi berdasarkan kunjungan terpilih; poli/unit hanya ditafsirkan untuk rawat jalan dan rawat inap sesuai ketersediaan kolom.")
    inpatient = selected_visits.loc[selected_visits["layanan"].eq("RI")]
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Poli — rawat jalan (RJ)**")
        _location_chart(selected_visits.loc[selected_visits["layanan"].eq("RJ")], "poli")
    with c2:
        st.markdown("**Unit — rawat inap (RI)**")
        _location_chart(inpatient, "unit")

    st.subheader("Temuan awal profil pasien")
    findings = []
    if age["n"]:
        findings.append(f"Umur pertama pasien yang tersedia memiliki median {age['median']:.1f} tahun (IQR {age['q1']:.1f}–{age['q3']:.1f}; rentang {age['min']:.0f}–{age['max']:.0f}), berdasarkan {angka(age['n'])} pasien.")
    if len(cohort):
        top_gender = gender_counts.sort_values("jumlah_pasien", ascending=False).iloc[0]
        findings.append(f"Kelompok jenis kelamin terbanyak adalah {top_gender['kategori']} ({angka(top_gender['jumlah_pasien'])}; {persen(100*top_gender['jumlah_pasien']/len(cohort))}).")
        top_age = age_counts.sort_values("jumlah_pasien", ascending=False).iloc[0]
        findings.append(f"Kelompok umur terbanyak adalah {top_age['kategori']} ({angka(top_age['jumlah_pasien'])}; {persen(100*top_age['jumlah_pasien']/len(cohort))}).")
    if not findings:
        st.info("Temuan belum dapat dihitung untuk filter yang dipilih.")
    else:
        for item in findings[:3]:
            st.markdown(f"- {item}")


main()
