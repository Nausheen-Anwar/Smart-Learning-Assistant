
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]

def show_header(page_title="Smart Learning Assistant", caption=""):

    logo_path = ROOT / "assets" / "ust_logo.jpg"

    logo_col, title_col, contact_col = st.columns(
    [2, 6, 2],
    vertical_alignment="center"
)

    with logo_col:
        if logo_path.exists():
            st.image(str(logo_path), width=120)

    with title_col:
        st.markdown(
            f'<div class="portal-brand" style="text-align:center;">{page_title}</div>',
            unsafe_allow_html=True
        )


    with contact_col:
        st.markdown(
            """
            <div style="text-align:right;">
                <strong>Contact Us</strong><br>
                <a href="mailto:shammi.kumar@ustindia.com">
                    shammi.kumar@ustindia.com
                </a>
            </div>
            """,
            unsafe_allow_html=True
        )

    # Caption between header and divider
    if caption:
        st.markdown(
            f'<p class="portal-subtitle" style="text-align:center;">'
            f'{caption}</p>',
            unsafe_allow_html=True
        )

    st.markdown("---")

