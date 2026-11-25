"""Halaman Profil Pasien - Dashboard DM RSUD Porsea.

Menampilkan:
  1. Tabel karakteristik pasien DM vs Non-DM
     - numerik: median (IQR), uji Mann-Whitney U
     - kategorik: n (%), uji Chi-square (Fisher exact bila ekspektasi < 5 pada tabel 2x2)
  2. Grafik prevalensi DM (% pasien DM, CI 95%) per kelompok usia dan kategori IMT (garis, kategori
     berurutan) serta jenis kelamin dan status merokok (batang, kategori nominal).

Sumber data: data/dm_pasien_bersih.csv (hasil `python bersihkan_data.py`).
Halaman ini berdiri sendiri; fungsi analisis (`tabel_karakteristik`, `prevalensi_per_kelompok`)
dapat dipindahkan ke analisis.py nanti tanpa perubahan.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from scipy.stats import chi2_contingency, fisher_exact, mannwhitneyu
from streamlit.errors import StreamlitAPIException
from utils import gaya_dashboard, gaya_grafik

ROOT = Path(__file__).resolve().parents[1]
FILE_PASIEN = ROOT / "data" / "dm_pasien_bersih.csv"

# Warna aman untuk buta warna (biru vs jingga-merah, palet Okabe-Ito).
WARNA = {"DM": "#D55E00", "Non-DM": "#0072B2"}
GRUP = ["DM", "Non-DM"]

LABEL_JK = {"L": "Laki-laki", "P": "Perempuan"}

# (kolom, label) - urutan tampil di tabel
VAR_NUMERIK = [
    ("usia", "Usia (tahun)"),
    ("imt", "IMT (kg/m²)"),
    ("lingkar_pinggang", "Lingkar pinggang (cm)"),
]
VAR_KATEGORIK = [
    ("jenis_kelamin", "Jenis kelamin"),
    ("kelompok_usia", "Kelompok usia"),
    ("kategori_imt", "Kategori IMT"),
    ("obesitas_sentral", "Obesitas sentral"),
    ("riwayat_keluarga_dm", "Riwayat keluarga DM"),
    ("hipertensi", "Hipertensi"),
    ("dislipidemia", "Dislipidemia"),
    ("riwayat_prediabetes", "Riwayat prediabetes"),
    ("merokok", "Merokok"),
    ("aktivitas_fisik", "Aktivitas fisik"),
    ("golongan_darah", "Golongan darah"),
]

# Urutan kategori yang bermakna (selain itu: urut abjad)
URUTAN = {
    "jenis_kelamin": ["Laki-laki", "Perempuan"],
    "kelompok_usia": ["<15", "15-29", "30-44", "45-59", "60+"],
    "kategori_imt": ["Kurus", "Normal", "Berisiko", "Obesitas I", "Obesitas II"],
    "obesitas_sentral": ["Tidak", "Ya"],
    "merokok": ["Tidak pernah", "Mantan", "Aktif"],
    "aktivitas_fisik": ["Rendah", "Sedang", "Tinggi"],
    "golongan_darah": ["A", "B", "AB", "O"],
}
INDEN = "   "  # spasi keras agar baris kategori menjorok di tabel


# ----------------------------------------------------------------- format ----
def _angka(x, desimal: int = 1) -> str:
    """Format angka gaya Indonesia: 1.234,5."""
    if x is None or pd.isna(x):
        return "-"
    teks = f"{x:,.{desimal}f}"
    return teks.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _n(x) -> str:
    return _angka(x, 0)


def format_p(p) -> str:
    """'<0,001' bila p < 0,001; selain itu 3 desimal dengan koma."""
    if p is None or pd.isna(p):
        return "-"
    if p < 0.001:
        return "<0,001"
    return f"{p:.3f}".replace(".", ",")


def median_iqr(s: pd.Series) -> str:
    s = pd.to_numeric(s, errors="coerce").dropna()
    if s.empty:
        return "-"
    q1, med, q3 = s.quantile([0.25, 0.5, 0.75])
    return f"{_angka(med)} ({_angka(q1)}–{_angka(q3)})"


# --------------------------------------------------------------- statistik ----
def uji_mann_whitney(a: pd.Series, b: pd.Series) -> float:
    a = pd.to_numeric(a, errors="coerce").dropna()
    b = pd.to_numeric(b, errors="coerce").dropna()
    if a.empty or b.empty:
        return np.nan
    return float(mannwhitneyu(a, b, alternative="two-sided").pvalue)


def uji_kategorik(kontingensi: pd.DataFrame) -> tuple[str, float]:
    """Chi-square Pearson; Fisher exact bila tabel 2x2 dengan ekspektasi < 5.

    Tabel lebih besar dengan ekspektasi < 5 tetap memakai chi-square dan diberi label.
    """
    t = kontingensi.loc[kontingensi.sum(axis=1) > 0, kontingensi.sum(axis=0) > 0]
    if t.shape[0] < 2 or t.shape[1] < 2:
        return "-", np.nan
    _, p, _, harapan = chi2_contingency(t, correction=False)
    if (harapan < 5).any():
        if t.shape == (2, 2):
            return "Fisher exact", float(fisher_exact(t)[1])
        return "Chi-square (ekspektasi <5)", float(p)
    return "Chi-square", float(p)


# ------------------------------------------------------------------- data ----
def _siapkan(pasien: pd.DataFrame) -> pd.DataFrame:
    """Salinan dengan kolom `status` (DM / Non-DM) dan label jenis kelamin terbaca."""
    p = pasien.copy()
    p["status"] = np.where(pd.to_numeric(p["status_dm"], errors="coerce") == 1, "DM", "Non-DM")
    if "jenis_kelamin" in p.columns:
        p["jenis_kelamin"] = p["jenis_kelamin"].replace(LABEL_JK)
    return p


def _urut_kategori(kolom: str, ada) -> list[str]:
    ada = list(ada)
    pakai = [k for k in URUTAN.get(kolom, []) if k in ada]
    return pakai + sorted(k for k in ada if k not in pakai)


def tabel_karakteristik(pasien: pd.DataFrame) -> pd.DataFrame:
    """Tabel karakteristik pasien DM vs Non-DM beserta uji kemaknaan."""
    p = _siapkan(pasien)
    dm, non = p[p["status"] == "DM"], p[p["status"] == "Non-DM"]
    kol_dm, kol_non = f"DM (n={_n(len(dm))})", f"Non-DM (n={_n(len(non))})"
    baris: list[dict] = []

    def tambah(variabel, a="", b="", uji="", pv=""):
        baris.append({"Variabel": variabel, kol_dm: a, kol_non: b, "Uji": uji, "p-value": pv})

    for kolom, label in VAR_NUMERIK:
        if kolom not in p.columns:
            continue
        pv = uji_mann_whitney(dm[kolom], non[kolom])
        tambah(f"{label}, median (IQR)", median_iqr(dm[kolom]), median_iqr(non[kolom]),
               "Mann-Whitney U", format_p(pv))

    for kolom, label in VAR_KATEGORIK:
        if kolom not in p.columns:
            continue
        ada = p[kolom].notna()
        kont = (pd.crosstab(p.loc[ada, kolom], p.loc[ada, "status"])
                .reindex(columns=GRUP, fill_value=0))
        kont = kont.reindex(_urut_kategori(kolom, kont.index))
        uji, pv = uji_kategorik(kont)
        tambah(f"{label}, n (%)", uji=uji, pv=format_p(pv))
        total_dm, total_non = int(kont["DM"].sum()), int(kont["Non-DM"].sum())
        for kategori, r in kont.iterrows():
            tambah(
                f"{INDEN}{kategori}",
                f"{_n(r['DM'])} ({_angka(100 * r['DM'] / total_dm)}%)" if total_dm else "-",
                f"{_n(r['Non-DM'])} ({_angka(100 * r['Non-DM'] / total_non)}%)" if total_non else "-",
            )
        kosong_dm, kosong_non = int(dm[kolom].isna().sum()), int(non[kolom].isna().sum())
        if kosong_dm or kosong_non:
            tambah(
                f"{INDEN}Data kosong",
                f"{_n(kosong_dm)} ({_angka(100 * kosong_dm / len(dm))}%)" if len(dm) else "-",
                f"{_n(kosong_non)} ({_angka(100 * kosong_non / len(non))}%)" if len(non) else "-",
            )
    return pd.DataFrame(baris)


# Jenis grafik per variabel: kategori berurutan -> garis (menonjolkan tren),
# kategori nominal -> batang. Semua menampilkan persentase DM dengan CI 95%.
JENIS_GRAFIK = {
    "kelompok_usia": "garis",
    "kategori_imt": "garis",
    "jenis_kelamin": "batang",
    "merokok": "batang",
}


def ci_wilson(k, n, z: float = 1.96):
    """Interval kepercayaan Wilson untuk proporsi k/n, dikembalikan dalam persen (bawah, atas)."""
    k = np.asarray(k, dtype=float)
    n = np.asarray(n, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = k / n
        penyebut = 1 + z**2 / n
        pusat = (p + z**2 / (2 * n)) / penyebut
        setengah = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / penyebut
    return 100 * (pusat - setengah), 100 * (pusat + setengah)


def prevalensi_per_kelompok(pasien: pd.DataFrame, kolom: str) -> pd.DataFrame:
    """Jumlah DM / Non-DM, persentase DM, dan CI 95% per kategori. Data kosong dikeluarkan."""
    p = _siapkan(pasien)
    p = p[p[kolom].notna()]
    kont = pd.crosstab(p[kolom], p["status"]).reindex(columns=GRUP, fill_value=0)
    kont = kont.reindex(_urut_kategori(kolom, kont.index))
    kont.index.name = "kategori"
    hasil = kont.reset_index().rename(columns={"DM": "dm", "Non-DM": "non_dm"})
    hasil["total"] = hasil["dm"] + hasil["non_dm"]
    hasil["prevalensi"] = np.where(hasil["total"] > 0, 100 * hasil["dm"] / hasil["total"], np.nan)
    hasil["ci_bawah"], hasil["ci_atas"] = ci_wilson(hasil["dm"], hasil["total"])
    return hasil


def grafik_prevalensi(pasien: pd.DataFrame, kolom: str, judul: str, jenis: str | None = None):
    """Prevalensi pasien DM per kelompok dalam grafik 2D dengan CI 95%."""
    jenis = jenis or JENIS_GRAFIK.get(kolom, "batang")
    semua = _siapkan(pasien)
    keseluruhan = 100 * float((semua["status"] == "DM").mean())
    kosong = int(semua[kolom].isna().sum())

    d = prevalensi_per_kelompok(pasien, kolom)
    d["label"] = [f"{k}" for k in d["kategori"]]
    d["Status"] = "DM"
    d["plus"] = d["ci_atas"] - d["prevalensi"]
    d["minus"] = d["prevalensi"] - d["ci_bawah"]
    d["pct_txt"] = [_angka(v) for v in d["prevalensi"]]
    d["ci_txt"] = [f"{_angka(a)}–{_angka(b)}" for a, b in zip(d["ci_bawah"], d["ci_atas"])]
    umum = dict(
        x="label", y="prevalensi", error_y="plus", error_y_minus="minus",
        color="Status", color_discrete_map=WARNA,
        category_orders={"label": list(d["label"])},
        custom_data=["kategori", "dm", "total", "pct_txt", "ci_txt"],
    )
    if jenis == "garis":
        fig = px.line(d, markers=True, **umum)
        fig.update_traces(line_width=2.5, marker_size=9)
    else:
        fig = px.bar(d, **umum)

    fig.update_traces(hovertemplate=(
        "<b>%{customdata[0]}</b><br>"
        "Pasien DM: %{customdata[3]}%<br>"
        "CI 95%: %{customdata[4]}%<br>"
        "%{customdata[1]} DM dari %{customdata[2]} pasien<extra></extra>"
    ))
    fig.add_hline(y=keseluruhan, line_dash="dash", line_color="gray", line_width=1)

    batas = max(float(d["ci_atas"].max()), keseluruhan) * 1.12
    fig.update_yaxes(range=[0, min(100.0, batas)], ticksuffix="%", title_text="% pasien DM")
    fig.update_xaxes(title_text=f"{_n(kosong)} pasien tanpa data tidak ditampilkan" if kosong else None,
                     title_font_size=11)
    fig.update_layout(
        title=dict(text=judul, font=dict(size=14)),
        showlegend=False,
        height=380,
        margin=dict(t=40, b=70, l=10, r=10),
        bargap=0.65 if len(d) <= 3 else 0.45,
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    fig = gaya_grafik(fig, height=360)
    return fig


# --------------------------------------------------------------- tampilan ----
@st.cache_data(show_spinner=False, ttl=3600)
def muat_pasien() -> pd.DataFrame | None:
    if not FILE_PASIEN.exists():
        return None
    return pd.read_csv(FILE_PASIEN)


def _banner() -> None:
    """Judul halaman. Ganti isi fungsi ini bila fondasi tim punya komponen banner."""
    st.title("Profil Pasien")
    st.caption(
        "Karakteristik pasien Diabetes Mellitus (DM) dan non-DM di RSUD Porsea, 2023-2025. "
        "Gunakan filter di sidebar untuk melihat subkelompok pasien."
    )


def _filter_sidebar(pasien: pd.DataFrame) -> pd.DataFrame:
    st.sidebar.header("Filter pasien")
    jk_asli = list(pasien["jenis_kelamin"].dropna().unique())
    jk_label = sorted(LABEL_JK.get(x, x) for x in jk_asli)
    usia = _urut_kategori("kelompok_usia", pasien["kelompok_usia"].dropna().unique())
    tahun = sorted(pasien["tahun_kunjungan_pertama"].dropna().astype(int).unique())
    with st.sidebar.form("filter_pasien_form", border=False):
        pilih_jk = st.multiselect(
            "Jenis kelamin", jk_label, key="profil_filter_jk", placeholder="Semua jenis kelamin",
            help="Pasien tanpa data jenis kelamin tetap ditampilkan saat filter ini aktif.",
        )
        pilih_usia = st.multiselect(
            "Kelompok usia", usia, key="profil_filter_usia", placeholder="Semua kelompok usia",
            help="Pasien tanpa data kelompok usia tetap ditampilkan saat filter ini aktif.",
        )
        pilih_tahun = st.multiselect(
            "Tahun kunjungan pertama", tahun, key="profil_filter_tahun", placeholder="Semua tahun",
            help="Pasien tanpa data tahun kunjungan tetap ditampilkan saat filter ini aktif.",
        )
        st.form_submit_button("Terapkan filter", type="primary", use_container_width=True)

    st.sidebar.caption("Pilih kategori lalu tekan Terapkan. Kosong berarti semua.")

    hasil = pasien
    if pilih_jk:
        cocok = hasil["jenis_kelamin"].replace(LABEL_JK).isin(pilih_jk)
        hasil = hasil[cocok | hasil["jenis_kelamin"].isna()]
    if pilih_usia:
        hasil = hasil[hasil["kelompok_usia"].isin(pilih_usia) | hasil["kelompok_usia"].isna()]
    if pilih_tahun:
        hasil = hasil[
            hasil["tahun_kunjungan_pertama"].isin(pilih_tahun)
            | hasil["tahun_kunjungan_pertama"].isna()
        ]
    return hasil


_CSS = (
    "<style>"
    '[data-testid="stMainBlockContainer"], .block-container '
    "{padding-top: 4rem; padding-bottom: 2rem; max-width: 1350px; margin: 0 auto;}"
    "h1 {padding: 0 0 .2rem 0 !important;}"
    "h3 {padding-top: .4rem !important; padding-bottom: .2rem !important;}"
    '[data-testid="stMetricValue"] {font-size: 1.7rem;}'
    '[data-testid="stVerticalBlock"] {gap: .75rem;}'
    '[data-testid="stElementContainer"]:has(style) {display: none;}'
    "</style>"
)
BARIS_PX = 30  # tinggi baris tabel (bawaan Streamlit 35)


def _gaya_tabel(df: pd.DataFrame):
    """Baris judul variabel (yang punya uji) diberi latar abu tipis, aman untuk tema gelap/terang."""
    judul = df["Uji"].ne("")
    return df.style.apply(
        lambda r: ["background-color: rgba(128,128,128,0.16)" if judul[r.name] else "" for _ in r],
        axis=1,
    )


def _tampilkan_tabel(df: pd.DataFrame) -> None:
    """Tabel ditampilkan penuh (tanpa scroll di dalam kotak) dengan baris yang lebih rapat."""
    tinggi = (len(df) + 1) * BARIS_PX + 3
    konfig = {
        "Variabel": st.column_config.TextColumn(width="large", help="Nama variabel dan kategorinya"),
        "Uji": st.column_config.TextColumn(width="medium", help="Jenis uji statistik yang dipakai"),
        "p-value": st.column_config.TextColumn(
            width="small", help="Nilai p; <0,05 biasanya dianggap bermakna secara statistik"
        ),
    }
    gaya = _gaya_tabel(df)
    try:
        st.dataframe(gaya, hide_index=True, height=tinggi, row_height=BARIS_PX, column_config=konfig)
    except TypeError:  # Streamlit lama tanpa parameter row_height
        st.dataframe(gaya, hide_index=True, height=tinggi, column_config=konfig)


def _kartu_metrik(terfilter: pd.DataFrame) -> None:
    """Tiga kartu ringkasan di atas halaman."""
    n_total = len(terfilter)
    n_dm = int((pd.to_numeric(terfilter["status_dm"], errors="coerce") == 1).sum())
    prev = 100 * n_dm / n_total if n_total else 0

    k1, k2, k3, _ = st.columns([1, 1, 1, 3])
    k1.metric("Pasien", _n(n_total), help="Jumlah pasien setelah filter sidebar diterapkan.")
    k2.metric("Pasien DM", _n(n_dm), help="Jumlah pasien dengan status DM = 1.")
    k3.metric("Prevalensi DM", f"{_angka(prev)}%",
              help="Proporsi pasien DM di antara pasien yang ditampilkan (bukan prevalensi populasi umum).")


def _penjelasan_grafik() -> None:
    """Keterangan singkat cara membaca grafik."""
    st.caption(
        "**Cara membaca:** tinggi titik/batang = persentase pasien DM di kelompok tersebut "
        "(bukan jumlah pasien). Garis tegak = interval kepercayaan 95% (CI 95%); makin pendek, "
        "makin presisi. Garis putus-putus abu-abu = proporsi DM seluruh pasien yang ditampilkan. "
        "Garis menghubungkan kategori berurutan (usia, IMT); batang untuk kategori nominal "
        "(jenis kelamin, merokok)."
    )


def tampilkan() -> None:
    try:  # harus pemanggilan Streamlit pertama; abaikan bila app.py sudah mengaturnya
        st.set_page_config(page_title="Profil Pasien | DM RSUD Porsea", layout="wide")
    except StreamlitAPIException:
        pass
    gaya_dashboard()
    st.markdown(_CSS, unsafe_allow_html=True)
    _banner()

    pasien = muat_pasien()
    if pasien is None:
        st.error(f"Data belum ada: {FILE_PASIEN.relative_to(ROOT)}. "
                 "Jalankan `python bersihkan_data.py` terlebih dahulu.")
        st.stop()

    terfilter = _filter_sidebar(pasien)
    if terfilter.empty:
        st.warning("Tidak ada pasien yang sesuai filter. Longgarkan filter di sidebar.")
        st.stop()

    _kartu_metrik(terfilter)

    tab_tabel, tab_grafik = st.tabs(["📋 Tabel karakteristik", "📈 Grafik prevalensi"])
    with tab_tabel:
        st.subheader("Karakteristik pasien DM vs Non-DM")
        _tampilkan_tabel(tabel_karakteristik(terfilter))
        st.caption(
            "**Numerik:** median (kuartil 1–kuartil 3), uji Mann-Whitney U. "
            "**Kategorik:** n (%) dari pasien yang datanya terisi, uji Chi-square "
            "(Fisher exact bila tabel 2×2 memiliki frekuensi harapan < 5). "
            "Pasien tanpa data pada suatu variabel tidak diikutkan dalam uji variabel tersebut."
        )
    with tab_grafik:
        st.subheader("Prevalensi DM per kelompok")
        _penjelasan_grafik()
        kiri, kanan = st.columns(2)
        with kiri:
            st.plotly_chart(grafik_prevalensi(terfilter, "kelompok_usia",
                                             "Prevalensi DM per kelompok usia"),
                            use_container_width=True)
            st.plotly_chart(grafik_prevalensi(terfilter, "jenis_kelamin",
                                             "Prevalensi DM per jenis kelamin"),
                            use_container_width=True)
        with kanan:
            st.plotly_chart(grafik_prevalensi(terfilter, "kategori_imt",
                                             "Prevalensi DM per kategori IMT"),
                            use_container_width=True)
            st.plotly_chart(grafik_prevalensi(terfilter, "merokok",
                                             "Prevalensi DM per status merokok"),
                            use_container_width=True)

    st.info(
        "Hubungan yang terlihat di sini bersifat deskriptif dan tidak menunjukkan sebab-akibat. "
        "Data ini berasal dari data simulasi (dummy); kemaknaan statistik tidak menggantikan penilaian klinis."
    )


if __name__ == "__main__":  # dijalankan sebagai halaman Streamlit
    tampilkan()
