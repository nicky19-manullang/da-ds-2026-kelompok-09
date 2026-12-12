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

Pipeline lengkap terakhir dijalankan ulang dari Tahap 04 sampai Tahap 06 pada
12 Desember 2026, memakai sumber lokal berperiode 2023–2025 dan mapping yang
telah dikonfirmasi ditinjau:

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

Hasil operasional resmi untuk snapshot sumber dan mapping yang disetujui adalah
**Y1 = 305** dan **Y2 = 249**. Ringkasan lama tanggal 2026-12-07 mencatat
**Y1 = 323**, tetapi angka itu tidak dapat direproduksi dari sumber dan mapping
yang tersedia. Perlakukan 323 sebagai angka historis yang superseded; jangan
campur ke naskah atau dashboard. Penyebab historis selisihnya tidak ditebak.

Alur kohor model utama sudah direkonsiliasi: 1.024 pasien; 1 umur kosong, 5 umur
tidak wajar, tanpa irisan; 1.018 berumur valid; 121 tanpa RJ, tetapi 1 di
antaranya juga berumur tidak valid, sehingga 120 pasien umur-valid dikeluarkan
karena tidak ada RJ. Kohor akhir adalah **898**, bukan 897. Mengurangkan 6
umur tidak valid dan 121 tanpa RJ langsung menghitung satu pasien dua kali.

### Data legacy yang harus dipisahkan

`data/dm_pasien_bersih.csv` dan `data/dm_kunjungan_bersih.csv` adalah dataset
legacy dengan skema berbeda (masing-masing 2.500 pasien dan 4.962 kunjungan
pada pemeriksaan sebelumnya). Tabel Supabase `dm_pasien` dan `dm_kunjungan`
dipertahankan untuk legacy, tetapi **bukan sumber kohort penelitian terkini**.
Jangan mencampur data atau hasil dari kedua alur tersebut.

### Kriteria kohort

Keluaran Tahap 05 mencakup 1.024 pasien dan 5.258 kunjungan pada register
2023–2025. Kohor operasional analisis utama adalah pasien berumur valid dengan
sedikitnya satu kunjungan RJ; faktor komorbid diambil dari RJ, sedangkan Y1/Y2
mencakup seluruh periode. Rincian ada di `docs/keputusan.md`; dashboard tidak
menetapkan kelayakan klinis.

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
Sumber register mencakup tahun 2023–2025, dengan tanggal kunjungan teramati
2023-01-05 sampai 2025-12-31. Kriteria analisis operasional dicatat dalam
`docs/keputusan.md`.

## ETL dan kualitas data

1. **Tahap 01–03:** penggabungan, pembersihan awal, dan anonimisasi. Tahap awal
   dapat menangani data sensitif; pengguna mengonfirmasi persetujuan yang
   diperlukan telah diperoleh. Peta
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
- Hasil yang dibekukan untuk snapshot saat ini adalah Y1=305/Y2=249 pada seluruh
  1.024 pasien, dan Y1=291/Y2=128 pada kohor utama n=898. Jangan gunakan lagi
  angka historis Y1=323 yang tidak dapat direproduksi.

Runner `src/06_analisis.py` sekarang menghasilkan M1, S1 (M1 ditambah log2
frekuensi hari RJ), dan S2 (Y1 tanpa nefropati/CKD). Rerun terbaru menghasilkan
32 baris regresi: 12 M1, 14 S1, dan 6 S2, termasuk OR, IK 95%, p, n, kejadian,
dan EPV. S1 memakai outcome utama; S2 menghasilkan Y1 tanpa ginjal=94 dari
n=898. Hasil ekspor berada di `data/processed/hasil_regresi.csv` secara lokal.
Tabel 7 naskah tidak ada di repo; penulis perlu menyalin hasil ekspor terbaru ke
naskah eksternal.

CSV Tahap 06 lokal telah dijalankan ulang pada 2026-12-12 dan memiliki label
M1/S1/S2 yang konsisten; file berada di `data/processed/` yang diabaikan Git.
Keluaran S2 lama yang berarti Y1 semua pasien tidak termasuk spesifikasi baru
dan tidak boleh dipertahankan dengan label S2 yang sama.

## Pendekatan klasifikasi

Dashboard penelitian memiliki eksperimen klasifikasi Y1 dan Y2 terpisah
dengan regresi logistik, Random Forest, dan Extra Trees. Tujuannya adalah
mengklasifikasikan **status retrospektif yang tercatat**, bukan memprediksi
kejadian mendatang. Kohor utama dan sensitivitas mengikuti `docs/keputusan.md`;
hasilnya tetap eksploratif dan bukan prediksi klinis.

Sebelum hasil klasifikasi dipakai dalam jurnal:

1. penulis memperbarui tabel metode dan hasil dari keluaran final yang
   direproduksi;
2. hasil utama dan sensitivitas ditinjau bersama metrik per kelas, class weight,
   dan keterbatasan kalibrasi skor; dan
3. peneliti utama menempatkan model sebagai analisis eksploratif,
   terpisah dari klaim asosiasi atau manfaat klinis.

Skrip klasifikasi `src/dm_analysis/classification_model.py` menggunakan regresi
logistik, Random Forest, dan Extra Trees dengan holdout 75/25, CV sampai lima
lipatan pada train, 100 pohon untuk kedua ensemble, dan ambang 0,50. Pengguna
menetapkan implementasi ini sebagai model resmi. Naskah harus mengikuti
konfigurasi kode ini; jangan mengklaim 5-fold × 2 pengulangan, 200 pohon, LASSO,
Gradient Boosting, atau hasil Stevani tanpa artefak pendukung. Dashboard
melaporkan metrik pada satu holdout, bukan ROC-AUC rata-rata/SD dari repeated CV
atau interval kepercayaan.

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
diubah. RLS tabel `wh_*` membatasi pembacaan pada UUID yang terdaftar di tabel
allowlist `wh_dashboard_access`. ETL mengganti isi tabel `wh_*` secara atomik
dan memakai `service_role` hanya dari lingkungan lokal.

Pengguna mengonfirmasi semua persetujuan yang diperlukan, termasuk izin
penggunaan data dan Supabase, serta menyatakan hanya satu akun autentikasi yang
terdaftar. Persetujuan bukan blocker proyek. Aplikasi hanya menyediakan login,
bukan pendaftaran. Backend `local` tetap menjadi default; backend `supabase`
membaca warehouse menggunakan token sesi user dan RLS. Sebelum deploy, terapkan
SQL terbaru, masukkan UUID user yang berwenang ke allowlist, atur Streamlit
secrets, dan uji koneksi terhadap proyek yang benar. Repo tidak memuat
kredensial atau UUID akun.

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
| Disetujui pengguna; verifikasi agregat lulus | Mapping lokal telah dinyatakan ditinjau/disetujui; rekonstruksi Tahap 04 in-memory lulus dan sembilan flag cocok dengan snapshot tersimpan setelah normalisasi tipe. Jangan menganggap saran otomatis sebagai persetujuan klinis. | Simpan rujukan review di catatan internal; jangan menaruh teks diagnosis mentah di Git. |
| Diselesaikan untuk snapshot saat ini | Rerun memakai sumber lokal dan mapping yang disetujui menghasilkan Y1=305/Y2=249. Angka lama Y1=323 tidak dapat direproduksi dan ditandai superseded; tidak digunakan pada hasil final saat ini. | Gunakan keluaran pipeline saat ini. Bila snapshot historis ditemukan, telusuri sebagai catatan sejarah; jangan mengganti angka tanpa revisi sumber/metode yang terdokumentasi. |
| Diselesaikan secara operasional | Periode sumber ditetapkan 2023–2025; rentang tanggal aktual 2023-01-05–2025-12-31. Definisi kohor serta alur 1.024 → 1.018 umur-valid → 898 umur-valid dengan RJ dicatat di `keputusan.md`. | Pakai penyebut dan eksklusi yang sama di semua tabel/naskah. |
| Selesai untuk snapshot; naskah eksternal perlu diperbarui | Tahap 06 menghasilkan 32 baris M1/S1/S2; ekspor terbaru berada di `data/processed/hasil_regresi.csv`. Tabel 7 naskah tidak ada di repo. | Salin nilai ekspor terbaru ke Tabel 7 dan cocokkan sebelum naskah dikirim. |
| Ditetapkan | Klasifikasi adalah status retrospektif; model resmi memakai konfigurasi aktif di `classification_model.py`. | Tulis metode dan keterbatasan sesuai implementasi; jangan klaim konfigurasi Stevani tanpa sumber. |
| Disetujui pengguna; siap konfigurasi deployment | Backend Supabase dan RLS allowlist tersedia di kode. Akun dan UUID tidak disimpan di repo. | Terapkan SQL terbaru, daftarkan UUID user pada `wh_dashboard_access`, atur secrets, dan smoke-test di proyek tujuan sebelum deploy. |
| Dikonfirmasi pengguna; bukan blocker | Pengguna menyatakan seluruh persetujuan yang diperlukan, termasuk etik dan penggunaan data, telah diperoleh. Dokumen sumber tidak berada di repo untuk menyalin metadata etik secara tepat. | Penulis menyalin nama komite/nomor keputusan persis dari dokumen sumber ke naskah. |
| Pengungkapan AI perlu finalisasi editorial | Data tingkat pasien pernah diproses dalam sesi berbantuan AI; jangan menyatakan sebaliknya. | Konfirmasi istilah/platform dan redaksi akhir sesuai kebijakan jurnal/institusi; ini pengungkapan, bukan penghalang persetujuan proyek. |
| Naskah aktual tidak tersedia di repo | Folder `paper/` hanya berisi lembar jurnal target dan ide judul/kontribusi; naskah dengan penanda kuning berada di luar workspace. | Penulis memperbarui naskah eksternal dengan keputusan etik yang disetujui dan pengungkapan AI yang akurat. |
| Siap dibekukan | Analisis lokal telah direproduksi; sumber/mapping disetujui; klasifikasi dan deployment memiliki konfigurasi terdokumentasi. | Catat commit/snapshot dan arsipkan hanya agregat yang disetujui sebelum publikasi. |

### Draf pernyataan untuk naskah - perlu persetujuan penulis

**Etika:** pengguna mengonfirmasi persetujuan etik telah diperoleh. Naskah aktual
tidak tersedia di repo; penulis menyalin nama komite, nomor, dan tanggal
persetujuan dari dokumen sumber yang disetujui. Jangan menebak atau mengganti
nomor persetujuan etik dengan nomor surat izin pelaksanaan.

**Penggunaan AI — draf untuk ditinjau tim:** “Perangkat berbantuan AI digunakan
untuk mendukung pengembangan perangkat lunak dan alur analisis. Selama
pengembangan, data tingkat pasien diproses dalam sesi berbantuan AI. Tim peneliti
tetap bertanggung jawab atas verifikasi kode, hasil analisis, dan interpretasi.”
Jangan menambahkan pernyataan bahwa tidak ada data pasien yang diproses/dibagikan
oleh AI. Sebelum dipakai, konfirmasi nama platform serta kesesuaian redaksi
dengan kebijakan institusi dan persyaratan jurnal.

Proyek siap dibekukan dan dipersiapkan untuk deployment. Deployment hosted masih
memerlukan konfigurasi manual Supabase/Streamlit dan smoke test di proyek tujuan.
Pembaruan Tabel 7, metadata etik, dan pernyataan AI pada naskah eksternal adalah
tugas finalisasi publikasi; persetujuan proyek, mapping, dan analisis bukan
blocker yang tertunda.

## Berkas acuan

- `keputusan.md` — keputusan analisis operasional, hasil rekonstruksi, dan
  hasil validasi yang sudah dijalankan.
- `data_dictionary.md` — kontrak kolom, unit analisis, dan definisi Y1/Y2.
- `laporan_pembersihan.md` — laporan kualitas dan nilai historis Y1=323 yang
  telah ditandai superseded terhadap hasil terkini.
- `../src/05_tabel_pasien.py` — pembentukan tabel pasien Tahap 05.
- `../src/06_analisis.py` dan `../src/dm_analysis/faktor.py` — implementasi
  analisis faktor dan ekspor M1/S1/S2 yang dapat direproduksi.
- `../warehouse/erd.md` dan `../supabase/schema_proyek_terkini.sql` — grain,
  struktur warehouse, dan skema Supabase proyek terkini.
