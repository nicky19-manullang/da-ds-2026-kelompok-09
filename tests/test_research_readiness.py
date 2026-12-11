import unittest

import pandas as pd

from src.dm_analysis.readiness import (
    event_per_feature,
    missing_data_summary,
    quality_flag_summary,
    target_summary,
    target_overlap,
    y1_by_observation_days,
)


class ResearchReadinessTests(unittest.TestCase):
    def setUp(self):
        self.patients = pd.DataFrame(
            {
                "id_pasien": ["P1", "P2", "P3", "P4", "P5"],
                "Y1": [1, 0, 1, 0, 1],
                "Y2": [0, 0, 1, 1, 1],
                "hari_kunjungan": [1, 1, 3, 5, 10],
                "umur_pertama": [40, None, 60, 55, 33],
            }
        )

    def test_target_overlap_counts_each_patient_once(self):
        overlap = target_overlap(self.patients)

        self.assertEqual(overlap.loc[0, 0], 1)
        self.assertEqual(overlap.loc[0, 1], 1)
        self.assertEqual(overlap.loc[1, 0], 1)
        self.assertEqual(overlap.loc[1, 1], 2)

    def test_target_summary_reports_denominator_and_percentage(self):
        result = target_summary(self.patients).set_index("Target")

        self.assertEqual(result.loc["Y1", "Kejadian positif"], 3)
        self.assertEqual(result.loc["Y1", "N pasien"], 5)
        self.assertEqual(result.loc["Y1", "Persentase"], 60.0)
        self.assertEqual(result.loc["Y2", "Persentase"], 60.0)

    def test_events_per_feature_uses_target_positive_counts(self):
        result = event_per_feature(self.patients, feature_count=2).set_index("Target")

        self.assertEqual(result.loc["Y1", "Kejadian positif"], 3)
        self.assertEqual(result.loc["Y1", "Kejadian per fitur"], 1.5)
        self.assertEqual(result.loc["Y2", "Kejadian positif"], 3)

    def test_events_per_feature_rejects_zero_predictors(self):
        with self.assertRaisesRegex(ValueError, "lebih besar dari nol"):
            event_per_feature(self.patients, feature_count=0)

    def test_observation_day_summary_has_denominators_and_percentages(self):
        result = y1_by_observation_days(self.patients).set_index("Hari kunjungan")

        self.assertEqual(result.loc["1", "pasien"], 2)
        self.assertEqual(result.loc["1", "komplikasi"], 1)
        self.assertEqual(result.loc["1", "persentase"], 50.0)
        self.assertEqual(result.loc["10+", "pasien"], 1)
        self.assertEqual(result.loc["10+", "persentase"], 100.0)

    def test_missing_summary_reports_missing_and_unavailable_columns(self):
        result = missing_data_summary(
            self.patients, ["umur_pertama", "kolom_tidak_ada"]
        ).set_index("Variabel")

        self.assertEqual(result.loc["umur_pertama", "Kosong"], 1)
        self.assertEqual(result.loc["umur_pertama", "N pasien"], 5)
        self.assertEqual(result.loc["umur_pertama", "Persen kosong"], 20.0)
        self.assertEqual(result.loc["kolom_tidak_ada", "Status"], "Kolom tidak tersedia")
        self.assertTrue(pd.isna(result.loc["kolom_tidak_ada", "N pasien"]))

    def test_quality_flags_count_rows_and_distinct_patients(self):
        visits = pd.DataFrame(
            {
                "id_pasien": ["P1", "P1", "P2"],
                "kunjungan_ganda_hari": [True, "False", "True"],
            }
        )

        result = quality_flag_summary(visits).set_index("Masalah")

        self.assertEqual(
            result.loc["Kunjungan ganda pada hari yang sama", "Baris kunjungan"], 2
        )
        self.assertEqual(
            result.loc["Kunjungan ganda pada hari yang sama", "Pasien terdampak"], 2
        )


if __name__ == "__main__":
    unittest.main()
