# Warehouse

Warehouse lokal memakai SQLite dan skema bintang pada `schema.sql`:

- `fact_visit`: satu baris per kunjungan;
- `fact_patient_outcome`: satu baris per pasien untuk riwayat Y1/Y2;
- `dim_patient`, `dim_date`, `dim_service`, dan `dim_diagnosis_profile`.

ERD, grain, dan batas interpretasi dijelaskan di `erd.md`. Untuk memvalidasi dan memuat
CSV hasil Tahap 05, jalankan `python etl/load_warehouse.py` dari root repository.
Skema Supabase pada `supabase/schema.sql` adalah skema aplikasi lama, bukan DDL
warehouse dimensional.

Untuk menyiapkan tabel warehouse proyek terkini di Supabase, jalankan
`supabase/schema_proyek_terkini.sql` melalui SQL Editor. File tersebut hanya membuat
skema dan mempertahankan tabel legacy; file itu tidak mengunggah CSV. RLS diaktifkan
tanpa policy client sampai aturan akses data proyek disepakati.

Setelah menjalankan ulang SQL terbaru (termasuk RPC penggantian atomik), data Tahap 05
yang sudah divalidasi dapat dimuat dengan:

```powershell
python etl/load_warehouse_supabase.py --confirm-authorized-upload
```

Loader memakai `SUPABASE_URL` dan `SUPABASE_SERVICE_KEY` dari `.env` lokal, hanya
mengganti tabel `wh_*`, dan tidak mengubah tabel legacy `dm_*`. Flag konfirmasi wajib
karena proses ini mengirim data kesehatan berpseudonim ke Supabase. Jalankan hanya
setelah izin pemrosesan dan penyimpanan data dipastikan. Jangan pernah menaruh service
key di aplikasi Streamlit atau commit ke Git.
