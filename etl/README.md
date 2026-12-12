# ETL dan Data Warehouse

Entry point `run_pipeline.py` membungkus skrip Tahap 01–06 yang masih dipelihara di
`src/`. Pipeline berhenti secara default pada Tahap 03. Pengguna telah
mengonfirmasi persetujuan pemrosesan dan peninjauan mapping; flag izin pada tahap
sensitif tetap menjadi pengaman operasional.

```powershell
# Tahap 01-03; pemrosesan sensitif terotorisasi dengan konfirmasi eksplisit
python etl/run_pipeline.py --input data/raw/sumber.xlsx --through 3 --allow-sensitive-processing

# Setelah pemetaan diagnosis ditinjau: Tahap 04-06
python etl/run_pipeline.py --start 4 --through 6

# Muat tabel Tahap 05 ke warehouse lokal
python etl/load_warehouse.py
```

Setiap entry point Tahap 01–03 juga menolak jalan tanpa flag
`--allow-sensitive-processing`; gunakan hanya untuk proses yang sudah
diotorisasi. Tahap 01–02 membuat keluaran interim yang dapat berisi
identitas langsung; Tahap 03 menyimpan peta identitas pribadi terpisah. Folder
`data/interim/` dan `data/processed/` diabaikan Git.

## Warehouse

`warehouse/schema.sql` membuat skema bintang SQLite. `etl/load_warehouse.py` memvalidasi
pasangan CSV Tahap 05, menolak ID yatim dan flag yang tidak valid, lalu mengganti isi
warehouse dalam satu transaksi. Input/output harus sudah dianonimkan dan tidak boleh
dianggap aman untuk publik hanya karena sudah dimuat ke SQLite.

Untuk Supabase, jalankan `supabase/schema_proyek_terkini.sql` di SQL Editor. File itu
mempertahankan tabel legacy, menambahkan RPC penggantian warehouse secara atomik,
dan membatasi pembacaan tabel `wh_*` pada user yang tercatat di
`public.wh_dashboard_access`. Tambahkan UUID user yang telah disetujui melalui
SQL Editor; jangan memberi akses ke semua user terautentikasi.

Loader lokal membaca `SUPABASE_URL` serta `SUPABASE_SERVICE_KEY` dari `.env`,
memvalidasi dan membangun warehouse sementara, lalu mengganti hanya tabel `wh_*`.
Jalankan `python etl/load_warehouse_supabase.py --confirm-authorized-upload`
hanya bila warehouse perlu dimuat ulang. Jangan pernah menaruh service-role key
di aplikasi hosted atau Git.

Untuk dashboard hosted, atur Streamlit secrets `SUPABASE_URL`, `SUPABASE_KEY`,
dan `RESEARCH_DATA_BACKEND="supabase"`. Aplikasi membaca warehouse memakai token
user yang login. Uji login, allowlist, dan pembacaan semua tabel pada proyek yang
benar sebelum deploy. Mode lokal tetap membaca CSV Tahap 05 dan menjadi default.
