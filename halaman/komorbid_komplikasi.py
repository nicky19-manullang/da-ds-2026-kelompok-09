import pandas as pd
import plotly.express as px
import streamlit as st

from src.dm_analysis.descriptive import (
    patient_flag_summary,
    visit_history_summary,
)
from utils import (
    ResearchDataAccessError,
    angka,
    gaya_dashboard,
    gaya_grafik,
    muat_data_penelitian,
    persen,
)

KOMORBID = [
    ("ht", "HT"),
    ("chf", "CHF"),
    ("ppok", "PPOK"),
    ("pjk", "PJK"),
]
KOMPONEN_Y1 = [
    ("ada_ulkus", "Ulkus"),
    ("ada_neuropati", "Neuropati"),
    ("ada_retinopati", "Retinopati"),
    ("ada_nefropati", "Nefropati"),
    ("ada_ckd", "CKD"),
]


def _data_status(pasien, kunjungan, variabel, berdasarkan_kunjungan):
    rows = []
    for flag, label in variabel:
        try:
            summary = (
                visit_history_summary(pasien, kunjungan, flag)
                if berdasarkan_kunjungan
                else patient_flag_summary(pasien, flag)
            )
        except ValueError as exc:
            st.error(f"Kolom `{flag}` tidak dapat dianalisis: {exc}")
            continue
        if summary is None:
            st.info(
                f"Kolom `{flag}` tidak tersedia; status {label} tidak dapat dihitung terpisah."
            )
            continue
        rows.append(
            {
                "status": label,
                "jumlah": summary["jumlah"],
                "persentase": summary["persentase"],
                "total": summary["total"],
                "label": (
                    f"{angka(summary['jumlah'])} "
                    f"({persen(summary['persentase'])})"
                ),
            }
        )
    return pd.DataFrame(rows)


def _tampilkan_grafik(data, sumbu):
    if data.empty:
        st.info(f"Tidak ada kolom {sumbu.lower()} yang dapat divisualisasikan.")
        return
    fig = px.bar(
        data,
        x="persentase",
        y="status",
        orientation="h",
        text="label",
        custom_data=["jumlah", "total"],
        labels={"persentase": "Pasien (%)", "status": ""},
    )
    fig.update_traces(
        textposition="outside",
        cliponaxis=False,
        hovertemplate=(
            "%{y}<br>Jumlah pasien: %{customdata[0]:,.0f} dari "
            "%{customdata[1]:,.0f}<br>Persentase: %{x:.1f}%<extra></extra>"
        ),
    )
    fig.update_xaxes(range=[0, 100], ticksuffix="%")
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(showlegend=False, xaxis_title="Persentase pasien", yaxis_title="")
    st.plotly_chart(
        gaya_grafik(fig, height=max(300, 65 * len(data) + 100)),
        use_container_width=True,
    )


def main():
    gaya_dashboard()
    st.title("Komorbid dan Komplikasi")
    st.caption("Data berasal dari register satu rumah sakit (RSUD Porsea) dan menunjukkan status riwayat yang tercatat.")
    st.caption(
        "Angka menunjukkan status riwayat yang tercatat selama periode data, "
        "bukan insidensi atau prediksi kejadian masa depan. Komorbid dan komponen "
        "komplikasi Y1 dihitung terpisah pada tingkat pasien."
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

    st.subheader("Status riwayat komorbid")
    st.caption("Batang menunjukkan persentase; label menampilkan jumlah dan persentase pasien.")
    data_komorbid = _data_status(pasien, kunjungan, KOMORBID, berdasarkan_kunjungan=False)
    _tampilkan_grafik(data_komorbid, "komorbid")

    st.subheader("Komponen status riwayat komplikasi Y1")
    st.caption(
        "Setiap komponen dihitung terpisah sebagai pasien yang pernah memiliki flag "
        "tersebut pada sedikitnya satu kunjungan. Batang menunjukkan persentase; "
        "label menampilkan jumlah dan persentase pasien."
    )
    data_komplikasi = _data_status(
        pasien, kunjungan, KOMPONEN_Y1, berdasarkan_kunjungan=True
    )
    _tampilkan_grafik(data_komplikasi, "komplikasi")

    st.caption(
        "CKD ditampilkan sebagai komponen Y1 dan tidak dihitung sebagai komorbid."
    )


main()
