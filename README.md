# Analisis Faktor Komplikasi dan Rawat Inap — RSUD Porsea

## Struktur repository

```text
.
├── README.md
├── data/           data mentah, interim, olahan, dan data sintetis
├── etl/            entry point dan dokumentasi pipeline ETL
├── warehouse/      DDL, model dimensi, dan ERD
├── notebooks/      EDA, baseline, dan eksperimen model
├── models/         model terbaik dan model card
├── app/            dokumentasi struktur aplikasi dan modul deployment
├── paper/          naskah, lembar jurnal target, dan bahan publikasi
├── reports/weekly/ laporan mingguan minggu-01.md sampai minggu-14.md
├── docs/           proposal, kamus data, kualitas data, dan keputusan
└── src/            implementasi pipeline dan modul aplikasi aktif saat ini
```

### ETL dan warehouse

Pipeline penelitian mengolah sumber lokal melalui Tahap 01–06. Tahap 01–03 perlu
konfirmasi eksplisit karena input/output tahap awal dapat memuat data sensitif;
runner dan setiap skrip tahap memerlukan flag `--allow-sensitive-processing`.
Pipeline berhenti default setelah Tahap 03.
Pengguna telah mengonfirmasi persetujuan yang diperlukan dan peninjauan mapping
diagnosis; flag pemrosesan tetap wajib sebagai pengaman operasional.

```powershell
python etl/run_pipeline.py --input data/raw/sumber.xlsx --through 3 --allow-sensitive-processing
python etl/run_pipeline.py --start 4 --through 6
python etl/load_warehouse.py
```

Warehouse SQLite memuat tabel Tahap 05 ke `data/processed/warehouse.sqlite`. File data
dan database tetap lokal serta diabaikan Git; jangan membagikan data tanpa otorisasi.

## Alur penelitian aktif

1. Tahap 01–03 memproses data sensitif. Persetujuan telah dikonfirmasi;
   gunakan `--allow-sensitive-processing` sebagai pengaman operasional.
2. Pastikan mapping diagnosis yang disetujui tersedia sebelum menjalankan Tahap 04.
3. Tahap 05 menghasilkan tabel pasien dan kunjungan untuk analisis.
4. Tahap 06 (`python src/06_analisis.py`) menghasilkan regresi M1 pada kohor
   umur valid dengan sedikitnya satu kunjungan RJ, S1 dengan tambahan log2
   frekuensi hari RJ, dan S2 untuk Y1 tanpa nefropati/CKD. HT, CHF, PPOK, dan
   PJK analisis utama diambil dari RJ. Model klasifikasi dashboard memiliki
   sensitivitas kohor yang berbeda: pasien dengan umur, jenis kelamin, dan
   fitur valid tanpa syarat RJ, menggunakan komorbid seluruh kunjungan.
   Keputusan rinci dicatat di `docs/keputusan.md`.
5. Warehouse lokal dimuat dari tabel Tahap 05.

Sumber data, kamus, dan definisi target dijelaskan di
[`docs/data_dictionary.md`](docs/data_dictionary.md) dan
[`docs/keputusan.md`](docs/keputusan.md). Y1/Y2 menunjukkan status riwayat yang
tercatat pada register satu rumah sakit; hasil tidak menyatakan sebab-akibat atau
memprediksi kejadian masa depan.

## Dashboard penelitian

Jalankan aplikasi dengan `streamlit run app.py`. Navigasi penelitian berisi
Kesiapan Data Y1/Y2, Ringkasan Deskriptif, Profil Pasien Penelitian, Komorbid dan
Komplikasi, Faktor yang Berhubungan, Model Klasifikasi Y1/Y2, Tentang Data dan
Metode, serta Kualitas Data. Halaman penelitian membaca keluaran Tahap 05 dan tidak
menggunakan fallback data demo.

Kode prototipe lama tetap tersedia di repositori, tetapi tidak ditampilkan dalam
navigasi aplikasi penelitian. Jangan gunakan data simulasi dari prototipe lama
untuk menyimpulkan temuan penelitian.

## Data dan privasi

- Simpan data sumber, hasil antara, tabel Tahap 05, pemetaan diagnosis, dan database
  warehouse secara lokal; jangan commit atau membagikan tanpa izin.
- Jangan memasukkan identitas pasien, kredensial, file peta identitas, atau baris
  pasien individual ke Issue, PR, prompt AI, maupun dokumentasi.
- Gunakan data sintetis untuk tes.
- Hasil Tahap 03 adalah data berpseudonim/de-identifikasi, bukan jaminan anonimitas;
  ID pasien yang konsisten dan tanggal kunjungan tetap memungkinkan pengaitan catatan.

## Menjalankan aplikasi dan tes

Pasang dependensi dari `requirements.txt`, lalu jalankan aplikasi:

```powershell
python -m pip install -r requirements.txt
streamlit run app.py
```

Login Supabase diwajibkan untuk membuka dashboard. Tanpa `SUPABASE_URL` dan
`SUPABASE_KEY`, aplikasi terkunci dan tidak beralih ke mode tanpa autentikasi.
Untuk penggunaan lokal, atur kedua variabel melalui `.env` lokal; jangan commit kredensial.
Akun dibuat oleh admin Supabase; aplikasi hanya menyediakan login, bukan pendaftaran.
Pilih sumber data secara eksplisit dengan `RESEARCH_DATA_BACKEND=local` atau
`RESEARCH_DATA_BACKEND=supabase`. Default-nya `local`, yang membaca CSV dari
`data/processed/`; file tersebut diabaikan Git.

### Deployment hosted melalui Supabase

Dashboard dapat membaca warehouse Supabase menggunakan token sesi pengguna, bukan
service-role key. Sebelum deploy:

1. Terapkan `supabase/schema_proyek_terkini.sql` pada proyek Supabase.
2. Tambahkan UUID akun dashboard yang disetujui ke `public.wh_dashboard_access`.
   Tanpa allowlist tersebut, tabel warehouse tertutup bagi user login.
3. Pastikan warehouse `wh_*` sudah dimuat dari CSV Tahap 05 melalui
   `python etl/load_warehouse_supabase.py --confirm-authorized-upload`.
4. Atur Streamlit secrets `SUPABASE_URL`, `SUPABASE_KEY`, dan
   `RESEARCH_DATA_BACKEND="supabase"`.
5. Jangan pernah mengatur `SUPABASE_SERVICE_KEY` pada aplikasi hosted; key itu
   hanya dipakai oleh loader lokal.

Jangan deploy sebelum skema, allowlist, login, dan pembacaan warehouse diuji pada
proyek Supabase yang benar. Proyek ini tidak menyimpan credential hosted di Git.

Jalankan tes dengan:

```powershell
python -m pytest
```

Tes tidak boleh bergantung pada CSV pasien lokal.