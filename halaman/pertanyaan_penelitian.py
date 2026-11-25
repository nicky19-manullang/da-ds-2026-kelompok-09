from __future__ import annotations

import pandas as pd
import streamlit as st

from model import latih_model_tipe
from utils import angka, banner, gaya_dashboard, muat_data, persen, versi_data


@st.cache_resource(show_spinner="Menyiapkan model klasifikasi tipe DM...")
def _model_tipe(versi: int, _pasien: pd.DataFrame) -> dict:
    return latih_model_tipe(versi, _pasien)


def _pct_ya(s: pd.Series) -> float:
    """Persentase 'Ya' di antara nilai yang tercatat."""
    s = s.dropna()
    return float((s.astype(str).str.casefold() == "ya").mean() * 100) if len(s) else float("nan")


def _med(s: pd.Series) -> str:
    s = pd.to_numeric(s, errors="coerce").dropna()
    return angka(s.median(), 1) if len(s) else "-"


def _pasangan(dm: pd.DataFrame, non: pd.DataFrame, kolom: str, nama: str) -> str:
    if kolom not in dm:
        return ""
    return f"{nama} {persen(_pct_ya(dm[kolom]), 1)} pada DM vs {persen(_pct_ya(non[kolom]), 1)} pada non-DM"


def _temuan_p1(pasien: pd.DataFrame) -> str:
    dm, non = pasien[pasien["status_dm"] == 1], pasien[pasien["status_dm"] == 0]
    baris = [f"Data memuat {angka(len(pasien))} pasien: {angka(len(dm))} DM "
             f"({persen(len(dm) / len(pasien) * 100, 1)}) dan {angka(len(non))} non-DM.",
             f"Median usia {_med(dm['usia'])} tahun pada DM vs {_med(non['usia'])} tahun pada non-DM; "
             f"median IMT {_med(dm['imt'])} vs {_med(non['imt'])} kg/m²."]
    ya = [t for t in (_pasangan(dm, non, "hipertensi", "hipertensi"),
                      _pasangan(dm, non, "riwayat_keluarga_dm", "riwayat keluarga DM")) if t]
    if ya:
        baris.append("Pasien DM cenderung lebih tua. Proporsi pasien yang tercatat memiliki: " + "; ".join(ya) + ".")
    return "\n".join(f"- {b}" for b in baris)


def _temuan_p2(pasien: pd.DataFrame) -> str:
    dm, non = pasien[pasien["status_dm"] == 1], pasien[pasien["status_dm"] == 0]
    faktor = [("hipertensi", "Hipertensi"), ("dislipidemia", "Dislipidemia"),
              ("riwayat_keluarga_dm", "Riwayat keluarga DM"), ("riwayat_prediabetes", "Riwayat prediabetes")]
    baris = [f"- {_pasangan(dm, non, k, n)}." for k, n in faktor if k in pasien]
    baris.append("- Halaman Faktor Berhubungan menampilkan perbandingan proporsi per kategori faktor. "
                 "Halaman ini bersifat deskriptif dan belum menghitung odds ratio maupun regresi multivariat.")
    return "\n".join(baris)


def _temuan_p3(pasien: pd.DataFrame) -> str:
    dm = pasien[pasien["status_dm"] == 1]
    kol = next((k for k in ("hba1c_rata", "hba1c") if k in dm), None)
    if kol is None:
        return "- Kolom HbA1c tidak tersedia pada data."
    h = pd.to_numeric(dm[kol], errors="coerce").dropna()
    if h.empty:
        return "- Belum ada pasien DM dengan HbA1c."
    kosong = 100 - len(h) / len(dm) * 100
    return "\n".join([
        f"- HbA1c tersedia pada {angka(len(h))} dari {angka(len(dm))} pasien DM; {persen(kosong, 1)} belum diperiksa.",
        f"- Rata-rata HbA1c {angka(h.mean(), 1)}%. Dengan ambang 7%, hanya {persen((h <= 7).mean() * 100, 1)} "
        "pasien yang terperiksa tergolong terkendali.",
    ])


def _temuan_p4(pasien: pd.DataFrame) -> str:
    try:
        m = _model_tipe(versi_data(), pasien)
    except ValueError as exc:
        return f"- Model belum dapat dilatih: {exc}"
    t1 = m["metrik"].set_index("Kelas").loc["Tipe 1"]
    return "\n".join([
        f"- Model regresi logistik dilatih pada {angka(m['n'])} pasien DM dengan validasi silang 5 lipatan: "
        f"F1 makro {angka(m['f1_makro'], 2)} dan akurasi seimbang {angka(m['akurasi_seimbang'], 2)}.",
        f"- Tipe 1: recall {angka(t1['Recall'], 2)} tetapi precision hanya {angka(t1['Precision'], 2)}, "
        "karena banyak pasien Tipe 2 salah terprediksi sebagai Tipe 1.",
        "- Pola pada data simulasi sengaja ditanam, jadi angka ini hanya menunjukkan bahwa kerangka analisis berfungsi.",
    ])


def _pertanyaan(kode: str, pertanyaan: str, halaman: str, temuan: str, batas: list[str], saran: list[str]):
    with st.expander(f"{kode}. {pertanyaan}"):
        st.markdown(f"**Pertanyaan penelitian**\n\n{pertanyaan}")
        st.markdown(f"**Ringkasan temuan** (lihat halaman *{halaman}*)\n\n{temuan}")
        st.markdown("**Keterbatasan relevan**\n\n" + "\n".join(f"- {b}" for b in batas))
        st.markdown("**Rekomendasi untuk data asli**\n\n" + "\n".join(f"- {s}" for s in saran))


def main():
    gaya_dashboard()
    banner()
    st.title("Pertanyaan penelitian")
    st.caption("Pemetaan pertanyaan penelitian ke temuan di dashboard, beserta keterbatasan dan saran untuk data asli.")
    try:
        pasien, _ = muat_data(versi_data())
    except (FileNotFoundError, ValueError, OSError) as exc:
        st.info(f"Data simulasi belum siap: {exc}")
        return

    _pertanyaan(
        "P1", "Bagaimana karakteristik pasien DM dibandingkan non-DM di RSUD Porsea 2023-2025?",
        "Profil Pasien", _temuan_p1(pasien),
        ["Pasien non-DM adalah pasien rumah sakit, bukan sampel populasi umum.",
         "Sebagian variabel (misalnya lingkar pinggang dan data laboratorium) banyak yang kosong."],
        ["Tambahkan uji perbedaan (uji t/Mann-Whitney, chi-square) disertai nilai p dan interval kepercayaan.",
         "Gunakan kelompok pembanding yang jelas, misalnya dicocokkan menurut usia dan jenis kelamin."],
    )
    _pertanyaan(
        "P2", "Faktor apa yang berhubungan dengan status DM?",
        "Faktor Berhubungan", _temuan_p2(pasien),
        ["Perbedaan proporsi tidak sama dengan hubungan sebab-akibat.",
         "Belum ada penyesuaian antarfaktor (confounding), misalnya usia dan IMT yang saling berkaitan.",
         "Riwayat keluarga DM (sekitar 37% kosong) dan riwayat prediabetes (sekitar 30% kosong) banyak yang tidak tercatat."],
        ["Hitung odds ratio dengan interval kepercayaan 95%.",
         "Jalankan regresi logistik multivariat untuk menyesuaikan faktor perancu.",
         "Tangani data kosong secara eksplisit (misalnya imputasi berganda), bukan membuangnya diam-diam."],
    )
    _pertanyaan(
        "P3", "Bagaimana kontrol glikemik pasien DM?",
        "Kontrol Glikemik", _temuan_p3(pasien),
        ["Hanya pasien yang diperiksa HbA1c yang dinilai, sehingga hasil bisa bias (pasien yang diperiksa mungkin lebih sakit).",
         "Ambang 7% bersifat umum; target individu dapat berbeda menurut usia dan penyakit penyerta.",
         "HbA1c rata-rata menyembunyikan perubahan dari waktu ke waktu."],
        ["Gunakan HbA1c terbaru atau seri HbA1c per pasien untuk melihat tren.",
         "Catat tanggal pemeriksaan dan terapi yang dipakai agar kontrol dapat dikaitkan dengan pengobatan."],
    )
    _pertanyaan(
        "P4", "Bisakah tipe DM diklasifikasikan dari data klinis?",
        "Klasifikasi Tipe DM", _temuan_p4(pasien),
        ["Label tipe berasal dari kode ICD-10, bukan gold standard.",
         "Jumlah pasien Tipe 1 dan Gestasional sedikit, sehingga metrik kelas tersebut tidak stabil.",
         "C-peptide dan autoantibodi GAD hampir seluruhnya kosong, padahal paling informatif untuk Tipe 1."],
        ["Validasi label tipe oleh dokter atau melalui rekam medis.",
         "Lengkapi pemeriksaan C-peptide dan autoantibodi, lalu uji ulang model.",
         "Lakukan validasi eksternal pada data periode atau rumah sakit lain."],
    )

    st.subheader("Keterbatasan umum")
    st.markdown(
        "- **Data simulasi:** pola sengaja ditanam, sehingga hasil tidak boleh dikutip sebagai temuan klinis.\n"
        "- **Bias seleksi:** data berasal dari rumah sakit, bukan populasi umum.\n"
        "- **Label tipe DM** berasal dari kode ICD-10 dan bukan gold standard.\n"
        "- **Banyak nilai kosong** pada pemeriksaan laboratorium.\n"
        "- **Hubungan statistik tidak sama dengan sebab-akibat.**"
    )


main()