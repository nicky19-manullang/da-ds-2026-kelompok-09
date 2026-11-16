import unittest
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dm_analysis.classification import classify_diabetes
from dm_analysis.data.cleaning import clean_patients


class PipelineTests(unittest.TestCase):
    def test_cleaning_normalizes_headers_and_rejects_invalid_rows(self) -> None:
        data = pd.DataFrame(
            {
                " Patient ID ": ["P001", None],
                "Visit Date": ["2024-01-02", "not-a-date"],
                "Diagnosis": ["DM", "DM"],
            }
        )

        cleaned, rejected = clean_patients(data)

        self.assertEqual(len(cleaned), 1)
        self.assertEqual(rejected, 1)
        self.assertEqual(cleaned.loc[0, "patient_id"], "P001")

    def test_unknown_diagnosis_is_not_assumed_to_be_a_dm_type(self) -> None:
        data = pd.DataFrame({"diagnosis": ["kode-yang-belum-dikenal"]})

        classified = classify_diabetes(data)

        self.assertEqual(classified.loc[0, "dm_type"], "Belum diklasifikasikan")


if __name__ == "__main__":
    unittest.main()
