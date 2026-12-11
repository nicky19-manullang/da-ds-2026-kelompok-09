-- Skema legacy untuk Dashboard DM RSUD Porsea.
-- Jalankan di Supabase Dashboard > SQL Editor.
-- Data pasien harus data samaran (pseudonymized) atau simulasi.
-- Warehouse proyek penelitian terkini ada di schema_proyek_terkini.sql.

-- ============ 1. Pasien ============
create table if not exists public.dm_pasien (
    patient_id      text primary key,
    jenis_kelamin   text,
    umur            integer,
    status_dm       boolean,
    tipe_dm         text,
    extra           jsonb not null default '{}'::jsonb,  -- kolom tambahan dari CSV
    created_at      timestamptz not null default now()
);

-- ============ 2. Kunjungan ============
create table if not exists public.dm_kunjungan (
    id              bigint generated always as identity primary key,
    patient_id      text not null,
    visit_date      date not null,
    diagnosis       text,
    kode_icd10      text,
    hba1c           numeric,
    gdp             numeric,
    gds             numeric,
    tipe_dm         text,
    extra           jsonb not null default '{}'::jsonb,
    created_at      timestamptz not null default now()
);

create index if not exists idx_dm_kunjungan_patient on public.dm_kunjungan (patient_id);
create index if not exists idx_dm_kunjungan_date    on public.dm_kunjungan (visit_date);

-- ============ 3. Riwayat deteksi manual ============
create table if not exists public.manual_detections (
    id              bigint generated always as identity primary key,
    user_id         uuid not null default auth.uid() references auth.users (id) on delete cascade,
    created_at      timestamptz not null default now(),
    input_data      jsonb not null,          -- isi field utils.MANUAL_HISTORY_COLUMNS
    probabilitas_dm numeric not null,
    kategori_risiko text not null,
    hasil_model     text not null
);

create index if not exists idx_manual_detections_user
    on public.manual_detections (user_id, created_at desc);

-- ============ 4. Row Level Security ============
alter table public.dm_pasien         enable row level security;
alter table public.dm_kunjungan      enable row level security;
alter table public.manual_detections enable row level security;

-- Data pasien/kunjungan: hanya user login yang boleh membaca.
-- Penulisan dilakukan lewat service_role (script upload), yang melewati RLS.
drop policy if exists "pasien_read_authenticated" on public.dm_pasien;
create policy "pasien_read_authenticated" on public.dm_pasien
    for select to authenticated using (true);

drop policy if exists "kunjungan_read_authenticated" on public.dm_kunjungan;
create policy "kunjungan_read_authenticated" on public.dm_kunjungan
    for select to authenticated using (true);

-- Riwayat deteksi manual: setiap user hanya mengakses barisnya sendiri.
drop policy if exists "manual_select_own" on public.manual_detections;
create policy "manual_select_own" on public.manual_detections
    for select to authenticated using (user_id = auth.uid());

drop policy if exists "manual_insert_own" on public.manual_detections;
create policy "manual_insert_own" on public.manual_detections
    for insert to authenticated with check (user_id = auth.uid());

drop policy if exists "manual_delete_own" on public.manual_detections;
create policy "manual_delete_own" on public.manual_detections
    for delete to authenticated using (user_id = auth.uid());