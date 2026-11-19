from __future__ import annotations

import json
from datetime import datetime
from uuid import uuid4

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils import (
    MANUAL_HISTORY_COLUMNS,
    banner,
    gaya_dashboard,
    gaya_grafik,
    muat_data,
    persen,
    versi_data,
)

try:
    from model import LABEL_RISIKO, kontribusi, fitur_risiko, kategori_risiko, latih_model_risiko
except ImportError:
    LABEL_RISIKO = kontribusi = fitur_risiko = kategori_risiko = latih_model_risiko = None


def _flatten(record: dict) -> dict:
    details = record.get("input_data") or {}
    if isinstance(details, str):
        try:
            details = json.loads(details)
        except (TypeError, json.JSONDecodeError):
            details = {}
    return {**record, **details}


@st.cache_resource(show_spinner="Menyiapkan model risiko dari data simulasi...")
def _model_risiko(versi: int):
    if not latih_model_risiko:
        raise RuntimeError("Modul model.py belum tersedia.")
    pasien, _ = muat_data(versi)
    return latih_model_risiko(versi, pasien)


def _gauge_risiko(probabilitas: float, judul: str = "Skor risiko model"):
    nilai = max(0.0, min(100.0, float(probabilitas) * 100))
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=nilai,
        number={"suffix": "%", "font": {"size": 42, "color": "#262730"}},
        title={"text": judul, "font": {"size": 18, "color": "#262730"}},
        gauge={
            "shape": "angular",
            "axis": {"range": [0, 100], "tickmode": "array", "tickvals": [0, 25, 55, 100],
                     "ticktext": ["0", "25", "55", "100"], "tickfont": {"size": 12}},
            "bar": {"color": "#E4572E", "thickness": 0.28},
            "bgcolor": "white",
            "steps": [
                {"range": [0, 25], "color": "#DCEFE6"},
                {"range": [25, 55], "color": "#FFF0C2"},
                {"range": [55, 100], "color": "#F9D8D6"},
            ],
            "threshold": {"line": {"color": "#262730", "width": 3}, "thickness": 0.85, "value": nilai},
        },
    ))
    fig.update_layout(height=330, margin={"l": 25, "r": 25, "t": 55, "b": 5}, paper_bgcolor="rgba(0,0,0,0)")
    return fig


def _grafik_kontribusi(series: pd.Series, key: str):
    if not isinstance(series, pd.Series) or series.empty:
        st.info("Kontribusi fitur belum tersedia untuk hasil ini.")
        return
    impact = series.rename_axis("kode_fitur").rename("kontribusi").reset_index()
    impact["Faktor"] = impact["kode_fitur"].map(LABEL_RISIKO).fillna(impact["kode_fitur"])
    impact["Arah"] = impact["kontribusi"].map(lambda value: "Menaikkan skor" if value >= 0 else "Menurunkan skor")
    impact["magnitudo"] = impact["kontribusi"].abs()
    impact = impact.nlargest(8, "magnitudo").sort_values("kontribusi")
    fig = px.bar(
        impact, x="kontribusi", y="Faktor", color="Arah", orientation="h",
        color_discrete_map={"Menaikkan skor": "#E4572E", "Menurunkan skor": "#2E86AB"},
        labels={"kontribusi": "Kontribusi relatif terhadap skor", "Faktor": "Faktor"},
    )
    fig.update_layout(
        height=340, margin={"l": 15, "r": 15, "t": 20, "b": 35},
        legend={"orientation": "h", "y": 1.12}, xaxis={"zeroline": True, "zerolinecolor": "#777"},
    )
    fig = gaya_grafik(fig, height=340)
    st.plotly_chart(fig, use_container_width=True, key=key)


def tampilkan_riwayat():
    st.subheader("Riwayat deteksi manual")
    rows = [_flatten(row) for row in st.session_state.get("riwayat_deteksi_manual_lokal", [])]

    if not rows:
        st.info("Belum ada hasil di sesi ini. Isi form dan hitung prediksi untuk membuat riwayat lokal.")
        return

    data = pd.DataFrame(rows)
    if "nama_pasien" not in data:
        data["nama_pasien"] = ""
    data["probabilitas_dm"] = pd.to_numeric(data.get("probabilitas_dm"), errors="coerce")
    st.caption("Riwayat disimpan sementara di sesi browser ini, maksimal 100 hasil terbaru. Data tidak dikirim ke Supabase dan akan hilang saat sesi berakhir.")
    query = st.text_input("Cari nama pasien", key="cari_riwayat_manual").strip().casefold()
    shown = data[data["nama_pasien"].fillna("").astype(str).str.casefold().str.contains(query, regex=False)] if query else data

    results = data.get("hasil_model", pd.Series("", index=data.index)).fillna("").astype(str).str.strip().str.casefold()
    high_risk = data.get("kategori_risiko", pd.Series("", index=data.index)).fillna("").astype(str).str.casefold().str.contains("tinggi", regex=False)
    kpi = st.columns(3)
    kpi[0].metric("Total pemeriksaan", f"{len(data):,}")
    kpi[1].metric("Hasil model: DM", f"{results.eq('dm').sum():,}")
    kpi[2].metric("Kategori risiko tinggi", f"{high_risk.sum():,}")

    st.markdown("**Daftar pemeriksaan**")
    table = shown.copy()
    if "created_at" in table:
        table["created_at"] = pd.to_datetime(table["created_at"], errors="coerce").dt.strftime("%d-%m-%Y %H:%M")
    table["probabilitas_dm"] = table["probabilitas_dm"].apply(lambda v: persen(v * 100) if pd.notna(v) and v <= 1 else persen(v))
    visible = [c for c in ["created_at", "nama_pasien", "usia", "jenis_kelamin", "probabilitas_dm", "kategori_risiko", "hasil_model"] if c in table]
    st.dataframe(table[visible], use_container_width=True, hide_index=True)
    if shown.empty:
        st.info("Tidak ada riwayat yang cocok dengan nama tersebut.")
    else:
        options = shown.index.tolist()
        selected_index = st.selectbox(
            "Pilih pemeriksaan untuk melihat detail",
            options=options,
            format_func=lambda idx: (
                f"{shown.loc[idx].get('nama_pasien', 'Tanpa nama')} — "
                f"{pd.to_datetime(shown.loc[idx].get('created_at'), errors='coerce').strftime('%d-%m-%Y %H:%M') if pd.notna(pd.to_datetime(shown.loc[idx].get('created_at'), errors='coerce')) else 'waktu tidak tersedia'}"
            ),
            key="pilihan_riwayat_manual",
        )
        record = shown.loc[selected_index].to_dict()
        probability = record.get("probabilitas_dm")
        if pd.notna(probability):
            value = float(probability) * 100 if float(probability) <= 1 else float(probability)
            _, gauge_column, _ = st.columns([1, 1.35, 1])
            with gauge_column:
                st.plotly_chart(_gauge_risiko(value / 100, "Skor risiko pada pemeriksaan"), use_container_width=True, key="manual_history_probability_chart")
                st.caption("Zona: Rendah 0–24% · Sedang 25–54% · Tinggi 55–100%.")
        st.write(f"**Kategori risiko:** {record.get('kategori_risiko', '—')}")
        st.write(f"**Hasil model:** {record.get('hasil_model', '—')}")
        st.subheader("Faktor yang paling memengaruhi skor")
        _grafik_kontribusi(record.get("kontribusi"), "manual_history_contribution_chart")
        with st.expander("Data detail pemeriksaan"):
            details = {column: record.get(column) for column in MANUAL_HISTORY_COLUMNS if column in record}
            st.dataframe(pd.DataFrame([details]), use_container_width=True, hide_index=True)

    st.divider()
    st.markdown("**Hapus riwayat**")
    confirm = st.checkbox("Saya memahami bahwa seluruh riwayat lokal di sesi ini akan dihapus.", key="konfirmasi_hapus_riwayat")
    if st.button("Hapus seluruh riwayat", type="secondary", disabled=not confirm, key="hapus_semua_riwayat"):
        st.session_state["riwayat_deteksi_manual_lokal"] = []
        st.success("Riwayat lokal sesi ini berhasil dihapus.")
        st.rerun()


gaya_dashboard()
banner()
st.title("Deteksi Pasien Manual")
st.caption("Form faktor risiko untuk prototipe. Hasil model bukan diagnosis medis.")
st.caption("Mode lokal aktif: input dan riwayat tidak dikirim ke Supabase.")

model_ready = all((kategori_risiko, latih_model_risiko, fitur_risiko))
if not model_ready:
    st.warning("Model risiko belum tersedia. Form prediksi akan aktif setelah modul model terintegrasi.")
else:
    st.caption("Model regresi logistik dilatih dari data simulasi lokal. Skornya hanya untuk demonstrasi alur, bukan penilaian klinis.")

st.info("Form ini sengaja tidak meminta kode diagnosis, glukosa, atau HbA1c sebagai fitur prediksi agar label tidak bocor ke model.")
with st.form("form_deteksi_manual"):
    st.subheader("Data demografi")
    c1, c2, c3 = st.columns(3)
    with c1:
        nama = st.text_input("Nama pasien", max_chars=120)
        usia = st.number_input("Usia (tahun)", min_value=15, max_value=110, value=45)
    with c2:
        jenis_kelamin = st.selectbox("Jenis kelamin", ["Perempuan", "Laki-laki"])
        imt = st.number_input("IMT (kg/m²)", min_value=10.0, max_value=70.0, value=23.0, step=0.1)
    with c3:
        lingkar_pinggang = st.number_input("Lingkar pinggang (cm)", min_value=40.0, max_value=200.0, value=80.0, step=0.5)

    st.subheader("Riwayat kesehatan")
    c1, c2, c3 = st.columns(3)
    with c1:
        riwayat_keluarga_dm = st.selectbox("Riwayat keluarga DM", ["Tidak", "Ya"])
        hipertensi = st.selectbox("Hipertensi", ["Tidak", "Ya"])
    with c2:
        dislipidemia = st.selectbox("Dislipidemia", ["Tidak", "Ya"])
        riwayat_prediabetes = st.selectbox("Riwayat prediabetes", ["Tidak", "Ya"])
    with c3:
        merokok = st.selectbox("Merokok", ["Tidak pernah", "Mantan", "Aktif"])
        aktivitas_fisik = st.selectbox("Aktivitas fisik", ["Rendah", "Sedang", "Tinggi"])

    st.subheader("Tekanan darah dan lipid")
    c1, c2, c3 = st.columns(3)
    with c1:
        sistolik_rata = st.number_input("Sistolik rata-rata (mmHg)", min_value=60.0, max_value=260.0, value=120.0, step=1.0)
        diastolik_rata = st.number_input("Diastolik rata-rata (mmHg)", min_value=30.0, max_value=160.0, value=80.0, step=1.0)
    with c2:
        ldl_rata = st.number_input("LDL rata-rata (mg/dL)", min_value=20.0, max_value=500.0, value=120.0, step=1.0)
        hdl_rata = st.number_input("HDL rata-rata (mg/dL)", min_value=10.0, max_value=150.0, value=45.0, step=1.0)
    with c3:
        trigliserida_rata = st.number_input("Trigliserida rata-rata (mg/dL)", min_value=20.0, max_value=1000.0, value=150.0, step=1.0)
        golongan_darah = st.selectbox("Golongan darah", ["Tidak diketahui", "O", "A", "B", "AB"])

    submitted = st.form_submit_button("Hitung prediksi", type="primary", disabled=not model_ready)

if submitted:
    st.session_state.pop("hasil_deteksi_manual", None)
    if not nama.strip():
        st.error("Nama pasien wajib diisi.")
    else:
        input_data = {
            "nama_pasien": nama.strip(), "usia": usia,
            "jenis_kelamin": "P" if jenis_kelamin == "Perempuan" else "L",
            "imt": imt, "lingkar_pinggang": lingkar_pinggang,
            "riwayat_keluarga_dm": riwayat_keluarga_dm, "hipertensi": hipertensi,
            "dislipidemia": dislipidemia, "riwayat_prediabetes": riwayat_prediabetes,
            "merokok": merokok, "aktivitas_fisik": aktivitas_fisik,
            "sistolik_rata": sistolik_rata, "diastolik_rata": diastolik_rata,
            "ldl_rata": ldl_rata, "hdl_rata": hdl_rata,
            "trigliserida_rata": trigliserida_rata, "golongan_darah": golongan_darah,
        }
        try:
            trained = _model_risiko(versi_data())
            features = fitur_risiko(pd.DataFrame([input_data]))
            probabilities = trained["pipe"].predict_proba(features)[0]
            classes = list(trained["pipe"].classes_)
            positive_index = classes.index(1) if 1 in classes else classes.index(True) if True in classes else len(classes) - 1
            probability = float(probabilities[positive_index])
            category = kategori_risiko(probability)
            result = "DM" if probability >= 0.5 else "Non-DM"
            contribution_data = None
            if kontribusi:
                try:
                    contribution_data = kontribusi(trained, features.iloc[[0]], kelas=1)
                except (TypeError, ValueError, KeyError, AttributeError):
                    contribution_data = None

            st.session_state["hasil_deteksi_manual"] = {
                "input_data": input_data, "probabilitas_dm": probability,
                "kategori_risiko": category, "hasil_model": result,
                "kontribusi": contribution_data,
            }
            item = {
                "id": str(uuid4()), "created_at": datetime.now().astimezone().isoformat(),
                "input_data": input_data, "probabilitas_dm": probability,
                "kategori_risiko": category, "hasil_model": result,
                "kontribusi": contribution_data,
            }
            history = st.session_state.setdefault("riwayat_deteksi_manual_lokal", [])
            history.insert(0, item)
            del history[100:]
            st.success("Prediksi berhasil dihitung dan disimpan sementara di riwayat sesi ini.")
        except Exception as exc:
            st.error(f"Prediksi belum dapat dihitung: {exc}")

hasil = st.session_state.get("hasil_deteksi_manual")
if hasil:
    st.subheader("Hasil prediksi")
    prob = float(hasil["probabilitas_dm"])
    c1, c2, c3 = st.columns(3)
    c1.metric("Probabilitas DM", persen(prob * 100))
    c2.metric("Probabilitas Non-DM", persen((1 - prob) * 100))
    c3.metric("Kategori risiko", str(hasil["kategori_risiko"]))
    st.info(
        f"Pada data simulasi yang digunakan model, input ini memperoleh estimasi risiko **{persen(prob * 100)}** "
        f"dan masuk kategori **{hasil['kategori_risiko']}**. Ini adalah keluaran model prototipe, bukan diagnosis atau keputusan klinis."
    )
    _, gauge_column, _ = st.columns([1, 1.35, 1])
    with gauge_column:
        st.plotly_chart(_gauge_risiko(prob, "Skor risiko Diabetes Mellitus"), use_container_width=True, key="manual_prediction_probability_chart")
        st.caption("Zona: Rendah 0–24% · Sedang 25–54% · Tinggi 55–100%. Ambang ini hanya untuk prototipe.")
    with st.expander("Nilai yang dimasukkan"):
        st.dataframe(pd.DataFrame([hasil["input_data"]]), use_container_width=True, hide_index=True)
    st.subheader("Faktor yang paling memengaruhi skor")
    _grafik_kontribusi(hasil.get("kontribusi"), "manual_prediction_contribution_chart")

st.divider()
tampilkan_riwayat()
