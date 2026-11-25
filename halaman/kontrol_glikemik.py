import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils import angka, banner, filter_sidebar, muat_data, persen, versi_data


def ringkas_kontrol(pasien: pd.DataFrame) -> dict:
    dm = pasien[pasien["status"].eq("DM")].copy()
    hba1c_kolom = next((kolom for kolom in ("hba1c_rata", "hba1c") if kolom in dm), None)
    glukosa_kolom = next((kolom for kolom in ("glukosa_rata", "gula_darah") if kolom in dm), None)
    hba1c = pd.to_numeric(dm[hba1c_kolom], errors="coerce") if hba1c_kolom else pd.Series(dtype="float")
    glukosa = pd.to_numeric(dm[glukosa_kolom], errors="coerce") if glukosa_kolom else pd.Series(dtype="float")
    terkendali = hba1c.dropna().le(7)

    hba1c_ada = int(hba1c.notna().sum())
    glukosa_ada = int(glukosa.notna().sum())
    n_dm = len(dm)

    if hba1c_ada:
        status_hba1c = pd.Series(
            ["Terkendali" if nilai <= 7 else "Tidak terkendali" for nilai in hba1c.dropna()],
            name="Status HbA1c",
        )
        distribusi = status_hba1c.value_counts().rename_axis("Status").reset_index(name="Pasien")
    else:
        distribusi = pd.DataFrame(columns=["Status", "Pasien"])

    laboratorium = dm.copy()
    laboratorium["HbA1c"] = hba1c
    laboratorium["Glukosa"] = glukosa
    laboratorium["Status kontrol"] = laboratorium["HbA1c"].map(
        lambda nilai: "Terkendali" if pd.notna(nilai) and nilai <= 7 else ("Tidak terkendali" if pd.notna(nilai) else "Belum diperiksa")
    )
    usia_kolom = next((kolom for kolom in ("kelompok_usia", "kelompok_umur") if kolom in laboratorium), None)
    jenis_kolom = "jenis_kelamin_label" if "jenis_kelamin_label" in laboratorium else "jenis_kelamin"

    karakteristik = laboratorium[
        laboratorium["Status kontrol"].ne("Belum diperiksa")
    ].copy()
    if usia_kolom:
        karakteristik["Kelompok usia"] = karakteristik[usia_kolom].astype("string").fillna("Tidak tercatat")
    karakteristik["Jenis kelamin"] = laboratorium[jenis_kolom].astype("string").fillna("Tidak tercatat") if jenis_kolom in laboratorium else "Tidak tersedia"

    return {
        "n_dm": n_dm,
        "n_hba1c": hba1c_ada,
        "n_glukosa": glukosa_ada,
        "kelengkapan_hba1c": (hba1c_ada / n_dm * 100) if n_dm else 0,
        "kelengkapan_glukosa": (glukosa_ada / n_dm * 100) if n_dm else 0,
        "terkendali": int(terkendali.sum()),
        "tidak_terkendali": int((~terkendali).sum()),
        "hba1c_rata": float(hba1c.dropna().mean()) if hba1c.notna().any() else None,
        "glukosa_rata": float(glukosa.dropna().mean()) if glukosa.notna().any() else None,
        "hba1c_median": float(hba1c.dropna().median()) if hba1c.notna().any() else None,
        "glukosa_median": float(glukosa.dropna().median()) if glukosa.notna().any() else None,
        "hba1c": hba1c.dropna(),
        "glukosa": glukosa.dropna(),
        "hba1c_kolom": hba1c_kolom,
        "glukosa_kolom": glukosa_kolom,
        "laboratorium": laboratorium,
        "karakteristik": karakteristik,
        "distribusi": distribusi,
    }


def filter_status(kolom_kontrol: str = "Status kontrol"):
    pilihan = st.pills(
        "Status kontrol",
        options=["Semua", "Terkendali", "Tidak terkendali", "Belum diperiksa"],
        default="Semua",
        key=f"filter_{kolom_kontrol}",
    )
    return None if pilihan == "Semua" else pilihan


def main():
    banner()
    st.title("Kontrol glikemik pasien Diabetes Mellitus")
    st.caption(
        "Ringkasan deskriptif pemeriksaan HbA1c dan glukosa pada pasien DM. "
        "Ambang 7% digunakan sebagai penanda kontrol untuk eksplorasi, bukan diagnosis klinis."
    )

    try:
        pasien, kunjungan = muat_data(versi_data())
    except (FileNotFoundError, ValueError, OSError) as exc:
        st.info(f"Data simulasi belum siap: {exc}. Letakkan CSV bersih yang sesuai skema di folder data.")
        return

    pasien, _ = filter_sidebar(pasien, kunjungan)
    if "status" not in pasien.columns:
        st.warning("Kolom status DM belum tersedia pada data.")
        return

    ringkasan = ringkas_kontrol(pasien)
    metrik = st.columns(6)
    metrik[0].metric("Pasien DM", angka(ringkasan["n_dm"]))
    metrik[1].metric("Kelengkapan HbA1c", persen(ringkasan["kelengkapan_hba1c"]))
    metrik[2].metric("DM dengan HbA1c", angka(ringkasan["n_hba1c"]))
    metrik[3].metric("Rata-rata HbA1c", f"{ringkasan['hba1c_rata']:.1f}%" if ringkasan["hba1c_rata"] is not None else "-")
    metrik[4].metric("Kelengkapan glukosa", persen(ringkasan["kelengkapan_glukosa"]))
    metrik[5].metric("Rata-rata glukosa", f"{ringkasan['glukosa_rata']:.1f} mg/dL" if ringkasan["glukosa_rata"] is not None else "-")

    st.subheader("Status kontrol berdasarkan HbA1c")
    pilihan_status_ringkasan = filter_status("ringkasan")
    distribusi_lab = ringkasan["laboratorium"]
    if pilihan_status_ringkasan:
        distribusi_lab = distribusi_lab[distribusi_lab["Status kontrol"].eq(pilihan_status_ringkasan)]
    distribusi = ringkasan["distribusi"]
    if pilihan_status_ringkasan:
        distribusi = distribusi[distribusi["Status"].eq(pilihan_status_ringkasan)]
    if distribusi.empty:
        st.info("Data HbA1c belum tersedia pada filter yang dipilih.")
    else:
        total = distribusi["Pasien"].sum()
        distribusi["Proporsi"] = distribusi["Pasien"] / total * 100
        distribusi["Label"] = distribusi.apply(
            lambda baris: f"{angka(baris['Pasien'])} ({persen(baris['Proporsi'])})",
            axis=1,
        )
        fig = px.bar(
            distribusi,
            x="Status",
            y="Pasien",
            text="Label",
            color="Status",
            color_discrete_map={"Terkendali": "#2E86AB", "Tidak terkendali": "#E4572E"},
        )
        fig.update_layout(showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(
            distribusi[["Status", "Pasien", "Proporsi"]].assign(
                Proporsi=lambda data: data["Proporsi"].map(lambda nilai: f"{nilai:.1f}%")
            ),
            hide_index=True,
            use_container_width=True,
        )

    st.subheader("Distribusi hasil pemeriksaan")
    lab = ringkasan["laboratorium"]
    col1, col2 = st.columns(2)
    with col1:
        pilihan_hba1c = st.pills(
            "Filter status HbA1c",
            options=["Semua", "Terkendali", "Tidak terkendali"],
            default="Semua",
            key="filter_histogram_hba1c",
        )
        lab_hba1c = lab if pilihan_hba1c == "Semua" else lab[lab["Status kontrol"].eq(pilihan_hba1c)]
        if lab_hba1c["HbA1c"].dropna().empty:
            st.info("Data HbA1c belum tersedia.")
        else:
            fig = px.histogram(
                lab_hba1c.dropna(subset=["HbA1c"]),
                x="HbA1c",
                nbins=12,
                labels={"HbA1c": "HbA1c (%)"},
            )
            fig.add_vline(x=7, line_dash="dash", line_color="#E4572E", annotation_text="Ambang 7%")
            st.plotly_chart(fig, use_container_width=True)
            median_hba1c = lab_hba1c["HbA1c"].median()
            st.caption(
                f"Median HbA1c pada filter ini {median_hba1c:.1f}%; garis 7% menjadi "
                "pembanding kontrol eksploratif, bukan diagnosis klinis."
            )
    with col2:
        pilihan_glukosa = st.pills(
            "Filter status glukosa",
            options=["Semua", "Terkendali", "Tidak terkendali"],
            default="Semua",
            key="filter_histogram_glukosa",
        )
        lab_glukosa = lab if pilihan_glukosa == "Semua" else lab[lab["Status kontrol"].eq(pilihan_glukosa)]
        if lab_glukosa["Glukosa"].dropna().empty:
            st.info("Data glukosa belum tersedia.")
        else:
            fig = px.histogram(
                lab_glukosa.dropna(subset=["Glukosa"]),
                x="Glukosa",
                nbins=12,
                labels={"Glukosa": "Glukosa rata-rata (mg/dL)"},
                color_discrete_sequence=["#2E86AB"],
            )
            st.plotly_chart(fig, use_container_width=True)
            median_glukosa = lab_glukosa["Glukosa"].median()
            st.caption(
                f"Median glukosa rata-rata pada filter ini {median_glukosa:.1f} mg/dL; "
                "nilai ringkasan ini tidak dapat ditafsirkan sebagai ambang glukosa puasa atau sewaktu."
            )

    st.subheader("Hubungan HbA1c dan glukosa")
    lab_scatter = lab
    if "terapi_insulin" in lab_scatter:
        terapi = lab_scatter["terapi_insulin"].astype("string").str.strip()
        terapi = terapi.mask(terapi.eq(""), pd.NA)
        terapi = terapi.str.casefold().map({"ya": "Ya", "tidak": "Tidak"}).fillna(terapi)
        terapi = terapi.fillna("Tidak tercatat")
        pilihan_terapi = st.pills(
            "Filter terapi insulin",
            options=["Semua"] + sorted(terapi.unique().tolist()),
            default="Semua",
            key="filter_scatter_terapi",
        )
        if pilihan_terapi != "Semua":
            lab_scatter = lab_scatter[terapi.eq(pilihan_terapi)]
    else:
        st.info("Kolom terapi insulin tidak tersedia; filter usia, jenis kelamin, dan periode dari sidebar tetap diterapkan.")

    berpasangan = lab_scatter.dropna(subset=["HbA1c", "Glukosa"])
    if len(berpasangan) < 2:
        st.info("Minimal dua pasien dengan HbA1c dan glukosa diperlukan untuk menampilkan hubungan.")
    else:
        label_hba1c = "HbA1c rata-rata (%)" if ringkasan["hba1c_kolom"] == "hba1c_rata" else "HbA1c (%)"
        label_glukosa = "Glukosa rata-rata (mg/dL)" if ringkasan["glukosa_kolom"] == "glukosa_rata" else "Glukosa (mg/dL)"
        fig = px.scatter(
            berpasangan,
            x="HbA1c",
            y="Glukosa",
            opacity=0.45,
            color_discrete_sequence=["#667085"],
            labels={
                "HbA1c": label_hba1c,
                "Glukosa": label_glukosa,
            },
        )
        fig.update_traces(marker_size=7, marker_line_width=0)
        x = berpasangan["HbA1c"].to_numpy()
        y = berpasangan["Glukosa"].to_numpy()
        if berpasangan["HbA1c"].nunique() > 1:
            x_garis = np.linspace(x.min(), x.max(), 100)
            gradien, intersep = np.polyfit(x, y, 1)
            fig.add_trace(
                go.Scatter(
                    x=x_garis,
                    y=gradien * x_garis + intersep,
                    mode="lines",
                    name="Tren linear",
                    line={"color": "#344054", "width": 2},
                )
            )
            if ringkasan["glukosa_kolom"] == "glukosa_rata":
                fig.add_trace(
                    go.Scatter(
                        x=x_garis,
                        y=28.7 * x_garis - 46.7,
                        mode="lines",
                        name="eAG dari HbA1c",
                        line={"color": "#E4572E", "width": 2, "dash": "dash"},
                    )
                )
        fig.update_layout(
            xaxis_title=label_hba1c,
            yaxis_title=label_glukosa,
            legend_title_text="Garis acuan",
        )
        st.plotly_chart(fig, use_container_width=True)
        korelasi = berpasangan["HbA1c"].corr(berpasangan["Glukosa"])
        st.caption(f"Koefisien korelasi Pearson pada pasien berpasangan: {korelasi:.3f}." if pd.notna(korelasi) else "Koefisien korelasi tidak dapat dihitung.")
        st.caption(
            "Garis tren merangkum arah pola pada data terpilih. Garis eAG memperkirakan "
            "rerata glukosa dari HbA1c (28,7 × HbA1c − 46,7), bukan ambang diagnosis; "
            "pola ini tidak membuktikan hubungan sebab-akibat."
        )

    st.subheader("Status kontrol berdasarkan karakteristik")
    karakteristik = ringkasan["karakteristik"]
    if karakteristik.empty:
        st.info("Data karakteristik dan HbA1c belum cukup untuk analisis.")
    else:
        c1, c2 = st.columns(2)
        with c1:
            pilihan_usia = st.pills(
                "Filter status usia",
                options=["Semua", "Terkendali", "Tidak terkendali"],
                default="Semua",
                key="filter_status_usia",
            )
            karakteristik_usia = (
                karakteristik
                if pilihan_usia == "Semua"
                else karakteristik[karakteristik["Status kontrol"].eq(pilihan_usia)]
            )
            if "Kelompok usia" in karakteristik:
                proporsi_usia = (
                    karakteristik_usia.groupby(["Kelompok usia", "Status kontrol"], dropna=False)
                    .size()
                    .rename("Pasien")
                    .reset_index()
                )
                if proporsi_usia.empty:
                    st.info("Tidak ada data untuk filter status usia.")
                else:
                    proporsi_usia["Proporsi"] = proporsi_usia["Pasien"] / proporsi_usia.groupby("Kelompok usia")["Pasien"].transform("sum") * 100
                    fig = px.bar(
                        proporsi_usia,
                        x="Kelompok usia",
                        y="Proporsi",
                        color="Status kontrol",
                        barmode="stack",
                        labels={"Proporsi": "Proporsi (%)"},
                    )
                    fig.update_layout(yaxis_ticksuffix="%")
                    st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Kolom kelompok usia belum tersedia.")
        with c2:
            pilihan_jk = st.pills(
                "Filter status jenis kelamin",
                options=["Semua", "Terkendali", "Tidak terkendali"],
                default="Semua",
                key="filter_status_jk",
            )
            karakteristik_jk = (
                karakteristik
                if pilihan_jk == "Semua"
                else karakteristik[karakteristik["Status kontrol"].eq(pilihan_jk)]
            )
            if "Jenis kelamin" in karakteristik:
                proporsi_jk = (
                    karakteristik_jk.groupby(["Jenis kelamin", "Status kontrol"], dropna=False)
                    .size()
                    .rename("Pasien")
                    .reset_index()
                )
                if proporsi_jk.empty:
                    st.info("Tidak ada data untuk filter status jenis kelamin.")
                else:
                    proporsi_jk["Proporsi"] = proporsi_jk["Pasien"] / proporsi_jk.groupby("Jenis kelamin")["Pasien"].transform("sum") * 100
                    fig = px.bar(
                        proporsi_jk,
                        x="Jenis kelamin",
                        y="Proporsi",
                        color="Status kontrol",
                        barmode="stack",
                        labels={"Proporsi": "Proporsi (%)"},
                    )
                    fig.update_layout(yaxis_ticksuffix="%")
                    st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Kolom jenis kelamin belum tersedia.")

    st.caption(
        "Interpretasi kontrol glikemik perlu dikonfirmasi oleh penanggung jawab klinis "
        "dan disesuaikan dengan pedoman serta konteks tiap pasien."
    )


main()
