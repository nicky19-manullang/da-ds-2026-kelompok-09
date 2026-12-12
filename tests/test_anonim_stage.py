import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd


SCRIPT = Path(__file__).resolve().parents[1] / "src" / "03_anonim.py"
SPEC = importlib.util.spec_from_file_location("stage03_anonim", SCRIPT)
stage03 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stage03)


class AnonymizationStageTests(unittest.TestCase):
    def _write_input(self, path: Path) -> None:
        pd.DataFrame(
            {
                "id_pasien": ["P0001", "P0001", "P0002"],
                "no_rm": ["40**01", "40**01", "40**02"],
                "nama_pasien": ["PASIEN CONTOH A", "PASIEN CONTOH A", "PASIEN CONTOH B"],
                "tgl_lahir": ["1970-01-01", "1970-01-01", "1980-02-02"],
                "umur_teks": ["56 tahun", "56 tahun", "46 tahun"],
                "umur_sumber": ["56", "56", "46"],
                "umur_hitung": ["56.01", "56.02", "46.03"],
                "umur_tahun": ["56", "56", "46"],
                "tgl_masuk": ["2026-01-01", "2026-01-02", "2026-01-03"],
                "dokter_dpjp": ["DOKTER CONTOH A", "DOKTER CONTOH B", None],
                "diagnosa_1": ["DM", "DM", "HT"],
            }
        ).to_csv(path, index=False, encoding="utf-8-sig")

    def test_removes_identifiers_age_leaks_and_codes_doctors(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "02_bersih.csv"
            output = root / "03_anon.csv"
            self._write_input(source)

            with patch.object(sys, "argv", ["03_anonim.py", "--allow-sensitive-processing", "--input", str(source), "--output", str(output)]):
                stage03.main()

            public = pd.read_csv(output, dtype=str, encoding="utf-8-sig")
            private_doctors = pd.read_csv(
                root / "03_peta_dpjp_PRIBADI.csv", dtype=str, encoding="utf-8-sig"
            )
            self.assertEqual(len(public), 3)
            self.assertEqual(public["id_pasien"].nunique(), 2)
            self.assertFalse(set(stage03.KOLOM_IDENTITAS + stage03.KOLOM_UMUR_BOCOR) & set(public.columns))
            self.assertIn("umur_tahun", public.columns)
            self.assertTrue(public["dokter_dpjp"].dropna().str.fullmatch(r"DPJP_\d{2}").all())
            self.assertFalse(public.fillna("").astype(str).apply(lambda col: col.str.contains(r"\*").any()).any())
            self.assertNotIn("DOKTER CONTOH A", set(public["dokter_dpjp"].dropna()))
            self.assertIn("DOKTER CONTOH A", set(private_doctors["nama_dpjp"]))

    def test_rejects_output_path_that_would_overwrite_input(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "02_bersih.csv"
            self._write_input(source)
            before = source.read_bytes()

            with patch.object(sys, "argv", ["03_anonim.py", "--allow-sensitive-processing", "--input", str(source), "--output", str(source)]):
                with self.assertRaisesRegex(SystemExit, "tidak boleh menimpa"):
                    stage03.main()

            self.assertEqual(source.read_bytes(), before)

    def test_rejects_input_missing_required_stage_two_columns(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "02_bersih.csv"
            output = Path(temp_dir) / "03_anon.csv"
            pd.DataFrame({"id_pasien": ["P0001"]}).to_csv(source, index=False)

            with patch.object(sys, "argv", ["03_anonim.py", "--allow-sensitive-processing", "--input", str(source), "--output", str(output)]):
                with self.assertRaisesRegex(SystemExit, "Kolom wajib"):
                    stage03.main()

            self.assertFalse(output.exists())

    def test_rejects_output_name_that_collides_with_private_map(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "02_bersih.csv"
            output = root / "03_peta_id_PRIBADI.csv"
            self._write_input(source)

            with patch.object(sys, "argv", ["03_anonim.py", "--allow-sensitive-processing", "--input", str(source), "--output", str(output)]):
                with self.assertRaisesRegex(SystemExit, "bertabrakan"):
                    stage03.main()

            self.assertFalse(output.exists())

    def test_rejects_output_named_for_another_stage(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "02_bersih.csv"
            output = root / "04_kunjungan_flag.csv"
            self._write_input(source)

            with patch.object(sys, "argv", ["03_anonim.py", "--allow-sensitive-processing", "--input", str(source), "--output", str(output)]):
                with self.assertRaisesRegex(SystemExit, "harus diawali '03_'"):
                    stage03.main()

            self.assertFalse(output.exists())

    def test_requires_sensitive_processing_confirmation_before_reading_input(self):
        with patch.object(
            sys,
            "argv",
            ["03_anonim.py", "--input", "missing.csv", "--output", "03_anon.csv"],
        ):
            with self.assertRaises(SystemExit) as error:
                stage03.main()

        self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
