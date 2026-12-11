import unittest

import pandas as pd

from src.dm_analysis import kualitas as kq


class KualitasDataTests(unittest.TestCase):
    def setUp(self):
        self.pasien = pd.DataFrame(
            {
                "id_pasien": ["P1", "P2", "P3", "P4"],
                "jk": ["L", "P", "L", "P"],
                "umur_pertama": [50, None, 61, 45],
                "umur_tidak_wajar": [False, True, "True", "False"],
                "Y1": [1, 0, 0, 1],
                "Y2": [0, 0, 1, 1],
            }
        )
        self.kunjungan = pd.DataFrame(
            {
                "id_pasien": ["P1", "P1", "P2", "P3"],
                "layanan": ["RJ", "RI", "RJ", "RJ"],
                "tgl_masuk": pd.to_datetime(["2024-01-01"] * 4),
                "poli": ["A", None, "A", "B"],
                "id_pasien_ragu": [False, True, False, False],
                "kunjungan_ganda_hari": ["False", "False", "True", "False"],
            }
        )

    def test_kelengkapan_pasien_has_denominator_and_marks_missing_columns(self):
        result = kq.kelengkapan_pasien(self.pasien).set_index("Variabel")

        self.assertTrue((result["Penyebut"] == 4).all())
        self.assertEqual(result.loc["umur_pertama", "Kosong"], 1)
        self.assertEqual(result.loc["umur_pertama", "Persen kosong"], 25.0)
        self.assertEqual(result.loc["Y1", "Status"], "Lengkap")
        self.assertEqual(result.loc["hari_kunjungan", "Status"], "Kolom tidak tersedia")

    def test_kelengkapan_kunjungan_reports_optional_columns(self):
        result = kq.kelengkapan_kunjungan(self.kunjungan).set_index("Variabel")

        self.assertEqual(result.loc["poli", "Kosong"], 1)
        self.assertEqual(result.loc["unit", "Status"], "Kolom tidak tersedia")
        self.assertEqual(result.loc["layanan", "Penyebut"], 4)

    def test_flag_pasien_counts_patients_with_mixed_boolean_formats(self):
        result = kq.flag_pasien(self.pasien)

        self.assertEqual(result.loc[0, "Pasien terdampak"], 2)
        self.assertEqual(result.loc[0, "Penyebut"], 4)

    def test_flag_pasien_empty_when_column_missing(self):
        result = kq.flag_pasien(self.pasien.drop(columns="umur_tidak_wajar"))

        self.assertTrue(result.empty)

    def test_flag_kunjungan_counts_rows_and_distinct_patients(self):
        result = kq.flag_kunjungan(self.kunjungan).set_index("Masalah")

        self.assertEqual(result.loc["ID pasien ragu", "Baris kunjungan"], 1)
        self.assertEqual(result.loc["ID pasien ragu", "Pasien terdampak"], 1)
        self.assertEqual(
            result.loc["Kunjungan ganda pada hari yang sama", "Pasien terdampak"], 1
        )

    def test_pasien_tanpa_kunjungan(self):
        self.assertEqual(kq.pasien_tanpa_kunjungan(self.pasien, self.kunjungan), 1)

    def test_pipeline_ringkasan_lists_five_stages_without_patient_data(self):
        result = kq.pipeline_ringkasan()

        self.assertEqual(len(result), 5)
        self.assertEqual(list(result["Tahap"])[0][:2], "01")
        self.assertEqual(list(result["Tahap"])[-1][:2], "05")


if __name__ == "__main__":
    unittest.main()
