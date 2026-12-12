from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.dm_analysis import classification_model as cm


FLAGS = [
    "ada_ulkus",
    "ada_neuropati",
    "ada_retinopati",
    "ada_nefropati",
    "ada_ckd",
    "ada_ht",
    "ada_chf",
    "ada_ppok",
    "ada_pjk",
]


def _synthetic_data(n=200):
    patients = []
    visits = []
    for index in range(n):
        patient_id = f"SYN-{index:04d}"
        y1 = int(index % 3 != 0)
        y2 = int(index % 5 in (0, 1))
        flags = {column: 0 for column in FLAGS}
        flags["ada_ulkus"] = y1
        flags["ada_ht"] = int(index % 4 == 0)
        flags["ada_chf"] = int(index % 7 == 0)
        flags["ada_ppok"] = int(index % 9 == 0)
        flags["ada_pjk"] = int(index % 11 == 0)
        patients.append(
            {
                "id_pasien": patient_id,
                "jk": "P" if index % 2 else "L",
                "umur_pertama": 25 + index % 65,
                "kelompok_umur_pertama": "40-49",
                "umur_tidak_wajar": False,
                "Y1": y1,
                "Y2": y2,
                "ht": flags["ada_ht"],
                "chf": flags["ada_chf"],
                "ppok": flags["ada_ppok"],
                "pjk": flags["ada_pjk"],
                "hari_kunjungan": 2 if y2 else 1,
            }
        )
        visit = {
            "id_pasien": patient_id,
            "layanan": "RJ",
            "tgl_masuk": f"2023-01-{index % 28 + 1:02d}",
            **flags,
        }
        visits.append(visit)
        if y2:
            visits.append(
                {
                    **visit,
                    "layanan": "RI",
                    "tgl_masuk": f"2023-02-{index % 28 + 1:02d}",
                }
            )
    return pd.DataFrame(patients), pd.DataFrame(visits)


def test_prepared_features_exclude_ids_targets_and_observation_count():
    patients, visits = _synthetic_data()

    prepared = cm.prepare_model_data(patients, visits)

    assert tuple(prepared.features.columns) == cm.FEATURE_COLUMNS
    assert len(prepared.features) == len(prepared.targets) == len(patients)
    assert "id_pasien" not in prepared.features
    assert not {"Y1", "Y2", "hari_kunjungan"} & set(prepared.features.columns)
    assert set(prepared.targets.columns) == {"Y1", "Y2"}


def test_primary_cohort_requires_rj_and_uses_rj_comorbidities():
    patients, visits = _synthetic_data()
    no_rj_id = patients.loc[1, "id_pasien"]
    visits = visits.loc[
        ~(
            visits["id_pasien"].eq(no_rj_id)
            & visits["layanan"].eq("RJ")
        )
    ].copy()
    visits.loc[
        visits["id_pasien"].eq("SYN-0004") & visits["layanan"].eq("RJ"),
        "ada_ht",
    ] = 0

    prepared = cm.prepare_model_data(patients, visits)

    assert prepared.cohort_summary["eligible"] == len(patients) - 1
    assert prepared.cohort_summary["no_rj"] == 1
    assert prepared.cohort_summary["invalid_comorbidities"] == 0
    assert prepared.features.loc[3, "ht"] == 0


def test_sensitivity_cohort_includes_no_rj_and_uses_all_visit_comorbidities():
    patients, visits = _synthetic_data()
    no_rj_id = patients.loc[1, "id_pasien"]
    visits = visits.loc[
        ~(
            visits["id_pasien"].eq(no_rj_id)
            & visits["layanan"].eq("RJ")
        )
    ].copy()
    visits.loc[
        visits["id_pasien"].eq("SYN-0004") & visits["layanan"].eq("RJ"),
        "ada_ht",
    ] = 0

    prepared = cm.prepare_sensitivity_model_data(patients, visits)

    assert prepared.cohort_summary["eligible"] == len(patients)
    assert prepared.cohort_summary["no_rj"] == 1
    assert prepared.features.loc[4, "ht"] == 1


def test_models_share_stratified_split_and_return_comparable_metrics():
    patients, visits = _synthetic_data()
    no_rj_id = patients.loc[1, "id_pasien"]
    visits = visits.loc[
        ~(visits["id_pasien"].eq(no_rj_id) & visits["layanan"].eq("RJ"))
    ].copy()

    analysis = cm.evaluate_models(patients, visits)

    assert set(analysis.target_results) == {"Y1", "Y2"}
    assert set(analysis.sensitivity_target_results) == {"Y1", "Y2"}
    assert analysis.prepared.cohort_summary["eligible"] == len(patients) - 1
    assert analysis.sensitivity_prepared.cohort_summary["eligible"] == len(patients)
    for results in analysis.target_results.values():
        assert set(results) == {
            cm.MODEL_LOGISTIC,
            cm.MODEL_FOREST,
            cm.MODEL_EXTRA_TREES,
        }
        assert len({result.n_train for result in results.values()}) == 1
        assert len({result.n_test for result in results.values()}) == 1
        for result in results.values():
            assert {"roc_auc", "pr_auc", "sensitivity", "specificity", "brier"} <= set(
                result.metrics
            )
            assert result.confusion.shape == (2, 2)
            assert result.cv_folds >= 2
            assert np.isfinite(result.cv_average_precision)
            assert result.best_params
            assert result.false_positive == int(result.confusion[0, 1])
            assert result.false_negative == int(result.confusion[1, 0])

    profile = cm.simulation_features(
        age=55, gender="P", ht=True, chf=False, ppok=False, pjk=True
    )
    score = analysis.target_results["Y1"][cm.MODEL_LOGISTIC].full_estimator.predict_proba(
        profile
    )[0, 1]
    assert 0 <= score <= 1


def test_invalid_age_is_excluded_and_reported():
    patients, visits = _synthetic_data()
    patients.loc[0, "umur_pertama"] = np.nan
    patients.loc[1, "umur_tidak_wajar"] = True
    no_rj_id = patients.loc[5, "id_pasien"]
    patients.loc[5, "umur_tidak_wajar"] = True
    visits = visits.loc[
        ~(visits["id_pasien"].eq(no_rj_id) & visits["layanan"].eq("RJ"))
    ].copy()

    prepared = cm.prepare_model_data(patients, visits)

    assert prepared.cohort_summary["total"] == len(patients)
    assert prepared.cohort_summary["eligible"] == len(patients) - 3
    assert prepared.cohort_summary["invalid_age"] == 3
    assert prepared.cohort_summary["age_missing"] == 1
    assert prepared.cohort_summary["age_unusual"] == 2
    assert prepared.cohort_summary["age_missing_and_unusual"] == 0
    assert prepared.cohort_summary["no_rj"] == 1
    assert prepared.cohort_summary["invalid_age_and_no_rj"] == 1
    assert prepared.cohort_flow[-1]["n"] == prepared.cohort_summary["eligible"]


def test_small_target_class_is_reported_as_unavailable():
    features = pd.DataFrame(
        np.zeros((20, len(cm.FEATURE_COLUMNS))),
        columns=cm.FEATURE_COLUMNS,
    )
    target = pd.Series([0] * 15 + [1] * 5)

    with pytest.raises(cm.InsufficientClassData, match="sedikitnya 8 pasien"):
        cm._evaluate_one_target(features, target, "Y1")


def test_simulation_rejects_invalid_values():
    with pytest.raises(ValueError, match="antara 18 dan 100"):
        cm.simulation_features(
            age=17, gender="L", ht=False, chf=False, ppok=False, pjk=False
        )
    with pytest.raises(ValueError, match="harus L atau P"):
        cm.simulation_features(
            age=55, gender="X", ht=False, chf=False, ppok=False, pjk=False
        )


def test_model_dashboard_renders_all_tabs_with_synthetic_data(monkeypatch):
    streamlit_testing = pytest.importorskip("streamlit.testing.v1")
    import utils

    patients, visits = _synthetic_data()
    monkeypatch.setattr(
        utils, "muat_data_penelitian", lambda: (patients.copy(), visits.copy())
    )
    page = Path(__file__).resolve().parents[1] / "halaman" / "model_klasifikasi.py"

    app = streamlit_testing.AppTest.from_file(str(page), default_timeout=180).run()

    assert not app.exception
    assert [tab.label for tab in app.tabs] == [
        "Y1 — Komplikasi",
        "Y2 — Rawat Inap",
        "Perbandingan",
        "Simulasi",
    ]
    assert any(
        "snapshot ini menghasilkan Y1=305" in item.value
        for item in app.warning
    )
