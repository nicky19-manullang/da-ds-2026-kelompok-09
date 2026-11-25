import unittest
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from halaman.faktor_berhubungan import terapkan_filter_faktor


class FilterFaktorTests(unittest.TestCase):
    def test_filters_multiple_factors_and_status_together(self) -> None:
        pasien = pd.DataFrame(
            {
                "status": ["DM", "DM", "Non-DM", "DM"],
                "jenis_kelamin_label": ["Laki-laki", "Laki-laki", "Laki-laki", "Perempuan"],
                "merokok": ["Aktif", "Tidak", "Aktif", "Aktif"],
            }
        )

        hasil = terapkan_filter_faktor(
            pasien,
            ["DM"],
            {
                "jenis_kelamin_label": ["Laki-laki"],
                "merokok": ["Aktif"],
            },
        )

        self.assertEqual(len(hasil), 1)
        self.assertEqual(hasil.index.tolist(), [0])

    def test_all_categories_leave_that_factor_unfiltered(self) -> None:
        pasien = pd.DataFrame(
            {
                "status": ["DM", "Non-DM"],
                "merokok": ["Aktif", "Tidak"],
            }
        )

        hasil = terapkan_filter_faktor(
            pasien,
            ["DM", "Non-DM"],
            {"merokok": ["Aktif", "Tidak"]},
        )

        self.assertEqual(hasil.index.tolist(), [0, 1])


if __name__ == "__main__":
    unittest.main()
