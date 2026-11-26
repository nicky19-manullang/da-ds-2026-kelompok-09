from __future__ import annotations

import io

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from model import (
    LABEL_RISIKO,
    LABEL_TIPE,
    SATUAN,
    fitur_risiko,
    fitur_tipe,
    kategori_risiko,
    kontribusi,
    latih_model_risiko,
    latih_model_tipe,
)
from utils import LABEL_JK, WARNA_TIPE, angka, banner, gaya_dashboard, gaya_grafik, muat_data, versi_data

PREFIKS_DM = ("E10", "E11", "E12", "E13", "E14", "O24")
SUMBER_DASAR = "Data bawaan"
AMBANG_YAKIN = 0.95  # di atas ini grafik probabilitas tipe disembunyikan

# Palet semantik, dipakai konsisten di seluruh halaman:
# merah = menaikkan risiko / di atas ambang, biru = menurunkan risiko / di bawah ambang.
MERAH, BIRU, ABU, ABU_MUDA = "#E4572E", "#2E86AB", "#6C757D", "#CBD1D9"
ZONA_RISIKO = [(0, 25, "#DCEFE6", "Rendah"), (25, 55, "#FFF0C2", "Sedang"), (55, 100, "#F9D8D6", "Tinggi")]
SATUAN_RISIKO = {
    "usia": "tahun", "imt": "kg/m²", "lingkar_pinggang": "cm", "sistolik": "mmHg",
    "diastolik": "mmHg", "ldl": "mg/dL", "hdl": "mg/dL", "trigliserida": "mg/dL",
}
SATUAN_SEMUA = {**SATUAN, **SATUAN_RISIKO}

# Pengaturan unggah CSV
ALIAS_ID = {"id_pasien", "id", "patient_id", "idpasien", "id_patient"}
ALIAS_KOLOM = {  # kolom alternatif -> kolom template yang diisi bila belum ada
    "hba1c": ["hba1c_maks", "hba1c_rata"], "umur": ["usia"],
    "glukosa_puasa": ["glukosa_puasa_maks"], "glukosa_sewaktu": ["glukosa_sewaktu_maks"],
}
KOLOM_PENTING = [
    "usia", "jenis_kelamin", "imt", "lingkar_pinggang", "riwayat_keluarga_dm", "hipertensi",
    "dislipidemia", "riwayat_prediabetes", "merokok", "aktivitas_fisik",
]
PETA_JK = {"LAKI-LAKI": "L", "LAKI LAKI": "L", "PRIA": "L", "MALE": "L",
           "PEREMPUAN": "P", "WANITA": "P", "FEMALE": "P"}


@st.cache_resource(show_spinner="Menyiapkan model risiko DM...")
def _model_risiko_pasien(versi: int, _pasien: pd.DataFrame) -> dict:
    return latih_model_risiko(versi, _pasien)


@st.cache_resource(show_spinner="Menyiapkan model tipe DM...")
def _model_tipe_pasien(versi: int, _pasien: pd.DataFrame) -> dict:
    return latih_model_tipe(versi, _pasien)


def baku(teks: str) -> str:
    """Rapikan ID: '3' atau 'p-00003' menjadi 'P00003'."""
    t = "".join(ch for ch in str(teks) if ch not in " -\t").upper()
    if t.isdigit():
        return "P" + t.zfill(5)
    if t.startswith("P") and t[1:].isdigit():
        return "P" + t[1:].zfill(5)
    return t


def _ada(x) -> bool:
    return pd.notna(x)


def _teks_nilai(kol: str, v) -> str:
    """Nilai fitur pasien dalam teks yang mudah dibaca (angka + satuan, atau Ya/Tidak)."""
    if pd.isna(v):
        return "tidak tercatat"
    if kol in SATUAN_SEMUA:
        return f"{angka(v, 1)} {SATUAN_SEMUA[kol]}"
    return "Ya" if v >= 0.5 else "Tidak"


# ---------------------------------------------------------------------------
# Unggah CSV
# ---------------------------------------------------------------------------
def _norm_kolom(nama) -> str:
    return "_".join(str(nama).strip().lower().replace("-", " ").split())


def baca_upload(file, tipe_kolom: pd.Series, sumber: str) -> tuple[pd.DataFrame | None, str]:
    """Baca satu CSV pasien menjadi DataFrame berkolom template.

    `tipe_kolom` adalah dtypes data bawaan (indeks = nama kolom template). Mengembalikan
    (DataFrame atau None, pesan status).
    """
    mentah = file.getvalue()
    df = None
    for enc in ("utf-8-sig", "latin-1"):
        try:
            teks = mentah.decode(enc)
        except UnicodeDecodeError:
            continue
        for sep in (",", ";"):  # coba koma dulu, lalu titik koma
            try:
                tmp = pd.read_csv(io.StringIO(teks), sep=sep, dtype=str)
            except (pd.errors.ParserError, pd.errors.EmptyDataError, ValueError):
                continue
            if tmp.shape[1] > 1:
                df = tmp
                break
        if df is not None:
            break
    if df is None:
        return None, f"{sumber}: file tidak dapat dibaca sebagai CSV (periksa pemisah koma atau titik koma)."

    df.columns = [_norm_kolom(c) for c in df.columns]
    df = df.loc[:, ~df.columns.duplicated()]
    kol_id = next((c for c in df.columns if c in ALIAS_ID), None)
    if kol_id is None:
        return None, f"{sumber}: tidak ada kolom ID (id_pasien, id, id pasien, atau patient_id)."
    if kol_id != "id_pasien":
        df = df.rename(columns={kol_id: "id_pasien"})

    n_awal = len(df)
    df["id_pasien"] = df["id_pasien"].map(lambda v: baku(v) if pd.notna(v) else "")
    df = df[df["id_pasien"].ne("")]
    n_kosong = n_awal - len(df)
    n_sebelum = len(df)
    df = df.drop_duplicates("id_pasien")
    n_dup = n_sebelum - len(df)
    if df.empty:
        return None, f"{sumber}: tidak ada baris dengan ID yang valid."

    hilang = [c for c in KOLOM_PENTING if c not in df.columns and not any(c in v for v in ALIAS_KOLOM.values())]
    for alias, target in ALIAS_KOLOM.items():
        if alias in df.columns:
            for t in target:
                if t not in df.columns:
                    df[t] = df[alias]

    # Kolom di file yang tidak dikenal template (akan dibuang di bawah).
    dikenal = set(tipe_kolom.index) | set(ALIAS_KOLOM) | ALIAS_ID
    asing = [c for c in df.columns if c not in dikenal]

    for k in tipe_kolom.index:  # kolom template yang belum ada diisi kosong
        if k not in df.columns:
            df[k] = np.nan
    df = df[list(tipe_kolom.index)].copy()

    for k, tipe in tipe_kolom.items():
        if pd.api.types.is_numeric_dtype(tipe):
            df[k] = pd.to_numeric(df[k].astype("string").str.replace(",", ".", regex=False), errors="coerce")
        elif k != "id_pasien":
            df[k] = df[k].astype("string").str.strip()
    df["jenis_kelamin"] = df["jenis_kelamin"].astype("string").str.upper().replace(PETA_JK)
    # Kolom kosong berarti belum diperiksa; model tipe tidak menerima nilai NA pada kolom ini.
    df["autoantibodi_gad"] = df["autoantibodi_gad"].fillna("Tidak diperiksa")
    df["sumber"] = sumber
    df["kolom_kosong"] = df[KOLOM_PENTING].isna().sum(axis=1)

    pesan = f"{sumber}: {len(df)} pasien terbaca."
    if n_kosong:
        pesan += f" {n_kosong} baris tanpa ID dibuang."
    if n_dup:
        pesan += f" {n_dup} ID ganda dibuang (baris pertama dipakai)."
    if hilang:
        pesan += " Kolom tidak ditemukan dan dikosongkan: " + ", ".join(hilang) + "."
    if asing:
        pesan += " Kolom tambahan yang tidak dipakai model: " + ", ".join(asing) + "."
    return df, pesan


def analisis_upload(df: pd.DataFrame, m_risiko: dict, m_tipe: dict) -> pd.DataFrame:
    """Hitung skor risiko, prediksi tipe, dan indikasi otomatis untuk pasien unggahan."""
    if df.empty:
        return df
    df = df.copy()
    kelas = list(m_risiko["pipe"].classes_)
    prob = m_risiko["pipe"].predict_proba(fitur_risiko(df))[:, kelas.index(1)]
    df["skor_risiko"] = prob
    df["kategori_risiko"] = [kategori_risiko(p) for p in prob]
    df["tipe_prediksi"] = m_tipe["pipe"].predict(fitur_tipe(df))

    status = pd.to_numeric(df["status_dm"], errors="coerce")
    kode = df["ada_kode_dm"].astype("string").str.strip().str.casefold().eq("ya").fillna(False)
    num = lambda c: pd.to_numeric(df[c], errors="coerce")  # noqa: E731
    lab = ((num("hba1c_maks") >= 6.5) | (num("glukosa_puasa_maks") >= 126)
           | (num("glukosa_sewaktu_maks") >= 200)).fillna(False)

    # Prioritas naik dari bawah ke atas: label eksplisit mengalahkan kode, kode mengalahkan lab.
    indikasi = pd.Series("Risiko " + df["kategori_risiko"].str.lower() + " - perlu verifikasi", index=df.index)
    indikasi[lab] = "DM dari lab"
    indikasi[kode] = "DM dari kode"
    indikasi[status.eq(0).fillna(False)] = "Non-DM terdata"
    indikasi[status.eq(1).fillna(False)] = "DM terdata"
    df["indikasi"] = indikasi

    dm = indikasi.str.startswith("DM")
    df["status_dm"] = dm.astype(int)
    df["ada_kode_dm"] = np.where(kode, "Ya", "Tidak")
    tipe = df["tipe_dm"].astype("string").fillna("Belum terklasifikasi").astype(object)
    df["tipe_dm"] = np.where(dm, tipe, "Non-DM")
    return df


def _tampilkan_unggahan(hasil: pd.DataFrame):
    """Ringkasan analisis batch: metrik, grafik jumlah per indikasi, tabel, dan unduhan."""
    total = len(hasil)
    n_dm = int(hasil["indikasi"].str.startswith("DM").sum())
    n_verif = int(hasil["indikasi"].str.startswith("Risiko").sum())
    n_tinggi = int(hasil["indikasi"].str.contains("tinggi").sum())
    c = st.columns(4)
    c[0].metric("Pasien terunggah", angka(total))
    c[1].metric("Terindikasi DM", angka(n_dm))
    c[2].metric("Perlu verifikasi", angka(n_verif))
    c[3].metric("Risiko tinggi", angka(n_tinggi))

    dm = hasil["indikasi"].str.startswith("DM")
    tabel = pd.DataFrame({
        "Sumber": hasil["sumber"], "ID pasien": hasil["id_pasien"], "Indikasi otomatis": hasil["indikasi"],
        "Skor risiko (%)": np.where(dm, np.nan, hasil["skor_risiko"] * 100).round(1),
        "Kategori risiko": np.where(dm, "-", hasil["kategori_risiko"]),
        "Prediksi tipe": np.where(dm, hasil["tipe_prediksi"], "-"),
    })
    st.dataframe(tabel, hide_index=True, width="stretch")
    st.download_button("Unduh hasil analisis (CSV)", tabel.to_csv(index=False).encode("utf-8-sig"),
                       file_name="hasil_analisis_unggahan.csv", mime="text/csv")
    st.caption("Skor risiko hanya untuk pasien yang belum terindikasi DM; prediksi tipe hanya untuk yang terindikasi DM. "
               "Pasien unggahan tidak ikut melatih model, jadi skornya bukan hasil hafalan data latih.")


# ---------------------------------------------------------------------------
# Grafik
# ---------------------------------------------------------------------------
def _persen(p: float) -> str:
    """Persen untuk label; nilai sangat kecil ditulis '<0,1%' agar tidak terbaca nol mutlak."""
    v = p * 100
    return "<0,1%" if 0 < v < 0.1 else f"{angka(v, 1)}%"


def _grafik_probabilitas(proba: pd.Series, tercatat: str, tinggi: int):
    """Bar horizontal: perbandingan probabilitas tiga tipe pada skala bersama 0-100%."""
    d = proba.rename_axis("Tipe").reset_index(name="p").sort_values("p", ascending=False)
    top = d.iloc[0]["Tipe"]
    label = [f"{t} (tercatat)" if t == tercatat else t for t in d["Tipe"]]
    fig = go.Figure(go.Bar(
        x=d["p"] * 100, y=label, orientation="h",
        marker_color=[WARNA_TIPE.get(t, ABU) if t == top else ABU_MUDA for t in d["Tipe"]],
        text=[_persen(v) for v in d["p"]], textposition="outside", cliponaxis=False,
        hovertemplate="%{y}: %{x:.2f}%<extra></extra>",
    ))
    # Sumbu dilebihkan sampai 120 agar label di ujung batang 100% tidak terpotong;
    # tick hanya sampai 100% karena probabilitas tidak bisa melebihi itu.
    fig.update_layout(
        title="Probabilitas tiap tipe", showlegend=False, bargap=0.5,
        xaxis={"range": [0, 120], "tickvals": [0, 25, 50, 75, 100], "ticksuffix": "%"},
        yaxis={"autorange": "reversed", "title": None},
    )
    return gaya_grafik(fig, tinggi)


def _grafik_bullet(prob: float):
    """Bullet graph (Few, 2006): satu skor dibandingkan dengan zona kategori."""
    skor = prob * 100
    fig = go.Figure()
    for a, b, warna, nama in ZONA_RISIKO:
        fig.add_shape(type="rect", x0=a, x1=b, y0=0, y1=1, fillcolor=warna, line_width=0, layer="below")
        fig.add_annotation(x=(a + b) / 2, y=1.2, text=nama, showarrow=False, font={"size": 11, "color": "#555"})
    fig.add_shape(type="rect", x0=0, x1=skor, y0=0.32, y1=0.68, fillcolor="#262730", line_width=0)
    fig.add_annotation(x=min(max(skor, 7), 93), y=-0.3, text=f"<b>{angka(skor, 1)}%</b>",
                       showarrow=False, font={"size": 14, "color": "#262730"})
    fig.add_trace(go.Scatter(x=[skor], y=[0.5], mode="markers", marker={"opacity": 0},
                             hovertemplate=f"Skor risiko: {angka(skor, 1)}%<extra></extra>"))
    fig.update_layout(showlegend=False, title="Skor risiko terhadap zona kategori")
    gaya_grafik(fig, 190)
    fig.update_xaxes(range=[0, 100], tickvals=[0, 25, 55, 100], ticksuffix="%", showgrid=False)
    fig.update_yaxes(visible=False, range=[-0.6, 1.45], showgrid=False)
    return fig


def _grafik_kontribusi(kon: pd.Series, X_row: pd.Series, label: dict, positif: str, negatif: str,
                       judul: str, tinggi: int, n: int = 8):
    """Bar divergen: kontribusi bertanda tiap fitur terhadap log-odds, dari garis nol bersama."""
    top = kon.reindex(kon.abs().sort_values(ascending=False).index).head(n)
    d = pd.DataFrame({"kol": top.index, "Kontribusi": top.values})
    d["Fitur"] = [f"{label[k]}: {_teks_nilai(k, X_row[k])}" for k in d["kol"]]
    d["Arah"] = np.where(d["Kontribusi"] >= 0, positif, negatif)
    d["Teks"] = d["Kontribusi"].map(lambda v: f"{v:+.2f}".replace(".", ","))
    d = d.iloc[::-1]  # fitur terbesar tampil di paling atas
    lim = max(float(d["Kontribusi"].abs().max()), 0.1) * 1.35
    fig = px.bar(d, x="Kontribusi", y="Fitur", orientation="h", color="Arah", text="Teks",
                 color_discrete_map={positif: MERAH, negatif: BIRU},
                 category_orders={"Fitur": list(d["Fitur"])}, title=judul)
    fig.update_traces(textposition="outside", cliponaxis=False,
                      hovertemplate="%{y}<br>Kontribusi: %{x:+.2f}<extra></extra>")
    fig.add_vline(x=0, line_color="#262730", line_width=1)
    fig.update_layout(
        showlegend=False, bargap=0.35, yaxis_title=None,
        xaxis={"range": [-lim, lim], "title": f"← {negatif}   |   {positif} →", "zeroline": False},
    )
    return gaya_grafik(fig, tinggi)


def _grafik_tren(visit: pd.DataFrame):
    """Small multiples: satu panel per pemeriksaan, masing-masing dengan ambang diagnostiknya."""
    glu = visit.dropna(subset=["glukosa_darah", "jenis_tes_glukosa"])
    panel = [
        ("Glukosa puasa (mg/dL)", glu[glu["jenis_tes_glukosa"] == "Puasa"], "glukosa_darah", 126, 0),
        ("Glukosa sewaktu (mg/dL)", glu[glu["jenis_tes_glukosa"] == "Sewaktu"], "glukosa_darah", 200, 0),
        ("HbA1c (%)", visit.dropna(subset=["hba1c"]), "hba1c", 6.5, 1),
    ]
    panel = [p for p in panel if not p[1].empty]
    if not panel:
        return None
    fig = make_subplots(rows=len(panel), cols=1, shared_xaxes=True, vertical_spacing=0.14,
                        subplot_titles=[p[0] for p in panel])
    for i, (_, d, kol, ambang, des) in enumerate(panel, start=1):
        d = d.sort_values("tanggal_kunjungan")
        lo, hi = min(d[kol].min(), ambang) * 0.85, max(d[kol].max(), ambang) * 1.15
        fig.add_hrect(y0=ambang, y1=hi, fillcolor="#F9D8D6", opacity=0.45, line_width=0, row=i, col=1)
        fig.add_hline(y=ambang, line_dash="dash", line_color=MERAH, line_width=1, row=i, col=1,
                      annotation_text=f"Ambang ≥ {angka(ambang, des)}", annotation_position="top left",
                      annotation_font={"size": 10, "color": MERAH})
        fig.add_trace(go.Scatter(
            x=d["tanggal_kunjungan"], y=d[kol], mode="lines+markers", showlegend=False,
            line={"color": ABU_MUDA, "width": 1.5},
            marker={"size": 9, "color": np.where(d[kol] >= ambang, MERAH, BIRU), "line": {"color": "#FFFFFF", "width": 1}},
            hovertemplate="%{x|%d %b %Y}<br>%{y:.1f}<extra></extra>",
        ), row=i, col=1)
        fig.update_yaxes(range=[lo, hi], row=i, col=1)
    fig.update_layout(title="Tren pemeriksaan terhadap ambang diagnostik")
    gaya_grafik(fig, 120 + 190 * len(panel))
    fig.update_xaxes(tickformat="%b %Y")
    return fig


# ---------------------------------------------------------------------------
# Bagian halaman
# ---------------------------------------------------------------------------
def _bagian_status(row: pd.Series, visit: pd.DataFrame) -> bool:
    """Tampilkan status DM dan kembalikan True jika pasien DM."""
    st.subheader("1. Status DM")
    kode = sorted({str(k) for k in visit["kode_icd10"].dropna() if str(k).startswith(PREFIKS_DM)})
    ada_kode = bool(kode) or row["ada_kode_dm"] == "Ya"
    kode_teks = ", ".join(kode) or ("Ya (menurut file)" if ada_kode else "-")
    hba1c, puasa, sewaktu = row["hba1c_maks"], row["glukosa_puasa_maks"], row["glukosa_sewaktu_maks"]
    lab_ok = (_ada(hba1c) and hba1c >= 6.5) or (_ada(puasa) and puasa >= 126) or (_ada(sewaktu) and sewaktu >= 200)
    kriteria = pd.DataFrame([
        ("Kode ICD-10 diabetes (E10-E14 atau O24)", kode_teks, "Terpenuhi" if ada_kode else "Tidak"),
        ("HbA1c tertinggi ≥ 6,5%", f"{angka(hba1c, 1)}%" if _ada(hba1c) else "Tidak diperiksa",
         "Terpenuhi" if _ada(hba1c) and hba1c >= 6.5 else "Tidak"),
        ("Glukosa puasa tertinggi ≥ 126 mg/dL", f"{angka(puasa)} mg/dL" if _ada(puasa) else "Tidak diperiksa",
         "Terpenuhi" if _ada(puasa) and puasa >= 126 else "Tidak"),
        ("Glukosa sewaktu tertinggi ≥ 200 mg/dL", f"{angka(sewaktu)} mg/dL" if _ada(sewaktu) else "Tidak diperiksa",
         "Terpenuhi" if _ada(sewaktu) and sewaktu >= 200 else "Tidak"),
    ], columns=["Kriteria", "Nilai pasien", "Hasil"])
    st.dataframe(kriteria, hide_index=True, width="stretch")

    is_dm = row["status_dm"] == 1
    indikasi = str(row.get("indikasi", "")) if _ada(row.get("indikasi", np.nan)) else ""
    if is_dm and ada_kode:
        st.error("Pasien terdeteksi **DM** (terdapat kode diagnosis diabetes pada rekam medis).")
    elif is_dm and lab_ok:
        st.warning("Pasien memenuhi kriteria **laboratorium** DM tetapi belum ada kode diagnosis diabetes. "
                   "Perlu konfirmasi klinis (pengulangan pemeriksaan dan penilaian dokter).")
    elif is_dm:
        st.warning("Status **DM** berasal dari label pada file yang diunggah, tanpa kode diagnosis atau hasil "
                   "laboratorium yang mendukung. Perlu konfirmasi klinis.")
    elif indikasi.startswith("Risiko"):
        st.info(f"Belum ada kode maupun hasil laboratorium DM pada data. Indikasi otomatis: **{indikasi}**.")
    else:
        st.success("Pasien **tidak memenuhi** kriteria DM pada data yang tercatat.")
    return is_dm


def _bagian_tipe(row: pd.Series, model: dict):
    st.subheader("2. Tipe diabetes")
    X = fitur_tipe(row.to_frame().T)
    proba = pd.Series(model["pipe"].predict_proba(X)[0], index=model["kelas"])
    top = proba.idxmax()
    tercatat = row["tipe_dm"]

    c = st.columns(3)
    c[0].metric("Tipe tercatat (ICD-10)", str(tercatat))
    c[1].metric("Prediksi model", top)
    c[2].metric("Keyakinan model", f"{angka(proba.max() * 100)}%")

    if tercatat in model["kelas"]:
        if tercatat == top:
            st.success("Prediksi model sesuai dengan tipe pada kode ICD-10.")
        else:
            st.warning(f"Prediksi model ({top}) berbeda dari tipe tercatat ({tercatat}). "
                       "Layak ditinjau ulang oleh dokter: bisa salah kode atau pola klinis yang tidak khas.")
    elif tercatat == "Tipe lain":
        st.info("Kode ICD-10 menunjukkan DM tipe lain (E12-E14). Model hanya membedakan Tipe 1, Tipe 2, dan "
                "Gestasional, jadi prediksi ini hanya gambaran pola.")
    else:
        st.info("Pasien belum punya kode diagnosis sehingga tipenya belum tercatat. Prediksi model adalah "
                "dugaan awal yang perlu dikonfirmasi dokter.")

    kon = kontribusi(model, X, kelas=top)
    fig_kon = _grafik_kontribusi(kon, X.iloc[0], LABEL_TIPE, f"Mendukung {top}", f"Menjauhkan dari {top}",
                                 f"Alasan prediksi {top} (8 fitur teratas)", 380)
    if proba.max() < AMBANG_YAKIN:  # batang hanya berguna bila tipe lain masih punya peluang berarti
        kiri, kanan = st.columns([1, 1.3])
        kiri.plotly_chart(_grafik_probabilitas(proba, tercatat, 300), width="stretch")
        kanan.plotly_chart(fig_kon, width="stretch")
    else:
        st.info(f"Model sangat yakin ({angka(proba.max() * 100, 1)}%), sehingga grafik probabilitas tidak ditampilkan: "
                "tipe lain hampir tidak punya peluang.")
        st.plotly_chart(fig_kon, width="stretch")
    st.caption("Panjang batang alasan = seberapa jauh fitur menggeser skor tipe tersebut dibanding pasien "
               "rata-rata (skala log-odds, sebelum diubah menjadi probabilitas). Fitur yang kosong diisi median "
               "seluruh pasien sehingga pengaruhnya kecil. Untuk pasien data bawaan, model dilatih dari data yang "
               "sama, jadi keyakinannya cenderung optimistis.")


def _bagian_risiko(row: pd.Series, model: dict):
    st.subheader("2. Skor risiko DM")
    st.caption("Skor ini sengaja tidak memakai hasil gula darah, HbA1c, atau kode diagnosis.")
    X = fitur_risiko(row.to_frame().T)
    kelas = list(model["pipe"].classes_)
    prob = float(model["pipe"].predict_proba(X)[0][kelas.index(1)])
    kat = kategori_risiko(prob)

    kiri, kanan = st.columns([1, 1.3])
    with kiri:
        c = st.columns(2)
        c[0].metric("Skor risiko", f"{angka(prob * 100)}%")
        c[1].metric("Kategori", kat)
        st.plotly_chart(_grafik_bullet(prob), width="stretch")
        st.caption("Zona: Rendah 0-24% · Sedang 25-54% · Tinggi 55-100%. Ambang ini hanya untuk prototipe. "
                   "Skor dari model dengan bobot kelas seimbang, jadi bukan peluang sebenarnya di populasi.")
    with kanan:
        kon = kontribusi(model, X, kelas=1)
        st.plotly_chart(
            _grafik_kontribusi(kon, X.iloc[0], LABEL_RISIKO, "Menaikkan risiko", "Menurunkan risiko",
                               "Faktor yang paling mempengaruhi skor (8 teratas)", 330),
            width="stretch",
        )
        st.caption("Panjang batang = seberapa jauh fitur menggeser skor dibanding pasien rata-rata "
                   "(skala log-odds). Fitur yang kosong diisi median sehingga pengaruhnya kecil.")

    if not _ada(row["hba1c_maks"]):
        st.info("Pasien belum pernah diperiksa HbA1c. Pada risiko sedang atau tinggi, pemeriksaan ini layak disarankan.")
    if kat != "Rendah":
        st.warning("Risiko tidak rendah: pertimbangkan pemeriksaan glukosa puasa atau HbA1c.")


def _bagian_riwayat(visit: pd.DataFrame):
    st.subheader("3. Riwayat kunjungan")
    if visit.empty:
        st.info("Tidak ada riwayat kunjungan. Pasien dari file unggahan hanya memuat data ringkasan.")
        return
    tabel = visit[["tanggal_kunjungan", "jenis_layanan", "kode_icd10", "jenis_tes_glukosa",
                   "glukosa_darah", "hba1c"]].copy()
    tabel["tanggal_kunjungan"] = tabel["tanggal_kunjungan"].dt.strftime("%Y-%m-%d")
    tabel.columns = ["Tanggal", "Layanan", "Kode ICD-10", "Jenis tes", "Glukosa (mg/dL)", "HbA1c (%)"]
    st.dataframe(tabel, hide_index=True, width="stretch")

    fig = _grafik_tren(visit)
    if fig is None:
        st.info("Belum ada hasil glukosa atau HbA1c pada kunjungan pasien ini.")
        return
    st.plotly_chart(fig, width="stretch")
    st.caption("Titik merah = hasil mencapai atau melewati ambang, titik biru = di bawah ambang. "
               "Tiap pemeriksaan dibuat panel terpisah karena ambang dan satuannya berbeda. "
               "Satu titik berarti baru satu kali diperiksa.")


def _bagian_unggah(tipe_kolom: pd.Series, m_risiko: dict, m_tipe: dict) -> list[pd.DataFrame]:
    """Uploader CSV; mengembalikan daftar DataFrame pasien unggahan yang sudah dianalisis."""
    hasil: list[pd.DataFrame] = []
    with st.expander("Unggah CSV pasien (opsional)", expanded=False):
        st.markdown("Satu baris = satu pasien. Hanya `id_pasien` yang wajib; kolom lain yang tidak ada akan "
                    "dikosongkan (tidak ditebak). Pasien unggahan hanya dianalisis, tidak dipakai melatih model.")
        skema = pd.DataFrame([
            ("Wajib", "id_pasien", "P00001 atau 1"),
            ("Faktor risiko", "usia, jenis_kelamin, imt, lingkar_pinggang, riwayat_keluarga_dm, hipertensi, "
                              "dislipidemia, riwayat_prediabetes, merokok, aktivitas_fisik", "L/P, Ya/Tidak, angka"),
            ("Lab ringkasan", "hba1c_maks, glukosa_puasa_maks, glukosa_sewaktu_maks", "angka"),
            ("Label (opsional)", "status_dm, tipe_dm, ada_kode_dm", "1/0, Tipe 1/Tipe 2, Ya/Tidak"),
        ], columns=["Kelompok", "Kolom", "Contoh nilai"])
        st.dataframe(skema, hide_index=True, width="stretch")
        st.caption("Format nilai: jenis_kelamin = L/P · merokok = Aktif/Mantan/Tidak pernah · "
                   "aktivitas_fisik = Rendah/Sedang/Tinggi · kolom Ya/Tidak = Ya atau Tidak.")
        kolom_tpl = [k for k in tipe_kolom.index if k not in ("status", "jenis_kelamin_label")]
        st.download_button("Unduh template kolom (CSV)", (",".join(kolom_tpl) + "\n").encode("utf-8"),
                           file_name="template_pasien.csv", mime="text/csv")
        files = st.file_uploader("File CSV pasien", type="csv", accept_multiple_files=True)
        dipakai: set[str] = {SUMBER_DASAR}
        for f in files or []:
            sumber, n = f.name, 2
            while sumber in dipakai:
                sumber, n = f"{f.name} ({n})", n + 1
            dipakai.add(sumber)
            df, pesan = baca_upload(f, tipe_kolom, sumber)
            if df is None:
                st.error(pesan)
                continue
            (st.warning if any(k in pesan for k in ("dibuang", "tidak ditemukan", "tidak dipakai"))
             else st.success)(pesan)
            try:
                hasil.append(analisis_upload(df, m_risiko, m_tipe))
            except (ValueError, KeyError) as exc:
                st.error(f"{sumber}: gagal dianalisis ({exc}).")
        if hasil:
            _tampilkan_unggahan(pd.concat(hasil, ignore_index=True))
    return hasil


def main():
    gaya_dashboard()
    banner()
    st.title("Deteksi pasien")
    st.caption("Masukkan ID pasien untuk melihat status DM, tipe diabetes, dan alasan di balik hasilnya. "
               "Alat bantu analisis pada data simulasi, bukan diagnosis.")
    try:
        pasien, kunjungan = muat_data(versi_data())
        m_risiko = _model_risiko_pasien(versi_data(), pasien)
        m_tipe = _model_tipe_pasien(versi_data(), pasien)
    except (FileNotFoundError, ValueError, OSError) as exc:
        st.info(f"Data atau model belum siap: {exc}")
        return

    dasar = pasien.copy()
    dasar["sumber"] = SUMBER_DASAR
    unggahan = _bagian_unggah(pasien.dtypes, m_risiko, m_tipe)
    semua = pd.concat([dasar, *unggahan], ignore_index=True, sort=False)
    semua["record_id"] = semua["sumber"] + "::" + semua["id_pasien"]

    contoh_dm = pasien.loc[pasien["status_dm"] == 1, "id_pasien"].iloc[0]
    contoh_non = pasien.loc[pasien["status_dm"] == 0, "id_pasien"].iloc[0]
    kiri, kanan = st.columns(2)
    with kanan:
        teks = st.text_input("Atau ketik ID pasien", placeholder=f"contoh: {contoh_dm} (DM) atau {contoh_non} (Non-DM)")
    with kiri:
        dipilih = st.selectbox("Pilih pasien dari daftar", semua["record_id"].tolist(), index=None,
                               placeholder="Pilih atau cari ID...", format_func=lambda r: r.replace("::", " · "))

    if teks.strip():  # ketikan diutamakan atas pilihan dropdown
        pid = baku(teks)
        cocok = semua[semua["id_pasien"] == pid]
        if cocok.empty:
            st.error(f"ID {pid} tidak ditemukan. Periksa kembali format ID (contoh: P00012).")
            return
        if len(cocok) > 1:
            dipilih = st.selectbox(f"ID {pid} ada di beberapa sumber, pilih satu", cocok["record_id"].tolist(),
                                   format_func=lambda r: r.replace("::", " · "))
        else:
            dipilih = cocok["record_id"].iloc[0]
    if dipilih is None:
        st.info("Pilih pasien dari daftar atau ketik ID. Spasi, tanda minus, dan huruf kecil dirapikan otomatis "
                "(3 menjadi P00003).")
        return

    row = semua[semua["record_id"] == dipilih].iloc[0]
    pid = row["id_pasien"]
    if row["sumber"] == SUMBER_DASAR:
        visit = kunjungan[kunjungan["id_pasien"] == pid].sort_values("tanggal_kunjungan")
    else:
        visit = kunjungan.iloc[0:0]
        st.caption(f"Sumber data: file unggahan **{row['sumber']}**.")

    c = st.columns(4)
    c[0].metric("ID pasien", pid)
    c[1].metric("Jenis kelamin", LABEL_JK.get(str(row["jenis_kelamin"]).upper(), "-"))
    c[2].metric("Usia", f"{angka(row['usia'])} tahun")
    c[3].metric("Jumlah kunjungan", angka(row["jumlah_kunjungan"]))

    n_kosong = row.get("kolom_kosong")
    if pd.notna(n_kosong) and n_kosong > 0:
        st.warning(f"Data pasien ini memiliki {int(n_kosong)} faktor risiko yang kosong. "
                   "Model mengisinya dengan median, jadi skornya kurang pasti.")

    is_dm = _bagian_status(row, visit)
    if is_dm:
        _bagian_tipe(row, m_tipe)
    else:
        _bagian_risiko(row, m_risiko)
    _bagian_riwayat(visit)

    st.caption("Peringatan: data ini simulasi dan model hanya alat bantu analisis. Hasil bukan diagnosis; "
               "penentuan status dan tipe DM tetap oleh dokter.")


main()