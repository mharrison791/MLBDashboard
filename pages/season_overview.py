"""Season Overview page — league-wide standings, leaders, and season progress."""

from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.mlb_api import (
    SEASON,
    TOTAL_GAMES,
    YESTERDAY,
    get_league_leaders,
    get_season_dates,
    get_standings,
    parse_standings_to_df,
)
from utils.ui import inject_css, progress_bar, section_title

inject_css()

# ── Page header ──────────────────────────────────────────────────────────────
st.markdown(
    """
    <div class="page-header">
        <span style="font-size:2.2rem;">⚾</span>
        <h1>MLB 2026 &nbsp;·&nbsp; Season Overview</h1>
    </div>
    """,
    unsafe_allow_html=True,
)
st.caption(f"Data as of {YESTERDAY}  ·  Regular season · All 30 teams")


# ── Load data ─────────────────────────────────────────────────────────────────
with st.spinner("Loading season data…"):
    standings_raw = get_standings()
    leaders = get_league_leaders()
    season_dates = get_season_dates()

if not standings_raw:
    st.error("Could not load standings from the MLB Stats API. Please try again later.")
    st.stop()


# ── Season Progress ───────────────────────────────────────────────────────────
section_title("2026 Regular Season Progress")

# Derive progress from standings (max games played by any team)
all_team_records = [
    tr
    for rec in standings_raw
    for tr in rec.get("teamRecords", [])
]
games_played_values = [tr["wins"] + tr["losses"] for tr in all_team_records]
avg_gp = sum(games_played_values) / max(len(games_played_values), 1)
max_gp = max(games_played_values) if games_played_values else 0
games_remaining = max(TOTAL_GAMES - avg_gp, 0)
pct_complete = avg_gp / TOTAL_GAMES

# Date-based progress
try:
    start = datetime.strptime(season_dates["regularSeasonStartDate"], "%Y-%m-%d").date()
    end = datetime.strptime(season_dates["regularSeasonEndDate"], "%Y-%m-%d").date()
    today = date.today()
    total_days = (end - start).days or 1
    elapsed_days = max(0, (today - start).days)
    days_remaining = max(0, (end - today).days)
except Exception:
    elapsed_days = 0
    days_remaining = 0
    total_days = 186

with st.container():
    st.markdown('<div class="stat-card" style="border-top:4px solid #002D72;padding:22px 28px 18px;">', unsafe_allow_html=True)

    prog_label = f"{pct_complete*100:.1f}% of season complete"
    progress_bar(pct_complete, label=prog_label)

    st.markdown("<br>", unsafe_allow_html=True)
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Season Start", season_dates["regularSeasonStartDate"])
    c2.metric("Days Into Season", f"{elapsed_days}")
    c3.metric("Avg Games Played", f"{avg_gp:.1f} / {TOTAL_GAMES}")
    c4.metric("Games Remaining", f"~{games_remaining:.0f}")
    c5.metric("Days Remaining", f"{days_remaining}")

    st.markdown("</div>", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)


# ── Standings ─────────────────────────────────────────────────────────────────
section_title("Standings")
leagues = parse_standings_to_df(standings_raw)

al_tab, nl_tab = st.tabs(["🔵 American League", "🔴 National League"])

DIVISION_ORDER = {
    "AL": ["American League East", "American League Central", "American League West"],
    "NL": ["National League East", "National League Central", "National League West"],
}

def render_standings_league(league_data: dict, division_order: list[str]) -> None:
    divs = {k: v for k, v in league_data.items()}
    ordered = [d for d in division_order if d in divs] + [d for d in divs if d not in division_order]

    cols = st.columns(3)
    for idx, div_name in enumerate(ordered):
        rows = divs.get(div_name, [])
        if not rows:
            continue
        df = pd.DataFrame(rows).drop(columns=["team_id"], errors="ignore")
        short_name = div_name.replace("American League ", "AL ").replace("National League ", "NL ")
        with cols[idx % 3]:
            st.markdown(f'<div class="standings-div-header">{short_name}</div>', unsafe_allow_html=True)
            st.dataframe(
                df,
                hide_index=True,
                use_container_width=True,
                column_config={
                    "Team": st.column_config.TextColumn("Team", width="medium"),
                    "W": st.column_config.NumberColumn("W", width="small"),
                    "L": st.column_config.NumberColumn("L", width="small"),
                    "PCT": st.column_config.TextColumn("PCT", width="small"),
                    "GB": st.column_config.TextColumn("GB", width="small"),
                    "Streak": st.column_config.TextColumn("Streak", width="small"),
                    "RS": st.column_config.NumberColumn("RS", width="small"),
                    "RA": st.column_config.NumberColumn("RA", width="small"),
                    "DIFF": st.column_config.NumberColumn("DIFF", width="small"),
                    "L10": st.column_config.TextColumn("L10", width="small"),
                },
                height=min(len(rows) * 38 + 46, 280),
            )

with al_tab:
    render_standings_league(leagues.get("AL", {}), DIVISION_ORDER["AL"])

with nl_tab:
    render_standings_league(leagues.get("NL", {}), DIVISION_ORDER["NL"])

st.markdown("<br>", unsafe_allow_html=True)


# ── League Leaders ────────────────────────────────────────────────────────────
section_title("League Leaders")

hitting_tab, pitching_tab = st.tabs(["🏏 Hitting", "⚡ Pitching"])

HITTING_CATS = {
    "homeRuns": ("Home Runs", "HR", False),
    "battingAverage": ("Batting Average", "AVG", True),
    "rbi": ("RBI", "RBI", False),
    "onBasePlusSlugging": ("OPS", "OPS", True),
    "stolenBases": ("Stolen Bases", "SB", False),
}

PITCHING_CATS = {
    "earnedRunAverage": ("ERA", "ERA", True),
    "strikeouts": ("Strikeouts", "K", False),
    "wins": ("Wins", "W", False),
    "whip": ("WHIP", "WHIP", True),
}


def render_leaders_grid(categories: dict, leaders: dict) -> None:
    cols = st.columns(len(categories))
    for col, (cat_key, (title, stat_label, is_decimal)) in zip(cols, categories.items()):
        cat_leaders = leaders.get(cat_key, [])
        with col:
            st.markdown(
                f'<div class="stat-card" style="border-top:4px solid #002D72;min-height:320px;">',
                unsafe_allow_html=True,
            )
            st.markdown(
                f"<div style='font-weight:700;font-size:0.95rem;color:#002D72;margin-bottom:10px;'>{title}</div>",
                unsafe_allow_html=True,
            )
            if not cat_leaders:
                st.caption("No data available")
            else:
                names = []
                values = []
                for entry in cat_leaders[:7]:
                    val_raw = entry.get("value", "0")
                    try:
                        val = float(val_raw)
                    except (ValueError, TypeError):
                        val = 0.0
                    names.append(entry.get("person", {}).get("fullName", "Unknown"))
                    values.append(val)

                # Horizontal bar chart
                fig = go.Figure(go.Bar(
                    x=values[::-1],
                    y=names[::-1],
                    orientation="h",
                    marker_color="#002D72",
                    text=[
                        f"{v:.3f}" if is_decimal else str(int(v))
                        for v in values[::-1]
                    ],
                    textposition="outside",
                    textfont={"size": 11},
                ))
                fig.update_layout(
                    margin=dict(l=0, r=40, t=4, b=4),
                    height=220,
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    xaxis=dict(showticklabels=False, showgrid=False, zeroline=False),
                    yaxis=dict(tickfont=dict(size=11), color="#1a1a2e"),
                    showlegend=False,
                )
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            st.markdown("</div>", unsafe_allow_html=True)


with hitting_tab:
    render_leaders_grid(HITTING_CATS, leaders)

with pitching_tab:
    render_leaders_grid(PITCHING_CATS, leaders)

st.markdown("<br>", unsafe_allow_html=True)


# ── Win % Distribution ────────────────────────────────────────────────────────
section_title("Win % by Team — All 30 Teams")

all_rows = []
for rec in standings_raw:
    div_name = rec.get("division", {}).get("name", "")
    league_name = rec.get("league", {}).get("name", "")
    for tr in rec.get("teamRecords", []):
        w = tr.get("wins", 0)
        l = tr.get("losses", 0)
        gp = w + l
        win_pct = w / gp if gp > 0 else 0
        all_rows.append({
            "Team": tr["team"]["name"],
            "W": w,
            "L": l,
            "GP": gp,
            "Win%": win_pct,
            "League": "AL" if "American" in league_name else "NL",
            "Division": div_name,
        })

if all_rows:
    df_all = pd.DataFrame(all_rows).sort_values("Win%", ascending=True)
    fig = px.bar(
        df_all,
        x="Win%",
        y="Team",
        color="League",
        color_discrete_map={"AL": "#002D72", "NL": "#C41E3A"},
        orientation="h",
        text=df_all["Win%"].apply(lambda v: f".{int(v * 1000):03d}"),
        hover_data={"W": True, "L": True, "GP": True, "Win%": ":.3f"},
        height=780,
    )
    fig.update_traces(textposition="outside", textfont_size=10)
    fig.add_vline(x=0.5, line_dash="dash", line_color="#6c757d", line_width=1.5,
                  annotation_text=".500", annotation_font_size=10)
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(
            tickformat=".3f",
            showgrid=True,
            gridcolor="#E4E8EF",
            title="Win Percentage",
        ),
        yaxis=dict(tickfont=dict(size=10), title=""),
        legend=dict(title="League", orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
        margin=dict(l=0, r=60, t=10, b=0),
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

st.markdown("<br>", unsafe_allow_html=True)


# ── Run Differential ─────────────────────────────────────────────────────────
section_title("Run Differential — All Teams")

if all_rows:
    df_diff = pd.DataFrame(all_rows).sort_values("Win%", ascending=False)
    # Need diff from standings
    diff_map = {}
    for rec in standings_raw:
        for tr in rec.get("teamRecords", []):
            diff_map[tr["team"]["name"]] = tr.get("runDifferential", 0)
    df_diff["RunDiff"] = df_diff["Team"].map(diff_map)
    df_diff = df_diff.sort_values("RunDiff")

    colors = ["#C41E3A" if v < 0 else "#1a7f4b" for v in df_diff["RunDiff"]]
    fig2 = go.Figure(go.Bar(
        x=df_diff["RunDiff"],
        y=df_diff["Team"],
        orientation="h",
        marker_color=colors,
        text=df_diff["RunDiff"].apply(lambda v: f"+{v}" if v > 0 else str(v)),
        textposition="outside",
        textfont={"size": 10},
    ))
    fig2.add_vline(x=0, line_color="#6c757d", line_width=1)
    fig2.update_layout(
        height=780,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=True, gridcolor="#E4E8EF", title="Run Differential"),
        yaxis=dict(tickfont=dict(size=10), title=""),
        margin=dict(l=0, r=60, t=10, b=0),
        showlegend=False,
    )
    st.plotly_chart(fig2, use_container_width=True, config={"displayModeBar": False})

st.markdown(
    f"<div style='text-align:center;color:#6c757d;font-size:0.8rem;padding:16px 0;'>"
    f"MLB 2026 Season Dashboard · Data via MLB Stats API · Updated daily"
    f"</div>",
    unsafe_allow_html=True,
)
