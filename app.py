import streamlit as st

st.set_page_config(
    page_title="MLB 2026 Dashboard",
    page_icon="⚾",
    layout="wide",
    initial_sidebar_state="expanded",
)

pages = {
    "MLB Dashboard": [
        st.Page("pages/season_overview.py", title="Season Overview", icon="📊", default=True),
        st.Page("pages/team_dashboard.py", title="Team Dashboard", icon="⚾"),
    ]
}

pg = st.navigation(pages)
pg.run()
