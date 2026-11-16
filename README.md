# Dashboard Analisis dan Klasifikasi Diabetes Mellitus — RSUD Porsea

Prototipe dashboard Streamlit untuk mengeksplorasi beban kunjungan, profil pasien, dan klasifikasi Diabetes Mellitus pada periode 2023–2025. Dataset prototipe harus berupa data simulasi (dummy), bukan data pasien asli.

## Halaman dashboard

- **Ringkasan:** KPI pasien unik dan kunjungan, prevalensi DM, tren tahunan/bulanan, dan sebaran tipe DM.
- **Profil Pasien, Faktor Berhubungan, Kontrol Glikemik:** disiapkan sebagai halaman pengembangan.
- **Klasifikasi Tipe DM, Deteksi Pasien, Deteksi Pasien Manual:** kerangka fitur deteksi.
- **Kualitas Data, Pertanyaan Penelitian:** kerangka halaman untuk pelaporan dan eksplorasi.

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
- Halaman selain Ringkasan masih berupa placeholder.
- Klasifikasi dan analisis faktor bukan diagnosis medis atau bukti sebab-akibat.
- Hasil bergantung pada kelengkapan, definisi, dan validasi data; pertumbuhan hitungan tidak otomatis berarti insidensi meningkat.
- Fitur autentikasi memerlukan kredensial Supabase yang valid dan kebijakan akses sisi database.

## Teknologi

Python, Streamlit, Supabase, pandas, NumPy, Plotly, SciPy, statsmodels, dan scikit-learn.

## Anggota tim

Lengkapi nama anggota tim dan perannya di sini.
