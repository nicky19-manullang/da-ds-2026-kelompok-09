from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.dm_analysis import classification_model as cm
from utils import (
    ResearchDataAccessError,
    angka,
    gaya_dashboard,
    gaya_grafik,
    muat_data_penelitian,
    persen,
)


@st.cache_data(show_spinner="Mengevaluasi model pada data penelitian...")
def _evaluasi(pasien: pd.DataFrame, kunjungan: pd.DataFrame) -> cm.ClassificationAnalysis:
    return cm.evaluate_models(pasien, kunjungan)


def _percent(value: float) -> str:
    return "—" if not np.isfinite(value) else persen(value * 100)


def _small_count(value: int) -> int | str:
    return "Disembunyikan (<5)" if 0 < value < 5 else value


def _roc_chart(result: cm.ModelEvaluation) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=[0, 1],
            y=[0, 1],
            mode="lines",
            name="Garis acak",
            line={"dash": "dash", "color": "#999999"},
        )
    )
    fig.add_trace(
        go.Scatter(
            x=result.false_positive_rate,
            y=result.true_positive_rate,
            mode="lines",
            name="ROC",
            line={"color": "#2E86AB", "width": 3},
        )
    )
    fig.update_layout(
        title=f"ROC — AUC {_percent(result.metrics['roc_auc'])}",
        xaxis_title="False positive rate",
        yaxis_title="True positive rate",
        xaxis={"range": [0, 1]},
        yaxis={"range": [0, 1]},
        showlegend=False,
    )
    return gaya_grafik(fig, height=350)


def _calibration_chart(
    results: dict[str, cm.ModelEvaluation],
) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=[0, 1],
            y=[0, 1],
            mode="lines",
            name="Kalibrasi ideal",
            line={"dash": "dash", "color": "#999999"},
        )
    )
    for model_key, result in results.items():
        fig.add_trace(
            go.Scatter(
                x=result.calibration["Prediksi rata-rata"],
                y=result.calibration["Proporsi aktual"],
                mode="lines+markers",
                name=cm.MODEL_LABELS[model_key],
            )
        )
    fig.update_layout(
        title="Kalibrasi pada holdout",
        xaxis_title="Skor rata-rata per kelompok",
        yaxis_title="Proporsi status aktual",
        xaxis={"range": [0, 1]},
        yaxis={"range": [0, 1]},
        legend_title_text="Model",
    )
    return gaya_grafik(fig, height=350)


def _confusion_table(matrix: np.ndarray) -> pd.DataFrame:
    values = [
        [_small_count(int(value)) for value in row]
        for row in matrix.tolist()
    ]
    return pd.DataFrame(
        values,
        index=["Aktual: status 0", "Aktual: status 1"],
        columns=["Prediksi: status 0", "Prediksi: status 1"],
    )


def _render_target(
    target: str,
    results: dict[str, cm.ModelEvaluation] | None,
    error: str | None,
) -> None:
    if not results:
        st.warning(error or f"Model {target} belum dapat dievaluasi.")
        return

    model_key = st.selectbox(
        "Model untuk ditinjau",
        options=list(results),
        format_func=lambda key: cm.MODEL_LABELS[key],
        key=f"model_{target}",
    )
    result = results[model_key]
    metrics = result.metrics

    st.caption(
        f"Holdout terstratifikasi 75/25; CV {result.cv_folds}-fold hanya pada train "
        f"(PR-AUC CV {_percent(result.cv_average_precision)}); "
        f"train n={angka(result.n_train)}, test n={angka(result.n_test)}. "
        f"Status 1 pada test: {_small_count(result.positive_test)}. "
        "Ambang klasifikasi tetap 0,50; parameter dipilih tanpa memakai holdout."
    )
    first_row = st.columns(5)
    for column, label, key in zip(
        first_row,
        ("ROC-AUC", "PR-AUC", "Akurasi seimbang", "Sensitivitas", "Spesifisitas"),
        ("roc_auc", "pr_auc", "balanced_accuracy", "sensitivity", "specificity"),
    ):
        column.metric(label, _percent(metrics[key]))

    second_row = st.columns(4)
    for column, label, key in zip(
        second_row,
        ("Akurasi", "Presisi", "F1", "Brier score"),
        ("accuracy", "precision", "f1", "brier"),
    ):
        value = (
            f"{metrics[key]:.3f}"
            if key == "brier" and np.isfinite(metrics[key])
            else _percent(metrics[key])
        )
        column.metric(label, value)

    left, right = st.columns(2)
    with left:
        st.plotly_chart(_roc_chart(result), use_container_width=True)
    with right:
        st.subheader("Confusion matrix")
        st.dataframe(
            _confusion_table(result.confusion),
            use_container_width=True,
        )
        st.caption("Sel dengan jumlah 1–4 disembunyikan.")

    error_columns = st.columns(2)
    error_columns[0].metric(
        "Positif palsu pada holdout", _small_count(result.false_positive)
    )
    error_columns[1].metric(
        "Negatif palsu pada holdout", _small_count(result.false_negative)
    )
    with st.expander("Parameter terbaik dari CV train"):
        st.dataframe(
            pd.DataFrame(
                [
                    {"Parameter": parameter, "Nilai": str(value)}
                    for parameter, value in result.best_params.items()
                ]
            ),
            hide_index=True,
            use_container_width=True,
        )

    st.plotly_chart(
        _calibration_chart(results),
        use_container_width=True,
    )
    st.caption(
        "Brier score dan kurva kalibrasi merangkum skor model berbobot kelas pada "
        "holdout; keduanya tidak menyatakan probabilitas risiko yang terkalibrasi."
    )
    st.subheader("Koefisien / kepentingan fitur")
    st.dataframe(result.feature_summary, hide_index=True, use_container_width=True)
    st.caption(
        "Koefisien regresi dan feature importance menjelaskan perilaku model pada "
        "data ini; keduanya bukan bukti sebab-akibat."
    )


def _comparison_table(
    target_results: dict[str, dict[str, cm.ModelEvaluation]],
) -> pd.DataFrame:
    rows = []
    for target, results in target_results.items():
        for model_key, result in results.items():
            rows.append(
                {
                    "Target": target,
                    "Model": cm.MODEL_LABELS[model_key],
                    "n test": result.n_test,
                    "PR-AUC CV (train)": result.cv_average_precision,
                    "ROC-AUC": result.metrics["roc_auc"],
                    "PR-AUC": result.metrics["pr_auc"],
                    "Akurasi seimbang": result.metrics["balanced_accuracy"],
                    "Sensitivitas": result.metrics["sensitivity"],
                    "Spesifisitas": result.metrics["specificity"],
                    "Brier score": result.metrics["brier"],
                    "Positif palsu": _small_count(result.false_positive),
                    "Negatif palsu": _small_count(result.false_negative),
                }
            )
    frame = pd.DataFrame(rows)
    if not frame.empty:
        for column in (
            "ROC-AUC",
            "PR-AUC CV (train)",
            "PR-AUC",
            "Akurasi seimbang",
            "Sensitivitas",
            "Spesifisitas",
        ):
            frame[column] = frame[column].map(_percent)
        frame["Brier score"] = frame["Brier score"].map(
            lambda value: f"{value:.3f}" if np.isfinite(value) else "—"
        )
    return frame


def _render_simulation(analysis: cm.ClassificationAnalysis) -> None:
    target_options = [
        target for target in cm.TARGETS if target in analysis.target_results
    ]
    if not target_options:
        st.info("Simulasi tersedia setelah sedikitnya satu target dapat dievaluasi.")
        return

    target = st.selectbox(
        "Target status riwayat",
        options=target_options,
        format_func=lambda value: (
            "Y1 — komplikasi tercatat" if value == "Y1" else "Y2 — rawat inap tercatat"
        ),
    )
    results = analysis.target_results[target]
    model_key = st.selectbox(
        "Model",
        options=list(results),
        format_func=lambda key: cm.MODEL_LABELS[key],
    )
    st.warning(
        "Gunakan profil hipotetis/sintetis saja. Jangan masukkan nama, nomor rekam "
        "medis, atau data pasien. Skor ini mengklasifikasikan status riwayat dalam "
        "register, bukan diagnosis atau prediksi kejadian masa depan. Fitur komorbid "
        "pada profil utama berarti yang tercatat di kunjungan RJ. Persentase adalah "
        "skor model berbobot kelas, bukan probabilitas risiko terkalibrasi."
    )

    with st.form("model_simulation"):
        age = st.number_input("Umur (tahun)", min_value=18, max_value=100, value=55)
        gender_label = st.selectbox("Jenis kelamin", ["Laki-laki", "Perempuan"])
        col1, col2 = st.columns(2)
        with col1:
            ht = st.checkbox("Hipertensi (HT) tercatat di RJ")
            chf = st.checkbox("Gagal jantung (CHF) tercatat di RJ")
        with col2:
            ppok = st.checkbox("PPOK tercatat di RJ")
            pjk = st.checkbox("Penyakit jantung koroner (PJK) tercatat di RJ")
        submitted = st.form_submit_button("Hitung skor demo")

    if submitted:
        features = cm.simulation_features(
            age=int(age),
            gender="P" if gender_label == "Perempuan" else "L",
            ht=ht,
            chf=chf,
            ppok=ppok,
            pjk=pjk,
        )
        score = float(
            results[model_key].full_estimator.predict_proba(features)[0, 1]
        )
        st.metric(
            f"Skor model — {target}=1 tercatat",
            persen(score * 100),
        )
        classification = "status 1" if score >= 0.5 else "status 0"
        st.caption(
            f"Pada ambang tetap 0,50, model mengklasifikasikan profil demo sebagai "
            f"{classification}. Ini bukan hasil untuk keputusan klinis."
        )


def main() -> None:
    gaya_dashboard()
    st.title("Model Klasifikasi Y1/Y2")
    st.caption(
        "Eksperimen klasifikasi retrospektif pada register RSUD Porsea. "
        "Y1/Y2 adalah status riwayat yang tercatat selama periode data—bukan "
        "kejadian baru, diagnosis, atau prediksi risiko masa depan."
    )
    st.warning(
        "Mapping lokal telah dikonfirmasi disetujui dan hasil Tahap 04–05 cocok "
        "saat direkonstruksi in-memory. Namun snapshot ini menghasilkan Y1=305, "
        "sedangkan ringkasan 2026-12-07 mencatat Y1=323; sumber/periode observasi "
        "dan selisih tersebut belum tuntas. Angka dan hasil model belum final."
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
        analysis = _evaluasi(pasien, kunjungan)
    except ValueError as exc:
        st.error(f"Model belum dapat dievaluasi: {exc}")
        return

    summary = analysis.prepared.cohort_summary
    st.caption(
        f"Umur kosong: {angka(summary['age_missing'])}; umur tidak wajar: "
        f"{angka(summary['age_unusual'])}; keduanya: "
        f"{angka(summary['age_missing_and_unusual'])}. Tanpa RJ: "
        f"{angka(summary['no_rj'])}, termasuk {angka(summary['no_rj_with_valid_age'])} "
        "pasien berumur valid; pasien dengan umur tidak valid dan tanpa RJ sekaligus: "
        f"{angka(summary['invalid_age_and_no_rj'])}."
    )
    st.dataframe(
        pd.DataFrame(analysis.prepared.cohort_flow),
        hide_index=True,
        use_container_width=True,
    )
    if any(analysis.target_errors.values()):
        st.warning("Sebagian target belum memenuhi jumlah minimum untuk evaluasi holdout.")

    tab_y1, tab_y2, tab_compare, tab_simulation = st.tabs(
        ["Y1 — Komplikasi", "Y2 — Rawat Inap", "Perbandingan", "Simulasi"]
    )
    with tab_y1:
        _render_target("Y1", analysis.target_results.get("Y1"), analysis.target_errors.get("Y1"))
    with tab_y2:
        _render_target("Y2", analysis.target_results.get("Y2"), analysis.target_errors.get("Y2"))
    with tab_compare:
        st.subheader("Hasil utama — kohor umur valid dengan kunjungan RJ")
        st.caption(
            "Tiga model memakai baris train/test yang sama per target. Tuning "
            "menggunakan PR-AUC pada CV terstratifikasi di data train; metrik test "
            "tetap dihitung pada holdout terpisah, seed 42, ambang 0,50. Jumlah "
            "positif palsu/negatif palsu disembunyikan bila kurang dari 5."
        )
        comparison = _comparison_table(analysis.target_results)
        if comparison.empty:
            st.info("Belum ada target yang dapat dievaluasi.")
        else:
            st.dataframe(comparison, hide_index=True, use_container_width=True)
        for _, error in analysis.target_errors.items():
            st.warning(error)

        with st.expander("Analisis sensitivitas — semua pasien dengan umur valid"):
            sensitivity = analysis.sensitivity_prepared
            sensitivity_summary = sensitivity.cohort_summary
            st.caption(
                f"Kohor sensitivitas: {angka(sensitivity_summary['eligible'])} dari "
                f"{angka(sensitivity_summary['total'])} pasien; umur, jenis kelamin, "
                "dan flag komorbid harus valid, tanpa syarat kunjungan RJ. Fitur "
                "komorbiditas memakai riwayat seluruh kunjungan. Ini spesifikasi "
                "alternatif, bukan validasi prospektif. Holdout sensitivitas berbeda "
                "dari holdout kohor utama."
            )
            st.dataframe(
                pd.DataFrame(sensitivity.cohort_flow),
                hide_index=True,
                use_container_width=True,
            )
            st.caption(
                "Jumlah status 1: "
                + ", ".join(
                    f"{target}={_small_count(int(sensitivity.targets[target].sum()))}"
                    for target in cm.TARGETS
                )
            )
            sensitivity_comparison = _comparison_table(
                analysis.sensitivity_target_results
            )
            if sensitivity_comparison.empty:
                st.info("Kohor sensitivitas belum dapat dievaluasi.")
            else:
                st.dataframe(
                    sensitivity_comparison,
                    hide_index=True,
                    use_container_width=True,
                )
            for _, error in analysis.sensitivity_target_errors.items():
                st.warning(error)

    with tab_simulation:
        _render_simulation(analysis)

    with st.expander("Model card dan batas penggunaan"):
        st.markdown(
            """
- **Tujuan:** membandingkan klasifikasi status Y1/Y2 yang tercatat pada data,
  bukan meramalkan kejadian mendatang.
- **Unit/populasi:** satu baris per pasien dari keluaran Tahap 05; hanya pasien
  dengan umur valid menurut pipeline, sedikitnya satu kunjungan RJ, jenis kelamin
  L/P, dan flag komorbid RJ biner yang dianalisis.
- **Sensitivitas:** pasien dengan umur, jenis kelamin, dan komorbiditas valid tanpa
  syarat RJ, memakai komorbiditas dari seluruh kunjungan; hasil dilaporkan terpisah
  dari kohor utama.
- **Fitur utama:** umur per 10 tahun, jenis kelamin, dan HT, CHF, PPOK, serta PJK
  yang tercatat pada kunjungan RJ.
  `hari_kunjungan`, layanan RI, Y1/Y2 lain, serta komponen diagnosis pembentuk
  Y1 tidak dipakai sebagai fitur.
- **Model:** regresi logistik, Random Forest, dan Extra Trees dengan class weight.
  Parameter dipilih menggunakan PR-AUC pada CV terstratifikasi data train saja;
  performa akhir dihitung pada holdout terstratifikasi 75/25 dengan seed 42 dan
  ambang tetap 0,50.
- **Batas temporal:** tidak ada fitur yang langsung membentuk target atau ID pasien,
  dan split dilakukan per pasien. Namun urutan waktu pencatatan fitur terhadap Y1/Y2
  tidak ditetapkan; evaluasi ini hanya klasifikasi retrospektif, bukan prediksi
  prospektif bebas leakage temporal.
- **Batasan:** satu rumah sakit, label berupa riwayat tercatat, potensi bias
  pencatatan/pengamatan, sampel holdout tunggal, dan belum ada validasi eksternal.
  Karena class weight, skor probabilitas, Brier, dan kurva kalibrasi adalah keluaran
  eksploratif yang belum dikalibrasi untuk interpretasi probabilitas. Koefisien,
  feature importance, skor, dan metrik tidak menunjukkan sebab-akibat atau
  kegunaan klinis.
- **Penggunaan:** untuk demonstrasi dan diskusi penelitian saja. Jangan gunakan
  untuk diagnosis, skrining, keputusan perawatan, atau menyampaikan risiko kepada pasien.
"""
        )


main()
