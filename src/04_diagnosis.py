"""Tahap 04: petakan teks diagnosis dan hasilkan tabel panjang serta flag kunjungan.

Alur:
  1. Buat docs/pemetaan_diagnosis.csv sebagai lembar kerja lokal dari data anonim.
  2. Isi kategori dan diagnosis_baku untuk setiap teks, lalu minta orang lain meninjau.
  3. Jalankan ulang skrip untuk menghasilkan file 04 di data/interim/.

File data dan pemetaan bersifat lokal/diabaikan Git. Skrip tidak menggunakan kode ICD
untuk menetapkan tipe DM.
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import re
import sys
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DIAGNOSIS_COLUMNS = [f"diagnosa_{i}" for i in range(1, 7)]
MAPPING_PATH = ROOT / "docs" / "pemetaan_diagnosis.csv"
MAPPING_DEFAULT = MAPPING_PATH
OUTPUT_DIR = ROOT / "data" / "interim"
OUTPUT_LONG = OUTPUT_DIR / "04_diagnosis_panjang.csv"
OUTPUT_FLAGS = OUTPUT_DIR / "04_kunjungan_flag.csv"
EXPECTED_ROWS = 5258
EXPECTED_PATIENTS = 1024

CANONICAL_CATEGORIES = {
    "DM TIPE 2": "TIPE DM",
    "DM TIDAK SPESIFIK": "TIPE DM",
    "ULKUS": "KOMPLIKASI",
    "NEUROPATI": "KOMPLIKASI",
    "RETINOPATI": "KOMPLIKASI",
    "NEFROPATI": "KOMPLIKASI",
    "CKD": "KOMPLIKASI",
    "HT": "KOMORBID",
    "CHF": "KOMORBID",
    "PPOK": "KOMORBID",
    "PJK": "KOMORBID",
    "LAINNYA": "LAINNYA",
}
CATEGORY_ORDER = ["TIPE DM", "KOMPLIKASI", "KOMORBID", "LAINNYA"]
CANONICAL_ORDER = list(CANONICAL_CATEGORIES)
FLAG_CANONICAL = {
    "ada_ulkus": "ULKUS",
    "ada_neuropati": "NEUROPATI",
    "ada_retinopati": "RETINOPATI",
    "ada_nefropati": "NEFROPATI",
    "ada_ckd": "CKD",
    "ada_ht": "HT",
    "ada_chf": "CHF",
    "ada_ppok": "PPOK",
    "ada_pjk": "PJK",
}
MAPPING_COLUMNS = ["teks_asli", "jumlah", "kategori", "diagnosis_baku"]


def _text(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def _labels(value: Any) -> list[str]:
    return [label.strip().upper() for label in _text(value).split(";") if label.strip()]


def unique_diagnoses(visits: pd.DataFrame) -> Counter[str]:
    missing = [column for column in DIAGNOSIS_COLUMNS if column not in visits.columns]
    if missing:
        raise ValueError("Kolom diagnosis wajib tidak tersedia: " + ", ".join(missing))

    counts: Counter[str] = Counter()
    for column in DIAGNOSIS_COLUMNS:
        counts.update(text for value in visits[column] if (text := _text(value)))
    return counts


def create_mapping_template(visits: pd.DataFrame) -> pd.DataFrame:
    counts = unique_diagnoses(visits)
    return pd.DataFrame(
        [
            {"teks_asli": text, "jumlah": count, "kategori": "", "diagnosis_baku": ""}
            for text, count in sorted(counts.items(), key=lambda item: (-item[1], item[0].casefold()))
        ],
        columns=MAPPING_COLUMNS,
    )


def suggest_canonical_labels(text: str) -> list[str]:
    """Map only explicit terms/aliases; unknown or unsupported diagnoses go to LAINNYA."""
    upper = re.sub(r"\s+", " ", text.strip().upper())
    compact = re.sub(r"[^A-Z0-9]", "", upper)
    labels: set[str] = set()

    type_2 = (
        "NONINSULINDEPENDENTDIABETESMELLITUS" in compact
        or "NIDDM" in compact
        or re.search(r"(?:DMY|DM)(?:TP|TIPE|TYPE|TY|Y)?(?:2|II)(?!I)", compact)
    )
    insulin_dependent = "INSULINDEPENDENTDIABETESMELLITUS" in compact
    has_diabetes = bool(
        re.search(r"\bDM\b|\bDMY\b|\bDIABETES\b|\bDIABETIC\b|\bDIABETIK\b", upper)
    )

    if type_2:
        labels.add("DM TIPE 2")
    elif has_diabetes or insulin_dependent:
        # Tipe DM tidak ditetapkan dari teks deskripsi kode ICD (mis. E10.0), jadi TIDAK SPESIFIK.
        labels.add("DM TIDAK SPESIFIK")

    # Ulkus komplikasi DM saja. Tukak lambung dan luka tekan (dekubitus) bukan komplikasi DM.
    if re.search(r"\b(?:ULKUS|ULCUS|ULCER)\b", upper) and not re.search(
        r"GASTRIC|LAMBUNG|DUODEN|PEPTIC|DECUBITUS|DEKUBITUS|DIAKUBITUS|PRESSURE", upper
    ):
        labels.add("ULKUS")
    # NEUROPH?AT menangkap ejaan "NEUROPHATI". Neuropati dengan sebab lain dikecualikan.
    if re.search(r"\b(?:NEUROPH?AT\w*|NEURPATI|NEUPAT|NEROPAT\w*|NERROPAT)\b", upper) and not re.search(
        r"AMYLOID|PARANEOPLASTIC|HEREDOFAMILIAL", upper
    ):
        labels.add("NEUROPATI")
    if re.search(r"\b(?:DN|NEFROPAT\w*|NEPHROPATH\w*)\b", upper):
        labels.add("NEFROPATI")
    # "SUSP CKD" (suspek) belum pasti, jadi tidak dihitung.
    if re.search(r"\b(?:CKD|CHRONIC KIDNEY DISEASE)\b", upper) and not re.search(r"\bSUSP\w*\b", upper):
        labels.add("CKD")
    if re.search(r"\b(?:RETINOPAT\w*|RETINOPATH\w*)\b", upper):
        labels.add("RETINOPATI")

    if (
        re.search(r"\b(?:HYPERTENSION|HYPERTENSIVE)\b", upper)
        or re.search(r"\bHT\b|\bHHD\b", upper)
        or re.match(r"^HT(?:ST|S|GR|KRISIS|TH)", compact)
    ):
        labels.add("HT")
    if (
        re.search(r"\bCHF\b|\bCONGESTIVE HEART FAILURE\b", upper)
        or ("HEART FAILURE" in upper and "WITHOUT" not in upper)
    ):
        labels.add("CHF")
    if re.search(r"\b(?:PPOK|COPD)\b|CHRONIC OBSTRUCTIVE PULMONARY DISEASE", upper):
        labels.add("PPOK")
    if (
        re.search(r"\b(?:PJK|CAD)\b", upper)
        or "CORONARY ARTERY DISEASE" in upper
        or re.search(r"\b(?:UNSTABLE ANGINA|ANGINA PECTORIS|MYOCARDIAL INFARCTION|STEMI|NSTEMI)\b", upper)
    ):
        labels.add("PJK")

    if not labels:
        labels.add("LAINNYA")
    return [label for label in CANONICAL_ORDER if label in labels]


def create_suggested_mapping(visits: pd.DataFrame) -> pd.DataFrame:
    template = create_mapping_template(visits)
    for index, row in template.iterrows():
        canonical = suggest_canonical_labels(row["teks_asli"])
        categories = {
            CANONICAL_CATEGORIES[label]
            for label in canonical
        }
        template.at[index, "kategori"] = ";".join(
            category for category in CATEGORY_ORDER if category in categories
        )
        template.at[index, "diagnosis_baku"] = ";".join(canonical)
    return template


def read_mapping(path: Path) -> pd.DataFrame:
    for separator in (",", "\t"):
        frame = pd.read_csv(path, sep=separator, dtype=str, encoding="utf-8-sig")
        frame.columns = [column.strip() for column in frame.columns]
        if set(MAPPING_COLUMNS).issubset(frame.columns):
            return frame
    raise ValueError("File pemetaan harus CSV atau TSV dengan kolom yang diwajibkan.")


def validate_mapping(
    visits: pd.DataFrame, mapping_frame: pd.DataFrame
) -> dict[str, dict[str, Any]]:
    missing_columns = [column for column in MAPPING_COLUMNS if column not in mapping_frame]
    if missing_columns:
        raise ValueError("Kolom pemetaan wajib tidak tersedia: " + ", ".join(missing_columns))

    counts = unique_diagnoses(visits)
    mapping = mapping_frame[MAPPING_COLUMNS].copy()
    mapping["teks_asli"] = mapping["teks_asli"].map(_text)
    mapped_texts = set(mapping["teks_asli"])
    missing_texts = set(counts) - mapped_texts
    extra_texts = mapped_texts - set(counts)
    blank_source = int(mapping["teks_asli"].eq("").sum())
    duplicate_source = int(mapping["teks_asli"].duplicated(keep="first").sum())
    blank_categories = int(mapping["kategori"].map(_text).eq("").sum())
    blank_canonical = int(mapping["diagnosis_baku"].map(_text).eq("").sum())
    issues = []
    if blank_source or duplicate_source:
        issues.append(
            f"teks_asli kosong: {blank_source}, duplikat: {duplicate_source}"
        )
    if missing_texts or extra_texts:
        issues.append(
            f"teks sumber belum tercakup: {len(missing_texts)}, "
            f"baris bukan dari sumber: {len(extra_texts)}"
        )
    if blank_categories or blank_canonical:
        issues.append(
            f"kategori kosong: {blank_categories}, diagnosis_baku kosong: {blank_canonical}"
        )
    if issues:
        raise ValueError("Pemetaan belum siap; " + "; ".join(issues) + ".")

    result: dict[str, dict[str, Any]] = {}
    for row in mapping.to_dict("records"):
        text = row["teks_asli"]
        parsed_count = pd.to_numeric(row["jumlah"], errors="coerce")
        if pd.isna(parsed_count) or not float(parsed_count).is_integer():
            raise ValueError("Kolom jumlah harus berupa bilangan bulat.") from None
        count = int(parsed_count)
        if count != counts[text]:
            raise ValueError("Kolom jumlah tidak sesuai sumber; buat ulang template pemetaan.")

        canonical = _labels(row["diagnosis_baku"])
        categories = _labels(row["kategori"])
        if not canonical or not categories:
            incomplete = mapping.apply(
                lambda item: not _labels(item["kategori"]) or not _labels(item["diagnosis_baku"]),
                axis=1,
            ).sum()
            raise ValueError(
                f"Masih ada pemetaan kosong untuk {incomplete} teks."
            )
        if len(set(canonical)) != len(canonical) or any(
            item not in CANONICAL_CATEGORIES for item in canonical
        ):
            raise ValueError("diagnosis_baku hanya boleh berisi label baku yang ditentukan.")
        expected_categories = {CANONICAL_CATEGORIES[item] for item in canonical}
        if len(set(categories)) != len(categories) or set(categories) != expected_categories:
            raise ValueError(
                "kategori harus sesuai diagnosis_baku: TIPE DM, KOMPLIKASI, KOMORBID, atau LAINNYA."
            )

        canonical_sorted = [item for item in CANONICAL_ORDER if item in canonical]
        category_sorted = [item for item in CATEGORY_ORDER if item in categories]
        result[text] = {
            "jumlah": count,
            "kategori": category_sorted,
            "diagnosis_baku": canonical_sorted,
        }
    return result


def process_visits(
    visits: pd.DataFrame, mapping: dict[str, dict[str, Any]]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    diagnosis_long: list[dict[str, Any]] = []
    diagnosis_columns = set(DIAGNOSIS_COLUMNS)
    context_columns = [column for column in visits.columns if column not in diagnosis_columns]
    flags = visits.copy()

    for flag, canonical in FLAG_CANONICAL.items():
        flags[flag] = 0

    for row_index, row in visits.iterrows():
        diagnoses_for_visit: set[str] = set()
        context = {column: row[column] for column in context_columns}
        for column in DIAGNOSIS_COLUMNS:
            original = _text(row[column])
            if not original:
                continue
            entry = mapping[original]
            diagnoses_for_visit.update(entry["diagnosis_baku"])
            diagnosis_long.append(
                {
                    **context,
                    "diagnosa_sumber": column,
                    "teks_asli": original,
                    "jumlah": entry["jumlah"],
                    "kategori": ";".join(entry["kategori"]),
                    "diagnosis_baku": ";".join(entry["diagnosis_baku"]),
                }
            )

        for flag, canonical in FLAG_CANONICAL.items():
            flags.at[row_index, flag] = int(canonical in diagnoses_for_visit)

    long_columns = context_columns + [
        "diagnosa_sumber", "teks_asli", "jumlah", "kategori", "diagnosis_baku",
    ]
    return pd.DataFrame(diagnosis_long, columns=long_columns), flags


def main() -> None:
    parser = argparse.ArgumentParser(description="Tahap 04: pemetaan diagnosis.")
    parser.add_argument(
        "--input",
        default=str(ROOT / "data" / "interim" / "03_anon.csv"),
        help="CSV anonim tahap 03 (default: data/interim/03_anon.csv)",
    )
    parser.add_argument(
        "--mapping",
        default=str(MAPPING_DEFAULT),
        help="CSV pemetaan diagnosis (default: docs/pemetaan_diagnosis.csv)",
    )
    parser.add_argument(
        "--buat-template",
        action="store_true",
        help="buat template pemetaan unik; tidak menimpa template yang sudah ada",
    )
    parser.add_argument(
        "--buat-saran",
        action="store_true",
        help="buat pemetaan awal dari istilah eksplisit; istilah lain menjadi LAINNYA",
    )
    parser.add_argument(
        "--timpa-template",
        action="store_true",
        help="timpa file pemetaan terpilih saat membuat template/saran",
    )
    parser.add_argument("--expected-rows", type=int, default=EXPECTED_ROWS)
    parser.add_argument("--expected-patients", type=int, default=EXPECTED_PATIENTS)
    args = parser.parse_args()

    input_path = Path(args.input)
    mapping_path = Path(args.mapping)
    if not input_path.exists():
        sys.exit(f"Input tidak ditemukan: {input_path}")
    if args.buat_template and args.buat_saran:
        parser.error("Pilih salah satu: --buat-template atau --buat-saran.")
    if args.timpa_template and not (args.buat_template or args.buat_saran):
        parser.error("--timpa-template hanya dapat dipakai saat membuat template/saran.")

    visits = pd.read_csv(input_path, dtype=str, encoding="utf-8-sig")
    try:
        template = (
            create_suggested_mapping(visits)
            if args.buat_saran
            else create_mapping_template(visits)
        )
    except ValueError as exc:
        sys.exit(str(exc))

    if args.buat_template or args.buat_saran:
        if mapping_path.exists() and not args.timpa_template:
            sys.exit(
                f"File pemetaan sudah ada: {mapping_path}. Gunakan --timpa-template hanya jika "
                "ingin menggantinya."
            )
        mapping_path.parent.mkdir(parents=True, exist_ok=True)
        template.to_csv(mapping_path, index=False, encoding="utf-8-sig")
        kind = "Saran pemetaan" if args.buat_saran else "Template lokal"
        print(
            f"{kind} dibuat: {mapping_path} ({len(template)} teks unik). "
            "Tinjau setiap baris; minta orang lain memeriksa pemetaan sebelum "
            "menggunakan hasil sebagai temuan."
        )
        return

    if "id_pasien" not in visits.columns:
        sys.exit("Kolom id_pasien wajib ada untuk validasi pasien unik.")
    if len(visits) != args.expected_rows:
        sys.exit(f"Jumlah kunjungan {len(visits)}; diharapkan {args.expected_rows}.")
    patient_count = int(visits["id_pasien"].nunique())
    if patient_count != args.expected_patients:
        sys.exit(f"Pasien unik {patient_count}; diharapkan {args.expected_patients}.")
    if not mapping_path.exists():
        sys.exit(
            f"Pemetaan belum ada: {mapping_path}. Buat template dengan --buat-template "
            "atau saran awal dengan --buat-saran."
        )

    try:
        mapping = validate_mapping(visits, read_mapping(mapping_path))
    except (ValueError, OSError) as exc:
        sys.exit(f"Pemetaan tidak valid; output tidak dibuat: {exc}")

    diagnosis_long, visit_flags = process_visits(visits, mapping)
    if len(visit_flags) != args.expected_rows or visit_flags["id_pasien"].nunique() != args.expected_patients:
        sys.exit("Validasi output kunjungan/pasien gagal; file output tidak dibuat.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    diagnosis_long.to_csv(OUTPUT_LONG, index=False, encoding="utf-8-sig")
    visit_flags.to_csv(OUTPUT_FLAGS, index=False, encoding="utf-8-sig")
    print(
        f"Lolos: {len(diagnosis_long)} diagnosis panjang, "
        f"{len(visit_flags)} kunjungan, {patient_count} pasien unik. "
        f"Output lokal: {OUTPUT_LONG.name}, {OUTPUT_FLAGS.name}"
    )


if __name__ == "__main__":
    main()