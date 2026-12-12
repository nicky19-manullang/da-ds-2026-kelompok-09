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
harus dibereskan: `docs/laporan_pembersihan.md` mencatat **Y1 = 323**, sedangkan
CSV Tahap 05 yang saat ini menjadi acuan menghasilkan **Y1 = 305**. Jangan
memilih salah satu angka untuk naskah sebelum sumber perbedaan ditelusuri dan
hasilnya direkonsiliasi.

### Data legacy yang harus dipisahkan

`data/dm_pasien_bersih.csv` dan `data/dm_kunjungan_bersih.csv` adalah dataset
legacy dengan skema berbeda (masing-masing 2.500 pasien dan 4.962 kunjungan
pada pemeriksaan sebelumnya). Tabel Supabase `dm_pasien` dan `dm_kunjungan`
dipertahankan untuk legacy, tetapi **bukan sumber kohort penelitian terkini**.
Jangan mencampur data atau hasil dari kedua alur tersebut.

### Kriteria kohort

Keluaran Tahap 05 mencakup 1.024 pasien dan 5.258 kunjungan. Kriteria inklusi
dan eksklusi klinis/administratif sebelum data masuk ke pipeline harus
dikonfirmasi dari protokol dan sumber rumah sakit. Jangan menyimpulkan kriteria
tersebut hanya dari jumlah baris atau dari filter pada kode analisis sementara.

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
referensi kategori, penanganan data kosong, dan populasi analisis masih harus
disahkan sebelum hasil dibekukan untuk jurnal.

## ETL dan kualitas data

1. **Tahap 01–03:** penggabungan, pembersihan awal, dan anonimisasi. Tahap awal
   dapat menangani data sensitif; izin pemrosesan harus dipastikan. Peta
   identitas dan peta DPJP tetap terpisah dan privat.
2. **Tahap 04:** teks diagnosis dari kolom diagnosis kunjungan dipetakan menjadi
   kategori/flag. Pemetaan konservatif; diagnosis yang tidak jelas masuk
   `LAINNYA`. Pemetaan perlu ditinjau orang lain sebelum diperlakukan sebagai
   hasil final. Kode ICD seperti E10.0 tidak digunakan untuk menentukan tipe DM
   pada tahap ini.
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

Namun, analisis utama yang ada saat ini masih **prototipe metodologis**:

- Kode dan dashboard membatasi populasi utama pada pasien dengan kunjungan RJ,
  mengecualikan umur tidak wajar dan umur pertama kosong, serta memakai
  komorbid dari kunjungan RJ.
- `docs/keputusan.md` menyatakan pilihan populasi/eksklusi tersebut belum
  disetujui dan sensitivitas belum boleh dihitung atau ditampilkan sebelum
  disahkan.
- Berkas hasil Tahap 06 yang tersedia memuat model/skenario tambahan, sementara
  catatan keputusan belum menyetujuinya. Hasil tersebut jangan dikutip sebagai
  temuan final sebelum kode, keputusan, dan hasil dihitung ulang secara
  konsisten.

Sebelum menyusun bagian Hasil, tetapkan populasi utama, aturan umur,
penanganan pasien tanpa RJ, model yang akan dilaporkan, dan apakah analisis
sensitivitas disetujui. Setelah itu jalankan ulang pipeline dan cocokkan angka
hasil dengan CSV acuan.

## Pendekatan klasifikasi

Judul mencantumkan “Pendekatan Klasifikasi”, tetapi **belum ada hasil
klasifikasi yang tervalidasi untuk kohort penelitian terkini**. Model pada
`model.py`/`halaman/klasifikasi_tipe.py` merupakan prototipe klasifikasi tipe DM
dengan skema dan alur legacy/simulasi; model tersebut bukan bukti performa
klasifikasi pada 1.024 pasien Tahap 05. Navigasi dashboard penelitian saat ini
berisi kesiapan data, ringkasan deskriptif, profil pasien, komorbid/komplikasi,
dan faktor yang berhubungan.

Sebelum bagian klasifikasi masuk ke jurnal, tim perlu menetapkan:

1. target klasifikasi yang tepat (misalnya Y1 dan Y2 secara terpisah atau target
   lain yang disetujui);
2. prediktor yang tersedia sebelum hasil terjadi, agar tidak terjadi kebocoran
   label atau penggunaan informasi dari periode hasil;
3. strategi pembagian data/validasi yang mencegah kunjungan dari pasien yang
   sama masuk ke data latih dan uji;
4. metrik yang akan dilaporkan, termasuk performa per kelas dan penanganan
   ketidakseimbangan kelas; dan
5. cara membedakan klasifikasi status tercatat dari prediksi kejadian masa
   depan.

Jika klasifikasi belum dapat didefinisikan dan divalidasi pada kohort terkini,
jangan gunakan metrik dari prototipe legacy sebagai hasil penelitian ini.
Pertimbangkan untuk meninjau kembali kecocokan frasa “Pendekatan Klasifikasi”
di judul setelah keputusan metodologis dibuat.

## Dashboard, warehouse, dan penyimpanan

Dashboard penelitian membaca tabel Tahap 05 dan menampilkan kesiapan data,
ringkasan deskriptif, profil pasien, komorbid/komplikasi, serta faktor yang
berhubungan. Dashboard tidak membuktikan validitas klinis pemetaan diagnosis.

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

Perubahan penyimpanan ini perlu direkonsiliasi dengan keputusan terdahulu yang
menyebut keluaran Tahap 05 tetap lokal. Pastikan izin penggunaan dan
penyimpanan data kesehatan di layanan cloud telah sesuai dengan persetujuan
rumah sakit, kebijakan institusi, dan aturan yang berlaku. Jangan memasukkan
data baris pasien, peta identitas, kredensial, atau kunci Supabase ke naskah,
Git, issue, maupun lampiran publik.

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

## Hal yang harus diselesaikan sebelum naskah final

1. Rekonsiliasi jumlah Y1 (305 pada CSV saat ini versus 323 pada laporan lama).
2. Dokumentasikan sumber data, kriteria inklusi/eksklusi, dan definisi periode
   observasi dari protokol/sumber resmi.
3. Sahkan pemetaan diagnosis dan pilihan populasi/eksklusi analisis faktor.
4. Sahkan model utama dan status analisis sensitivitas; regenerasi seluruh
   hasil dari satu implementasi yang konsisten.
5. Tetapkan target dan protokol klasifikasi untuk kohort terkini, atau tinjau
   kembali frasa klasifikasi pada judul.
6. Rekonsiliasi keputusan penyimpanan lokal dengan pemuatan warehouse ke
   Supabase, termasuk izin, RLS, dan siapa yang boleh membaca data.
7. Bekukan versi data, kode, dan tabel agregat yang dipakai dalam jurnal;
   jangan mengambil angka dari prototipe lama atau CSV legacy.

## Berkas acuan

- `keputusan.md` — keputusan metodologis dan status persetujuan.
- `data_dictionary.md` — kontrak kolom, unit analisis, dan definisi Y1/Y2.
- `laporan_pembersihan.md` — laporan kualitas dan ringkasan terdahulu; angka
  target perlu direkonsiliasi dengan CSV terkini.
- `../src/05_tabel_pasien.py` — pembentukan tabel pasien Tahap 05.
- `../src/06_analisis.py` dan `../src/dm_analysis/faktor.py` — implementasi
  analisis faktor; samakan sebelum hasil final.
- `../warehouse/erd.md` dan `../supabase/schema_proyek_terkini.sql` — grain,
  struktur warehouse, dan skema Supabase proyek terkini.
