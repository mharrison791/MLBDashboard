"""Shared UI helpers and CSS injection."""

from __future__ import annotations

import streamlit as st

GLOBAL_CSS = """
<style>
/* ── Layout & background ── */
.stApp { background-color: #F8F9FA; }

/* ── Page headers ── */
.page-header {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px 0 20px;
    border-bottom: 3px solid #002D72;
    margin-bottom: 28px;
}
.page-header h1 {
    margin: 0;
    font-size: 2rem;
    font-weight: 800;
    color: #002D72;
    letter-spacing: -0.5px;
}

/* ── Section headers ── */
.section-title {
    font-size: 1.15rem;
    font-weight: 700;
    color: #002D72;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    border-left: 4px solid #002D72;
    padding-left: 10px;
    margin: 24px 0 14px;
}

/* ── Cards ── */
.stat-card {
    background: #ffffff;
    border-radius: 12px;
    padding: 18px 22px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.07);
    height: 100%;
}
.stat-card-accent {
    border-top: 4px solid #002D72;
}

/* ── Progress bar ── */
.mlb-progress-wrap {
    background: #E4E8EF;
    border-radius: 50px;
    height: 22px;
    overflow: hidden;
    position: relative;
    margin: 8px 0 4px;
}
.mlb-progress-fill {
    height: 100%;
    border-radius: 50px;
    background: linear-gradient(90deg, #002D72 0%, #1a5fc8 100%);
    transition: width 0.6s ease;
}
.mlb-progress-label {
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    font-size: 12px;
    font-weight: 700;
    color: #ffffff;
    text-shadow: 0 1px 3px rgba(0,0,0,0.4);
    white-space: nowrap;
}

/* ── Result badges ── */
.badge-w {
    display: inline-block;
    background: #1a7f4b;
    color: #fff;
    font-size: 11px;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 4px;
}
.badge-l {
    display: inline-block;
    background: #C0392B;
    color: #fff;
    font-size: 11px;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 4px;
}

/* ── Standings table tweaks ── */
.standings-div-header {
    font-size: 0.78rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    color: #6c757d;
    padding: 8px 0 4px;
}

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background-color: #ffffff;
    border-right: 1px solid #DEE2E6;
}

/* ── Metric overrides ── */
[data-testid="stMetricValue"] {
    font-size: 1.6rem !important;
    font-weight: 800 !important;
    color: #002D72 !important;
}
[data-testid="stMetricLabel"] {
    font-size: 0.8rem !important;
    font-weight: 600 !important;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    color: #6c757d !important;
}

/* ── Divider ── */
hr { border-color: #DEE2E6; }
</style>
"""


def inject_css() -> None:
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)


def section_title(text: str) -> None:
    st.markdown(f'<div class="section-title">{text}</div>', unsafe_allow_html=True)


def progress_bar(pct: float, label: str = "", color: str = "#002D72") -> None:
    """Render a styled horizontal progress bar. pct should be 0.0–1.0."""
    pct = max(0.0, min(1.0, pct))
    fill = pct * 100
    st.markdown(
        f"""
        <div class="mlb-progress-wrap">
            <div class="mlb-progress-fill" style="width:{fill:.1f}%;background:linear-gradient(90deg,{color} 0%,{color}bb 100%);"></div>
            <span class="mlb-progress-label">{label}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def card_start(accent_color: str = "#002D72") -> None:
    st.markdown(
        f'<div class="stat-card" style="border-top:4px solid {accent_color};">',
        unsafe_allow_html=True,
    )


def card_end() -> None:
    st.markdown("</div>", unsafe_allow_html=True)
