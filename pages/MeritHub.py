from pathlib import Path
import streamlit as st
from services.branding import show_header

st.set_page_config(
    page_title="MeritHub Online Classes",
    page_icon="🎓",
    layout="wide"
)

st.markdown(
    """
    <style>
    [data-testid="stSidebar"] {
        display: none;
    }
    </style>
    """,
    unsafe_allow_html=True
)

ROOT = Path(__file__).resolve().parents[1]

css_file = ROOT / "static" / "style.css"

if css_file.exists():
    st.markdown(
        f"<style>{css_file.read_text(encoding='utf-8')}</style>",
        unsafe_allow_html=True
    )

show_header(
    "MeritHub Online Classes",
    "Access your online classroom and learning sessions."
)

# Center the MeritHub card
left, center, right = st.columns([1, 2, 1])

with center:
    with st.container(border=True):
        st.markdown("### 🎓 Open MeritHub")

        st.write(
            "Access your online classes, lectures and "
            "learning sessions through the MeritHub platform."
        )

        st.link_button(
            "Open MeritHub Login ↗",
            "https://merithub.com/login",
            use_container_width=True
        )

    st.write("")

    if st.button("← Back to Home", use_container_width=True):
        st.switch_page("app.py")
