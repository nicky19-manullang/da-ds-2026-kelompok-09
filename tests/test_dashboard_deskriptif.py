import unittest

import pandas as pd

from src.dm_analysis.descriptive import (
    dashboard_summary,
    filter_visits_by_service,
    location_visit_counts,
    monthly_visit_counts,
    patient_flag_summary,
    patient_category_counts,
    patient_profile_summary,
    service_visit_counts,
    visit_history_summary,
    visits_per_patient,
)


class DashboardDeskriptifTests(unittest.TestCase):
    def setUp(self):
        self.pasien = pd.DataFrame(
            {
                "id_pasien": ["A", "B", "C"],
                "Y1": [1, 0, 1],
                "Y2": [0, 1, 1],
                "ht": [1, 0, 1],
                "umur_tidak_wajar": [True, False, True],
                "umur_pertama": [52, 48, pd.NA],
                "jk": ["L", "P", "L"],
                "kelompok_umur_pertama": ["50-59", "40-49", "TIDAK DIKETAHUI"],
            }
        )
        self.kunjungan = pd.DataFrame(
            {
                "id_pasien": ["A", "A", "B"],
                "layanan": ["RJ", "RI", "RJ"],
                "tgl_masuk": pd.to_datetime(
                    ["2024-01-03", "2024-01-18", "2024-02-04"]
                ),
                "ada_ulkus": [0, 1, 1],
                "poli": ["Penyakit Dalam", "Penyakit Dalam", "Jantung"],
            }
        )

    def test_patient_status_is_counted_once_per_patient(self):
        summary = patient_flag_summary(self.pasien, "Y2")

        self.assertEqual(summary, {"jumlah": 2, "persentase": 200 / 3, "total": 3})

    def test_visit_complication_counts_patients_with_any_positive_visit(self):
        summary = visit_history_summary(self.pasien, self.kunjungan, "ada_ulkus")

        self.assertEqual(summary, {"jumlah": 2, "persentase": 200 / 3, "total": 3})

    def test_service_filter_and_monthly_trend_count_visits(self):
        filtered = filter_visits_by_service(self.kunjungan, ["RJ"])

        self.assertEqual(len(filtered), 2)
        self.assertEqual(
            monthly_visit_counts(filtered)["jumlah_kunjungan"].tolist(), [1, 1]
        )
        self.assertEqual(
            service_visit_counts(self.kunjungan)["jumlah_kunjungan"].sum(), 3
        )

    def test_service_filter_does_not_change_patient_status_totals(self):
        all_data = dashboard_summary(self.pasien, self.kunjungan)
        rj_only = dashboard_summary(
            self.pasien, filter_visits_by_service(self.kunjungan, ["RJ"])
        )

        self.assertEqual(rj_only["kunjungan"], 2)
        self.assertEqual(rj_only["Y1"], all_data["Y1"])
        self.assertEqual(rj_only["Y2"], all_data["Y2"])

    def test_profile_counts_include_patients_without_selected_visits(self):
        filtered = filter_visits_by_service(self.kunjungan, ["RI"])

        self.assertEqual(visits_per_patient(self.pasien, filtered).tolist(), [1, 0, 0])

    def test_profile_summary_counts_single_visits_and_preserves_missing_age(self):
        summary = patient_profile_summary(self.pasien, self.kunjungan)

        self.assertEqual(summary["pasien_sekali_kunjungan"], 1)
        self.assertEqual(summary["pasien_umur_tidak_wajar"], 2)
        self.assertEqual(summary["pasien_umur_pertama_kosong"], 1)

    def test_optional_columns_are_reported_as_unavailable(self):
        self.assertIsNone(
            visit_history_summary(self.pasien, self.kunjungan, "ada_ckd")
        )
        self.assertIsNone(location_visit_counts(self.kunjungan, "unit"))
        poli = location_visit_counts(self.kunjungan, "poli")
        self.assertEqual(poli.iloc[0]["lokasi"], "Penyakit Dalam")
        self.assertEqual(poli.iloc[0]["jumlah_kunjungan"], 2)

    def test_demographic_categories_are_aggregated_without_patient_rows(self):
        ages = patient_category_counts(
            self.pasien,
            "kelompok_umur_pertama",
            labels={">=70": "≥70", "TIDAK DIKETAHUI": "Tidak diketahui"},
            order=["<40", "40-49", "50-59", "60-69", "≥70", "Tidak diketahui"],
        )
        genders = patient_category_counts(
            self.pasien, "jk", labels={"L": "Laki-laki", "P": "Perempuan"}
        )

        self.assertEqual(ages["jumlah_pasien"].sum(), 3)
        self.assertEqual(ages["kategori"].tolist(), ["40-49", "50-59", "Tidak diketahui"])
        self.assertEqual(set(genders["kategori"]), {"Laki-laki", "Perempuan"})

    def test_age_groups_are_labeled_and_ordered_as_defined(self):
        source = pd.DataFrame(
            {
                "kelompok_umur_pertama": [
                    "TIDAK DIKETAHUI",
                    ">=70",
                    "60-69",
                    "50-59",
                    "40-49",
                    "<40",
                ]
            }
        )

        ages = patient_category_counts(
            source,
            "kelompok_umur_pertama",
            labels={">=70": "≥70", "TIDAK DIKETAHUI": "Tidak diketahui"},
            order=["<40", "40-49", "50-59", "60-69", "≥70", "Tidak diketahui"],
        )

        self.assertEqual(
            ages["kategori"].tolist(),
            ["<40", "40-49", "50-59", "60-69", "≥70", "Tidak diketahui"],
        )


if __name__ == "__main__":
    unittest.main()
