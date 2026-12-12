# Kamus Data Penelitian

Dokumen ini mendefinisikan kontrak data lokal untuk dashboard penelitian Y1/Y2. Sumber
analisis adalah keluaran Tahap 05, bukan CSV dummy yang dipakai prototipe dashboard lama.

## Lokasi dan unit analisis

| Tabel | Lokasi lokal | Unit analisis |
|---|---|---|
| Pasien | `data/processed/pasien_bersih.csv` | Satu baris per `id_pasien` |
| Kunjungan | `data/processed/kunjungan_bersih.csv` | Satu baris per kunjungan |

File data mentah dan hasil olahan tetap lokal serta tidak dimasukkan ke Git. Jalankan
pipeline Tahap 01–05 untuk menghasilkan tabel analisis; loader dashboard tidak membuat,
mengganti, atau mengimputasi file tersebut.

## Kolom wajib tabel pasien

| Kolom | Tipe/format | Arti dan aturan |
|---|---|---|
| `id_pasien` | String | ID samaran; wajib terisi dan unik pada tabel pasien |
| `jk` | Kategori `L` / `P` | Jenis kelamin dari kunjungan pertama; wajib terisi |
| `umur_pertama` | Integer atau kosong | Umur pada kunjungan paling awal |
| `kelompok_umur_pertama` | Kategori/string | Kelompok umur pasien pada kunjungan pertama |
| `umur_tidak_wajar` | Boolean | Penanda umur tidak wajar pada sedikitnya satu kunjungan |
| `Y1` | Bilangan bulat 0/1 | Status riwayat komplikasi yang tercatat |
| `Y2` | Bilangan bulat 0/1 | Status riwayat rawat inap yang tercatat |
| `ht` | Bilangan bulat 0/1 | Pernah tercatat memiliki HT |
| `chf` | Bilangan bulat 0/1 | Pernah tercatat memiliki CHF |
| `ppok` | Bilangan bulat 0/1 | Pernah tercatat memiliki PPOK |
| `pjk` | Bilangan bulat 0/1 | Pernah tercatat memiliki PJK |
| `jumlah_komorbid` | Bilangan bulat | Jumlah flag HT, CHF, PPOK, dan PJK |
| `hari_kunjungan` | Bilangan bulat | Jumlah tanggal kunjungan unik pasien |

Umur dapat kosong; data sumber Tahap 05 tetap dipertahankan, tetapi pasien dengan umur
pertama kosong atau bertanda `umur_tidak_wajar` tidak masuk kohor utama Tahap 06.
Tabel pasien tidak boleh memiliki ID kosong atau ganda, dan target Y1/Y2 tidak boleh
kosong.

## Kolom wajib tabel kunjungan

| Kolom | Tipe/format | Arti dan aturan |
|---|---|---|
| `id_pasien` | String | ID samaran yang harus ada pada tabel pasien |
| `layanan` | Kategori `RJ` / `RI` | Jenis layanan; wajib terisi |
| `tgl_masuk` | Tanggal | Tanggal kunjungan/masuk; wajib dapat diparse |

Kolom berikut tersedia pada keluaran Tahap 05 dan dapat dipakai fitur terkait bila masih
ada pada input aktual: `poli`, `unit`, `lama_rawat_hari`, `status_keluar`, `Y1`, `Y2`,
serta flag diagnosis dan komorbid. Loader inti tidak mensyaratkan kolom opsional ini.
Dashboard deskriptif memakai `ada_ulkus`, `ada_neuropati`, `ada_retinopati`,
`ada_nefropati`, dan `ada_ckd` pada tabel kunjungan untuk menghitung pasien dengan
masing-masing status riwayat komplikasi; bila suatu kolom tidak tersedia, halaman
menjelaskannya dan tidak menghitungnya dari Y1 sebagai pengganti.

## Definisi target dan faktor

- **Y1:** 1 bila pasien pernah memiliki flag ulkus, neuropati, retinopati, nefropati, atau
  CKD; selain itu 0.
- **Y2:** 1 bila pasien pernah memiliki layanan `RI`; selain itu 0.
- `ht`, `chf`, `ppok`, dan `pjk` adalah komorbid/faktor yang digunakan pada analisis.
  CKD merupakan bagian definisi Y1, bukan bagian `jumlah_komorbid`.
- Target menunjukkan **status riwayat yang tercatat dalam periode data**, bukan kejadian
  baru atau risiko masa depan.
- Filter layanan pada dashboard deskriptif hanya memengaruhi metrik dan grafik kunjungan
  yang menyatakan layanan terpilih. Pasien unik dan persentase Y1/Y2 tetap dihitung dari
  seluruh tabel pasien, sehingga pemilihan RJ saja tidak mengubah interpretasi Y2.
- Untuk analisis utama Tahap 06, populasi adalah pasien berumur valid dengan sedikitnya
  satu kunjungan RJ; HT, CHF, PPOK, dan PJK diambil dari kunjungan RJ. Analisis sensitivitas
  mensyaratkan umur, jenis kelamin, dan fitur valid, tetapi tidak mensyaratkan kunjungan
  RJ; analisis ini menggunakan riwayat komorbiditas seluruh kunjungan.
- Model klasifikasi Y1/Y2 adalah klasifikasi retrospektif status tercatat, bukan prediksi
  prospektif. Keputusan populasi dan sensitivitas dirinci di `docs/keputusan.md`.

Definisi tersebut mengikuti `docs/keputusan.md`. Perubahan definisi memerlukan persetujuan
tim/pembimbing dan catatan keputusan baru sebelum dipakai pada kode atau laporan.

## Validasi loader

Loader penelitian harus:

- menolak file yang tidak tersedia atau tabel kosong dan tidak menggantinya dengan data
  demo;
- memvalidasi kolom wajib, ID pasien, nilai Y1/Y2 0/1, kategori layanan, dan tanggal;
- menolak baris kunjungan yang merujuk ke ID pasien yang tidak ada pada tabel pasien;
- mengembalikan tabel pasien dan kunjungan tanpa mengubah file sumber.

Loader tidak menentukan validitas klinis diagnosis, tidak mengubah definisi target, dan
tidak menampilkan baris pasien pada output dokumentasi.
