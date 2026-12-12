"""Research-only classifiers for recorded Y1/Y2 history status."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import calibration_curve
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split

from src.dm_analysis import faktor

TARGETS = ("Y1", "Y2")
COMORBIDITIES = ("ht", "chf", "ppok", "pjk")
FEATURE_COLUMNS = ("umur_per10", "jk_P", *COMORBIDITIES)
FEATURE_LABELS = {
    "umur_per10": "Umur (per 10 tahun)",
    "jk_P": "Perempuan (vs laki-laki)",
    "ht": "Hipertensi (HT)",
    "chf": "Gagal jantung (CHF)",
    "ppok": "PPOK",
    "pjk": "PJK",
}
MODEL_LOGISTIC = "logistic"
MODEL_FOREST = "random_forest"
MODEL_EXTRA_TREES = "extra_trees"
MODEL_LABELS = {
    MODEL_LOGISTIC: "Regresi logistik (baseline)",
    MODEL_FOREST: "Random Forest",
    MODEL_EXTRA_TREES: "Extra Trees",
}
MODEL_PARAMETER_GRIDS = {
    MODEL_LOGISTIC: {"C": [0.1, 1.0, 10.0]},
    MODEL_FOREST: {"max_depth": [None, 8], "min_samples_leaf": [3, 8]},
    MODEL_EXTRA_TREES: {"max_depth": [None, 8], "min_samples_leaf": [3, 8]},
}
RANDOM_STATE = 42
TEST_SIZE = 0.25
MIN_PER_CLASS = 8
MAX_CV_FOLDS = 5


class InsufficientClassData(ValueError):
    """Raised when a stratified holdout cannot be evaluated meaningfully."""


@dataclass
class PreparedModelData:
    features: pd.DataFrame
    targets: pd.DataFrame
    cohort_summary: dict[str, int]
    cohort_flow: list[dict[str, int | str]]


@dataclass
class ModelEvaluation:
    metrics: dict[str, float]
    confusion: np.ndarray
    false_positive_rate: np.ndarray
    true_positive_rate: np.ndarray
    calibration: pd.DataFrame
    feature_summary: pd.DataFrame
    test_estimator: Any
    full_estimator: Any
    n_train: int
    n_test: int
    positive_train: int
    positive_test: int
    cv_average_precision: float
    cv_folds: int
    best_params: dict[str, Any]
    false_positive: int
    false_negative: int


@dataclass
class ClassificationAnalysis:
    prepared: PreparedModelData
    target_results: dict[str, dict[str, ModelEvaluation]]
    target_errors: dict[str, str]
    sensitivity_prepared: PreparedModelData
    sensitivity_target_results: dict[str, dict[str, ModelEvaluation]]
    sensitivity_target_errors: dict[str, str]


def _prepare_model_data_from_table(
    table: pd.DataFrame, *, require_rj: bool
) -> PreparedModelData:
    for target in TARGETS:
        values = pd.to_numeric(table[target], errors="coerce")
        if values.isna().any() or not values.isin([0, 1]).all():
            raise ValueError(f"Target {target} harus berupa nilai biner 0/1.")
        table[target] = values.astype("int8")

    age = pd.to_numeric(table["umur_pertama"], errors="coerce")
    valid_age = table["umur_valid"] & age.notna()
    valid_gender = table["jk"].isin(["L", "P"])
    has_rj = table["punya_rj"].eq(1)

    numeric_comorbidities = pd.DataFrame(index=table.index)
    valid_flags = pd.Series(True, index=table.index)
    for column in COMORBIDITIES:
        source_column = f"{column}_rj" if require_rj else column
        values = pd.to_numeric(table[source_column], errors="coerce")
        valid_flags &= values.isin([0, 1])
        numeric_comorbidities[column] = values

    eligible = valid_age & valid_gender & valid_flags
    if require_rj:
        eligible &= has_rj
    if not eligible.any():
        population = "kohor RJ" if require_rj else "kohor sensitivitas"
        raise ValueError(
            f"Tidak ada pasien yang memenuhi kriteria umur, jenis kelamin, "
            f"dan fitur untuk {population}."
        )

    features = pd.DataFrame(
        {
            "umur_per10": age.loc[eligible] / 10.0,
            "jk_P": table.loc[eligible, "jk"].eq("P").astype("int8"),
            **{
                column: numeric_comorbidities.loc[eligible, column].astype("int8")
                for column in COMORBIDITIES
            },
        }
    ).loc[:, FEATURE_COLUMNS].reset_index(drop=True)
    targets = table.loc[eligible, list(TARGETS)].reset_index(drop=True)

    age_missing = age.isna()
    age_unusual = table["umur_tidak_wajar"]
    age_rj_eligible = valid_age & (has_rj if require_rj else True)
    gender_eligible = age_rj_eligible & valid_gender
    flags_eligible = gender_eligible & valid_flags
    cohort_summary = {
        "total": int(len(table)),
        "eligible": int(eligible.sum()),
        "excluded": int((~eligible).sum()),
        "invalid_age": int((~valid_age).sum()),
        "age_missing": int(age_missing.sum()),
        "age_unusual": int(age_unusual.sum()),
        "age_missing_and_unusual": int((age_missing & age_unusual).sum()),
        "no_rj": int((~has_rj).sum()),
        "no_rj_with_valid_age": int((valid_age & ~has_rj).sum()),
        "invalid_age_and_no_rj": int((~valid_age & ~has_rj).sum()),
        "invalid_gender": int((~valid_gender).sum()),
        "invalid_gender_after_age_rj": int((age_rj_eligible & ~valid_gender).sum()),
        "invalid_comorbidities": int(
            ((~valid_flags) & (has_rj if require_rj else True)).sum()
        ),
        "invalid_comorbidities_after_age_rj_gender": int(
            (gender_eligible & ~valid_flags).sum()
        ),
    }
    rj_label = "Memiliki rawat jalan" if require_rj else "Kohor umur valid (RJ tidak disyaratkan)"
    cohort_flow = [
        {"Tahap": "Pasien pada tabel Tahap 05", "n": int(len(table))},
        {"Tahap": "Umur valid", "n": int(valid_age.sum())},
        {"Tahap": rj_label, "n": int(age_rj_eligible.sum())},
        {"Tahap": "Jenis kelamin valid", "n": int(gender_eligible.sum())},
        {"Tahap": "Flag komorbid valid", "n": int(flags_eligible.sum())},
        {"Tahap": "Masuk analisis", "n": int(eligible.sum())},
    ]
    return PreparedModelData(features, targets, cohort_summary, cohort_flow)


def prepare_model_data(
    patients: pd.DataFrame, visits: pd.DataFrame
) -> PreparedModelData:
    """Prepare the approved primary cohort: valid age and at least one RJ visit."""
    table = faktor.siapkan_tabel_analisis(patients, visits)
    return _prepare_model_data_from_table(table, require_rj=True)


def prepare_sensitivity_model_data(
    patients: pd.DataFrame, visits: pd.DataFrame
) -> PreparedModelData:
    """Prepare valid-age patients without an RJ requirement, using all-visit flags."""
    table = faktor.siapkan_tabel_analisis(patients, visits)
    return _prepare_model_data_from_table(table, require_rj=False)


def _new_estimators() -> dict[str, Any]:
    return {
        MODEL_LOGISTIC: LogisticRegression(
            max_iter=1000, solver="liblinear", class_weight="balanced"
        ),
        MODEL_FOREST: RandomForestClassifier(
            n_estimators=100,
            min_samples_leaf=3,
            class_weight="balanced_subsample",
            random_state=RANDOM_STATE,
            n_jobs=1,
        ),
        MODEL_EXTRA_TREES: ExtraTreesClassifier(
            n_estimators=100,
            min_samples_leaf=3,
            class_weight="balanced",
            random_state=RANDOM_STATE,
            n_jobs=1,
        ),
    }


def _feature_summary(model_key: str, estimator: Any) -> pd.DataFrame:
    if model_key == MODEL_LOGISTIC:
        coefficients = np.asarray(estimator.coef_).ravel()
        return pd.DataFrame(
            {
                "Fitur": [FEATURE_LABELS[column] for column in FEATURE_COLUMNS],
                "Koefisien": coefficients,
                "OR model (exp beta)": np.exp(np.clip(coefficients, -30, 30)),
            }
        )

    importances = np.asarray(estimator.feature_importances_)
    return (
        pd.DataFrame(
            {
                "Fitur": [FEATURE_LABELS[column] for column in FEATURE_COLUMNS],
                "Kepentingan relatif": importances,
            }
        )
        .sort_values("Kepentingan relatif", ascending=False)
        .reset_index(drop=True)
    )


def _evaluate_one_target(
    features: pd.DataFrame, target: pd.Series, target_name: str
) -> dict[str, ModelEvaluation]:
    counts = target.value_counts()
    if len(counts) != 2 or int(counts.min()) < MIN_PER_CLASS:
        raise InsufficientClassData(
            f"{target_name} memerlukan sedikitnya {MIN_PER_CLASS} pasien pada "
            "masing-masing kelas untuk evaluasi holdout 75/25."
        )

    x_train, x_test, y_train, y_test = train_test_split(
        features,
        target,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=target,
    )
    results: dict[str, ModelEvaluation] = {}

    cv_folds = min(MAX_CV_FOLDS, int(y_train.value_counts().min()))
    if cv_folds < 2:
        raise InsufficientClassData(
            f"{target_name} memerlukan sedikitnya dua pasien per kelas pada data train."
        )
    cv = StratifiedKFold(
        n_splits=cv_folds, shuffle=True, random_state=RANDOM_STATE
    )
    for model_key, estimator in _new_estimators().items():
        search = GridSearchCV(
            estimator=estimator,
            param_grid=MODEL_PARAMETER_GRIDS[model_key],
            scoring="average_precision",
            cv=cv,
            n_jobs=1,
            refit=True,
        )
        search.fit(x_train, y_train)
        fitted = search.best_estimator_
        probabilities = fitted.predict_proba(x_test)[:, 1]
        predictions = (probabilities >= 0.5).astype("int8")
        matrix = confusion_matrix(y_test, predictions, labels=[0, 1])
        tn, fp, fn, _ = matrix.ravel()
        fpr, tpr, _ = roc_curve(y_test, probabilities)
        calibration_true, calibration_predicted = calibration_curve(
            y_test, probabilities, n_bins=5, strategy="quantile"
        )
        full_estimator = clone(search.best_estimator_).fit(features, target)

        results[model_key] = ModelEvaluation(
            metrics={
                "accuracy": float(accuracy_score(y_test, predictions)),
                "balanced_accuracy": float(
                    balanced_accuracy_score(y_test, predictions)
                ),
                "sensitivity": float(recall_score(y_test, predictions, zero_division=0)),
                "specificity": float(tn / (tn + fp)) if tn + fp else float("nan"),
                "precision": float(
                    precision_score(y_test, predictions, zero_division=0)
                ),
                "f1": float(f1_score(y_test, predictions, zero_division=0)),
                "roc_auc": float(roc_auc_score(y_test, probabilities)),
                "pr_auc": float(average_precision_score(y_test, probabilities)),
                "brier": float(brier_score_loss(y_test, probabilities)),
            },
            confusion=matrix,
            false_positive_rate=fpr,
            true_positive_rate=tpr,
            calibration=pd.DataFrame(
                {
                    "Prediksi rata-rata": calibration_predicted,
                    "Proporsi aktual": calibration_true,
                }
            ),
            feature_summary=_feature_summary(model_key, fitted),
            test_estimator=fitted,
            full_estimator=full_estimator,
            n_train=int(len(y_train)),
            n_test=int(len(y_test)),
            positive_train=int(y_train.sum()),
            positive_test=int(y_test.sum()),
            cv_average_precision=float(search.best_score_),
            cv_folds=cv_folds,
            best_params=dict(search.best_params_),
            false_positive=int(fp),
            false_negative=int(fn),
        )

    return results


def evaluate_models(
    patients: pd.DataFrame, visits: pd.DataFrame
) -> ClassificationAnalysis:
    """Evaluate the primary RJ cohort and the prespecified all-valid-age sensitivity."""
    table = faktor.siapkan_tabel_analisis(patients, visits)
    prepared = _prepare_model_data_from_table(table, require_rj=True)
    sensitivity_prepared = _prepare_model_data_from_table(table, require_rj=False)

    def evaluate_prepared(
        data: PreparedModelData,
    ) -> tuple[dict[str, dict[str, ModelEvaluation]], dict[str, str]]:
        results: dict[str, dict[str, ModelEvaluation]] = {}
        errors: dict[str, str] = {}
        for target in TARGETS:
            try:
                results[target] = _evaluate_one_target(
                    data.features, data.targets[target], target
                )
            except InsufficientClassData as exc:
                errors[target] = str(exc)
        return results, errors

    results, errors = evaluate_prepared(prepared)
    sensitivity_results, sensitivity_errors = evaluate_prepared(sensitivity_prepared)
    return ClassificationAnalysis(
        prepared=prepared,
        target_results=results,
        target_errors=errors,
        sensitivity_prepared=sensitivity_prepared,
        sensitivity_target_results=sensitivity_results,
        sensitivity_target_errors=sensitivity_errors,
    )


def simulation_features(
    age: int,
    gender: str,
    *,
    ht: bool,
    chf: bool,
    ppok: bool,
    pjk: bool,
) -> pd.DataFrame:
    """Build one hypothetical profile using the exact training feature schema."""
    if not 18 <= age <= 100:
        raise ValueError("Umur simulasi harus antara 18 dan 100 tahun.")
    if gender not in {"L", "P"}:
        raise ValueError("Jenis kelamin simulasi harus L atau P.")
    return pd.DataFrame(
        [
            {
                "umur_per10": age / 10.0,
                "jk_P": int(gender == "P"),
                "ht": int(ht),
                "chf": int(chf),
                "ppok": int(ppok),
                "pjk": int(pjk),
            }
        ],
        columns=FEATURE_COLUMNS,
    )
