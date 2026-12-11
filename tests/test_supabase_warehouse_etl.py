import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from etl.load_warehouse import load_warehouse
from etl.load_warehouse_supabase import build_rpc_payload, main


class SupabaseWarehouseEtlTests(unittest.TestCase):
    def test_builds_rpc_payload_with_postgres_boolean_values(self):
        patients = pd.DataFrame(
            [
                {
                    "id_pasien": "P0001",
                    "jk": "L",
                    "umur_pertama": 52,
                    "kelompok_umur_pertama": "50-59",
                    "umur_tidak_wajar": False,
                    "Y1": 0,
                    "Y2": 0,
                    "ht": 0,
                    "chf": 0,
                    "ppok": 0,
                    "pjk": 0,
                    "jumlah_komorbid": 0,
                    "hari_kunjungan": 1,
                }
            ]
        )
        visits = pd.DataFrame(
            [
                {
                    "id_pasien": "P0001",
                    "layanan": "RJ",
                    "tgl_masuk": "2024-01-03",
                    "ada_ulkus": 0,
                    "ada_neuropati": 0,
                    "ada_retinopati": 0,
                    "ada_nefropati": 0,
                    "ada_ckd": 0,
                    "ada_ht": 0,
                    "ada_chf": 0,
                    "ada_ppok": 0,
                    "ada_pjk": 0,
                }
            ]
        )

        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "warehouse.sqlite"
            load_warehouse(patients, visits, database)
            payload = build_rpc_payload(database)

        self.assertEqual(len(payload["p_dim_patient"]), 1)
        self.assertEqual(len(payload["p_fact_visit"]), 1)
        self.assertIs(payload["p_dim_patient"][0]["age_unusual"], False)
        self.assertIs(
            payload["p_dim_diagnosis_profile"][0]["has_ulcer"], False
        )
        self.assertIs(
            payload["p_fact_patient_outcome"][0]["y1_complication_history"], False
        )

    def test_requires_explicit_upload_confirmation_before_connecting(self):
        with patch("sys.argv", ["load_warehouse_supabase.py"]):
            with patch("etl.load_warehouse_supabase.get_admin_client") as get_client:
                with contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as error:
                        main()

        self.assertEqual(error.exception.code, 2)
        get_client.assert_not_called()


if __name__ == "__main__":
    unittest.main()
