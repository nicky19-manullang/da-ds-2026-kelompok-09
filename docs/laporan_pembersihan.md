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

## Tahap 05 - Tabel per Pasien (2026-12-07)

Sumber: `data/interim/04_kunjungan_flag.csv` (hasil Tahap 04 lokal).

### Ringkasan sebelum dan sesudah

| Ukuran | Sebelum (Tahap 04) | Sesudah (Tahap 05) |
| --- | ---: | ---: |
| Baris kunjungan | 5.258 | 5.258 |
| Pasien unik | 1.024 | 1.024 |
| Baris tabel pasien | - | 1.024 |
| ID pasien ganda di tabel pasien | - | 0 |
| Tanggal kunjungan unik per pasien (total) | - | 4.854 |

Tabel `kunjungan_bersih.csv` mempertahankan seluruh 5.258 baris sumber dan menambahkan ringkasan pasien. Ada 404 baris kunjungan yang berbagi tanggal dengan baris lain untuk pasien yang sama; baris-baris tersebut tetap dipertahankan, tetapi tanggal hanya dihitung sekali pada `hari_kunjungan`.

### Nilai kosong

| Variabel/kelompok | Kosong sebelum | Kosong pada tabel pasien |
| --- | ---: | ---: |
| `id_pasien` | 0 | 0 |
| `jk` | 0 | 0 |
| `umur_tahun` / `umur_pertama` | 1 | 1 |
| `umur_tidak_wajar` | 0 | 0 |
| `layanan` / `Y2` | 0 | 0 |
| `tgl_masuk` / `hari_kunjungan` | 0 | 0 |
| Semua flag komplikasi/komorbid dan `Y1` | 0 | 0 |

Satu pasien memiliki umur pertama kosong; pasien tersebut tetap disertakan dan kelompok umurnya `TIDAK DIKETAHUI`. Tidak ada nilai kosong pada `Y1` atau `Y2`.

### Hasil variabel target

| Variabel | Pasien bernilai 1 |
| --- | ---: |
| `Y1` (pernah memiliki komplikasi: ulkus, neuropati, retinopati, nefropati, atau CKD) | 323 |
| `Y2` (pernah memiliki layanan rawat inap/RI) | 249 |

**Catatan rekonsiliasi (2026-12-12):** angka Y1=323 di atas adalah angka pada
ringkasan historis ini dan tidak dapat direproduksi dari snapshot lokal saat ini.
Pemrosesan in-memory Tahap 04 dari sumber anonim dengan mapping lokal yang telah
dikonfirmasi disetujui menghasilkan flag yang sama dengan snapshot Tahap 04
tersimpan; Tahap 05 menghasilkan 1.024 pasien, 5.258 kunjungan, Y1=305, dan
Y2=249, cocok dengan CSV Tahap 05 lokal. Sumber berperiode 2023–2025 dan
mapping telah dikonfirmasi pengguna; gunakan 305/249 sebagai hasil operasional
resmi untuk snapshot proyek saat ini. Angka 323 tetap tercatat di bagian ini
hanya sebagai nilai historis superseded; penyebab selisihnya tidak diketahui.

### Keputusan dan keterbatasan

- Umur pertama diambil dari baris dengan `tgl_masuk` paling awal; bila tanggal sama, urutan baris sumber menjadi pemutus. `jk` diambil dari kunjungan pertama; tidak ditemukan pasien dengan nilai `jk` yang berbeda antarkunjungan.
- Terdapat 6 baris kunjungan dengan `umur_tidak_wajar=True`, mencakup 5 pasien. Semua pasien tetap dipertahankan; umur dikelompokkan menurut nilai umur, sedangkan flag pasien bernilai benar jika ada sedikitnya satu kunjungan yang ditandai tidak wajar.
- Umur pertama kosong tidak diimputasi. Tabel pasien menandai kelompoknya `TIDAK DIKETAHUI`.
- `jumlah_komorbid` menjumlahkan HT, CHF, PPOK, dan PJK. CKD adalah bagian dari `Y1` dan tidak dimasukkan sebagai faktor X.
- `kunjungan_bersih.csv` mengulang nilai hasil pasien pada tiap baris kunjungan; observasi tersebut bukan pasien independen. Hasil agregasi mengikuti nilai flag Tahap 04 dan tidak memvalidasi ulang diagnosis.