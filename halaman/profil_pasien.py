"""Halaman Profil pasien (Orang 2).

Sumber data (hanya data anonim):
    data/processed/05_pasien_bersih.csv
    data/processed/05_kunjungan_bersih.csv

Halaman ini deskriptif: hanya menghitung dan meringkas, tanpa uji hipotesis
atau pemodelan. Aturan bersama: kelompok dengan kurang dari 5 pasien tidak
ditampilkan (disembunyikan atau digabung), dan tidak ada tabel data mentah.
"""
import math

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ------------------------------------------------------------------ konstanta
PASIEN_CSV = "data/processed/05_pasien_bersih.csv"
KUNJUNGAN_CSV = "data/processed/05_kunjungan_bersih.csv"
JUMLAH_PASIEN, JUMLAH_KUNJUNGAN = 1024, 5258
PASIEN_WAJIB = ["id_pasien", "jk", "umur_pertama", "kelompok_umur_pertama", "umur_tidak_wajar"]
KUNJUNGAN_WAJIB = [
    "id_pasien", "layanan", "poli", "unit", "tgl_masuk", "id_pasien_ragu", "kunjungan_ganda_hari",
]

BATAS = 5  # kelompok dengan pasien < BATAS tidak ditampilkan atau digabung
INF = 10**9

URUTAN_UMUR = ["<40", "40-49", "50-59", "60-69", ">=70"]
LABEL_UMUR = {"<40": "<40", "40-49": "40-49", "50-59": "50-59", "60-69": "60-69", ">=70": "≥70"}
LABEL_JK = {"L": "Laki-laki", "P": "Perempuan"}
KODE_JK = {v: k for k, v in LABEL_JK.items()}
LAYANAN = {"Semua": None, "Rawat jalan": "RJ", "Rawat inap": "RI"}

WARNA_JK = {"Laki-laki": "#F2B705", "Perempuan": "#F06292"}
WARNA_PILIHAN = {"Semua": "#2E75B6", **WARNA_JK}
WARNA_UTAMA, WARNA_MUDA = "#2E75B6", "#9DC3E6"
KONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}


# ------------------------------------------------------------ data dan helper
@st.cache_data
def muat():
    pasien = pd.read_csv(PASIEN_CSV)
    kunjungan = pd.read_csv(KUNJUNGAN_CSV)
    kunjungan["tahun"] = pd.to_datetime(kunjungan["tgl_masuk"], errors="coerce").dt.year
    return pasien, kunjungan


def angka(n):
    """Angka dengan titik ribuan (format Indonesia)."""
    return f"{int(n):,}".replace(",", ".")


def n_persen(n, total):
    """'n (xx%)' atau '< 5' bila n di bawah batas (aturan sel kecil)."""
    return f"{angka(n)} ({n / total:.0%})" if n >= BATAS else "< 5"


def n_aman(n):
    """Angka untuk teks catatan; di bawah batas ditulis 'kurang dari 5'."""
    return angka(n) if n >= BATAS else "kurang dari 5"


def cek_data(pasien, kunjungan):
    """Hentikan halaman bila kolom atau jumlah baris tidak sesuai sumber."""
    hilang_p = [c for c in PASIEN_WAJIB if c not in pasien.columns]
    hilang_k = [c for c in KUNJUNGAN_WAJIB if c not in kunjungan.columns]
    if hilang_p or hilang_k:
        st.error(f"Kolom tidak ditemukan. pasien_bersih: {hilang_p or '-'}; kunjungan_bersih: {hilang_k or '-'}.")
        st.stop()
    if len(pasien) != JUMLAH_PASIEN or len(kunjungan) != JUMLAH_KUNJUNGAN:
        st.error(
            f"Jumlah baris tidak sesuai: {len(pasien)} pasien (seharusnya {JUMLAH_PASIEN}) "
            f"dan {len(kunjungan)} kunjungan (seharusnya {JUMLAH_KUNJUNGAN}). Periksa file sumber."
        )
        st.stop()


def ringkas_kategori(kunjungan, kolom):
    """Kunjungan dan pasien unik per kategori. Kategori dengan < BATAS pasien
    digabung ke 'Lainnya'; bila gabungannya masih < BATAS, disembunyikan."""
    d = kunjungan.dropna(subset=[kolom])
    t = d.groupby(kolom).agg(kunjungan=("id_pasien", "size"), pasien=("id_pasien", "nunique"))
    kecil = t.index[t["pasien"] < BATAS]
    disembunyikan = False
    if len(kecil):
        gab = d[d[kolom].isin(kecil)]
        t = t.drop(kecil)
        if gab["id_pasien"].nunique() >= BATAS:
            t.loc["Lainnya"] = [len(gab), gab["id_pasien"].nunique()]
        else:
            disembunyikan = True
    t = t.sort_values("kunjungan", ascending=False)
    if "Lainnya" in t.index:
        t = pd.concat([t.drop("Lainnya"), t.loc[["Lainnya"]]])
    return t.reset_index(names=kolom), disembunyikan


def kelompok_kunjungan(n):
    """Jumlah kunjungan per pasien: 1 sampai 10 satu per satu, lalu 11 atau lebih.
    Kelompok < BATAS pasien digabung ke tetangganya. Mengembalikan (tabel, digabung?)."""
    rentang = [[i, i] for i in range(1, 11)] + [[11, INF]]
    hitung = [int(n.between(a, b).sum()) for a, b in rentang]
    digabung = False
    while len(rentang) > 1 and min(hitung) < BATAS:
        i = hitung.index(min(hitung))
        j = i - 1 if i > 0 else i + 1
        lo, hi = min(i, j), max(i, j)
        rentang[lo] = [rentang[lo][0], rentang[hi][1]]
        hitung[lo] += hitung[hi]
        del rentang[hi], hitung[hi]
        digabung = True
    label = [str(a) if a == b else (f"≥{a}" if b == INF else f"{a}-{b}") for a, b in rentang]
    return pd.DataFrame({"Jumlah kunjungan": label, "Pasien": hitung}), digabung


# ------------------------------------------------------------------ grafik
def piramida_umur(tab, persen):
    """Piramida umur: laki-laki di kiri, perempuan di kanan."""
    nilai = "Persen" if persen else "Pasien"
    fig = go.Figure()
    for jenis, tanda in [("Laki-laki", -1), ("Perempuan", 1)]:
        d = tab[tab["Jenis kelamin"] == jenis]
        fig.add_bar(
            y=d["Kelompok umur"], x=tanda * d[nilai], orientation="h", name=jenis,
            marker_color=WARNA_JK[jenis], customdata=d[["Pasien", "Persen"]].to_numpy(),
            text=[f"{v:.1f}%" if persen else f"{int(v)}" for v in d[nilai]],
            textposition="outside", cliponaxis=False,
            hovertemplate=(
                f"<b>{jenis}</b><br>Umur %{{y}} tahun<br>"
                f"%{{customdata[0]}} pasien (%{{customdata[1]:.1f}}% dari {jenis.lower()})<extra></extra>"
            ),
        )
    maks = float(tab[nilai].max())
    langkah = next(s for s in (5, 10, 20, 25, 50, 100, 200) if maks / s <= 5)
    batas = math.ceil(maks / langkah) * langkah
    ticks = list(range(-batas, batas + 1, langkah))
    fig.update_layout(
        barmode="overlay", bargap=0.15, margin=dict(t=30, b=10), legend_title=None,
        xaxis=dict(
            tickvals=ticks, ticktext=[f"{abs(v)}%" if persen else f"{abs(v)}" for v in ticks],
            range=[-batas * 1.2, batas * 1.2], title="% pasien" if persen else "Jumlah pasien",
        ),
        yaxis=dict(
            categoryorder="array", categoryarray=[LABEL_UMUR[u] for u in URUTAN_UMUR],
            title="Kelompok umur (tahun)",
        ),
    )
    return fig


def tampil(fig):
    st.plotly_chart(fig, config=KONFIG)


# ------------------------------------------------------------------ bagian halaman
def bagian_umur(pasien):
    st.subheader("Jenis kelamin dan kelompok umur")
    st.caption("Kelompok umur menurut umur pada kunjungan pertama.")

    jk = pasien["jk"].map(LABEL_JK).value_counts()
    c1, c2, c3 = st.columns(3)
    c1.metric("Total pasien", angka(len(pasien)))
    c2.metric("Laki-laki", n_persen(jk.get("Laki-laki", 0), len(pasien)))
    c3.metric("Perempuan", n_persen(jk.get("Perempuan", 0), len(pasien)))

    umur_valid = pd.to_numeric(pasien["umur_pertama"], errors="coerce").dropna()
    d1, d2 = st.columns(2)
    d1.metric("Median umur pertama", f"{umur_valid.median():.0f} tahun")
    d2.metric("Rata-rata umur pertama", f"{umur_valid.mean():.1f} tahun")
    st.caption("Median dan rata-rata dihitung dari umur yang tercatat, termasuk yang ditandai tidak wajar (tidak diubah).")

    nilai = st.radio(
        "Nilai yang ditampilkan", ["Jumlah pasien", "Persen per jenis kelamin"], horizontal=True, key="umur_nilai"
    )
    umur = pasien[pasien["kelompok_umur_pertama"].isin(URUTAN_UMUR)].copy()
    umur["Kelompok umur"] = umur["kelompok_umur_pertama"].map(LABEL_UMUR)
    umur["Jenis kelamin"] = umur["jk"].map(LABEL_JK)
    tab = umur.groupby(["Kelompok umur", "Jenis kelamin"]).size().reset_index(name="Pasien")
    tab["Persen"] = tab["Pasien"] / tab.groupby("Jenis kelamin")["Pasien"].transform("sum") * 100
    tab = tab[tab["Pasien"] >= BATAS]  # sel kecil disembunyikan
    tampil(piramida_umur(tab, nilai.startswith("Persen")))

    tidak_wajar = int(pasien["umur_tidak_wajar"].sum())
    kosong = int(pasien["umur_pertama"].isna().sum())
    catatan = []
    if tidak_wajar:
        catatan.append(
            f"{n_aman(tidak_wajar).capitalize()} pasien berumur tidak wajar (di bawah 18 atau di atas 100 tahun "
            "pada tahap 02). Mereka ditandai saja dan tetap dikelompokkan menurut umur yang tercatat."
        )
    if kosong:
        catatan.append(
            f"{n_aman(kosong).capitalize()} pasien tidak punya umur pertama; dibiarkan kosong dan tidak masuk grafik."
        )
    if catatan:
        st.info("**Catatan kualitas data:** " + " ".join(catatan))


def bagian_kunjungan(pasien, kunjungan):
    st.subheader("Jumlah kunjungan per pasien")
    f1, f2 = st.columns(2)
    pilih_jk = f1.selectbox("Jenis kelamin", ["Semua", "Laki-laki", "Perempuan"], key="kunj_jk")
    nilai = f2.radio("Nilai yang ditampilkan", ["Jumlah pasien", "Persen pasien"], horizontal=True, key="kunj_nilai")

    n = kunjungan.groupby("id_pasien").size()
    if pilih_jk != "Semua":
        n = n[n.index.isin(pasien.loc[pasien["jk"] == KODE_JK[pilih_jk], "id_pasien"])]
    if len(n) < BATAS:
        st.warning("Terlalu sedikit pasien untuk ditampilkan.")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("Pasien dalam pilihan", angka(len(n)))
    c2.metric("Hanya sekali datang", n_persen(int((n == 1).sum()), len(n)))
    c3.metric("Median kunjungan per pasien", f"{n.median():.0f}")

    kel, digabung = kelompok_kunjungan(n)
    kel["Persen"] = kel["Pasien"] / len(n) * 100
    persen = nilai.startswith("Persen")
    fig = px.bar(kel, x="Jumlah kunjungan", y="Persen" if persen else "Pasien", custom_data=["Pasien", "Persen"])
    fig.update_traces(
        marker_color=WARNA_PILIHAN[pilih_jk], texttemplate="%{y:.1f}%" if persen else "%{y}",
        textposition="outside", cliponaxis=False,
        hovertemplate="<b>%{x} kunjungan</b><br>%{customdata[0]} pasien (%{customdata[1]:.1f}%)<extra></extra>",
    )
    fig.update_layout(
        margin=dict(t=30, b=10), xaxis_title="Jumlah kunjungan per pasien",
        yaxis_title="% pasien" if persen else "Jumlah pasien",
    )
    tampil(fig)
    st.caption(
        "Satu kunjungan = satu baris di tabel kunjungan (rawat jalan atau rawat inap). "
        "Batang menunjukkan 1 sampai 10 kunjungan satu per satu, lalu 11 atau lebih."
        + (" Kelompok dengan kurang dari 5 pasien digabung ke kelompok di sebelahnya." if digabung else "")
    )


def bagian_tahun(kunjungan):
    st.subheader("Pasien dan kunjungan per tahun")
    pilih = st.radio("Layanan", list(LAYANAN), horizontal=True, key="thn_layanan")
    kt = kunjungan if LAYANAN[pilih] is None else kunjungan[kunjungan["layanan"] == LAYANAN[pilih]]
    kt = kt.dropna(subset=["tahun"])
    kt = kt.assign(tahun=kt["tahun"].astype(int))
    tahun_ada = sorted(kunjungan["tahun"].dropna().astype(int).unique())

    per_tahun = kt.groupby("tahun").agg(Pasien=("id_pasien", "nunique"), Kunjungan=("id_pasien", "size")).reset_index()
    per_tahun = per_tahun[per_tahun["Pasien"] >= BATAS]  # sel kecil disembunyikan
    if per_tahun.empty:
        st.warning("Terlalu sedikit pasien untuk ditampilkan.")
        return

    panjang = per_tahun.melt("tahun", var_name="Ukuran", value_name="Jumlah")
    panjang["tahun"] = panjang["tahun"].astype(str)
    fig = px.bar(
        panjang, x="tahun", y="Jumlah", color="Ukuran", barmode="group", text="Jumlah",
        color_discrete_map={"Pasien": WARNA_UTAMA, "Kunjungan": WARNA_MUDA},
    )
    fig.update_traces(
        textposition="outside", cliponaxis=False,
        hovertemplate="<b>%{fullData.name}</b> %{x}: %{y}<extra></extra>",
    )
    fig.update_layout(margin=dict(t=30, b=10), xaxis_title="Tahun kunjungan", yaxis_title=None, legend_title=None)
    tampil(fig)

    n_tahun = kt.groupby("id_pasien")["tahun"].nunique()
    m1, m2 = st.columns(2)
    m1.metric("Datang di satu tahun saja", n_persen(int((n_tahun == 1).sum()), len(n_tahun)))
    m2.metric(
        f"Datang di ketiga tahun ({tahun_ada[0]}-{tahun_ada[-1]})",
        n_persen(int((n_tahun == len(tahun_ada)).sum()), len(n_tahun)),
    )

    st.markdown("**Pasien yang datang lagi di tahun berikutnya**")
    baris = []
    for t in tahun_ada[:-1]:
        dasar = set(kt.loc[kt["tahun"] == t, "id_pasien"])
        kembali = dasar & set(kt.loc[kt["tahun"] == t + 1, "id_pasien"])
        if len(dasar) >= BATAS and len(kembali) >= BATAS:
            baris.append({
                "Periode": f"{t} → {t + 1}", "Pasien": len(dasar), "Kembali": len(kembali),
                "Persen": len(kembali) / len(dasar) * 100,
            })
    if baris:
        fig = px.bar(pd.DataFrame(baris), x="Periode", y="Persen", custom_data=["Pasien", "Kembali"])
        fig.update_traces(
            marker_color=WARNA_UTAMA, texttemplate="%{y:.1f}%", textposition="outside", cliponaxis=False,
            hovertemplate="<b>%{x}</b><br>%{customdata[1]} dari %{customdata[0]} pasien datang lagi (%{y:.1f}%)<extra></extra>",
        )
        fig.update_layout(
            margin=dict(t=30, b=10), xaxis_title=None, yaxis_title="% pasien yang datang lagi", yaxis_range=[0, 100]
        )
        tampil(fig)
    else:
        st.caption("Jumlah pasien yang datang lagi kurang dari 5 untuk pilihan ini, sehingga tidak ditampilkan.")
    st.caption(
        "Pasien dihitung sekali per tahun. \"Datang lagi\" berarti punya kunjungan di tahun berikutnya pada data "
        f"RSUD Porsea (layanan: {pilih.lower()}); pasien yang berobat di tempat lain tidak terlihat. "
        f"Tahun {tahun_ada[-1]} tidak bisa dinilai karena data berakhir di tahun itu."
    )


def bagian_poli(kunjungan):
    st.subheader("Poli dan unit yang paling sering dikunjungi")
    g1, g2 = st.columns(2)
    tahun_ada = sorted(kunjungan["tahun"].dropna().astype(int).unique())
    pilih_tahun = g1.selectbox("Tahun", ["Semua tahun"] + [str(t) for t in tahun_ada], key="poli_tahun")
    urut = g2.radio("Urutkan menurut", ["Kunjungan", "Pasien"], horizontal=True, key="poli_urut")
    kj = kunjungan if pilih_tahun == "Semua tahun" else kunjungan[kunjungan["tahun"] == int(pilih_tahun)]

    tab_rj, tab_ri = st.tabs(["Rawat jalan (poli)", "Rawat inap (unit)"])
    for tab_ui, kolom, judul in [(tab_rj, "poli", "Poli"), (tab_ri, "unit", "Unit")]:
        with tab_ui:
            t, sembunyi = ringkas_kategori(kj, kolom)
            if t.empty:
                st.warning("Tidak ada data yang dapat ditampilkan untuk pilihan ini.")
                continue
            t = t.rename(columns={kolom: judul, "kunjungan": "Kunjungan", "pasien": "Pasien"})
            isi = t[t[judul] != "Lainnya"].sort_values(urut, ascending=False)
            t = pd.concat([isi, t[t[judul] == "Lainnya"]])
            t["Persen kunjungan"] = t["Kunjungan"] / t["Kunjungan"].sum() * 100
            fig = px.bar(
                t.iloc[::-1], x=urut, y=judul, orientation="h",
                custom_data=["Kunjungan", "Pasien", "Persen kunjungan"],
            )
            fig.update_traces(
                marker_color=WARNA_UTAMA, texttemplate="%{x}", textposition="outside", cliponaxis=False,
                hovertemplate="<b>%{y}</b><br>%{customdata[0]} kunjungan (%{customdata[2]:.1f}%)"
                              "<br>%{customdata[1]} pasien<extra></extra>",
            )
            fig.update_layout(margin=dict(t=10, b=10), yaxis_title=None, xaxis_title=f"Jumlah {urut.lower()}")
            tampil(fig)
            with st.expander("Lihat tabel"):
                st.dataframe(t.drop(columns="Persen kunjungan"), hide_index=True)
            pesan = f"{judul} dengan kurang dari 5 pasien digabung ke 'Lainnya'."
            if sembunyi:
                pesan += " Sisanya masih kurang dari 5 pasien sehingga tidak ditampilkan."
            st.caption(
                pesan + f" Satu pasien bisa mengunjungi lebih dari satu {judul.lower()}, "
                "jadi kolom Pasien tidak dijumlahkan."
            )

# ------------------------------------------------------------------ halaman
st.title("Profil pasien")
st.caption(
    "Jumlah pasien adalah perkiraan karena identitas disamarkan. "
    "Halaman ini hanya menggambarkan data, bukan menguji hubungan sebab-akibat. "
    "Arahkan kursor ke grafik untuk melihat rincian; seret untuk memperbesar, klik dua kali untuk mengembalikan."
)

try:
    pasien, kunjungan = muat()
except FileNotFoundError as e:
    st.error(f"File data tidak ditemukan: {e.filename}")
    st.stop()
cek_data(pasien, kunjungan)

bagian_umur(pasien)
bagian_kunjungan(pasien, kunjungan)
bagian_tahun(kunjungan)
bagian_poli(kunjungan)