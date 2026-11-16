# Kamus Data (Draf)

Lengkapi dokumen ini setelah menerima skema resmi dari pemilik data. Catat nama kolom sumber, tipe data, arti, format/kode yang valid, aturan nilai kosong, dan apakah kolom dapat mengidentifikasi pasien.

| Kolom kanonis | Wajib | Tipe/format yang diharapkan | Catatan |
|---|---:|---|---|
| `patient_id` | Ya | String pseudonim | Jangan menyimpan nama, NIK, nomor rekam medis, alamat, atau kontak di dashboard. |
| `visit_date` | Ya | Tanggal yang dapat dibaca pandas | Tetapkan zona waktu/periode penelitian jika relevan. |
| `diagnosis` | Ya | String | Simpan nilai sumber; definisikan kode dan istilah diagnosis. |
| `dm_type` | Tidak | Label/kode terverifikasi | Gunakan hanya jika ditetapkan/diturunkan melalui aturan klinis yang disetujui. |
| `age` | Tidak | Angka tahun | Tentukan perlakuan usia tidak wajar atau hilang. |
| `sex` | Tidak | Kategori sesuai sumber | Dokumentasikan semua kategori dan nilai tidak diketahui. |

## Aturan pemrosesan awal

- Header kolom diubah ke huruf kecil dan spasi menjadi garis bawah.
- `patient_id`, `visit_date`, dan `diagnosis` diperlukan oleh pipeline.
- Baris tanpa ID samaran, tanggal valid, atau diagnosis dihapus; tanggal tidak valid dianggap kosong.
- Duplikat baris identik dihapus. Aturan deduplikasi berbasis kunjungan/pasien perlu disepakati, karena kunjungan berulang bisa sah.
- Diagnosis dan tipe DM tidak dikoreksi secara klinis oleh pipeline. Mapping harus eksplisit dan tervalidasi.

## Mapping diagnosis

Tambahkan mapping kode/teks sumber ke kategori keluaran di `src/dm_analysis/config.py` hanya setelah disahkan. Catat versi aturan, tanggal berlaku, dan pihak yang memvalidasi.
