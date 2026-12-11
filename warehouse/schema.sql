PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS dim_patient (
    patient_key INTEGER PRIMARY KEY,
    patient_id TEXT NOT NULL UNIQUE,
    gender TEXT,
    age_first INTEGER,
    age_group TEXT,
    age_unusual INTEGER NOT NULL CHECK (age_unusual IN (0, 1))
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key INTEGER PRIMARY KEY,
    full_date TEXT NOT NULL UNIQUE,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    quarter INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    day_of_month INTEGER NOT NULL CHECK (day_of_month BETWEEN 1 AND 31),
    iso_weekday INTEGER NOT NULL CHECK (iso_weekday BETWEEN 1 AND 7)
);

CREATE TABLE IF NOT EXISTS dim_service (
    service_key INTEGER PRIMARY KEY,
    service_code TEXT NOT NULL,
    unit TEXT NOT NULL,
    clinic TEXT NOT NULL,
    UNIQUE (service_code, unit, clinic)
);

CREATE TABLE IF NOT EXISTS dim_diagnosis_profile (
    diagnosis_profile_key INTEGER PRIMARY KEY,
    profile_code TEXT NOT NULL UNIQUE,
    profile_label TEXT NOT NULL,
    has_ulcer INTEGER NOT NULL CHECK (has_ulcer IN (0, 1)),
    has_neuropathy INTEGER NOT NULL CHECK (has_neuropathy IN (0, 1)),
    has_retinopathy INTEGER NOT NULL CHECK (has_retinopathy IN (0, 1)),
    has_nephropathy INTEGER NOT NULL CHECK (has_nephropathy IN (0, 1)),
    has_ckd INTEGER NOT NULL CHECK (has_ckd IN (0, 1)),
    has_hypertension INTEGER NOT NULL CHECK (has_hypertension IN (0, 1)),
    has_chf INTEGER NOT NULL CHECK (has_chf IN (0, 1)),
    has_copd INTEGER NOT NULL CHECK (has_copd IN (0, 1)),
    has_cad INTEGER NOT NULL CHECK (has_cad IN (0, 1))
);

CREATE TABLE IF NOT EXISTS fact_visit (
    visit_key INTEGER PRIMARY KEY,
    source_row_number INTEGER NOT NULL UNIQUE,
    patient_key INTEGER NOT NULL REFERENCES dim_patient(patient_key),
    date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    service_key INTEGER NOT NULL REFERENCES dim_service(service_key),
    diagnosis_profile_key INTEGER NOT NULL
        REFERENCES dim_diagnosis_profile(diagnosis_profile_key),
    visit_count INTEGER NOT NULL DEFAULT 1 CHECK (visit_count = 1),
    length_of_stay_days REAL
);

CREATE TABLE IF NOT EXISTS fact_patient_outcome (
    patient_key INTEGER PRIMARY KEY REFERENCES dim_patient(patient_key),
    y1_complication_history INTEGER NOT NULL CHECK (y1_complication_history IN (0, 1)),
    y2_inpatient_history INTEGER NOT NULL CHECK (y2_inpatient_history IN (0, 1)),
    hypertension INTEGER NOT NULL CHECK (hypertension IN (0, 1)),
    chf INTEGER NOT NULL CHECK (chf IN (0, 1)),
    copd INTEGER NOT NULL CHECK (copd IN (0, 1)),
    coronary_artery_disease INTEGER NOT NULL CHECK (coronary_artery_disease IN (0, 1)),
    comorbidity_count INTEGER NOT NULL CHECK (comorbidity_count >= 0),
    unique_visit_days INTEGER NOT NULL CHECK (unique_visit_days >= 0)
);

CREATE INDEX IF NOT EXISTS idx_fact_visit_patient ON fact_visit(patient_key);
CREATE INDEX IF NOT EXISTS idx_fact_visit_date ON fact_visit(date_key);
CREATE INDEX IF NOT EXISTS idx_fact_visit_service ON fact_visit(service_key);
CREATE INDEX IF NOT EXISTS idx_fact_visit_diagnosis ON fact_visit(diagnosis_profile_key);
