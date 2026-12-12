# ETL dan Data Warehouse

Entry point `run_pipeline.py` membungkus skrip Tahap 01–06 yang masih dipelihara di
`src/`. Pipeline berhenti secara default pada Tahap 03 karena pemetaan diagnosis perlu
ditinjau anggota tim sebelum dipakai sebagai hasil.

```powershell
# Tahap 01-03; memerlukan izin memproses file sumber yang sensitif
python etl/run_pipeline.py --input data/raw/sumber.xlsx --through 3 --allow-sensitive-processing

# Setelah pemetaan diagnosis ditinjau: Tahap 04-06
python etl/run_pipeline.py --start 4 --through 6

# Muat tabel Tahap 05 ke warehouse lokal
python etl/load_warehouse.py
```

Jangan jalankan Tahap 01–03 jika izin pemrosesan belum dikonfirmasi. Tahap 01–02
membuat keluaran interim yang dapat berisi identitas langsung; Tahap 03 menyimpan
peta identitas pribadi terpisah. Folder `data/interim/` dan `data/processed/`
diabaikan Git.

## Warehouse

`warehouse/schema.sql` membuat skema bintang SQLite. `etl/load_warehouse.py` memvalidasi
pasangan CSV Tahap 05, menolak ID yatim dan flag yang tidak valid, lalu mengganti isi
warehouse dalam satu transaksi. Input/output harus sudah dianonimkan dan tidak boleh
dianggap aman untuk publik hanya karena sudah dimuat ke SQLite.

Untuk Supabase, jalankan `supabase/schema_proyek_terkini.sql` di SQL Editor. File itu
mempertahankan tabel legacy dan menambahkan RPC penggantian warehouse secara atomik.
Setelah SQL terbaru dijalankan dan izin penyimpanan cloud dipastikan, muat CSV Tahap 05
dengan `python etl/load_warehouse_supabase.py --confirm-authorized-upload`. Loader
membaca `SUPABASE_URL` serta `SUPABASE_SERVICE_KEY` dari `.env`, memvalidasi dan
membangun warehouse lokal sementara, lalu mengganti hanya tabel `wh_*`. Jangan pernah
menaruh service-role key di aplikasi atau Git.
