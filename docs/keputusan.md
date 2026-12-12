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
- Pemetaan harus ditinjau orang lain sebelum hasil tahap 04 dipakai sebagai temuan final.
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
- Pengguna menetapkan pada 2026-12-12 bahwa dashboard dijalankan lokal pada mesin yang memiliki data berizin. CSV penelitian tetap lokal; autentikasi Supabase diwajibkan dan tidak ada fallback tanpa login.
- Pengguna mengonfirmasi pada 2026-12-12 bahwa pemetaan diagnosis telah ditinjau dan disetujui. Validasi Tahap 04 in-memory terhadap sumber anonim dan file mapping lokal lulus; sembilan flag biner hasil hitung ulang cocok dengan snapshot tersimpan setelah normalisasi tipe data.
- Pada snapshot lokal yang diperiksa, `pasien_bersih.csv` berisi 1.024 pasien dan Y1=305. Rekonstruksi Tahap 05 langsung dari hasil Tahap 04 yang sama, tanpa menulis berkas, menghasilkan 1.024 pasien, 5.258 kunjungan, Y1=305, dan Y2=249; hasil target cocok dengan CSV Tahap 05 lokal.
- Tanggal kunjungan yang teramati pada snapshot lokal adalah 2023-01-05 sampai 2025-12-31 (5.258 tanggal dapat diparse). Rentang ini berasal dari data, bukan konfirmasi periode resmi dalam protokol; rujukan sumber/periode observasi belum diberikan.
- Ringkasan Tahap 05 tanggal 2026-12-07 di `docs/laporan_pembersihan.md` mencatat Y1=323. Angka 323 tidak dapat direproduksi dari snapshot Tahap 04 lokal saat ini, dan sumber historisnya belum tersedia untuk perbandingan. Karena itu 305 adalah angka yang dapat direproduksi untuk snapshot lokal, tetapi belum menjadi angka penelitian final sampai sumber periode observasi dan penyebab selisih historis dipastikan.
- Aturan saran otomatis pada `src/04_diagnosis.py` berubah pada commit `6435ef9`, setelah file mapping lokal dibuat. Saran otomatis bukan mapping yang dipakai bila label manual telah ditinjau; hasil in-memory di atas memverifikasi bahwa mapping manual lokal yang disetujui menghasilkan flag yang sama dengan snapshot Tahap 04 tersimpan.
- Rekonsiliasi final harus memakai snapshot sumber, versi pipeline, dan versi mapping yang sama; rincian pasien tetap lokal. Jangan mengubah mapping hanya untuk menyamakan jumlah. Bila angka 323 tidak dapat direproduksi dari sumber historis yang sama, catat sebagai angka laporan lama yang belum tervalidasi. Angka final mengikuti keluaran ETL dengan mapping yang telah disetujui.
