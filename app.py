from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parent

st.set_page_config(
    page_title="AI Learning Assistant",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="collapsed",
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

# Load CSS from static folder
css_file = ROOT / "static" / "style.css"

if css_file.exists():
    st.markdown(
        f"<style>{css_file.read_text(encoding='utf-8')}</style>",
        unsafe_allow_html=True,
    )

logo_col, title_col, image_col = st.columns(
    [1, 4, 2],
    vertical_alignment="center"
)

# UST Logo
with logo_col:
    logo_path = ROOT / "assets" / "ust_logo.jpg"

    if logo_path.exists():
        st.image(str(logo_path), width=120)

# Application Title
with title_col:
    st.markdown(
        '<div class="portal-brand">Smart Learning Assistant</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<p class="portal-subtitle">'
        'A central place for online classes, '
        'AI-powered learning and student evaluation.'
        '</p>',
        unsafe_allow_html=True
    )

# Assistance Image
with image_col:
    assistance_path = ROOT / "assets" / "assistance.png"

    if assistance_path.exists():
        st.image(str(assistance_path), width=300)

st.markdown("---")

image1, image2, image3 = st.columns(3, gap="medium")

with image1:
    st.image(
        str(ROOT / "assets" / "online-class.png"),
        width= 500
    )

with image2:
    st.image(
        str(ROOT / "assets" / "ai-tutor.png"),
        width= 500
    )

with image3:
    st.image(
        str(ROOT / "assets" / "evaluation.png"),
        width= 500
    )

col1, col2, col3 = st.columns(3, gap="large")

# MeritHub card
with col1:
    st.markdown(
        '<div class="portal-card">'
        '<div class="portal-icon">🎥</div>'
        '<h3>Online Learning Classes</h3>'
        '<p>Access your online classes and learning sessions.</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    if st.button(
        "Open Online Learning Classes",
        key="open_merithub",
        use_container_width=True
    ):
        st.switch_page("pages/MeritHub.py")


# Smart Learning Assistant card
with col2:
    st.markdown(
        '<div class="portal-card">'
        '<div class="portal-icon">🤖</div>'
        '<h3>Smart AI Tutor</h3>'
        '<p>Learn from your uploaded training documents with AI.</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    if st.button(
        "Open Smart AI Tutor",
        key="open_tutor",
        use_container_width=True
    ):
        st.switch_page("pages/Smart_Learning_Assistant.py")


# Evaluation card
with col3:
    st.markdown(
        '<div class="portal-card">'
        '<div class="portal-icon">📝</div>'
        '<h3>Evaluation</h3>'
        '<p>Open the student evaluation section.</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    if st.button(
        "Open Evaluation",
        key="open_evaluation",
        use_container_width=True
    ):
        st.switch_page("pages/Evaluation.py")


st.markdown(
    """
    <div class="portal-footer">
        <strong>Smart Learning Assistant</strong>
        <p>
            Contact:
            <a href="mailto:shammi.kumar@ustindia.com">
                shammi.kumar@ustindia.com
            </a>
        </p>
        <p>New Delhi, India</p>
    </div>
    """,
    unsafe_allow_html=True
)