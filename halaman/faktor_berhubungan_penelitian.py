import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.dm_analysis import faktor as fk
from utils import (
    ResearchDataAccessError,
    angka,
    gaya_dashboard,
    gaya_grafik,
    muat_data_penelitian,
    persen,
)

BIRU = "#2E86AB"
ABU = "#8C8C8C"
OUTCOME = {"Y1": "Status riwayat komplikasi (Y1)", "Y2": "Status riwayat rawat inap (Y2)"}
@st.cache_data(show_spinner="Menghitung analisis faktor...")
def _hitung(pasien, kunjungan):
    return fk.jalankan_analisis(pasien, kunjungan)


def _p(nilai):
    if pd.isna(nilai):
        return "-"
    return "< 0,001" if nilai < 0.001 else angka(nilai, 3)


def _or(o, lo, hi):
    if pd.isna(o):
        return "-"
    return f"{angka(o, 2)} ({angka(lo, 2)}-{angka(hi, 2)})"


def _grafik(fig, height):
    gaya_grafik(fig, height=height)
    try:
        st.plotly_chart(fig, width="stretch")
    except TypeError:  # Streamlit versi lama
        st.plotly_chart(fig, use_container_width=True)


def _tabel(df):
    try:
        st.dataframe(df, hide_index=True, width="stretch")
    except TypeError:  # Streamlit versi lama
        st.dataframe(df, hide_index=True, use_container_width=True)


def _peringatan_model(reg_model):
    status = reg_model["status"].iloc[0]
    if reg_model["or_"].isna().all():
        st.warning(f"Model tidak dapat dihitung pada data ini: {status}.")
    elif status != "ok":
        st.info(f"Catatan model: {status}.")


def _tabel_tampil(t):
    baris = []
    for r in t.itertuples():
        kecil = bool(r.sel_kecil)
        if r.n < fk.AMBANG_KELOMPOK_KECIL:
            n_txt, kasus_txt = f"< {fk.AMBANG_KELOMPOK_KECIL}", "disembunyikan"
        elif kecil:
            n_txt, kasus_txt = angka(r.n), "kelompok kecil (disembunyikan)"
        elif r.kategori.startswith("Per +10"):
            n_txt, kasus_txt = angka(r.n), f"{angka(r.kasus)} dari {angka(r.n)}"
        else:
            n_txt, kasus_txt = angka(r.n), f"{angka(r.kasus)} dari {angka(r.n)} ({persen(r.persen_kasus)})"
        if kecil:
            kasar = adj = "-"
        elif r.referensi:
            kasar = adj = "1,00 (referensi)"
        else:
            kasar = _or(r.or_kasar, r.kasar_low, r.kasar_high) + (" †" if r.koreksi_sel_nol else "")
            adj = _or(r.or_adj, r.adj_low, r.adj_high)
        baris.append({
            "Faktor": r.faktor, "Kategori": r.kategori, "Kasus dari n (%)": kasus_txt,
            "OR kasar (95% CI)": kasar, "OR disesuaikan (95% CI)": adj,
            "p bivariat": "-" if kecil else _p(r.p_bivariat),
            "p OR kasar": "-" if kecil else _p(r.p_kasar),
            "p M1 (disesuaikan)": "-" if kecil else _p(r.p_adj),
            "Uji bivariat": r.uji,
        })
    df = pd.DataFrame(baris)
    ulang = df["Faktor"].eq(df["Faktor"].shift())
    df.loc[ulang, ["Faktor", "p bivariat", "Uji bivariat"]] = ""
    return df


def _forest(df, judul):
    df = df.copy()
    urut = {v: i for i, v in enumerate(fk.FAKTOR_MODEL)}
    df = df.assign(_u=df["variabel"].map(urut)).sort_values("_u")
    warna = np.where((df["ci_low"] > 1) | (df["ci_high"] < 1), BIRU, ABU)
    fig = go.Figure()
    fig.add_vline(x=1, line_dash="dash", line_color="#999999")
    fig.add_trace(go.Scatter(
        x=df["or_"], y=df["label"], mode="markers", marker={"size": 10, "color": list(warna), "symbol": "square"},
        error_x={"type": "data", "symmetric": False, "array": (df["ci_high"] - df["or_"]).tolist(),
                 "arrayminus": (df["or_"] - df["ci_low"]).tolist(), "color": "#666666", "thickness": 1.5},
        customdata=np.stack([df["ci_low"], df["ci_high"], df["p_value"]], axis=-1),
        hovertemplate="%{y}<br>OR %{x:.2f} (95% CI %{customdata[0]:.2f}-%{customdata[1]:.2f})"
                      "<br>p = %{customdata[2]:.3f}<extra></extra>",
        showlegend=False))
    fig.update_yaxes(autorange="reversed", title=None)
    fig.update_xaxes(type="log", title="Odds ratio (skala log; garis putus-putus = 1)",
                     tickvals=[0.25, 0.5, 1, 2, 4, 8], ticktext=["0,25", "0,5", "1", "2", "4", "8"])
    fig.update_layout(title=judul)
    return fig


def main():
    gaya_dashboard()
    st.title("Faktor yang Berhubungan")
    st.caption(
        "Hubungan faktor pasien dengan status riwayat komplikasi (Y1) dan status riwayat rawat inap (Y2) "
        "yang tercatat pada register satu rumah sakit. Hasil menunjukkan asosiasi, bukan sebab-akibat "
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
    try:
        hasil = _hitung(pasien, kunjungan)
    except ValueError as exc:
        st.error(f"Analisis faktor tidak dapat dijalankan: {exc}")
        return

    r = hasil.ringkasan
    c1, c2, c3 = st.columns(3)
    c1.metric("Pasien pada tabel penelitian", angka(r["n_pasien"]))
    c2.metric("Dianalisis (punya rawat jalan)", angka(r["n_utama"]))
    c3.metric("Kasus Y1 / Y2 (dianalisis)", f"{angka(r['kasus_utama']['Y1'])} / {angka(r['kasus_utama']['Y2'])}")
    st.caption(
        f"{angka(r['n_umur_dikeluarkan'])} pasien dikeluarkan dari analisis karena umur tidak wajar "
        f"({angka(r['n_umur_tidak_wajar'])}) atau umur pertama kosong ({angka(r['n_umur_kosong'])}); "
        "tidak ada nilai yang diisi. "
        f"{angka(r['n_tanpa_rj'])} pasien tanpa kunjungan rawat jalan tidak masuk kohor utama "
        "sesuai keputusan di `docs/keputusan.md`. "
        "Halaman ini tidak memiliki filter tahun atau "
        "layanan: Y1 dan Y2 selalu dihitung dari seluruh riwayat pasien."
    )

    tab_tabel, tab_forest, tab_batas = st.tabs(
        ["Tabel faktor", "Forest plot", "Keterbatasan"]
    )

    with tab_tabel:
        y = st.radio("Hasil", ["Y1", "Y2"], format_func=OUTCOME.get, horizontal=True, key="tabel_y")
        m1 = hasil.regresi[(hasil.regresi["outcome"] == y) & (hasil.regresi["populasi"] == fk.POP_UTAMA)
                           & (hasil.regresi["model"] == "M1 utama")]
        _peringatan_model(m1)
        _tabel(_tabel_tampil(hasil.tabel[(y, fk.POP_UTAMA)]))
        st.caption(
            f"n = {angka(m1['n'].iloc[0])}, kasus = {angka(m1['kasus'].iloc[0])}. "
            "OR disesuaikan berasal dari satu model regresi logistik yang memuat jenis kelamin, umur "
            "(per +10 tahun), HT, CHF, PPOK, dan PJK. Kelompok umur ditampilkan sebagai OR kasar terhadap "
            "kelompok termuda dan tidak masuk model. p bivariat memakai chi-square/Fisher untuk kategori "
            "dan Mann-Whitney untuk umur; p OR kasar dan p M1 masing-masing merujuk pada model kasar dan "
            "model tersesuaikan. † = OR kasar memakai koreksi 0,5 karena ada sel nol. Nilai disembunyikan "
            f"bila salah satu sel outcome berisi <{fk.AMBANG_KELOMPOK_KECIL} pasien (ambang sementara)."
        )

    with tab_forest:
        y = st.radio("Hasil", ["Y1", "Y2"], format_func=OUTCOME.get, horizontal=True, key="forest_y")
        m1 = hasil.regresi[(hasil.regresi["outcome"] == y) & (hasil.regresi["populasi"] == fk.POP_UTAMA)
                           & (hasil.regresi["model"] == "M1 utama")]
        _peringatan_model(m1)
        if m1["or_"].notna().any():
            _grafik(_forest(m1, f"{OUTCOME[y]} | OR disesuaikan"), height=60 * len(m1) + 150)
            tabel = m1.assign(**{"OR (95% CI)": [_or(*x) for x in zip(m1["or_"], m1["ci_low"], m1["ci_high"])],
                                 "Nilai p": m1["p_value"].map(_p)})[["label", "OR (95% CI)", "Nilai p"]]
            _tabel(tabel.rename(columns={"label": "Faktor"}))
            st.caption(
                f"n = {angka(m1['n'].iloc[0])}, kasus = {angka(m1['kasus'].iloc[0])}. Biru = interval "
                "kepercayaan tidak memuat 1. OR > 1: peluang status riwayat tercatat lebih tinggi pada kelompok "
                "tersebut setelah faktor lain dalam model disesuaikan."
            )

    with tab_batas:
        st.warning(
            "**Hasil adalah asosiasi, bukan sebab-akibat.** Data berasal dari register satu rumah sakit "
            "dan menunjukkan status riwayat yang tercatat, bukan insidensi atau prediksi masa depan."
        )
        st.markdown(
            """
- **Tanpa data laboratorium.** HbA1c, gula darah, tekanan darah terukur, BMI, lama menderita DM, obat, dan
  gaya hidup tidak tersedia. Faktor yang dianalisis hanya yang tercatat sebagai diagnosis.
- **Komorbid berasal dari catatan administrasi.** Penyakit yang ada tetapi tidak dicatat dianggap tidak ada.
- **Bias deteksi pada pasien dengan sedikit kunjungan.** Pasien yang lebih sering datang punya lebih banyak
  kesempatan dicatat memiliki komplikasi dan komorbid. Banyak pasien hanya tercatat satu kali datang.
- **Pasien rawat inap tanpa kunjungan rawat jalan** memiliki komorbid yang jauh lebih sedikit tercatat, sehingga
  analisis utama memakai pasien dengan kunjungan rawat jalan dan komorbid dari kunjungan rawat jalan.
- **Pemetaan diagnosis telah ditinjau tim, tetapi bukan validasi klinis formal.** Jumlah pasien bergantung
  pada aturan deduplikasi pseudonim. Komponen Y1 tidak dipakai sebagai faktor.
            """
        )


main()