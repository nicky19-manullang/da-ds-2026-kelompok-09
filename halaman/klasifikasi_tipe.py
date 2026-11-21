from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from model import KELAS_TIPE, LABEL_TIPE, SATUAN, latih_model_tipe
from utils import WARNA_TIPE, URUTAN_TIPE, angka, banner, gaya_dashboard, gaya_grafik, muat_data, persen, versi_data


@st.cache_resource(show_spinner="Melatih model klasifikasi tipe DM...")
def _model_tipe(versi: int, _pasien: pd.DataFrame) -> dict:
    return latih_model_tipe(versi, _pasien)


def _ringkas_numerik(s: pd.Series) -> str:
    s = pd.to_numeric(s, errors="coerce").dropna()
    if s.empty:
        return "-"
    q1, med, q3 = s.quantile([0.25, 0.5, 0.75])
    return f"{angka(med, 1)} ({angka(q1, 1)}-{angka(q3, 1)})"


def _ringkas_ya(s: pd.Series, nilai: str) -> str:
    s = s.dropna()
    if s.empty:
        return "-"
    n = int((s.astype(str).str.casefold() == nilai.casefold()).sum())
    return f"{n} ({persen(n / len(s) * 100, 1)})"


def tabel_karakteristik_tipe(dm: pd.DataFrame) -> pd.DataFrame:
    """Karakteristik klinis per tipe DM: median (IQR) untuk numerik, n (%) untuk kategorik."""
    kolom = [k for k in KELAS_TIPE[::-1] if k in set(dm["tipe_dm"])]  # Tipe 2, Tipe 1, Gestasional
    numerik = [("usia", "Usia (tahun)"), ("usia_onset", "Usia saat didiagnosis (tahun)"), ("imt", "IMT (kg/m²)"),
               ("hba1c_rata", "HbA1c rata-rata (%)"), ("glukosa_rata", "Glukosa rata-rata (mg/dL)"),
               ("c_peptide", "C-peptide (ng/mL)")]
    kategorik = [("riwayat_ketoasidosis", "Ya", "Riwayat ketoasidosis"),
                 ("autoantibodi_gad", "Positif", "Autoantibodi GAD positif"),
                 ("riwayat_keluarga_dm", "Ya", "Riwayat keluarga DM"),
                 ("hipertensi", "Ya", "Hipertensi"), ("terapi_insulin", "Ya", "Terapi insulin")]
    baris = [{"Karakteristik": "Jumlah pasien", **{k: str((dm["tipe_dm"] == k).sum()) for k in kolom}}]
    for kol, nama in numerik:
        if kol in dm:
            baris.append({"Karakteristik": f"{nama}, median (IQR)",
                          **{k: _ringkas_numerik(dm.loc[dm["tipe_dm"] == k, kol]) for k in kolom}})
    for kol, nilai, nama in kategorik:
        if kol in dm:
            data = dm[kol].replace("Tidak diperiksa", pd.NA)  # tidak diperiksa bukan negatif
            baris.append({"Karakteristik": f"{nama}, n (%)",
                          **{k: _ringkas_ya(data[dm["tipe_dm"] == k], nilai) for k in kolom}})
    return pd.DataFrame(baris)


def _grafik_sebaran(dm: pd.DataFrame):
    dist = dm["tipe_dm"].value_counts().reindex([t for t in URUTAN_TIPE if t in set(dm["tipe_dm"])]).reset_index()
    dist.columns = ["Tipe", "Jumlah"]
    fig = px.pie(dist, names="Tipe", values="Jumlah", hole=0.45, color="Tipe", color_discrete_map=WARNA_TIPE)
    fig.update_traces(textinfo="label+value+percent", textposition="outside", sort=False)
    fig.update_layout(showlegend=False, annotations=[
        {"text": f"Total<br>{angka(dist['Jumlah'].sum())}", "x": 0.5, "y": 0.5, "showarrow": False, "font": {"size": 16}}])
    return gaya_grafik(fig, 400)


def _grafik_konfusi(cm: pd.DataFrame):
    fig = px.imshow(cm, text_auto=True, color_continuous_scale="Blues", aspect="auto",
                    labels={"x": "Tipe prediksi", "y": "Tipe aktual", "color": "Pasien"})
    fig.update_xaxes(side="bottom")
    return gaya_grafik(fig, 360)


def _grafik_koefisien(koef: pd.Series, kelas: str):
    d = koef.rename(index=LABEL_TIPE).rename("Koefisien").to_frame()
    d = d.reindex(d["Koefisien"].abs().sort_values(ascending=False).index).head(10).iloc[::-1].reset_index()
    d.columns = ["Fitur", "Koefisien"]
    d["Arah"] = d["Koefisien"].map(lambda v: "Mendorong" if v >= 0 else "Menjauhkan")
    fig = px.bar(d, x="Koefisien", y="Fitur", orientation="h", color="Arah",
                 color_discrete_map={"Mendorong": "#E4572E", "Menjauhkan": "#2E86AB"})
    fig.update_layout(title=f"10 fitur paling berpengaruh untuk {kelas}", yaxis_title=None, legend_title=None)
    return gaya_grafik(fig, 420)


def main():
    gaya_dashboard()
    banner()
    st.title("Klasifikasi tipe diabetes")
    st.caption("Apakah tipe DM (Tipe 1, Tipe 2, Gestasional) dapat dikenali dari data klinis rutin RSUD Porsea?")
    try:
        pasien, _ = muat_data(versi_data())
    except (FileNotFoundError, ValueError, OSError) as exc:
        st.info(f"Data simulasi belum siap: {exc}")
        return
    if "tipe_dm" not in pasien:
        st.info("Kolom tipe_dm tidak tersedia pada data.")
        return
    dm = pasien[pasien["status_dm"].astype(str).isin(["1", "1.0"])]

    st.subheader("Sebaran tipe")
    st.plotly_chart(_grafik_sebaran(dm), use_container_width=True)

    st.subheader("Karakteristik tiap tipe")
    st.dataframe(tabel_karakteristik_tipe(dm), hide_index=True, use_container_width=True)
    st.caption("Nilai kosong tidak dihitung. Autoantibodi 'Tidak diperiksa' dikeluarkan dari perhitungan, bukan dianggap negatif.")

    st.subheader("Performa model")
    st.write("Regresi logistik multinomial dengan bobot kelas seimbang. Performa dihitung dari prediksi out-of-fold "
             "pada validasi silang 5 lipatan, sehingga tiap pasien dinilai oleh model yang tidak melihatnya.")
    try:
        model = _model_tipe(versi_data(), pasien)
    except ValueError as exc:
        st.info(str(exc))
        return
    c = st.columns(3)
    c[0].metric("Pasien dalam model", angka(model["n"]))
    c[1].metric("F1 makro", angka(model["f1_makro"], 2))
    c[2].metric("Akurasi seimbang", angka(model["akurasi_seimbang"], 2))
    m = model["metrik"].copy()
    for kol in ["Precision", "Recall", "F1", "AUC"]:
        m[kol] = m[kol].map(lambda v: angka(v, 2))
    st.dataframe(m, hide_index=True, use_container_width=True)
    st.markdown("**Matriks konfusi** (baris = tipe aktual, kolom = tipe prediksi)")
    st.plotly_chart(_grafik_konfusi(model["cm"]), use_container_width=True)
    st.caption("Pola pada data simulasi sengaja ditanam, sehingga performa ini tidak boleh dikutip sebagai klaim klinis.")

    st.subheader("Fitur yang paling berpengaruh")
    kelas = st.selectbox("Pilih tipe DM", model["kelas"], index=model["kelas"].index("Tipe 1"))
    st.plotly_chart(_grafik_koefisien(model["koef"][kelas], kelas), use_container_width=True)
    st.caption("Koefisien dihitung pada fitur terstandar. 'Mendorong' berarti meningkatkan peluang tipe terpilih; "
               "'Menjauhkan' menurunkannya.")
main()