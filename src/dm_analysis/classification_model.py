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


def prepare_model_data(
    patients: pd.DataFrame, visits: pd.DataFrame
) -> PreparedModelData:
    """Validate Stage 05 labels and create an ID-free, complete-case feature table."""
    table = faktor.siapkan_tabel_analisis(patients, visits)

    for target in TARGETS:
        values = pd.to_numeric(table[target], errors="coerce")
        if values.isna().any() or not values.isin([0, 1]).all():
            raise ValueError(f"Target {target} harus berupa nilai biner 0/1.")
        table[target] = values.astype("int8")

    age = pd.to_numeric(table["umur_pertama"], errors="coerce")
    valid_age = table["umur_valid"] & age.between(18, 100)
    valid_gender = table["jk"].isin(["L", "P"])

    numeric_comorbidities = pd.DataFrame(index=table.index)
    valid_flags = pd.Series(True, index=table.index)
    for column in COMORBIDITIES:
        values = pd.to_numeric(table[column], errors="coerce")
        valid_flags &= values.isin([0, 1])
        numeric_comorbidities[column] = values

    eligible = valid_age & valid_gender & valid_flags
    if not eligible.any():
        raise ValueError("Tidak ada pasien dengan umur, jenis kelamin, dan fitur yang valid.")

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

    cohort_summary = {
        "total": int(len(table)),
        "eligible": int(eligible.sum()),
        "excluded": int((~eligible).sum()),
        "invalid_age": int((~valid_age).sum()),
        "invalid_gender": int((~valid_gender).sum()),
        "invalid_comorbidities": int((~valid_flags).sum()),
    }
    return PreparedModelData(features, targets, cohort_summary)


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
    """Tune three classifiers on train CV and score the same holdout per target."""
    prepared = prepare_model_data(patients, visits)
    results: dict[str, dict[str, ModelEvaluation]] = {}
    errors: dict[str, str] = {}
    for target in TARGETS:
        try:
            results[target] = _evaluate_one_target(
                prepared.features, prepared.targets[target], target
            )
        except InsufficientClassData as exc:
            errors[target] = str(exc)
    return ClassificationAnalysis(prepared, results, errors)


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
