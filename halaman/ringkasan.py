import pandas as pd
import plotly.express as px
import streamlit as st

from utils import WARNA, WARNA_TIPE, URUTAN_TIPE, angka, persen, banner, filter_sidebar, gaya_dashboard, gaya_grafik, muat_data, versi_data


def _share(numerator, denominator):
    return (float(numerator) / denominator * 100) if denominator else 0.0


def ringkas_temuan(p, k):
    p = p.copy()
    k = k.copy()
    status = p.get("status", pd.Series(index=p.index, dtype="object"))
    is_dm = status.eq("DM")
    dm = p.loc[is_dm]
    n = int(p["id_pasien"].nunique()) if "id_pasien" in p else int(p["patient_id"].nunique()) if "patient_id" in p else len(p)
    n_dm = int(is_dm.sum())
    patient_key = "id_pasien" if "id_pasien" in p else "patient_id" if "patient_id" in p else None
    visits_per_patient = len(k) / n if n else 0
    dm_per_tahun = {}
    if patient_key and patient_key in k and "tanggal_kunjungan" in k:
        tmp = k[[patient_key, "tanggal_kunjungan"]].merge(p[[patient_key, "status"]], on=patient_key, how="inner")
        for year in [2023, 2024, 2025]:
            dm_per_tahun[year] = int(tmp[(tmp.tanggal_kunjungan.dt.year == year) & (tmp.status == "DM")][patient_key].nunique())
    growth = _share(dm_per_tahun.get(2025, 0) - dm_per_tahun.get(2023, 0), dm_per_tahun.get(2023, 0)) if dm_per_tahun.get(2023, 0) else 0.0
    age_col = "usia" if "usia" in dm else "umur" if "umur" in dm else None
    imt_col = "kategori_imt" if "kategori_imt" in dm else "imt_kategori" if "imt_kategori" in dm else None
    hba1c_col = next((c for c in ["hba1c", "hba1c_terakhir", "hba1c_rata"] if c in dm), None)
    riwayat_col = next((c for c in ["riwayat_keluarga_dm", "riwayat_keluarga"] if c in p), None)
    tipe_col = next((c for c in ["tipe_dm", "jenis_dm", "dm_type"] if c in dm), None)
    no_hba = int(dm[hba1c_col].isna().sum()) if hba1c_col else len(dm)
    high_hba = int(pd.to_numeric(dm[hba1c_col], errors="coerce").ge(7).sum()) if hba1c_col else 0
    return {
        "n_pasien": n, "n_kunjungan": len(k), "n_dm": n_dm,
        "prev_dm": _share(n_dm, len(p)), "kunjungan_per_pasien": visits_per_patient,
        "dm_per_tahun": dm_per_tahun, "pertumbuhan_dm": growth,
        "dm_usia45": _share(pd.to_numeric(dm[age_col], errors="coerce").ge(45).sum(), n_dm) if age_col else 0,
        "dm_obesitas": _share(dm[imt_col].isin(["Obesitas I", "Obesitas II"]).sum(), n_dm) if imt_col else 0,
        "dm_tanpa_hba1c": _share(no_hba, n_dm), "dm_hba1c_7": _share(high_hba, n_dm),
        "riwayat_kosong": _share(p[riwayat_col].isna().sum(), len(p)) if riwayat_col else 0,
        "tipe_dm": dm[tipe_col].value_counts() if tipe_col else pd.Series(dtype="int64"),
    }


def main():
    gaya_dashboard()
    banner()
    st.title("Ringkasan beban kasus Diabetes Mellitus")
    st.caption("RSUD Porsea, Januari 2023 sampai Desember 2025. Unit analisis adalah pasien unik; kunjungan dihitung terpisah untuk melihat beban layanan.")
    try:
        pasien, kunjungan = muat_data(versi_data())
    except (FileNotFoundError, ValueError, OSError) as exc:
        st.info(f"Data simulasi belum siap: {exc}. Letakkan CSV bersih yang sesuai skema di folder data.")
        return
    p, k = filter_sidebar(pasien, kunjungan)
    s = ringkas_temuan(p, k)
    cols = st.columns(4)
    cols[0].metric("Pasien unik", angka(s["n_pasien"]))
    cols[1].metric("Kunjungan", angka(s["n_kunjungan"]))
    cols[2].metric("Prevalensi DM pada pasien", persen(s["prev_dm"]))
    cols[3].metric("Kunjungan per pasien", angka(s["kunjungan_per_pasien"], 1))

    patient_key = "id_pasien" if "id_pasien" in p else "patient_id"
    visit_key = "id_pasien" if "id_pasien" in k else "patient_id"
    if patient_key in p and visit_key in k:
        annual = k.assign(tahun=k.tanggal_kunjungan.dt.year).merge(p[[patient_key, "status"]], left_on=visit_key, right_on=patient_key, how="inner")
        annual = annual.groupby(["tahun", "status"])[patient_key].nunique().reset_index(name="Pasien unik")
        monthly = k.dropna(subset=["tanggal_kunjungan"]).merge(p[[patient_key, "status"]], left_on=visit_key, right_on=patient_key, how="inner")
        monthly["bulan"] = monthly.tanggal_kunjungan.dt.to_period("M").dt.to_timestamp()
        monthly = monthly.groupby(["bulan", "status"]).size().reset_index(name="Kunjungan")
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Pasien unik per tahun")
            fig = px.bar(annual, x="tahun", y="Pasien unik", color="status", barmode="group", text_auto=True,
                         color_discrete_map=WARNA, labels={"tahun": "Tahun", "status": "Status", "Pasien unik": "Pasien unik"},
                         hover_data={"tahun": False, "status": True, "Pasien unik": ":,.0f"})
            fig.update_traces(textposition="outside", cliponaxis=False,
                              hovertemplate="Tahun: %{x}<br>Status: %{fullData.name}<br>Pasien unik: %{y:,}<extra></extra>")
            fig.update_layout(legend_title_text="Status", yaxis_title="Pasien unik", title="Perbandingan pasien unik",
                              yaxis_range=[0, max(annual["Pasien unik"].max() * 1.18, 1)])
            fig.update_yaxes(rangemode="tozero")
            fig = gaya_grafik(fig, height=380)
            st.plotly_chart(fig, use_container_width=True)
        with c2:
            st.subheader("Tren kunjungan per bulan")
            fig = px.line(monthly, x="bulan", y="Kunjungan", color="status", markers=True,
                          color_discrete_map=WARNA, labels={"bulan": "Bulan", "status": "Status"})
            fig.update_layout(legend_title_text="Status", yaxis_title="Jumlah kunjungan", title="Beban kunjungan bulanan")
            fig.update_traces(line={"width": 2.5}, marker={"size": 6})
            for year in sorted(monthly["bulan"].dt.year.dropna().unique()):
                if year > monthly["bulan"].dt.year.min():
                    fig.add_vline(x=pd.Timestamp(year=int(year), month=1, day=1), line_dash="dash",
                                  line_color="#8A8F98", line_width=1,
                                  annotation_text=str(year), annotation_position="top")
            fig.update_traces(hovertemplate="Bulan: %{x|%B %Y}<br>Status: %{fullData.name}<br>Kunjungan: %{y:,}<extra></extra>")
            fig = gaya_grafik(fig, height=380)
            st.plotly_chart(fig, use_container_width=True)

        st.subheader("Cerita dari data")
        if not monthly.empty:
            monthly_total = monthly.groupby("bulan", as_index=False)["Kunjungan"].sum()
            peak = monthly_total.loc[monthly_total["Kunjungan"].idxmax()]
            month_story = f"Bulan tersibuk pada data terpilih adalah **{peak['bulan']:%B %Y}** dengan **{angka(peak['Kunjungan'])} kunjungan total**."
        else:
            month_story = "Tidak ada kunjungan yang cocok dengan filter aktif."
        dominant = s["tipe_dm"]
        if not dominant.empty:
            dominant_type, dominant_count = dominant.idxmax(), int(dominant.max())
            type_story = f"Tipe yang paling sering tercatat adalah **{dominant_type}** ({angka(dominant_count)} pasien DM)."
        else:
            type_story = "Distribusi tipe DM belum dapat ditampilkan karena kolom tipe belum tersedia."
        st.markdown(
            f"Dari **{angka(s['n_pasien'])} pasien unik**, **{angka(s['n_dm'])}** berstatus DM "
            f"(prevalensi **{persen(s['prev_dm'])}**). Terdapat **{angka(s['n_kunjungan'])} kunjungan**; "
            f"{month_story} "
            f"{type_story}"
        )
    st.subheader("Tipe diabetes pada pasien DM")
    counts = s["tipe_dm"].reindex(URUTAN_TIPE).dropna().rename_axis("Tipe").reset_index(name="Pasien")
    counts = counts.sort_values("Pasien", ascending=True)
    if not counts.empty:
        counts["Label"] = counts.apply(lambda r: f"{angka(r.Pasien)} ({persen(_share(r.Pasien, s['n_dm']), 1)})", axis=1)
        fig = px.bar(
            counts, x="Pasien", y="Tipe", orientation="h", text="Label", color="Tipe",
            color_discrete_map=WARNA_TIPE,
            labels={"Pasien": "Pasien unik", "Tipe": "Tipe DM"},
        )
        fig.update_traces(textposition="outside", cliponaxis=False,
                          hovertemplate="Tipe: %{y}<br>Pasien unik: %{x:,}<br>Proporsi: %{customdata}<extra></extra>",
                          customdata=counts["Label"])
        fig.update_layout(showlegend=False, yaxis_title="", title="Komposisi tipe DM")
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(rangemode="tozero", range=[0, max(counts["Pasien"].max() * 1.28, 1)])
        fig = gaya_grafik(fig, height=340)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Kolom tipe DM belum tersedia pada data pasien.")

    st.subheader("Sorotan masalah pencatatan dan profil")
    cols = st.columns(4)
    cols[0].metric("Pertumbuhan pasien DM 2023–2025", persen(s["pertumbuhan_dm"]))
    cols[1].metric("Pasien DM usia 45+", persen(s["dm_usia45"]))
    cols[2].metric("Pasien DM dengan obesitas", persen(s["dm_obesitas"]))
    cols[3].metric("Pasien DM tanpa HbA1c", persen(s["dm_tanpa_hba1c"]))
    st.caption("Kenaikan pada grafik belum dapat ditafsirkan sebagai kenaikan kasus; periksa kelengkapan pencatatan dan cakupan layanan terlebih dahulu.")


main()
