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
konfirmasi izin karena input/output tahap awal dapat memuat data sensitif; runner
memerlukan flag `--allow-sensitive-processing` dan berhenti default setelah anonimisasi.
Pemetaan diagnosis tetap perlu ditinjau manual sebelum Tahap 04.

```powershell
python etl/run_pipeline.py --input data/raw/sumber.xlsx --through 3 --allow-sensitive-processing
python etl/run_pipeline.py --start 4 --through 6
python etl/load_warehouse.py
```

Warehouse SQLite memuat tabel Tahap 05 ke `data/processed/warehouse.sqlite`. File data
dan database tetap lokal serta diabaikan Git; jangan membagikan data tanpa otorisasi.

## Alur penelitian aktif

1. Tahap 01–03 memproses data sensitif. Pastikan izin dan gunakan
   `--allow-sensitive-processing`.
2. Tinjau pemetaan diagnosis secara manual sebelum menjalankan Tahap 04.
3. Tahap 05 menghasilkan tabel pasien dan kunjungan untuk analisis.
4. Tahap 06 menjalankan analisis faktor Y1/Y2 pada pasien berumur valid dengan
   sedikitnya satu kunjungan RJ; HT, CHF, PPOK, dan PJK diambil dari kunjungan RJ.
   Sensitivitas memakai pasien berumur, berjenis kelamin, dan berfitur valid tanpa
   syarat RJ dan dilaporkan terpisah. Keputusan rinci dicatat di `docs/keputusan.md`.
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

## Menjalankan aplikasi dan tes

Pasang dependensi dari `requirements.txt`, lalu jalankan aplikasi:

```powershell
python -m pip install -r requirements.txt
streamlit run app.py
```

Login Supabase diwajibkan untuk membuka dashboard. Tanpa `SUPABASE_URL` dan
`SUPABASE_KEY`, aplikasi terkunci dan tidak beralih ke mode tanpa autentikasi.
Atur kedua variabel tersebut melalui `.env` lokal; jangan commit kredensial.
Akun dibuat oleh admin Supabase; aplikasi hanya menyediakan login, bukan pendaftaran.
Halaman penelitian membaca CSV dari `data/processed/` lokal; file tersebut
diabaikan Git. Jalankan aplikasi hanya pada mesin yang memiliki data berizin.
Deployment hosted belum siap karena pembacaan data penelitian belum memakai
storage terproteksi Supabase.

Jalankan tes dengan:

```powershell
python -m pytest
```

Tes tidak boleh bergantung pada CSV pasien lokal.