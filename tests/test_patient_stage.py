import importlib.util
from pathlib import Path
import unittest

import pandas as pd


SCRIPT = Path(__file__).resolve().parents[1] / "src" / "05_tabel_pasien.py"
SPEC = importlib.util.spec_from_file_location("stage05_patients", SCRIPT)
stage05 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stage05)


class PatientStageTests(unittest.TestCase):
    def setUp(self):
        self.visits = pd.DataFrame(
            [
                self._visit("P0001", "2024-02-02", age="60", service="RI", ht="1"),
                self._visit(
                    "P0001", "2024-01-01", age="59", ulcer="1", ckd="1",
                    ht="1", chf="1",
                ),
                self._visit("P0001", "2024-01-01", age="59"),
                self._visit(
                    "P0002", "2024-03-01", age="17", unusual="True"
                ),
                self._visit("P0003", "2024-04-01", age=None, pjk="1"),
            ]
        )

    @staticmethod
    def _visit(
        patient_id,
        date,
        age="50",
        service="RJ",
        unusual="False",
        ulcer="0",
        neuropathy="0",
        retinopathy="0",
        nephropathy="0",
        ckd="0",
        ht="0",
        chf="0",
        ppok="0",
        pjk="0",
    ):
        return {
            "id_pasien": patient_id,
            "jk": "L",
            "umur_tahun": age,
            "umur_tidak_wajar": unusual,
            "layanan": service,
            "tgl_masuk": date,
            "ada_ulkus": ulcer,
            "ada_neuropati": neuropathy,
            "ada_retinopati": retinopathy,
            "ada_nefropati": nephropathy,
            "ada_ckd": ckd,
            "ada_ht": ht,
            "ada_chf": chf,
            "ada_ppok": ppok,
            "ada_pjk": pjk,
        }

    def test_patient_targets_factors_and_unique_visit_days(self):
        patients, clean_visits, _ = stage05.aggregate_visits(self.visits)
        p1 = patients.set_index("id_pasien").loc["P0001"]

        self.assertEqual(len(patients), 3)
        self.assertEqual((p1["Y1"], p1["Y2"]), (1, 1))
        self.assertEqual((p1["ht"], p1["chf"], p1["ppok"], p1["pjk"]), (1, 1, 0, 0))
        self.assertEqual(p1["jumlah_komorbid"], 2)
        self.assertEqual(p1["hari_kunjungan"], 2)
        self.assertEqual(p1["umur_pertama"], 59)
        self.assertEqual(p1["kelompok_umur_pertama"], "50-59")
        self.assertNotIn("ada_ckd", patients.columns)
        self.assertEqual(len(clean_visits), len(self.visits))
        self.assertTrue(patients[["Y1", "Y2"]].notna().all().all())

    def test_unusual_and_missing_ages_are_retained_and_marked(self):
        patients, _, quality = stage05.aggregate_visits(self.visits)
        indexed = patients.set_index("id_pasien")

        self.assertTrue(indexed.loc["P0002", "umur_tidak_wajar"])
        self.assertEqual(indexed.loc["P0002", "kelompok_umur_pertama"], "<40")
        self.assertTrue(pd.isna(indexed.loc["P0003", "umur_pertama"]))
        self.assertEqual(indexed.loc["P0003", "kelompok_umur_pertama"], "TIDAK DIKETAHUI")
        self.assertEqual(quality["umur_tidak_wajar_pasien"], 1)

    def test_missing_source_flags_are_rejected(self):
        visits = self.visits.copy()
        visits.loc[0, "ada_ckd"] = None

        with self.assertRaisesRegex(ValueError, "ada_ckd harus berisi nilai 0 atau 1"):
            stage05.aggregate_visits(visits)

    def test_empty_gender_is_rejected(self):
        visits = self.visits.copy()
        visits.loc[0, "jk"] = " "

        with self.assertRaisesRegex(ValueError, "Kolom jk berisi nilai kosong"):
            stage05.aggregate_visits(visits)

    def test_age_group_boundaries(self):
        self.assertEqual(stage05._age_group(39), "<40")
        self.assertEqual(stage05._age_group(40), "40-49")
        self.assertEqual(stage05._age_group(50), "50-59")
        self.assertEqual(stage05._age_group(60), "60-69")
        self.assertEqual(stage05._age_group(70), ">=70")


if __name__ == "__main__":
    unittest.main()
