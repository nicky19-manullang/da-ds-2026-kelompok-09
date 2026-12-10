"""Halaman 5: Hasil analisis faktor (komplikasi dan rawat inap).

Hanya membaca hasil jadi dari Tahap 06 (angka agregat, bukan data pasien):
    data/processed/hasil_bivariat.csv
    data/processed/hasil_regresi.csv
Jalankan dulu: python src/06_analisis.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
BIVARIAT = ROOT / "data" / "processed" / "hasil_bivariat.csv"
REGRESI = ROOT / "data" / "processed" / "hasil_regresi.csv"

POP_UTAMA = "utama (punya rawat jalan)"
OUTCOME = {
    "Y1": {
        "judul": "Komplikasi (Y1)",
        "tanpa": "Tanpa komplikasi",
        "dengan": "Dengan komplikasi",
        "definisi": "Pernah tercatat ulkus, neuropati, retinopati, nefropati, atau CKD.",
    },
    "Y2": {
        "judul": "Rawat inap (Y2)",
        "tanpa": "Tidak pernah rawat inap",
        "dengan": "Pernah rawat inap",
        "definisi": "Pernah tercatat dalam layanan rawat inap.",
    },
}
URUT_VARIABEL = ["jk_P", "umur_per10", "ht", "chf", "ppok", "pjk", "log2_hari"]
WARNA_SIGNIFIKAN = "#1f77b4"
WARNA_TIDAK = "#8c8c8c"


@st.cache_data(show_spinner=False)
def muat(path: str, mtime: float) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig")


def tampil_tabel(df: pd.DataFrame) -> None:
    try:
        st.dataframe(df, hide_index=True, width="stretch")
    except TypeError:  # Streamlit versi lama
        st.dataframe(df, hide_index=True, use_container_width=True)


def tampil_grafik(fig: go.Figure) -> None:
    try:
        st.plotly_chart(fig, width="stretch")
    except TypeError:  # Streamlit versi lama
        st.plotly_chart(fig, use_container_width=True)


def fmt_p(p) -> str:
    if pd.isna(p):
        return "-"
    return "< 0,001" if p < 0.001 else f"{p:.3f}".replace(".", ",")


def fmt_or(row) -> str:
    if pd.isna(row["OR"]):
        return "-"
    return f"{row['OR']:.2f} ({row['ci_low']:.2f}-{row['ci_high']:.2f})".replace(".", ",")


def sel(n, pct, kecil) -> str:
    """Tampilkan n (%) kelompok; sembunyikan bila < 5 pasien."""
    if kecil:
        return "< 5"
    return f"{int(n)} ({str(pct).replace('.', ',')}%)"


# ------------------------------------------------------------------ data
st.title("Hasil Analisis Faktor")
st.caption(
    "Faktor yang berhubungan dengan komplikasi dan rawat inap pada pasien DM, "
    "RSUD Porsea 2023-2025. Hasil adalah **asosiasi, bukan sebab-akibat**."
)

hilang = [p.name for p in (BIVARIAT, REGRESI) if not p.exists()]
if hilang:
    st.error(
        "File hasil belum ada: " + ", ".join(hilang) + ". "
        "Jalankan `python src/05_tabel_pasien.py` lalu `python src/06_analisis.py`."
    )
    st.stop()

biv = muat(str(BIVARIAT), BIVARIAT.stat().st_mtime)
reg = muat(str(REGRESI), REGRESI.stat().st_mtime)

utama_reg = reg[reg["populasi"] == POP_UTAMA]
n_utama = int(utama_reg["n"].max()) if not utama_reg.empty else 0
n_y1 = int(utama_reg.loc[utama_reg["outcome"] == "Y1", "n_kejadian"].max())
n_y2 = int(utama_reg.loc[utama_reg["outcome"] == "Y2", "n_kejadian"].max())

c1, c2, c3 = st.columns(3)
c1.metric("Pasien dianalisis (punya rawat jalan)", f"{n_utama}")
c2.metric("Dengan komplikasi (Y1)", f"{n_y1} ({100 * n_y1 / n_utama:.0f}%)")
c3.metric("Pernah rawat inap (Y2)", f"{n_y2} ({100 * n_y2 / n_utama:.0f}%)")
st.caption(
    "Pasien dengan umur tidak wajar atau umur kosong dikeluarkan dari analisis (tidak diisi). "
    "Komorbid pada analisis utama diambil dari kunjungan rawat jalan. "
    "Jumlah pasien adalah perkiraan karena identitas disamarkan."
)

tab_tabel, tab_reg, tab_sens, tab_batas = st.tabs(
    ["Tabel perbandingan", "Regresi logistik", "Sensitivitas", "Keterbatasan"]
)

# ------------------------------------------------------------------ 1. tabel perbandingan
with tab_tabel:
    y = st.radio(
        "Hasil yang dibandingkan",
        ["Y1", "Y2"],
        format_func=lambda k: OUTCOME[k]["judul"],
        horizontal=True,
    )
    st.caption(OUTCOME[y]["definisi"])
    pops = sorted(biv.loc[biv["outcome"] == y, "populasi"].unique(), key=lambda s: s != POP_UTAMA)
    pop = st.selectbox("Populasi", pops, index=0, disabled=len(pops) == 1)
    d = biv[(biv["outcome"] == y) & (biv["populasi"] == pop)].copy()

    kat = d["ringkasan_y0"].isna() | d["ringkasan_y0"].astype(str).str.strip().eq("")
    tabel = pd.DataFrame(
        {
            "Faktor": d["faktor"],
            "Kategori": d["kategori"],
            OUTCOME[y]["tanpa"]: np.where(
                kat, [sel(n, p, k) for n, p, k in zip(d["n_y0"], d["pct_y0"], d["sel_kecil"])], d["ringkasan_y0"]
            ),
            OUTCOME[y]["dengan"]: np.where(
                kat, [sel(n, p, k) for n, p, k in zip(d["n_y1"], d["pct_y1"], d["sel_kecil"])], d["ringkasan_y1"]
            ),
            "Nilai p": d["p_value"].map(fmt_p),
            "Uji": d["uji"],
        }
    )
    # p-value hanya ditulis sekali per faktor (baris pertama)
    ulang = tabel["Faktor"].eq(tabel["Faktor"].shift())
    tabel.loc[ulang, ["Faktor", "Nilai p", "Uji"]] = ""
    tampil_tabel(tabel)
    st.caption(
        "Kategori: n (%) dari kelompok. Umur dan hari kunjungan: median [Q1-Q3]. "
        "Uji: Chi-square atau Fisher exact (kategori), Mann-Whitney U (numerik). "
        "Kelompok < 5 pasien disembunyikan. Nilai p < 0,05 dianggap bermakna secara statistik."
    )

# ------------------------------------------------------------------ 2. regresi + forest plot
def forest(df: pd.DataFrame, judul: str) -> go.Figure:
    df = df.copy()
    df["urut"] = df["variabel"].map({v: i for i, v in enumerate(URUT_VARIABEL)})
    df = df.sort_values("urut")
    warna = np.where((df["ci_low"] > 1) | (df["ci_high"] < 1), WARNA_SIGNIFIKAN, WARNA_TIDAK)
    fig = go.Figure()
    fig.add_vline(x=1, line_dash="dash", line_color="#999999")
    fig.add_trace(
        go.Scatter(
            x=df["OR"],
            y=df["label"],
            mode="markers",
            marker=dict(size=10, color=list(warna), symbol="square"),
            error_x=dict(
                type="data",
                symmetric=False,
                array=(df["ci_high"] - df["OR"]).tolist(),
                arrayminus=(df["OR"] - df["ci_low"]).tolist(),
                color="#666666",
                thickness=1.5,
            ),
            customdata=np.stack([df["ci_low"], df["ci_high"], df["p_value"]], axis=-1),
            hovertemplate="%{y}<br>OR %{x:.2f} (95% CI %{customdata[0]:.2f}-%{customdata[1]:.2f})"
            "<br>p = %{customdata[2]:.3f}<extra></extra>",
            showlegend=False,
        )
    )
    fig.update_yaxes(autorange="reversed", title=None)
    fig.update_xaxes(type="log", title="Odds ratio (skala log; garis putus-putus = 1)",
                     tickvals=[0.25, 0.5, 1, 2, 4, 8], ticktext=["0,25", "0,5", "1", "2", "4", "8"])
    fig.update_layout(title=judul, height=60 * len(df) + 150, margin=dict(l=10, r=10, t=50, b=10))
    return fig


with tab_reg:
    st.markdown(
        "Odds ratio (OR) dengan interval kepercayaan 95% dari regresi logistik. "
        "OR > 1 berarti peluang kejadian lebih tinggi pada kelompok tersebut, setelah faktor lain dalam model "
        "disesuaikan. Biru = interval tidak memuat 1."
    )
    y = st.radio(
        "Hasil",
        ["Y1", "Y2"],
        format_func=lambda k: OUTCOME[k]["judul"],
        horizontal=True,
        key="reg_y",
    )
    sub = utama_reg[utama_reg["outcome"] == y]
    modelnya = list(dict.fromkeys(sub["model"]))
    pilih = st.radio("Model", modelnya, horizontal=False)
    m = sub[sub["model"] == pilih]
    if m["OR"].isna().all():
        st.warning("Model ini tidak dapat diestimasi pada data (" + str(m["catatan"].iloc[0]) + ").")
    else:
        tampil_grafik(forest(m, f"{OUTCOME[y]['judul']} | {pilih}"))
        st.caption(
            f"n = {int(m['n'].iloc[0])}, kejadian = {int(m['n_kejadian'].iloc[0])}, "
            f"kejadian per variabel (EPV) = {m['epv'].iloc[0]}. "
            "Umur dalam per +10 tahun; frekuensi kunjungan dalam per 2x lipat hari kunjungan."
        )
        if m["catatan"].astype(str).str.len().gt(3).any():
            st.info(str(m["catatan"].dropna().iloc[0]))
        tab = m.assign(
            Variabel=m["label"], **{"OR (95% CI)": m.apply(fmt_or, axis=1), "Nilai p": m["p_value"].map(fmt_p)}
        )[["Variabel", "OR (95% CI)", "Nilai p"]]
        tampil_tabel(tab)

# ------------------------------------------------------------------ 3. sensitivitas
with tab_sens:
    st.markdown(
        "Apakah kesimpulan komplikasi (Y1) bertahan jika definisinya atau populasinya diubah? "
        "Semua model memakai variabel yang sama seperti M1."
    )
    skenario = {
        "Utama (M1)": reg[(reg["outcome"] == "Y1") & reg["model"].str.startswith("M1")],
        "Tanpa nefropati dan CKD": reg[reg["outcome"] == "Y1_tanpa_ginjal"],
        "Semua pasien, komorbid semua kunjungan": reg[reg["model"].str.startswith("S2")],
    }
    skenario = {k: v[v["OR"].notna()] for k, v in skenario.items() if not v.empty}
    if not skenario:
        st.warning("Hasil sensitivitas tidak tersedia.")
    else:
        variabel = [v for v in URUT_VARIABEL if v in set(pd.concat(skenario.values())["variabel"]) and v != "log2_hari"]
        label = {v: pd.concat(skenario.values()).query("variabel == @v")["label"].iloc[0] for v in variabel}
        warna = ["#1f77b4", "#ff7f0e", "#2ca02c"]
        offset = np.linspace(-0.25, 0.25, len(skenario))
        fig = go.Figure()
        fig.add_vline(x=1, line_dash="dash", line_color="#999999")
        for (nama, df), off, wr in zip(skenario.items(), offset, warna):
            df = df.set_index("variabel").reindex(variabel).dropna(subset=["OR"])
            ypos = [variabel.index(v) + off for v in df.index]
            fig.add_trace(
                go.Scatter(
                    x=df["OR"], y=ypos, mode="markers", name=f"{nama} (n={int(df['n'].iloc[0])})",
                    marker=dict(size=9, color=wr),
                    error_x=dict(type="data", symmetric=False, array=(df["ci_high"] - df["OR"]).tolist(),
                                 arrayminus=(df["OR"] - df["ci_low"]).tolist(), color=wr, thickness=1.5),
                    customdata=np.stack([df["ci_low"], df["ci_high"], df["p_value"]], axis=-1),
                    hovertemplate=nama + "<br>OR %{x:.2f} (%{customdata[0]:.2f}-%{customdata[1]:.2f})"
                    "<br>p = %{customdata[2]:.3f}<extra></extra>",
                )
            )
        fig.update_yaxes(tickvals=list(range(len(variabel))), ticktext=[label[v] for v in variabel],
                         autorange="reversed")
        fig.update_xaxes(type="log", title="Odds ratio (skala log)",
                         tickvals=[0.25, 0.5, 1, 2, 4, 8], ticktext=["0,25", "0,5", "1", "2", "4", "8"])
        fig.update_layout(height=520, legend=dict(orientation="h", y=-0.2), margin=dict(l=10, r=10, t=20, b=10))
        tampil_grafik(fig)
        st.caption(
            "Jika titik dan garis ketiga skenario searah dan sama-sama menjauhi garis 1, "
            "kesimpulannya kuat terhadap definisi komplikasi dan pemilihan populasi."
        )

# ------------------------------------------------------------------ 4. keterbatasan
with tab_batas:
    ht = {}
    for kode in ("M1", "M2"):
        r = utama_reg[(utama_reg["outcome"] == "Y1") & utama_reg["model"].str.startswith(kode) & (utama_reg["variabel"] == "ht")]
        if not r.empty and r["OR"].notna().all():
            ht[kode] = r.iloc[0]
    st.warning(
        "**Hasil adalah asosiasi, bukan sebab-akibat.** Data berasal dari satu rumah sakit dan "
        "bersifat observasional, sehingga faktor yang berhubungan belum tentu menyebabkan komplikasi atau rawat inap."
    )
    st.markdown(
        """
- **Tanpa data laboratorium.** Tidak ada HbA1c, gula darah, tekanan darah terukur, BMI, lama menderita DM,
  obat, atau gaya hidup. Faktor yang dianalisis hanya yang tercatat sebagai diagnosis.
- **Komorbid dari catatan administrasi.** HT, CHF, PPOK, dan PJK hanya diketahui jika dicatat sebagai diagnosis
  pada suatu kunjungan. Penyakit yang ada tetapi tidak dicatat dianggap tidak ada.
- **Bias deteksi pada pasien dengan sedikit kunjungan.** Pasien yang sering datang punya lebih banyak kesempatan
  untuk dicatat memiliki komplikasi dan komorbid. Sebanyak 414 pasien hanya sekali datang.
- **Pasien rawat inap tanpa rawat jalan (121 pasien)** komorbidnya jauh lebih sedikit tercatat, sehingga analisis
  utama hanya memakai pasien yang punya kunjungan rawat jalan.
- **Pemetaan diagnosis dan identitas pasien.** Komplikasi dan komorbid ditentukan dari teks diagnosis yang
  dipetakan ke kategori; pemetaan ini belum divalidasi klinis. Pasien digabung dari identitas yang disamarkan,
  sehingga jumlah pasien merupakan perkiraan.
- **Pasien umur tidak wajar (< 18 tahun) dan umur kosong** dikeluarkan dari analisis.
        """
    )
    if "M1" in ht and "M2" in ht:
        a, b = ht["M1"], ht["M2"]

        def d2(x) -> str:
            return f"{x:.2f}".replace(".", ",")

        st.info(
            "**Contoh bias deteksi pada data ini:** OR hipertensi untuk komplikasi adalah "
            f"{d2(a['OR'])} ({d2(a['ci_low'])}-{d2(a['ci_high'])}) pada model M1, dan menjadi "
            f"{d2(b['OR'])} ({d2(b['ci_low'])}-{d2(b['ci_high'])}) setelah frekuensi kunjungan dikontrol (M2). "
            "Sebagian hubungan pada M1 kemungkinan mencerminkan seberapa sering pasien tercatat, "
            "bukan pengaruh hipertensi itu sendiri."
        )