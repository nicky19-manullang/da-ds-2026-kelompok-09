import pandas as pd
import pytest

from halaman.ringkasan_deskriptif import (
    agregasi_bulanan,
    agregasi_target_tahun_pertama,
    agregasi_tahunan,
    filter_ringkasan,
    hitung_kpi,
    nilai_agregat_ditampilkan,
    pola_perubahan_2025,
    rentang_periode,
    tabel_silang_y1_y2,
    temuan_awal,
)


@pytest.fixture
def data_sintetis():
    pasien = pd.DataFrame(
        {
            "id_pasien": ["SYN-A", "SYN-B", "SYN-C", "SYN-D"],
            "jk": ["L", "P", "L", "P"],
            "kelompok_umur_pertama": [
                "<40",
                "40-49",
                "50-59",
                "TIDAK DIKETAHUI",
            ],
            "Y1": [1, 0, 1, 0],
            "Y2": [1, 0, 0, 1],
        }
    )
    kunjungan = pd.DataFrame(
        {
            "id_pasien": [
                "SYN-A",
                "SYN-A",
                "SYN-A",
                "SYN-A",
                "SYN-B",
                "SYN-C",
                "SYN-D",
            ],
            "layanan": ["RJ", "RJ", "RJ", "RI", "RJ", "RJ", "RI"],
            "tgl_masuk": pd.to_datetime(
                [
                    "2023-01-03",
                    "2023-01-03",
                    "2023-01-04",
                    "2024-02-01",
                    "2023-01-03",
                    "2024-02-03",
                    "2023-01-03",
                ]
            ),
        }
    )
    return pasien, kunjungan


def test_filters_define_patient_cohort_and_owned_visits(data_sintetis):
    pasien, kunjungan = data_sintetis

    selected_patients, selected_visits = filter_ringkasan(
        pasien,
        kunjungan,
        tahun_terpilih=[2023],
        jk_terpilih=["L"],
        umur_terpilih=["<40"],
        layanan_terpilih=["RJ"],
    )

    assert selected_patients["id_pasien"].tolist() == ["SYN-A"]
    assert len(selected_visits) == 3
    assert selected_visits["layanan"].eq("RJ").all()


def test_service_filter_changes_visit_kpis_not_patient_targets(data_sintetis):
    pasien, kunjungan = data_sintetis
    selected_patients, selected_visits = filter_ringkasan(
        pasien,
        kunjungan,
        tahun_terpilih=[2024],
        jk_terpilih=["L"],
        umur_terpilih=["<40", "50-59"],
        layanan_terpilih=["RI"],
    )

    kpi = hitung_kpi(selected_patients, selected_visits)

    assert selected_patients["id_pasien"].tolist() == ["SYN-A", "SYN-C"]
    assert kpi["pasien_unik"] == 2
    assert kpi["kunjungan"] == 1
    assert kpi["Y1"]["jumlah"] == 2
    assert kpi["Y2"]["jumlah"] == 1
    assert kpi["median_hari_kunjungan"] == 0.5
    assert kpi["pasien_satu_hari"] == 1
    assert kpi["persentase_pasien_satu_hari"] == 50
    assert kpi["proporsi_kunjungan_ri"] == 100


def test_kpis_count_distinct_visit_days_and_handle_empty_data(data_sintetis):
    pasien, kunjungan = data_sintetis
    selected_patients, selected_visits = filter_ringkasan(
        pasien,
        kunjungan,
        tahun_terpilih=[2023],
        jk_terpilih=["L"],
        umur_terpilih=["<40"],
        layanan_terpilih=["RJ"],
    )

    kpi = hitung_kpi(selected_patients, selected_visits)
    assert kpi["median_hari_kunjungan"] == 2
    assert kpi["pasien_satu_hari"] == 0
    assert kpi["proporsi_kunjungan_ri"] == 0

    empty_patients, empty_visits = filter_ringkasan(
        pasien, kunjungan, [], ["L", "P"], ["<40"], ["RJ", "RI"]
    )
    empty_kpi = hitung_kpi(empty_patients, empty_visits)

    assert empty_kpi["pasien_unik"] == 0
    assert empty_kpi["kunjungan"] == 0
    assert empty_kpi["Y1"]["jumlah"] == 0
    assert empty_kpi["median_hari_kunjungan"] == 0
    assert rentang_periode(empty_visits) == (None, None)


def test_period_range_uses_available_visit_dates(data_sintetis):
    _, kunjungan = data_sintetis

    start, end = rentang_periode(kunjungan)

    assert start == pd.Timestamp("2023-01-03")
    assert end == pd.Timestamp("2024-02-03")


def test_empty_service_selection_keeps_patient_statuses(data_sintetis):
    pasien, kunjungan = data_sintetis
    selected_patients, selected_visits = filter_ringkasan(
        pasien,
        kunjungan,
        tahun_terpilih=[2023],
        jk_terpilih=["L", "P"],
        umur_terpilih=["<40", "40-49", "TIDAK DIKETAHUI"],
        layanan_terpilih=[],
    )

    kpi = hitung_kpi(selected_patients, selected_visits)

    assert kpi["pasien_unik"] == 3
    assert kpi["kunjungan"] == 0
    assert kpi["Y1"]["jumlah"] == 1
    assert kpi["Y2"]["jumlah"] == 2


def test_annual_aggregation_keeps_patient_counts_independent_of_service(data_sintetis):
    _, kunjungan = data_sintetis
    rj_visits = kunjungan.loc[kunjungan["layanan"].eq("RJ")]

    annual = agregasi_tahunan(kunjungan, rj_visits)

    assert annual.to_dict("records") == [
        {"tahun": 2023, "pasien_unik": 3, "jumlah_kunjungan": 4},
        {"tahun": 2024, "pasien_unik": 2, "jumlah_kunjungan": 1},
    ]


def test_monthly_aggregation_counts_visits_and_unique_patients_by_month(data_sintetis):
    _, kunjungan = data_sintetis
    rj_visits = kunjungan.loc[kunjungan["layanan"].eq("RJ")]

    monthly = agregasi_bulanan(kunjungan, rj_visits)

    january = monthly.loc[monthly["bulan"].eq(pd.Timestamp("2023-01-01"))].iloc[0]
    february = monthly.loc[monthly["bulan"].eq(pd.Timestamp("2024-02-01"))].iloc[0]
    assert january["pasien_unik"] == 3
    assert january["RJ"] == 4
    assert january["RI"] == 0
    assert february["pasien_unik"] == 2
    assert february["RJ"] == 1
    assert february["RI"] == 0


def test_2025_pattern_annotation_requires_monthly_counts_and_e10_records():
    dates = pd.date_range("2025-01-01", "2025-12-01", freq="MS")
    monthly_totals = [150, 77, 46, 140, 195, 82, 245, 222, 228, 236, 248, 248]
    rows = []
    for date, count in zip(dates, monthly_totals):
        for index in range(count):
            rows.append(
                {
                    "id_pasien": f"synthetic-{date:%m}-{index}",
                    "layanan": "RJ",
                    "tgl_masuk": date + pd.Timedelta(days=1),
                    "icd10_1": "E10.0" if date.month >= 4 else "E11.9",
                }
            )
    visits = pd.DataFrame(rows)

    assert pola_perubahan_2025(visits)

    visits.loc[
        visits["tgl_masuk"].dt.month.eq(9), "icd10_1"
    ] = "E11.9"
    assert not pola_perubahan_2025(visits)


@pytest.mark.parametrize(
    ("count", "visible"),
    [(0, False), (4, False), (5, True), (12, True)],
)
def test_small_aggregate_counts_are_suppressed(count, visible):
    assert nilai_agregat_ditampilkan(count) is visible


def test_y1_y2_crosstab_reports_patient_counts_and_suppresses_small_cells():
    patients = pd.DataFrame(
        {
            "Y1": [1, 1, 1, 1, 1, 1, 1, 0, 0, 0],
            "Y2": [1, 1, 1, 1, 1, 0, 0, 1, 0, 0],
        }
    )

    table = tabel_silang_y1_y2(patients)

    assert table["kategori"].tolist() == [
        "Y1 dan Y2",
        "Y1 saja",
        "Y2 saja",
        "Tidak keduanya",
    ]
    assert table.iloc[0]["jumlah_pasien"] == "5"
    assert table.iloc[0]["persentase"] == "50,0%"
    assert table.iloc[1]["jumlah_pasien"] == "Disembunyikan (n<5)"
    assert table.iloc[2]["persentase"] == "Disembunyikan (n<5)"


def test_y1_y2_crosstab_empty_patients_suppresses_small_categories():
    table = tabel_silang_y1_y2(pd.DataFrame(columns=["Y1", "Y2"]))

    assert len(table) == 4
    assert table["jumlah_pasien"].eq("Disembunyikan (n<5)").all()


def test_first_visit_year_target_aggregation_and_small_cell_suppression():
    patients = pd.DataFrame(
        {
            "id_pasien": ["A", "B", "C", "D", "E", "F"],
            "Y1": [1, 1, 1, 1, 1, 0],
            "Y2": [1, 0, 0, 0, 0, 1],
        }
    )
    visits = pd.DataFrame(
        {
            "id_pasien": ["A", "B", "C", "D", "E", "F", "F"],
            "tgl_masuk": pd.to_datetime(
                [
                    "2023-01-01",
                    "2023-03-01",
                    "2023-05-01",
                    "2023-07-01",
                    "2023-09-01",
                    "2024-01-01",
                    "2025-01-01",
                ]
            ),
        }
    )

    summary = agregasi_target_tahun_pertama(patients, visits)

    y1_2023 = summary.loc[
        summary["tahun_pertama"].eq(2023) & summary["target"].eq("Y1")
    ].iloc[0]
    y2_2023 = summary.loc[
        summary["tahun_pertama"].eq(2023) & summary["target"].eq("Y2")
    ].iloc[0]
    y1_2024 = summary.loc[
        summary["tahun_pertama"].eq(2024) & summary["target"].eq("Y1")
    ].iloc[0]
    assert y1_2023["jumlah"] == 5
    assert y1_2023["persentase"] == 100
    assert pd.isna(y2_2023["jumlah"])
    assert y1_2024["label"] == "Disembunyikan (n<5)"


def test_initial_findings_are_derived_from_synthetic_cohort(data_sintetis):
    patients, visits = data_sintetis
    findings = temuan_awal(patients, visits, visits)

    assert len(findings) == 5
    assert "4 pasien" in findings[0]
    assert "pasien" in findings[2]
    assert "Y1" in findings[3]
    assert "Y2" in findings[4]
