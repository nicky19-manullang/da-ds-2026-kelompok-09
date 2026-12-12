import unittest

import pandas as pd

from src.dm_analysis import ekspor as ex


def _pasien(rows):
    """rows: (jk, kelompok_umur, ht, y1, y2, jumlah) -> frame sintetis."""
    data = []
    for jk, umur, ht, y1, y2, jumlah in rows:
        for _ in range(jumlah):
            data.append({"id_pasien": f"P{len(data):04d}", "jk": jk,
                         "kelompok_umur_pertama": umur, "ht": ht, "chf": 0,
                         "ppok": 0, "pjk": 0, "Y1": y1, "Y2": y2})
    return pd.DataFrame(data)


class EksporTests(unittest.TestCase):
    def setUp(self):
        self.pasien = _pasien([
            ("L", "50-59", 1, 1, 0, 30), ("L", "50-59", 0, 0, 1, 30),
            ("P", "40-49", 0, 0, 0, 40), ("P", "40-49", 1, 1, 1, 20),
        ])

    def test_output_has_only_allowed_columns_and_no_ids(self):
        result = ex.ringkasan_agregat(self.pasien)
        csv = ex.ke_csv(result).decode("utf-8-sig")

        self.assertEqual(list(result.columns), ex.OUTPUT_COLUMNS)
        self.assertNotIn("id_pasien", csv)
        self.assertNotIn("P0001", csv)

    def test_large_groups_show_numbers_with_denominator(self):
        result = ex.ringkasan_agregat(self.pasien).set_index("kelompok")

        self.assertEqual(result.loc["Semua pasien", "pasien"], 120)
        self.assertEqual(result.loc["Semua pasien", "y1_n"], 50)
        self.assertEqual(result.loc["Semua pasien", "y1_persen"], 41.7)

    def test_small_positive_or_negative_cell_is_suppressed(self):
        data = _pasien([("L", "50-59", 0, 1, 0, 2), ("L", "50-59", 0, 0, 0, 58),
                        ("P", "40-49", 0, 0, 0, 60)])
        result = ex.ringkasan_agregat(data).set_index("kelompok")

        self.assertEqual(result.loc["Laki-laki", "y1_n"], ex.MARKER)
        self.assertEqual(result.loc["Laki-laki", "y1_persen"], ex.MARKER)
        self.assertEqual(result.loc["Perempuan", "y1_n"], 0)

    def test_small_complement_is_also_suppressed(self):
        data = _pasien([("L", "50-59", 0, 1, 0, 58), ("L", "50-59", 0, 0, 0, 2),
                        ("P", "40-49", 0, 0, 0, 60)])
        result = ex.ringkasan_agregat(data).set_index("kelompok")

        self.assertEqual(result.loc["Laki-laki", "y1_n"], ex.MARKER)

    def test_small_denominator_hides_pair_in_partition(self):
        data = _pasien([("L", "50-59", 0, 0, 0, 3), ("P", "40-49", 0, 0, 0, 57),
                        ("P", "40-49", 0, 1, 0, 40)])
        result = ex.ringkasan_agregat(data)
        jk = result[result["tabel"] == "Jenis kelamin"]

        self.assertEqual(jk["pasien"].tolist().count(ex.MARKER), 2)

    def test_single_group_partition_does_not_crash(self):
        data = _pasien([("L", "50-59", 0, 0, 0, 3)])
        result = ex.ringkasan_agregat(data)

        self.assertEqual(result.loc[result["kelompok"] == "Laki-laki", "pasien"].iloc[0], ex.MARKER)

    def test_secondary_suppression_hides_counts_and_percentages_too(self):
        data = _pasien([("L", "40-49", 0, 0, 0, 100), ("L", "<40", 0, 1, 0, 11),
                        ("L", "<40", 0, 0, 0, 47), ("P", "TIDAK DIKETAHUI", 0, 0, 0, 1)])
        result = ex.ringkasan_agregat(data)
        umur = result[result["tabel"] == "Kelompok umur pertama"].set_index("kelompok")

        for kelompok in ("<40", "TIDAK DIKETAHUI"):
            for kolom in ("pasien", "y1_n", "y1_persen", "y2_n", "y2_persen"):
                self.assertEqual(umur.loc[kelompok, kolom], ex.MARKER, (kelompok, kolom))
        self.assertEqual(umur.loc["40-49", "pasien"], 100)

    def test_guard_rejects_identity_columns(self):
        bad = ex.ringkasan_agregat(self.pasien).assign(id_pasien="P1")

        with self.assertRaises(ValueError):
            ex.ke_csv(bad)

    def test_rejects_invalid_threshold(self):
        with self.assertRaises(ValueError):
            ex.ringkasan_agregat(self.pasien, ambang=0)


if __name__ == "__main__":
    unittest.main()
