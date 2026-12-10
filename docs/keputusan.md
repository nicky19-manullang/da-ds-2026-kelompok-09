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

## Tahap 06 - Faktor dan sensitivitas (2026-12-10)

- Implementasi sementara menampilkan Y1 dan Y2 secara terpisah pada pasien dengan kunjungan rawat jalan; ini bukan persetujuan metodologis atas pilihan populasi atau eksklusi.
- Belum ada definisi analisis sensitivitas yang disetujui dan dicatat. Sampai persetujuan tim dan pembimbing dicatat di dokumen ini, skenario sensitivitas tidak dihitung atau ditampilkan.
