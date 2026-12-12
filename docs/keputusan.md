# Keputusan Proyek

## Tahap 03 - Anonimisasi (2026-12-07)

- Skrip 03 hanya membaca hasil tahap 02 dan menulis hasilnya ke file output tahap 03; output tidak boleh menimpa input atau file peta pribadi.
- Nama file output publik tahap 03 harus diawali `03_` agar tidak menimpa hasil tahap lain.
- File peta identitas dan peta DPJP tetap sebagai file pribadi lokal dan tidak dimasukkan ke Git.
- Pemeriksaan teknis pada skrip bukan jaminan keamanan berbagi; izin dan aturan berbagi data tetap harus dipastikan sebelum output dibagikan.

## Tahap 04 - Pemetaan diagnosis (2026-12-07)

- Daftar teks dan frekuensinya dibuat dari `diagnosa_1` sampai `diagnosa_6` pada output tahap 03.
- File kerja pemetaan disimpan di `docs/pemetaan_diagnosis.csv`, tetapi diabaikan Git karena berisi nilai dan frekuensi yang berasal dari data kesehatan.
- Saran kategori dibuat secara konservatif; diagnosis yang tidak jelas masuk `LAINNYA`. Kode ICD `E10.0` tidak digunakan untuk menentukan tipe DM.
- Pengguna mengonfirmasi pada 2026-12-12 bahwa pemetaan telah ditinjau dan disetujui sebelum digunakan untuk hasil proyek saat ini.
- Output tahap 04 disimpan terpisah di `data/interim/` dan tidak menimpa keluaran tahap sebelumnya.

## Tahap 05 - Tabel per Pasien (2026-12-07)

- Input Tahap 05 adalah `data/interim/04_kunjungan_flag.csv`; input Tahap 04 tidak diubah.
- Kunjungan pertama ditentukan oleh `tgl_masuk` paling awal; jika tanggal sama, urutan baris input dipertahankan. Nilai `jk` diambil dari kunjungan pertama.
- `Y1` bernilai 1 jika salah satu flag ulkus, neuropati, retinopati, nefropati, atau CKD pernah bernilai 1. CKD tidak menjadi faktor X.
- `Y2` bernilai 1 jika pasien pernah memiliki layanan `RI`. HT, CHF, PPOK, dan PJK menjadi faktor X; `jumlah_komorbid` adalah jumlah flag tersebut yang pernah bernilai 1.
- `hari_kunjungan` menghitung tanggal kunjungan unik per pasien, bukan jumlah baris.
- Umur tidak wajar tidak mengeluarkan pasien: umur tetap dikelompokkan menurut nilai umur, dengan flag pasien bernilai benar jika sedikitnya satu kunjungan memiliki `umur_tidak_wajar=True`. Umur pertama kosong diberi kelompok `TIDAK DIKETAHUI`.
- CSV hasil Tahap 05 tetap lokal dan tidak dimasukkan ke Git.

## Tahap 06 - Populasi utama dan sensitivitas (2026-12-12)

- Unit analisis adalah satu baris per pasien. Populasi utama mencakup pasien dengan umur pertama tersedia, tidak ditandai `umur_tidak_wajar` oleh pipeline, dan memiliki sedikitnya satu kunjungan RJ.
- Faktor HT, CHF, PPOK, dan PJK untuk analisis utama diambil dari kunjungan RJ. Y1 dan Y2 tetap merupakan status riwayat yang dihitung selama seluruh periode data.
- Sensitivitas menggunakan pasien dengan umur valid dan data fitur/jenis kelamin valid tanpa mensyaratkan kunjungan RJ. Faktor komorbiditas sensitivitas menggunakan riwayat seluruh kunjungan. Hasilnya dilaporkan terpisah dari populasi utama.
- Model Y1/Y2 adalah klasifikasi retrospektif status yang tercatat, bukan prediksi kejadian setelah tanggal indeks dan bukan alat klinis. Urutan waktu fitur-outcome belum ditetapkan.
- Pengguna mengonfirmasi pada 2026-12-12 bahwa semua persetujuan yang diperlukan telah diperoleh. Persetujuan tidak dianggap blocker; jangan masukkan dokumen izin atau data pasien ke Git.
- Backend dashboard `local` tetap default. Untuk deployment hosted, gunakan warehouse Supabase melalui login user, RLS, dan allowlist UUID pada `wh_dashboard_access`; jangan gunakan service-role key pada aplikasi.
- Pengguna mengonfirmasi pada 2026-12-12 bahwa pemetaan diagnosis telah ditinjau dan disetujui. Validasi Tahap 04 in-memory terhadap sumber anonim dan file mapping lokal lulus; sembilan flag biner hasil hitung ulang cocok dengan snapshot tersimpan setelah normalisasi tipe data.
- Rerun penuh Tahap 04–06 pada 2026-12-12 dari mapping yang disetujui menghasilkan 1.024 pasien, 5.258 kunjungan, Y1=305, dan Y2=249. Angka tersebut menjadi hasil operasional resmi untuk snapshot proyek saat ini.
- Sumber berjudul `PASIEN_DM_RAWAT_INAP_DAN_RAWAT_JALAN_2023-2025.xlsx`; rentang tanggal kunjungan yang teramati adalah 2023-01-05 sampai 2025-12-31. Periode analisis proyek ditetapkan 2023–2025 sesuai cakupan sumber.
- Laporan lama Tahap 05 mencatat Y1=323, tetapi tidak ada snapshot atau keluaran historis pendukung di repo. Angka 323 ditandai superseded dan tidak digunakan; penyebab historisnya tidak ditebak.
- Alur kohor menjelaskan selisih 897/898: total 1.024; umur kosong 1; umur tidak wajar 5; keduanya tidak beririsan; umur valid 1.018; tanpa RJ 121, termasuk 1 pasien yang juga berumur tidak valid; tanpa RJ di antara umur valid 120; kohor akhir umur valid + RJ 898.
- Aturan saran otomatis pada `src/04_diagnosis.py` berubah pada commit `6435ef9`, setelah file mapping lokal dibuat. Saran otomatis bukan mapping yang dipakai bila label manual telah ditinjau; hasil in-memory di atas memverifikasi bahwa mapping manual lokal yang disetujui menghasilkan flag yang sama dengan snapshot Tahap 04 tersimpan.
- `src/06_analisis.py` menghasilkan M1, S1 (M1 ditambah log2 frekuensi hari RJ), dan S2 (Y1 tanpa nefropati/CKD). Rerun terbaru menghasilkan 32 baris regresi: M1 12, S1 14, S2 6; kohor utama n=898, Y1=291, Y2=128; S2 Y1=94.
- Berkas Tabel 7 naskah tidak ditemukan di repositori. Karena itu kecocokan telah diverifikasi terhadap CSV hasil lama, tetapi penulis tetap harus membandingkan keluaran baru secara langsung dengan Tabel 7 sebelum mengirim naskah.
- `src/dm_analysis/classification_model.py` adalah model resmi proyek. Gunakan konfigurasi kode (logistik, Random Forest, Extra Trees; holdout 75/25; CV hingga 5-fold pada train; 100 pohon; ambang 0,50) pada naskah. Tidak ada bukti bahwa konfigurasi identik dengan Stevani/Tabel 2; jangan mengklaim demikian.
- Pengguna mengonfirmasi bahwa persetujuan etik dan penggunaan data telah didapat. Surat persetujuan tidak berada di repo; penulis menyalin nama komite/nomor keputusan secara akurat dari dokumen sumber ke naskah, tanpa menganggap nomor surat izin sebagai nomor etik.
- Data tingkat pasien pernah diproses dalam sesi berbantuan AI. Naskah harus menyatakannya secara jujur; jangan menulis bahwa tidak ada data pasien yang diproses/dibagikan AI. Platform dan redaksi final perlu dicocokkan dengan kebijakan jurnal/institusi, bukan sebagai blocker izin proyek.
- Naskah dengan penanda kuning berada di luar workspace; folder `paper/` hanya berisi lembar target jurnal dan ide judul. Placeholder naskah eksternal belum diubah.
- Rekonsiliasi menggunakan snapshot sumber, versi pipeline, dan mapping yang sama; rincian pasien tetap lokal. Jangan mengubah mapping untuk menyamakan hasil lama. Bila snapshot historis 323 ditemukan, catat sebagai investigasi histori saja dan jangan mengganti hasil saat ini tanpa persetujuan revisi metode/data.
