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
