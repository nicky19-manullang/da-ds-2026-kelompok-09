import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.dm_analysis import faktor as fk
from utils import angka, gaya_dashboard, gaya_grafik, muat_data_penelitian, persen

BIRU = "#2E86AB"
ABU = "#8C8C8C"
OUTCOME = {"Y1": "Status riwayat komplikasi (Y1)", "Y2": "Status riwayat rawat inap (Y2)"}
SKENARIO_WARNA = ["#2E86AB", "#E4572E", "#F2A541", "#6C757D"]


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
        if r.referensi:
            kasar = adj = "1,00 (referensi)"
        elif kecil:
            kasar = adj = "-"
        else:
            kasar = _or(r.or_kasar, r.kasar_low, r.kasar_high) + (" †" if r.koreksi_sel_nol else "")
            adj = _or(r.or_adj, r.adj_low, r.adj_high)
        baris.append({
            "Faktor": r.faktor, "Kategori": r.kategori, "Kasus dari n (%)": kasus_txt,
            "OR kasar (95% CI)": kasar, "OR disesuaikan (95% CI)": adj,
            "Nilai p": _p(r.p_bivariat), "Uji": r.uji,
        })
    df = pd.DataFrame(baris)
    ulang = df["Faktor"].eq(df["Faktor"].shift())
    df.loc[ulang, ["Faktor", "Nilai p", "Uji"]] = ""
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
        f"{angka(r['n_tanpa_rj'])} pasien tanpa kunjungan rawat jalan tidak masuk analisis utama, tetapi "
        "tetap ada pada analisis pembanding (semua pasien). Halaman ini tidak memiliki filter tahun atau "
        "layanan: Y1 dan Y2 selalu dihitung dari seluruh riwayat pasien."
    )

    tab_tabel, tab_forest, tab_sens, tab_batas = st.tabs(
        ["Tabel faktor", "Forest plot", "Analisis sensitivitas", "Keterbatasan"]
    )

    with tab_tabel:
        y = st.radio("Hasil", ["Y1", "Y2"], format_func=OUTCOME.get, horizontal=True, key="tabel_y")
        pop = st.radio("Populasi", [fk.POP_UTAMA, fk.POP_SEMUA], format_func=fk.LABEL_POPULASI.get,
                       horizontal=True, key="tabel_pop")
        m1 = hasil.regresi[(hasil.regresi["outcome"] == y) & (hasil.regresi["populasi"] == pop)
                           & (hasil.regresi["model"] == "M1 utama")]
        _peringatan_model(m1)
        _tabel(_tabel_tampil(hasil.tabel[(y, pop)]))
        st.caption(
            f"n = {angka(m1['n'].iloc[0])}, kasus = {angka(m1['kasus'].iloc[0])}. "
            "OR disesuaikan berasal dari satu model regresi logistik yang memuat jenis kelamin, umur "
            "(per +10 tahun), HT, CHF, PPOK, dan PJK. Kelompok umur ditampilkan sebagai OR kasar terhadap "
            "kelompok termuda dan tidak masuk model. Uji: chi-square atau Fisher (kategori), Mann-Whitney "
            "(umur). † = OR kasar dihitung dengan koreksi 0,5 karena ada sel bernilai nol. Kelompok kurang "
            f"dari {fk.AMBANG_KELOMPOK_KECIL} pasien disembunyikan (ambang sementara)."
        )

    with tab_forest:
        y = st.radio("Hasil", ["Y1", "Y2"], format_func=OUTCOME.get, horizontal=True, key="forest_y")
        pop = st.radio("Populasi", [fk.POP_UTAMA, fk.POP_SEMUA], format_func=fk.LABEL_POPULASI.get,
                       horizontal=True, key="forest_pop")
        m1 = hasil.regresi[(hasil.regresi["outcome"] == y) & (hasil.regresi["populasi"] == pop)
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

    with tab_sens:
        st.info(
            "Analisis sensitivitas berikut berstatus **usulan**: definisi dan populasinya menunggu "
            "persetujuan tim dan pembimbing di `docs/keputusan.md`. Model utama tidak bergantung padanya."
        )
        y = st.radio("Hasil", ["Y1", "Y2"], format_func=OUTCOME.get, horizontal=True, key="sens_y")
        reg = hasil.regresi
        skenario = {
            "Model utama (populasi rawat jalan)": reg[(reg["outcome"] == y) & (reg["populasi"] == fk.POP_UTAMA)
                                                      & (reg["model"] == "M1 utama")],
            "Semua pasien (komorbid dari semua kunjungan)": reg[(reg["outcome"] == y)
                                                                & (reg["populasi"] == fk.POP_SEMUA)
                                                                & (reg["model"] == "M1 utama")],
            "Ditambah frekuensi kunjungan rawat jalan": reg[(reg["outcome"] == y)
                                                            & (reg["model"].str.startswith("S-frekuensi"))],
        }
        if y == "Y1":
            skenario["Y1 tanpa nefropati dan CKD"] = reg[reg["outcome"] == "Y1_tanpa_ginjal"]
        skenario = {k: v[v["or_"].notna() & v["variabel"].isin(fk.FAKTOR_MODEL)] for k, v in skenario.items()}
        skenario = {k: v for k, v in skenario.items() if not v.empty}
        if not skenario:
            st.warning("Tidak ada model sensitivitas yang dapat dihitung.")
        else:
            variabel = list(fk.FAKTOR_MODEL)
            fig = go.Figure()
            fig.add_vline(x=1, line_dash="dash", line_color="#999999")
            offset = np.linspace(-0.27, 0.27, len(skenario))
            for (nama, df), off, warna in zip(skenario.items(), offset, SKENARIO_WARNA):
                df = df.set_index("variabel").reindex(variabel).dropna(subset=["or_"])
                fig.add_trace(go.Scatter(
                    x=df["or_"], y=[variabel.index(v) + off for v in df.index], mode="markers",
                    name=f"{nama} (n={angka(df['n'].iloc[0])})", marker={"size": 9, "color": warna},
                    error_x={"type": "data", "symmetric": False, "array": (df["ci_high"] - df["or_"]).tolist(),
                             "arrayminus": (df["or_"] - df["ci_low"]).tolist(), "color": warna, "thickness": 1.5},
                    customdata=np.stack([df["ci_low"], df["ci_high"], df["p_value"]], axis=-1),
                    hovertemplate=nama + "<br>OR %{x:.2f} (%{customdata[0]:.2f}-%{customdata[1]:.2f})"
                                  "<br>p = %{customdata[2]:.3f}<extra></extra>"))
            fig.update_yaxes(tickvals=list(range(len(variabel))),
                             ticktext=[fk.LABEL_FAKTOR[v] for v in variabel], autorange="reversed")
            fig.update_xaxes(type="log", title="Odds ratio (skala log)",
                             tickvals=[0.25, 0.5, 1, 2, 4, 8], ticktext=["0,25", "0,5", "1", "2", "4", "8"])
            fig.update_layout(legend={"orientation": "h", "y": -0.25})
            _grafik(fig, height=560)
            baris = []
            for nama, df in skenario.items():
                for x in df.itertuples():
                    baris.append({"Skenario": nama, "Faktor": x.label, "OR (95% CI)": _or(x.or_, x.ci_low, x.ci_high),
                                  "Nilai p": _p(x.p_value), "n": angka(x.n), "Kasus": angka(x.kasus)})
            _tabel(pd.DataFrame(baris))
            st.caption(
                "Jika ketiga atau keempat skenario searah, kesimpulan tidak bergantung pada definisi atau populasi "
                "yang dipilih. Frekuensi kunjungan hanya dipakai di sini sebagai pemeriksaan bias deteksi, bukan "
                "sebagai kontrol utama."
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
- **Pemetaan diagnosis belum divalidasi klinis** dan jumlah pasien merupakan perkiraan karena identitas
  disamarkan. Komponen Y1 tidak dipakai sebagai faktor.
- **Sensitivitas** (frekuensi kunjungan, definisi Y1 alternatif) berstatus usulan sampai disetujui di
  `docs/keputusan.md`.
            """
        )
        reg = hasil.regresi
        m = reg[(reg["outcome"] == "Y1") & (reg["populasi"] == fk.POP_UTAMA) & (reg["variabel"] == "ht")]
        a = m[m["model"] == "M1 utama"]
        b = m[m["model"].str.startswith("S-frekuensi")]
        if not a.empty and not b.empty and a["or_"].notna().all() and b["or_"].notna().all():
            a, b = a.iloc[0], b.iloc[0]
            st.info(
                f"**Contoh bias deteksi pada data ini:** OR hipertensi untuk Y1 adalah "
                f"{_or(a.or_, a.ci_low, a.ci_high)} pada model utama dan {_or(b.or_, b.ci_low, b.ci_high)} setelah "
                "frekuensi kunjungan ditambahkan. Perubahan ini menunjukkan bahwa sebagian hubungan pada model "
                "utama mungkin mencerminkan seberapa sering pasien tercatat."
            )


main()