import unittest

import pandas as pd

from src.dm_analysis import metode as mt
from src.dm_analysis.readiness import MODEL_FEATURES


class MetodeTests(unittest.TestCase):
    def test_feature_table_matches_readiness_model_features(self):
        table = mt.feature_table()

        self.assertEqual(table["Variabel"].tolist(), MODEL_FEATURES)
        self.assertTrue(table["Keterangan"].notna().all())
        self.assertNotIn("hari_kunjungan", table["Variabel"].tolist())

    def test_targets_cover_y1_and_y2_and_exclude_visit_days_as_feature(self):
        self.assertEqual([t["Target"] for t in mt.TARGET_DEFINITIONS], ["Y1", "Y2"])
        self.assertTrue(any("hari_kunjungan" in rule for rule in mt.MODEL_RULES))

    def test_cakupan_data_counts_from_tables(self):
        pasien = pd.DataFrame({"id_pasien": ["P1", "P2"]})
        kunjungan = pd.DataFrame(
            {
                "id_pasien": ["P1", "P1", "P2"],
                "layanan": ["RJ", "ri", "RJ"],
                "tgl_masuk": ["2023-03-05", "2025-11-30", "2024-01-01"],
            }
        )

        result = mt.cakupan_data(pasien, kunjungan)

        self.assertEqual(result["pasien"], 2)
        self.assertEqual(result["kunjungan"], 3)
        self.assertEqual(result["kunjungan_rj"], 2)
        self.assertEqual(result["kunjungan_ri"], 1)
        self.assertEqual(str(result["tanggal_awal"]), "2023-03-05")
        self.assertEqual(str(result["tanggal_akhir"]), "2025-11-30")

    def test_limitations_state_single_hospital_and_no_causality(self):
        text = " ".join(mt.LIMITATIONS).lower()

        self.assertIn("satu rumah sakit", text)
        self.assertIn("bukan sebab-akibat", text)


if __name__ == "__main__":
    unittest.main()
