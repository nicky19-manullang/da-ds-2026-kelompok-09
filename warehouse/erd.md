# ERD Warehouse

```mermaid
erDiagram
    DIM_PATIENT ||--o{ FACT_VISIT : visits
    DIM_DATE ||--o{ FACT_VISIT : occurs_on
    DIM_SERVICE ||--o{ FACT_VISIT : provided_by
    DIM_DIAGNOSIS_PROFILE ||--o{ FACT_VISIT : classified_as
    DIM_PATIENT ||--|| FACT_PATIENT_OUTCOME : has

    DIM_PATIENT {
        int patient_key PK
        string patient_id UK
        string gender
        int age_first
        string age_group
        int age_unusual
    }
    DIM_DATE {
        int date_key PK
        string full_date UK
        int year
        int month
        int quarter
        int iso_weekday
    }
    DIM_SERVICE {
        int service_key PK
        string service_code
        string unit
        string clinic
    }
    DIM_DIAGNOSIS_PROFILE {
        int diagnosis_profile_key PK
        string profile_code UK
        string profile_label
        int condition_flags
    }
    FACT_VISIT {
        int visit_key PK
        int source_row_number UK
        int patient_key FK
        int date_key FK
        int service_key FK
        int diagnosis_profile_key FK
        int visit_count
        float length_of_stay_days
    }
    FACT_PATIENT_OUTCOME {
        int patient_key PK,FK
        int y1_complication_history
        int y2_inpatient_history
        int comorbidity_count
        int unique_visit_days
    }
```

## Grain dan aturan

- `fact_visit`: satu baris per baris kunjungan pada keluaran Tahap 05. Kunjungan pada
  tanggal yang sama tetap dipertahankan; `visit_count` selalu 1.
- `fact_patient_outcome`: satu baris per pasien samaran; Y1/Y2 adalah riwayat yang
  tercatat pada periode sumber, bukan kejadian baru atau prediksi risiko.
- `dim_diagnosis_profile` mewakili kombinasi flag kondisi pada satu kunjungan. Profil
  dibentuk dari flag diagnosis hasil pemetaan yang sudah ditinjau; teks diagnosis
  mentah tidak dimuat ke warehouse.
- `patient_id` harus sudah dianonimkan oleh pipeline. File warehouse lokal tidak
  otomatis aman untuk dibagikan atau dipublikasikan.
