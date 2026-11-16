import pandas as pd

from dm_analysis.config import DIAGNOSIS_MAPPING, UNCLASSIFIED_LABEL


def classify_diabetes(data: pd.DataFrame) -> pd.DataFrame:
    """Memetakan diagnosis hanya dengan mapping eksplisit yang telah divalidasi."""
    result = data.copy()
    normalized_mapping = {
        str(diagnosis).strip().casefold(): category
        for diagnosis, category in DIAGNOSIS_MAPPING.items()
    }

    if "dm_type" not in result.columns:
        result["dm_type"] = result["diagnosis"].map(
            lambda diagnosis: normalized_mapping.get(
                str(diagnosis).strip().casefold(), UNCLASSIFIED_LABEL
            )
        )
    else:
        result["dm_type"] = result["dm_type"].astype("string").str.strip()
        missing_type = result["dm_type"].isna() | result["dm_type"].eq("")
        mapped = result["diagnosis"].map(
            lambda diagnosis: normalized_mapping.get(
                str(diagnosis).strip().casefold(), UNCLASSIFIED_LABEL
            )
        )
        result.loc[missing_type, "dm_type"] = mapped.loc[missing_type]

    result["dm_type"] = result["dm_type"].fillna(UNCLASSIFIED_LABEL)
    return result
