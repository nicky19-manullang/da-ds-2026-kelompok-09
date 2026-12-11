import streamlit as st

from streamlit_auth import init_supabase, require_login

st.set_page_config(page_title="DM RSUD Porsea", page_icon=":material/monitoring:", layout="wide")
init_supabase()
halaman = st.navigation({
    "Penelitian": [
        st.Page(
            "halaman/kesiapan_data.py",
            title="Kesiapan Data Y1/Y2",
            icon=":material/fact_check:",
            default=True,
        ),
        st.Page(
            "halaman/ringkasan_deskriptif.py",
            title="Ringkasan Deskriptif",
            icon=":material/dashboard:",
        ),
        st.Page(
            "halaman/profil_pasien_penelitian.py",
            title="Profil Pasien Penelitian",
            icon=":material/groups:",
        ),
        st.Page(
            "halaman/komorbid_komplikasi.py",
            title="Komorbid dan Komplikasi",
            icon=":material/health_and_safety:",
        ),
        st.Page(
            "halaman/faktor_berhubungan_penelitian.py",
            title="Faktor yang Berhubungan",
            icon=":material/analytics:",
        ),
        st.Page(
            "halaman/kualitas_data_penelitian.py",
            title="Kualitas Data",
            icon=":material/rule:",
        ),
    ],
    "Prototipe lama (data simulasi)": [
        st.Page("halaman/ringkasan.py", title="Ringkasan", icon=":material/dashboard:"),
        st.Page("halaman/profil_pasien.py", title="Profil Pasien", icon=":material/groups:"),
        st.Page("halaman/faktor_berhubungan.py", title="Faktor Berhubungan", icon=":material/analytics:"),
        st.Page("halaman/kontrol_glikemik.py", title="Kontrol Glikemik", icon=":material/bloodtype:"),
        st.Page("halaman/klasifikasi_tipe.py", title="Klasifikasi Tipe DM", icon=":material/category:"),
        st.Page("halaman/deteksi_pasien.py", title="Deteksi Pasien", icon=":material/person_search:"),
        st.Page("halaman/deteksi_manual.py", title="Deteksi Pasien Manual", icon=":material/edit_note:"),
        st.Page("halaman/kualitas_data.py", title="Kualitas Data", icon=":material/fact_check:"),
        st.Page("halaman/pertanyaan_penelitian.py", title="Pertanyaan Penelitian", icon=":material/help:"),
    ],
})
if not require_login():
    st.stop()
halaman.run()
