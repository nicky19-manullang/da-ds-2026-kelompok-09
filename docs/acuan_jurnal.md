# Acuan Proyek untuk Penyusunan Jurnal

Dokumen ini merangkum ruang lingkup, data, definisi variabel, alur pengolahan,
analisis, dashboard, dan keputusan yang masih perlu disahkan. Gunakan sebagai
acuan kerja naskah; jangan menganggap bagian berstatus sementara sebagai hasil
final. Tidak ada data baris pasien atau identitas yang dicantumkan di sini.

## Judul

**Analisis Faktor yang Berhubungan dengan Komplikasi dan Rawat Inap pada Pasien
Diabetes Melitus di RSUD Porsea Tahun 2023–2025: Dashboard Analitik dan
Pendekatan Klasifikasi**

## Ringkasan proyek

Penelitian berfokus pada catatan pasien diabetes melitus di RSUD Porsea selama
periode 2023–2025. Proyek mengembangkan pipeline ETL yang dapat diulang,
dashboard analitik, analisis hubungan faktor pasien dengan dua status hasil
(Y1 dan Y2), serta rencana pendekatan klasifikasi. Data bersifat observasional
dan berasal dari satu rumah sakit. Analisis hubungan menunjukkan asosiasi,
bukan sebab-akibat.

Unit analisis utama untuk Y1/Y2 adalah **pasien**; satu pasien hanya dihitung
satu kali pada tabel pasien. Kunjungan tetap dianalisis pada tingkat kunjungan
untuk metrik layanan dan waktu. Y1 dan Y2 menggambarkan status yang pernah
tercatat selama periode data, bukan insidensi baru atau risiko masa depan.

## Sumber data dan kohort

### Sumber acuan proyek terkini

Gunakan keluaran Tahap 05 berikut sebagai sumber analisis terkini:

- `data/processed/pasien_bersih.csv`: satu baris per ID pasien samaran.
- `data/processed/kunjungan_bersih.csv`: satu baris per baris kunjungan.

Pemeriksaan agregat lokal pada 11 Desember 2026 menunjukkan:

| Ukuran | Jumlah |
|---|---:|
| Pasien | 1.024 |
| ID pasien unik | 1.024 |
| Kunjungan | 5.258 |
| Rentang tanggal kunjungan | 5 Januari 2023–31 Desember 2025 |
| Pasien dengan Y1 = 1 pada CSV saat ini | 305 |
| Pasien dengan Y2 = 1 pada CSV saat ini | 249 |
| Kunjungan RJ / RI | 4.965 / 293 |
| Umur pertama kosong | 1 pasien |
| Pasien dengan penanda umur tidak wajar | 5 |

Angka tersebut adalah ringkasan berkas lokal yang tersedia saat dokumen dibuat,
bukan pengganti pemeriksaan ulang saat analisis final. Ada ketidaksesuaian yang
harus dibereskan: ringkasan Tahap 05 tanggal 2026-12-07 di
`docs/laporan_pembersihan.md` mencatat **Y1 = 323**, sedangkan rekonstruksi
Tahap 05 dari snapshot lokal saat ini menghasilkan **Y1 = 305** dan cocok dengan
CSV Tahap 05 lokal. Snapshot historis yang menghasilkan 323 belum tersedia untuk
perbandingan. Angka 305 dapat direproduksi untuk snapshot saat ini, tetapi jangan
tetapkan sebagai hasil penelitian final sebelum pemetaan diagnosis ditinjau dan
sumber perbedaan historis dibereskan. File mapping dan Tahap 04 lokal juga
ditulis sebelum perubahan aturan saran diagnosis pada commit `6435ef9`;
rekonsiliasi harus memastikan versi aturan dan mapping yang benar-benar dipakai.

### Data legacy yang harus dipisahkan

`data/dm_pasien_bersih.csv` dan `data/dm_kunjungan_bersih.csv` adalah dataset
legacy dengan skema berbeda (masing-masing 2.500 pasien dan 4.962 kunjungan
pada pemeriksaan sebelumnya). Tabel Supabase `dm_pasien` dan `dm_kunjungan`
dipertahankan untuk legacy, tetapi **bukan sumber kohort penelitian terkini**.
Jangan mencampur data atau hasil dari kedua alur tersebut.

### Kriteria kohort

Keluaran Tahap 05 mencakup 1.024 pasien dan 5.258 kunjungan. Kriteria inklusi
dan eksklusi klinis/administratif sebelum data masuk ke pipeline tetap harus
dikonfirmasi dari protokol dan sumber rumah sakit. Untuk analisis Tahap 06,
keputusan kohor operasional adalah pasien berumur valid dengan sedikitnya satu
kunjungan RJ; definisi lengkap ada di `docs/keputusan.md`. Jangan menyimpulkan
kelayakan klinis hanya dari jumlah baris atau filter kode.

## Definisi hasil dan faktor

### Hasil utama

- **Y1 — riwayat komplikasi tercatat:** bernilai 1 jika selama periode data
  pasien pernah memiliki setidaknya satu flag ulkus, neuropati, retinopati,
  nefropati, atau CKD; selain itu 0.
- **Y2 — riwayat rawat inap tercatat:** bernilai 1 jika pasien pernah memiliki
  layanan rawat inap (`RI`) selama periode data; selain itu 0.

Kedua hasil adalah riwayat yang tercatat. Ketiadaan flag bukan bukti klinis
bahwa kondisi tidak ada; kondisi yang tidak didokumentasikan dapat tidak
terhitung. CKD merupakan komponen Y1 dan tidak dimasukkan ke jumlah komorbid.
HT, CHF, PPOK, dan PJK menjadi faktor kandidat. Layanan RI mendefinisikan Y2,
jadi urutan waktu untuk memperlakukannya sebagai prediktor Y2 belum ditetapkan.

### Faktor kandidat pada implementasi analisis

Implementasi analisis faktor menggunakan jenis kelamin, umur pada kunjungan
pertama, HT, CHF, PPOK, dan PJK. Umur dimodelkan per kenaikan 10 tahun dalam
regresi; kelompok umur dipakai untuk ringkasan kategorik. Definisi faktor,
referensi kategori, dan populasi operasional dicatat di `keputusan.md`.
Sumber periode observasi dan kriteria resmi inklusi/eksklusi masih harus
didokumentasikan sebelum hasil dibekukan untuk jurnal.

## ETL dan kualitas data

1. **Tahap 01–03:** penggabungan, pembersihan awal, dan anonimisasi. Tahap awal
   dapat menangani data sensitif; izin pemrosesan harus dipastikan. Peta
   identitas dan peta DPJP tetap terpisah dan privat.
2. **Tahap 04:** teks diagnosis dari kolom diagnosis kunjungan dipetakan menjadi
   kategori/flag. Pemetaan konservatif; diagnosis yang tidak jelas masuk
   `LAINNYA`. Pengguna mengonfirmasi mapping lokal telah ditinjau dan disetujui
   pada 2026-12-12; simpan bukti review internal. Kode ICD seperti E10.0 tidak
   digunakan untuk menentukan tipe DM pada tahap ini.
3. **Tahap 05:** tabel pasien dan kunjungan dibentuk dari flag Tahap 04.
   Kunjungan pertama ditentukan oleh tanggal masuk paling awal; jika sama,
   urutan baris sumber dipertahankan. Hari kunjungan menghitung tanggal unik
   pasien, sementara kunjungan pada tanggal sama tetap dipertahankan.
4. **Validasi:** loader menolak kolom wajib yang hilang, nilai flag tidak biner,
   tanggal tidak valid, ID pasien kosong/ganda, ID kunjungan tanpa pasien, dan
   ketidaksesuaian definisi Y1/Y2 antara tabel.

Umur kosong tidak diimputasi dan pasien tetap ada pada keluaran Tahap 05.
Penanda umur tidak wajar juga tidak menghapus pasien dari tabel sumber
penelitian. Jika analisis mengecualikan kelompok tertentu, jumlah dan alasannya
harus dilaporkan sebagai keputusan metode, bukan perubahan diam-diam pada
dataset.

## Analisis yang tersedia dan statusnya

Implementasi analisis faktor memisahkan Y1 dan Y2. Uji bivariat yang tersedia
adalah chi-square/Fisher untuk variabel kategorik dan Mann–Whitney U untuk umur.
Model logistik menghasilkan odds ratio dan interval kepercayaan 95% yang
disesuaikan terhadap faktor kandidat. Hasil tetap harus ditafsirkan sebagai
asosiasi.

Namun, Rancangan analisis Tahap 06 yang disetujui:

- Analisis utama memakai pasien berumur valid dengan kunjungan RJ dan komorbid
  yang tercatat pada RJ; sensitivitas memakai pasien dengan umur, jenis kelamin,
  dan fitur valid tanpa syarat RJ, dengan komorbid seluruh kunjungan.
- Model Y1/Y2 hanya mengklasifikasikan status retrospektif yang tercatat; model
  bukan prediksi prospektif atau alat klinis. Hasil klasifikasi tetap eksploratif.
- Jumlah Y1=305 dapat direproduksi pada snapshot lokal saat ini, tetapi belum
  final; ringkasan Tahap 05 tanggal 2026-12-07 mencatat Y1=323. Jangan kutip
  hitungan atau hasil model sebagai final sebelum pemetaan diagnosis ditinjau dan
  perbedaan snapshot historis diperiksa.

Sebelum menyusun bagian Hasil, selesaikan peninjauan mapping, jalankan ulang
pipeline, dan cocokkan denominator serta angka hasil dengan CSV acuan dan
keputusan yang tercatat.

## Pendekatan klasifikasi

Dashboard penelitian kini memiliki eksperimen klasifikasi Y1 dan Y2 terpisah
dengan regresi logistik, Random Forest, dan Extra Trees. Tujuannya adalah
mengklasifikasikan **status retrospektif yang tercatat**, bukan memprediksi
kejadian mendatang. Kohor utama dan sensitivitas mengikuti `docs/keputusan.md`;
hasilnya tetap eksploratif dan belum boleh dipakai sebagai hasil final sebelum
validasi pemetaan diagnosis selesai.

Sebelum hasil klasifikasi dipakai dalam jurnal:

1. peninjau pemetaan diagnosis menyetujui pemetaan; pemilik pipeline mencari
   snapshot historis yang menghasilkan Y1=323 dan merekonsiliasinya dengan
   Y1=305 yang direproduksi pada snapshot lokal saat ini, termasuk memastikan
   versi aturan saran diagnosis dan mapping manual;
2. pipeline dijalankan kembali pada snapshot/mapping yang disetujui dan angka
   denominator serta outcome diperbarui;
3. hasil utama dan sensitivitas ditinjau bersama metrik per kelas, class weight,
   dan keterbatasan kalibrasi skor; dan
4. peneliti utama menyetujui penempatan model sebagai analisis eksploratif,
   terpisah dari klaim asosiasi atau manfaat klinis.

Pembagian data per pasien mencegah pasien yang sama masuk train dan holdout,
tetapi tidak menyelesaikan urutan waktu prediktor-outcome. Karena itu model ini
tidak dapat dipresentasikan sebagai prediksi prospektif. Jangan gunakan hasil
dari prototipe klasifikasi legacy sebagai hasil model penelitian terkini.

## Dashboard, warehouse, dan penyimpanan

Dashboard penelitian membaca tabel Tahap 05 dan menampilkan kesiapan data,
ringkasan deskriptif, profil pasien, komorbid/komplikasi, faktor yang
berhubungan, model klasifikasi, tentang data/metode, dan kualitas data.
Dashboard tidak membuktikan validitas klinis pemetaan diagnosis.

Warehouse proyek terkini menggunakan model bintang dengan:

- `wh_dim_patient`, `wh_dim_date`, `wh_dim_service`,
  `wh_dim_diagnosis_profile`;
- `wh_fact_visit` (satu baris per kunjungan); dan
  `wh_fact_patient_outcome` (satu baris per pasien).

Warehouse tersebut telah dimuat ke Supabase: 1.024 pasien, 5.258 kunjungan,
678 tanggal, 17 layanan, dan 31 profil diagnosis. Tabel legacy `dm_*` tidak
diubah. RLS aktif pada tabel `wh_*`; belum ada policy client, sehingga akses
aplikasi melalui API tetap tertutup sampai aturan akses anggota tim disepakati.
ETL mengganti isi tabel `wh_*` secara atomik dan memakai `service_role` hanya
dari lingkungan lokal.

Pengguna mengonfirmasi izin rumah sakit dan Supabase, serta menyatakan hanya ada
satu akun autentikasi yang didaftarkan. Kode aplikasi hanya menyediakan
`sign_in_with_password`; tidak ada alur pendaftaran. Tanpa konfigurasi Supabase,
dashboard sekarang terkunci, bukan terbuka sebagai demo lokal. Keberadaan akun
dan status konfigurasi pada proyek Supabase aktif tidak dapat diverifikasi dari
repo. Policy client untuk `wh_*` sengaja tetap tidak ada; aplikasi penelitian
membaca `data/processed/*.csv` lokal, bukan warehouse Supabase. Data tersebut
diabaikan Git, jadi deployment hosted belum siap tanpa storage/mount terproteksi
dan keputusan akses yang sesuai.

Jangan memasukkan data baris pasien, peta identitas, kredensial, atau kunci
Supabase ke naskah, Git, issue, maupun lampiran publik.

## Keterbatasan yang perlu dibahas

- Data berasal dari satu rumah sakit dan bersifat observasional; generalisasi
  ke fasilitas lain terbatas.
- Status komplikasi dan komorbid ditentukan dari diagnosis yang tercatat dan
  pemetaan teks; pencatatan yang tidak lengkap dapat menimbulkan bias.
- Pasien dengan kunjungan lebih banyak mempunyai lebih banyak kesempatan untuk
  memiliki kondisi yang tercatat (bias deteksi).
- Data Tahap 05 untuk analisis faktor berfokus pada demografi dasar dan flag
  diagnosis; banyak variabel klinis/laboratorium, terapi, dan gaya hidup tidak
  menjadi fitur pada analisis tersebut.
- Y1/Y2 merupakan status sepanjang periode pengamatan; hasil tidak menetapkan
  urutan temporal atau kausalitas.
- Penggabungan pasien memakai ID samaran; jumlah pasien dan keterkaitan rekam
  perlu dijelaskan sesuai proses anonimisasi dan deduplikasi.

## Gerbang penyelesaian sebelum naskah final

| Status | Tindakan | Penanggung jawab / bukti selesai |
|---|---|---|
| Dikonfirmasi pengguna; peran/bukti belum dicatat | Mapping lokal telah dinyatakan ditinjau/disetujui; rekonstruksi Tahap 04 in-memory lulus dan sembilan flag cocok dengan snapshot tersimpan setelah normalisasi tipe. Jangan menganggap saran otomatis sebagai persetujuan klinis. | Catat peran reviewer, tanggal, dan rujukan bukti di catatan internal; jangan menaruh teks diagnosis mentah di Git. |
| Menunggu | Cari sumber/snapshot yang menghasilkan Y1=323 dan cocokkan dengan Y1=305 yang direproduksi dari snapshot lokal. | Pemilik pipeline; catat versi input, aturan/mapping, pipeline, dan agregat per tahap. |
| Menunggu | Konfirmasi sumber resmi, periode observasi, dan kriteria inklusi/eksklusi dari protokol atau pemilik data. Snapshot saat ini mencakup kunjungan 2023-01-05–2025-12-31; rentang teramati ini bukan bukti periode resmi. | Peneliti utama/pemilik data; dokumentasikan rujukan dan denominator yang disetujui. |
| Diverifikasi in-memory; finalisasi menunggu protokol | Tahap 04–05 direkonstruksi tanpa menulis file; kohor, analisis faktor, dan model utama/sensitivitas berhasil dihitung pada snapshot lokal. Ulangi dan arsipkan hanya setelah sumber/periode resmi dipastikan. | Pemilik pipeline; semua hasil final harus memakai snapshot dan mapping yang sama. |
| Ditetapkan, belum final | Model adalah klasifikasi retrospektif status tercatat; kohor utama RJ + umur valid, sensitivitas pasien berumur valid dengan fitur/jenis kelamin valid. | Keputusan operasional ada di `keputusan.md`; hasil tetap eksploratif sampai sumber/periode dan Y1 direkonsiliasi. |
| Dikonfirmasi pengguna; konfigurasi remote belum diverifikasi | Pengguna menyatakan izin RS/Supabase telah disetujui dan satu akun dibuat. Kode hanya mengizinkan login Supabase; RLS `wh_*` tetap tanpa policy client. | Pemilik data/admin; pastikan daftar akun aktif dan scope izin sesuai, lalu simpan rujukan internal. Jangan membuat policy client atau mengunggah ulang tanpa kebutuhan eksplisit. |
| Diputuskan: lokal | Dashboard membaca CSV lokal yang diabaikan Git; pengguna memilih menjalankan hanya pada mesin yang memiliki data berizin. Tidak ada deployment hosted dalam scope saat ini. | Pastikan `.env` lokal tidak masuk Git dan mesin dibatasi ke pengguna berwenang; jangan salin CSV ke repository/hosting publik. |
| Menunggu | Bekukan versi data, mapping, kode, konfigurasi akses, dan tabel agregat untuk naskah. | Peneliti utama; catat commit/snapshot dan arsipkan hanya agregat yang sudah disetujui. |

Proyek tidak boleh disebut selesai untuk publikasi selama gerbang bertanda
**Menunggu** belum ditutup. Tes perangkat lunak yang lulus tidak menggantikan
review mapping, persetujuan pemilik data, atau persetujuan metodologi.

## Berkas acuan

- `keputusan.md` — keputusan analisis operasional, hasil rekonstruksi, dan
  validasi yang masih menunggu.
- `data_dictionary.md` — kontrak kolom, unit analisis, dan definisi Y1/Y2.
- `laporan_pembersihan.md` — laporan kualitas dan ringkasan terdahulu; angka
  target perlu direkonsiliasi dengan CSV terkini.
- `../src/05_tabel_pasien.py` — pembentukan tabel pasien Tahap 05.
- `../src/06_analisis.py` dan `../src/dm_analysis/faktor.py` — implementasi
  analisis faktor; samakan sebelum hasil final.
- `../warehouse/erd.md` dan `../supabase/schema_proyek_terkini.sql` — grain,
  struktur warehouse, dan skema Supabase proyek terkini.
