"""Tes koneksi Supabase (jalankan dari root proyek).

    python scripts/tes_koneksi.py

Memeriksa: .env, tabel ada, login user, RLS, simpan/hapus riwayat deteksi.
Akan meminta email & password user yang dibuat di Supabase > Authentication.
"""
from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dm_analysis.storage.repository import (  # noqa: E402
    delete_manual_detection,
    load_manual_history,
    save_manual_detection,
)
from dm_analysis.storage.supabase_client import (  # noqa: E402
    get_admin_client,
    get_client,
    is_configured,
    sign_in,
)

OK, FAIL = "[OK]  ", "[GAGAL]"


def step(label: str, fn):
    try:
        result = fn()
        print(f"{OK} {label}" + (f" -> {result}" if result is not None else ""))
        return result, True
    except Exception as e:  # noqa: BLE001
        print(f"{FAIL} {label}: {e}")
        return None, False


def main() -> None:
    print("=== Tes koneksi Supabase ===\n")

    if not is_configured():
        print(f"{FAIL} SUPABASE_URL / SUPABASE_KEY belum terisi di .env")
        return
    print(f"{OK} .env terbaca (URL: {os.getenv('SUPABASE_URL')})")

    # 1. Tabel ada? (anon tanpa login: RLS mengembalikan 0 baris, bukan error)
    anon = get_client()
    for tabel in ("dm_pasien", "dm_kunjungan", "manual_detections"):
        step(f"Tabel {tabel} ada", lambda t=tabel: (
            anon.table(t).select("*", count="exact").limit(1).execute() and "ada"
        ))

    # 2. Login user
    email = input("\nEmail user Supabase: ").strip()
    password = getpass.getpass("Password: ")
    sesi, ok = step("Login", lambda: sign_in(email, password))
    if not ok:
        print("\nBuat user dulu di Supabase > Authentication > Users, lalu ulangi.")
        return
    client = get_client(sesi["access_token"])

    # 3. Baca data klinis sebagai user login
    for tabel in ("dm_pasien", "dm_kunjungan"):
        step(f"Baca {tabel} (login)", lambda t=tabel: (
            f"{client.table(t).select('*', count='exact').limit(1).execute().count} baris"
        ))

    # 4. Simpan, baca, hapus riwayat deteksi
    def uji_riwayat():
        save_manual_detection(
            client,
            input_data={"tes": "koneksi", "umur": 40},
            probabilitas_dm=0.5,
            kategori_risiko="Tes",
            hasil_model="Tes koneksi",
        )
        df = load_manual_history(client, limit=5)
        baris_tes = df[df["kategori_risiko"] == "Tes"]
        for _id in baris_tes["id"]:
            delete_manual_detection(client, int(_id))
        return f"simpan, baca, hapus berhasil ({len(baris_tes)} baris tes)"

    step("Riwayat deteksi manual", uji_riwayat)

    # 5. RLS: anon (tanpa login) tidak boleh melihat data klinis
    def uji_rls():
        n = len(anon.table("dm_kunjungan").select("id").limit(5).execute().data or [])
        return "RLS aktif (anon tidak melihat data)" if n == 0 else f"PERHATIAN: anon melihat {n} baris"

    step("RLS data klinis", uji_rls)

    # 6. Service key (opsional, untuk script upload)
    if os.getenv("SUPABASE_SERVICE_KEY"):
        step("Secret key (admin)", lambda: (
            f"{get_admin_client().table('dm_pasien').select('*', count='exact').limit(1).execute().count} baris dm_pasien"
        ))
    else:
        print("[LEWATI] SUPABASE_SERVICE_KEY kosong (perlu hanya untuk upload CSV)")

    print("\nSelesai. Semua [OK] berarti Supabase siap dipakai.")


if __name__ == "__main__":
    main()