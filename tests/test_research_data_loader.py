import tempfile
import unittest
from pathlib import Path

import pandas as pd

from utils import muat_data_penelitian


class ResearchDataLoaderTests(unittest.TestCase):
    def setUp(self):
        self.patients = pd.DataFrame(
            {
                "id_pasien": ["P0001", "P0002"],
                "jk": ["L", "P"],
                "umur_pertama": [52, 48],
                "kelompok_umur_pertama": ["50-59", "40-49"],
                "umur_tidak_wajar": [False, False],
                "Y1": [1, 0],
                "Y2": [0, 1],
                "ht": [1, 0],
                "chf": [0, 0],
                "ppok": [0, 1],
                "pjk": [0, 0],
                "jumlah_komorbid": [1, 1],
                "hari_kunjungan": [3, 2],
            }
        )
        self.visits = pd.DataFrame(
            {
                "id_pasien": ["P0001", "P0002"],
                "layanan": ["RJ", "RI"],
                "tgl_masuk": ["2024-01-03", "2024-02-04"],
            }
        )

    def _write_tables(self, directory, patients=None, visits=None):
        patients_path = Path(directory) / "pasien_bersih.csv"
        visits_path = Path(directory) / "kunjungan_bersih.csv"
        (patients if patients is not None else self.patients).to_csv(
            patients_path, index=False
        )
        (visits if visits is not None else self.visits).to_csv(
            visits_path, index=False
        )
        return patients_path, visits_path

    def test_loads_valid_stage_five_tables_and_normalizes_types(self):
        with tempfile.TemporaryDirectory() as directory:
            patients_path, visits_path = self._write_tables(directory)

            patients, visits = muat_data_penelitian(patients_path, visits_path)

        self.assertEqual(patients["id_pasien"].tolist(), ["P0001", "P0002"])
        self.assertEqual(patients["Y1"].tolist(), [1, 0])
        self.assertEqual(patients["Y1"].dtype, "int8")
        self.assertEqual(visits["layanan"].tolist(), ["RJ", "RI"])
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(visits["tgl_masuk"]))

    def test_missing_file_does_not_fall_back_to_demo_data(self):
        with tempfile.TemporaryDirectory() as directory:
            patients_path, visits_path = self._write_tables(directory)
            visits_path.unlink()

            with self.assertRaisesRegex(FileNotFoundError, "Data penelitian Tahap 05"):
                muat_data_penelitian(patients_path, visits_path)

    def test_missing_required_column_is_reported(self):
        patients = self.patients.drop(columns=["Y2"])
        with tempfile.TemporaryDirectory() as directory:
            patients_path, visits_path = self._write_tables(
                directory, patients=patients
            )

            with self.assertRaisesRegex(ValueError, "tabel pasien: Y2"):
                muat_data_penelitian(patients_path, visits_path)

    def test_non_binary_target_is_rejected(self):
        patients = self.patients.copy()
        patients.loc[0, "Y1"] = 2
        with tempfile.TemporaryDirectory() as directory:
            patients_path, visits_path = self._write_tables(
                directory, patients=patients
            )

            with self.assertRaisesRegex(ValueError, "Y1 harus berisi nilai 0 atau 1"):
                muat_data_penelitian(patients_path, visits_path)

    def test_orphan_visit_is_rejected(self):
        visits = self.visits.copy()
        visits.loc[0, "id_pasien"] = "P9999"
        with tempfile.TemporaryDirectory() as directory:
            patients_path, visits_path = self._write_tables(
                directory, visits=visits
            )

            with self.assertRaisesRegex(ValueError, "tidak ada pada tabel pasien"):
                muat_data_penelitian(patients_path, visits_path)


if __name__ == "__main__":
    unittest.main()
