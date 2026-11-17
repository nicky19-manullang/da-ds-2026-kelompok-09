# Laporan Pembersihan Data

Dibuat: 2026-11-17  
Sumber: `dummy_dm_porsea_v2.csv`

## Ringkasan

| Ukuran | Jumlah |
| --- | --- |
| Baris data mentah | 5,052 |
| Baris data bersih (kunjungan) | 4,962 |
| Baris dihapus | 90 |
| ID pasien mentah (unik) | 2,584 |
| Pasien unik setelah bersih | 2,500 |
| Pasien DM (status_dm = 1) | 980 (39.2%) |

## Masalah yang ditemukan dan penanganannya

| No | Masalah | Jumlah | Penanganan |
| --- | --- | --- | --- |
| 1 | ID pasien tidak baku (spasi, huruf kecil, tanda '-', tanpa pola P#####) | 91 | Diambil angkanya lalu diformat ulang menjadi P00001. |
| 2 | Format tanggal campuran (mis. dd/mm/yyyy) | 106 | Diparse dengan dayfirst=True, format='mixed', lalu disimpan sebagai yyyy-mm-dd. |
| 3 | Golongan darah huruf kecil (a, b, ab, o) | 75 | Distandarkan menjadi huruf besar (A, B, AB, O). |
| 4 | Rhesus ditulis '+' / '-' | 126 | Distandarkan menjadi Positif / Negatif. |
| 5 | Glukosa dalam satuan mmol/L | 255 | Dikalikan 18.018 agar seragam dalam mg/dL. |
| 6 | Kunjungan duplikat (pasien + tanggal + layanan sama) | 90 | Dihapus; dipertahankan baris dengan data paling lengkap. |
| 7 | usia di luar rentang wajar (1-120) | 9 | Diubah menjadi NaN. Usia 0 / di luar 1-120 dianggap placeholder. |
| 8 | imt di luar rentang wajar (10-70) | 9 | Diubah menjadi NaN. |
| 9 | lingkar_pinggang di luar rentang wajar (40-200) | 7 | Diubah menjadi NaN. |
| 10 | glukosa_darah di luar rentang wajar (20-600) | 3 | Diubah menjadi NaN. |
| 11 | kolesterol_total di luar rentang wajar (50-600) | 1 | Diubah menjadi NaN. |
| 12 | hdl di luar rentang wajar (10-150) | 1 | Diubah menjadi NaN. |
| 13 | trigliserida di luar rentang wajar (20-2000) | 1 | Diubah menjadi NaN. |
| 14 | IMT kosong (termasuk yang dikosongkan di atas) namun berat dan tinggi badan tersedia | 8 | Dihitung ulang: IMT = BB / (TB/100)^2. |
| 15 | IMT hasil hitung ulang masih di luar rentang | 1 | Diubah menjadi NaN. |
| 16 | Usia onset DM lebih besar dari usia pasien | 6 | Usia onset diubah menjadi NaN. |

## Distribusi tipe DM (pasien)

| Tipe DM | Pasien | Persen |
| --- | --- | --- |
| Non-DM | 1,520 | 60.8% |
| Tipe 2 | 856 | 34.2% |
| Tipe 1 | 56 | 2.2% |
| Gestasional | 35 | 1.4% |
| Tipe lain | 29 | 1.2% |
| Belum terklasifikasi | 4 | 0.2% |

## Pembanding dengan label mentah

Status DM hasil hitung ulang berbeda dari label mentah pada **2** pasien.  
Tipe DM berbeda pada **4** pasien.

| Tipe mentah | Tipe hitung ulang | Pasien |
| --- | --- | --- |
| Gestasional | Gestasional | 35 |
| Non-DM | Belum terklasifikasi | 2 |
| Non-DM | Non-DM | 1,520 |
| Tipe 1 | Tipe 1 | 56 |
| Tipe 2 | Belum terklasifikasi | 2 |
| Tipe 2 | Tipe 2 | 856 |
| Tipe lain | Tipe lain | 29 |

## Kelengkapan variabel pasien (nilai kosong)

| Variabel | Kosong | Persen kosong |
| --- | --- | --- |
| c_peptide | 2,426 | 97.0% |
| hba1c_rata | 1,614 | 64.6% |
| riwayat_keluarga_dm | 917 | 36.7% |
| riwayat_prediabetes | 740 | 29.6% |
| lingkar_pinggang | 710 | 28.4% |
| golongan_darah | 526 | 21.0% |
| dislipidemia | 510 | 20.4% |
| imt | 370 | 14.8% |
| hipertensi | 69 | 2.8% |

## Catatan dan asumsi

- Status DM = 1 bila ada kode ICD-10 E10-E14 atau O24 pada salah satu kunjungan, ATAU HbA1c maks >= 6,5, ATAU glukosa puasa maks >= 126, ATAU glukosa sewaktu maks >= 200 mg/dL.
- Tipe DM: E10 = Tipe 1, E11 = Tipe 2, O24 = Gestasional, E12-E14 = Tipe lain. Bila ada beberapa kode, dipakai yang paling sering (seri: yang terbaru). Memenuhi kriteria lab tanpa kode DM = Belum terklasifikasi.
- Kolom `status_dm` dan `tipe_dm` pada tabel kunjungan diisi dari hasil hitung ulang di tabel pasien.
- Variabel numerik pasien memakai rata-rata (HbA1c maks dan glukosa maks memakai nilai tertinggi); variabel kategorik memakai modus. Hasil autoantibodi GAD mengutamakan hasil pemeriksaan.
- Pasien berusia < 15 tahun diberi kelompok usia `<15` agar tidak kosong.
- Rentang wajar selain IMT, lingkar pinggang, dan tekanan darah ditambahkan karena data memuat nilai placeholder (0 dan 9999).
