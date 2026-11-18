import pandas as pd
import plotly.express as px
import streamlit as st

from utils import angka, banner, filter_sidebar, muat_data, persen, versi_data


def ringkas_kontrol(pasien: pd.DataFrame) -> dict:
    dm = pasien[pasien["status"].eq("DM")].copy()
    hba1c = pd.to_numeric(dm["hba1c_rata"], errors="coerce") if "hba1c_rata" in dm else pd.Series(dtype="float")
    glukosa = pd.to_numeric(dm["glukosa_rata"], errors="coerce") if "glukosa_rata" in dm else pd.Series(dtype="float")

    terkendali = hba1c.dropna().le(7).sum()
    tidak_terkendali = hba1c.dropna().gt(7).sum()
    hba1c_ada = hba1c.notna().sum()

    if hba1c_ada:
        status_hba1c = pd.Series(
            ["Terkendali" if nilai <= 7 else "Tidak terkendali" for nilai in hba1c.dropna()],
            name="Status HbA1c",
        )
        distribusi = status_hba1c.value_counts().rename_axis("Status").reset_index(name="Pasien")
    else:
        distribusi = pd.DataFrame(columns=["Status", "Pasien"])

    return {
        "n_dm": len(dm),
        "n_hba1c": int(hba1c_ada),
        "n_glukosa": int(glukosa.notna().sum()),
        "terkendali": int(terkendali),
        "tidak_terkendali": int(tidak_terkendali),
        "hba1c_rata": float(hba1c.dropna().mean()) if hba1c.notna().any() else None,
        "glukosa_rata": float(glukosa.dropna().mean()) if glukosa.notna().any() else None,
        "distribusi": distribusi,
    }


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
    metrik = st.columns(4)
    metrik[0].metric("Pasien DM", angka(ringkasan["n_dm"]))
    metrik[1].metric("DM dengan HbA1c", angka(ringkasan["n_hba1c"]))
    metrik[2].metric("Rata-rata HbA1c", f"{ringkasan['hba1c_rata']:.1f}%" if ringkasan["hba1c_rata"] is not None else "-")
    metrik[3].metric("Rata-rata glukosa", f"{ringkasan['glukosa_rata']:.1f} mg/dL" if ringkasan["glukosa_rata"] is not None else "-")

    st.subheader("Status kontrol berdasarkan HbA1c")
    distribusi = ringkasan["distribusi"]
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

    st.caption(
        "Interpretasi kontrol glikemik perlu dikonfirmasi oleh penanggung jawab klinis "
        "dan disesuaikan dengan pedoman serta konteks tiap pasien."
    )


main()
