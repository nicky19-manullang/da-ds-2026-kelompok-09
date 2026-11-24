# Dashboard Analisis dan Klasifikasi Diabetes Mellitus — RSUD Porsea

Prototipe dashboard Streamlit untuk mengeksplorasi beban kunjungan, profil pasien, dan klasifikasi Diabetes Mellitus pada periode 2023–2025. Dataset prototipe harus berupa data simulasi (dummy), bukan data pasien asli.

## Halaman dashboard

- **Ringkasan:** KPI pasien unik dan kunjungan, prevalensi DM, tren tahunan/bulanan, dan sebaran tipe DM.
- **Faktor Berhubungan:** analisis deskriptif proporsi faktor pasien menurut status DM dan Non-DM.
- **Kontrol Glikemik:** KPI kelengkapan, histogram HbA1c/glukosa, hubungan keduanya, serta ringkasan menurut usia dan jenis kelamin pada pasien DM dengan filter lokal tiap visualisasi.
- **Profil Pasien:** disiapkan sebagai halaman pengembangan.
- **Klasifikasi Tipe DM, Deteksi Pasien, Deteksi Pasien Manual:** kerangka fitur deteksi.
- **Kualitas Data:** ringkasan jumlah baris dan pasien sebelum/sesudah pembersihan, grafik nilai kosong, serta laporan pembersihan.
- **Pertanyaan Penelitian:** kerangka halaman untuk eksplorasi.

## Data dan definisi

Siapkan file simulasi berikut di folder `data/` (file data yang sudah tersedia jangan ditimpa): `dummy_dm_porsea_v2.csv`, `dm_kunjungan_bersih.csv`, dan `dm_pasien_bersih.csv`. Utilitas juga dapat membaca `laporan_pembersihan.md` bila tersedia. Data pasien dan hasil olahan diabaikan Git.

Untuk prototipe, status DM dapat ditandai berdasarkan kode diagnosis ICD-10 E10–E14 atau O24, atau kriteria laboratorium HbA1c ≥ 6,5%, GDP ≥ 126 mg/dL, atau GDS ≥ 200 mg/dL. Ambang dan interpretasi ini perlu dikonfirmasi oleh penanggung jawab klinis; data sintetis tidak mendukung kesimpulan klinis.

## Menjalankan aplikasi

1. Buat environment Python dan pasang dependensi: `pip install -r requirements.txt`.
2. Salin `.env.example` menjadi `.env`, lalu isi `SUPABASE_URL` dan `SUPABASE_KEY`.
3. Jalankan `streamlit run app.py`.

Tanpa kredensial Supabase, aplikasi berjalan pada mode demo lokal dengan data sintetis yang dibuat sementara di memori. Jika `.env` diisi, aplikasi menggunakan login Supabase. Siapkan akun melalui admin Supabase Auth. Riwayat deteksi manual memerlukan tabel `manual_detections` dengan kolom `user_id`, `created_at`, field pada `utils.MANUAL_HISTORY_COLUMNS`, `probabilitas_dm`, `kategori_risiko`, dan `hasil_model`; aktifkan kebijakan RLS agar pengguna hanya dapat mengakses baris miliknya.

## Keterbatasan

- CSV harus mengikuti skema yang diharapkan aplikasi; validasi memerlukan penyesuaian bila nama kolom sumber berbeda.
- Halaman Profil Pasien dan Kontrol Glikemik masih berupa placeholder; analisis Faktor Berhubungan saat ini bersifat deskriptif.
- Klasifikasi dan analisis faktor bukan diagnosis medis atau bukti sebab-akibat.
- Hasil bergantung pada kelengkapan, definisi, dan validasi data; pertumbuhan hitungan tidak otomatis berarti insidensi meningkat.
- Fitur autentikasi memerlukan kredensial Supabase yang valid dan kebijakan akses sisi database.

## Teknologi

Python, Streamlit, Supabase, pandas, NumPy, Plotly, SciPy, statsmodels, dan scikit-learn.

## Anggota tim

Lengkapi nama anggota tim dan perannya di sini.

---

## Versi Alternatif: Aplikasi Penyiapan Data Kunjungan Pasien

Aplikasi Streamlit untuk menyiapkan dan meninjau data kunjungan pasien Diabetes Mellitus. Aplikasi menerima data CSV atau Excel, memvalidasi dan membersihkan baris, lalu menampilkan distribusi kategori diagnosis serta menyediakan unduhan hasil dalam format CSV.

### Fitur

- Memuat berkas `.csv` dan `.xlsx` melalui aplikasi atau dari folder `data/raw`.
- Menormalkan nama kolom dan memvalidasi data pasien.
- Menghitung jumlah kunjungan dan pasien unik berdasarkan ID samaran.
- Menampilkan distribusi kategori diabetes dan tabel hasil pemrosesan.
- Menyimpan hasil bersih di `data/processed/patients_clean.csv` dan menyediakan unduhan.

### Persyaratan

- Python 3.10 atau lebih baru.
- Dependensi yang tercantum di `requirements.txt`.

### Instalasi dan menjalankan aplikasi

Buat dan aktifkan virtual environment, lalu pasang dependensi:

```bash
python -m venv .venv
```

Di Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Di macOS atau Linux:

```bash
source .venv/bin/activate
```

Pasang dependensi dan jalankan aplikasi:

```bash
pip install -r requirements.txt
streamlit run app.py
```

Buka alamat lokal yang ditampilkan Streamlit di terminal.

### Format data

Unggah CSV atau Excel (`.xlsx`) dengan kolom wajib berikut. Nama kolom tidak peka huruf besar/kecil; spasi akan dinormalisasi menjadi garis bawah.

| Kolom | Keterangan |
| --- | --- |
| `patient_id` | ID pasien samaran; tidak boleh kosong |
| `visit_date` | Tanggal kunjungan yang dapat dibaca sebagai tanggal |
| `diagnosis` | Kode atau label diagnosis |

Baris dengan nilai wajib yang kosong atau tanggal tidak valid akan ditolak. Baris duplikat akan dihapus. Jumlah baris yang ditolak ditampilkan di aplikasi.

Sebagai alternatif unggah, letakkan berkas CSV atau Excel di `data/raw` lalu pilih berkas tersebut pada sidebar.

### Kategori diagnosis

Pemetaan kategori dikonfigurasi melalui `DIAGNOSIS_MAPPING` di `src/dm_analysis/config.py`. Isikan pasangan kode/label diagnosis dengan kategori yang telah divalidasi oleh tim klinis. Pencocokan mengabaikan spasi di awal/akhir serta perbedaan kapitalisasi.

Sebelum pemetaan diisi, diagnosis yang belum dikenal akan ditampilkan sebagai **Belum diklasifikasikan**. Aplikasi tidak menyimpulkan tipe diabetes dari kode yang tidak dipetakan.

### Hasil pemrosesan

Setelah data berhasil diproses, aplikasi menulis `data/processed/patients_clean.csv`. Folder `data/raw` disediakan untuk berkas masukan lokal; jangan memasukkan data pasien yang belum dianonimkan atau tidak diotorisasi.

### Menjalankan pengujian

```bash
python -m unittest discover -s tests
```

### Integrasi Supabase

Klien Supabase tersedia di `src/dm_analysis/storage/supabase_client.py`, tetapi belum digunakan oleh alur aplikasi saat ini. Jika integrasi tersebut akan digunakan, salin `.env.example` menjadi `.env` lalu isi `SUPABASE_URL` dan `SUPABASE_KEY` melalui secret yang aman. Jangan commit `.env` atau membagikan kredensial.