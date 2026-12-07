import importlib.util
from pathlib import Path
import tempfile
import unittest

import pandas as pd


SCRIPT = Path(__file__).resolve().parents[1] / "src" / "04_diagnosis.py"
SPEC = importlib.util.spec_from_file_location("stage04_diagnosis", SCRIPT)
stage04 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stage04)


class DiagnosisStageTests(unittest.TestCase):
    def setUp(self):
        self.visits = pd.DataFrame(
            {
                "id_pasien": ["P0001", "P0002"],
                "tgl_masuk": ["2025-01-01", "2025-01-02"],
                "diagnosa_1": ["DM TP II + HT", "DM"],
                "diagnosa_2": ["Neuropati", None],
                "diagnosa_3": [None, None],
                "diagnosa_4": [None, None],
                "diagnosa_5": [None, None],
                "diagnosa_6": [None, None],
            }
        )
        self.mapping_frame = pd.DataFrame(
            [
                {
                    "teks_asli": "DM TP II + HT",
                    "jumlah": "1",
                    "kategori": "Tipe DM;Komorbid",
                    "diagnosis_baku": "DM TIPE 2;HT",
                },
                {
                    "teks_asli": "Neuropati",
                    "jumlah": "1",
                    "kategori": "Komplikasi",
                    "diagnosis_baku": "NEUROPATI",
                },
                {
                    "teks_asli": "DM",
                    "jumlah": "1",
                    "kategori": "Tipe DM",
                    "diagnosis_baku": "DM TIDAK SPESIFIK",
                },
            ]
        )

    def test_multiple_diagnoses_set_all_matching_visit_flags(self):
        mapping = stage04.validate_mapping(self.visits, self.mapping_frame)

        long, flagged = stage04.process_visits(self.visits, mapping)

        self.assertEqual(len(long), 3)
        self.assertEqual(flagged.loc[0, "ada_ht"], 1)
        self.assertEqual(flagged.loc[0, "ada_neuropati"], 1)
        self.assertEqual(flagged.loc[1, "ada_ht"], 0)
        self.assertEqual(flagged.loc[1, "ada_neuropati"], 0)

    def test_missing_mapping_is_rejected_before_outputs(self):
        incomplete = self.mapping_frame.iloc[:-1]

        with self.assertRaisesRegex(ValueError, "teks sumber belum tercakup: 1"):
            stage04.validate_mapping(self.visits, incomplete)

    def test_duplicate_mapping_rows_are_reported(self):
        duplicated = pd.concat(
            [self.mapping_frame, self.mapping_frame.iloc[[0]]], ignore_index=True
        )

        with self.assertRaisesRegex(ValueError, "duplikat: 1"):
            stage04.validate_mapping(self.visits, duplicated)

    def test_template_counts_repeated_diagnosis_texts(self):
        visits = self.visits.copy()
        visits.loc[1, "diagnosa_2"] = "DM"

        template = stage04.create_mapping_template(visits)

        count = template.loc[template["teks_asli"].eq("DM"), "jumlah"].iloc[0]
        self.assertEqual(count, 2)

    def test_suggested_mapping_uses_explicit_aliases_and_fallback(self):
        visits = pd.DataFrame(
            {
                **{
                    f"diagnosa_{i}": [None, None, None]
                    for i in range(1, 7)
                },
                "id_pasien": ["P0001", "P0002", "P0003"],
            }
        )
        visits.loc[0, "diagnosa_1"] = "DM TP II + HT"
        visits.loc[1, "diagnosa_1"] = "DN"
        visits.loc[2, "diagnosa_1"] = "diagnosis tidak dikenal"

        suggestions = stage04.create_suggested_mapping(visits).set_index("teks_asli")

        self.assertEqual(suggestions.loc["DM TP II + HT", "diagnosis_baku"], "DM TIPE 2;HT")
        self.assertEqual(suggestions.loc["DN", "diagnosis_baku"], "NEFROPATI")
        self.assertEqual(suggestions.loc["diagnosis tidak dikenal", "diagnosis_baku"], "LAINNYA")

    def test_icd_code_alone_does_not_determine_diabetes_type(self):
        self.assertEqual(stage04.suggest_canonical_labels("E10.0"), ["LAINNYA"])
        self.assertEqual(stage04.suggest_canonical_labels("DM E10.0"), ["DM TIDAK SPESIFIK"])

    def test_type_2_variants_normalize_to_same_label(self):
        for text in ("DM TP II", "DMY II", "DM TIPE 2"):
            with self.subTest(text=text):
                self.assertEqual(stage04.suggest_canonical_labels(text), ["DM TIPE 2"])

    def test_reads_tab_separated_mapping_saved_with_csv_extension(self):
        contents = (
            "teks_asli\tjumlah\tkategori\tdiagnosis_baku\n"
            "DM\t1\tTIPE DM\tDM TIDAK SPESIFIK\n"
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "pemetaan_diagnosis.csv"
            path.write_text(contents, encoding="utf-8")

            mapping = stage04.read_mapping(path)

        self.assertEqual(mapping.columns.tolist(), stage04.MAPPING_COLUMNS)
        self.assertEqual(mapping.loc[0, "teks_asli"], "DM")


if __name__ == "__main__":
    unittest.main()
