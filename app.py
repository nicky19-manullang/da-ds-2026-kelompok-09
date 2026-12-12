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
            "halaman/model_klasifikasi.py",
            title="Model Klasifikasi Y1/Y2",
            icon=":material/science:",
        ),
        st.Page(
            "halaman/tentang_data_metode.py",
            title="Tentang Data dan Metode",
            icon=":material/menu_book:",
        ),
        st.Page(
            "halaman/kualitas_data_penelitian.py",
            title="Kualitas Data",
            icon=":material/rule:",
        ),
        st.Page(
            "halaman/unduh_ringkasan.py",
            title="Unduh Ringkasan Agregat",
            icon=":material/download:",
        ),
    ],
})
if not require_login():
    st.stop()
halaman.run()