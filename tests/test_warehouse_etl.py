import sqlite3
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from etl.load_warehouse import load_warehouse


class WarehouseEtlTests(unittest.TestCase):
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
                "hari_kunjungan": [2, 1],
            }
        )
        self.visits = pd.DataFrame(
            {
                "id_pasien": ["P0001", "P0001", "P0002"],
                "layanan": ["RJ", "RJ", "RI"],
                "tgl_masuk": ["2024-01-03", "2024-01-03", "2024-02-04"],
                "unit": ["Poli", "Poli", "Rawat Inap"],
                "poli": ["Penyakit Dalam", "Penyakit Dalam", ""],
                "Y1": [1, 1, 0],
                "Y2": [0, 0, 1],
                "ada_ulkus": [1, 1, 0],
                "ada_neuropati": [0, 0, 0],
                "ada_retinopati": [0, 0, 0],
                "ada_nefropati": [0, 0, 0],
                "ada_ckd": [0, 0, 0],
                "ada_ht": [1, 0, 0],
                "ada_chf": [0, 0, 0],
                "ada_ppok": [0, 0, 1],
                "ada_pjk": [0, 0, 0],
                "lama_rawat_hari": ["", "2", "3"],
            }
        )

    def test_loads_patient_and_visit_grains_with_dimensions(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "warehouse.sqlite"

            counts = load_warehouse(self.patients, self.visits, database)

            connection = sqlite3.connect(database)
            try:
                fact_visits = connection.execute(
                    "SELECT COUNT(*) FROM fact_visit"
                ).fetchone()[0]
                same_day_visits = connection.execute(
                    """SELECT COUNT(*) FROM fact_visit
                       WHERE date_key = 20240103"""
                ).fetchone()[0]
                patient_outcomes = connection.execute(
                    """SELECT y1_complication_history, y2_inpatient_history
                       FROM fact_patient_outcome ORDER BY patient_key"""
                ).fetchall()
                dimensions = connection.execute(
                    """SELECT COUNT(*) FROM dim_patient"""
                ).fetchone()[0]
            finally:
                connection.close()

        self.assertEqual(counts["visits"], 3)
        self.assertEqual(counts["dates"], 2)
        self.assertEqual(fact_visits, 3)
        self.assertEqual(same_day_visits, 2)
        self.assertEqual(patient_outcomes, [(1, 0), (0, 1)])
        self.assertEqual(dimensions, 2)

    def test_rejects_orphan_visits_without_creating_warehouse_rows(self):
        visits = self.visits.copy()
        visits.loc[0, "id_pasien"] = "P9999"
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "warehouse.sqlite"

            with self.assertRaisesRegex(ValueError, "tidak ada pada tabel pasien"):
                load_warehouse(self.patients, visits, database)

            self.assertFalse(database.exists())

    def test_rejects_non_binary_condition_flags(self):
        visits = self.visits.copy()
        visits.loc[0, "ada_ulkus"] = 2
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "warehouse.sqlite"

            with self.assertRaisesRegex(ValueError, "ada_ulkus"):
                load_warehouse(self.patients, visits, database)

    def test_rejects_patient_targets_that_do_not_match_visit_definitions(self):
        for column, message in (
            ("Y1", "flag komplikasi"),
            ("Y2", "layanan RI"),
        ):
            patients = self.patients.copy()
            patients.loc[0, column] = 1 - patients.loc[0, column]
            visits = self.visits.copy()
            visits.loc[visits["id_pasien"] == "P0001", column] = patients.loc[0, column]
            with tempfile.TemporaryDirectory() as directory:
                database = Path(directory) / "warehouse.sqlite"

                with self.assertRaisesRegex(ValueError, message):
                    load_warehouse(patients, visits, database)

    def test_rejects_patient_without_any_visit(self):
        visits = self.visits.loc[self.visits["id_pasien"] != "P0002"]
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "warehouse.sqlite"

            with self.assertRaisesRegex(ValueError, "tanpa kunjungan"):
                load_warehouse(self.patients, visits, database)
