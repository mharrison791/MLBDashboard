"""Team Dashboard page — per-team stats, roster, schedule results."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.mlb_api import (
    SEASON,
    TOTAL_GAMES,
    YESTERDAY,
    get_player_hitting_stats,
    get_player_pitching_stats,
    get_standings,
    get_team_aggregate_stats,
    get_team_roster,
    get_team_schedule,
    get_teams,
    parse_standings_to_df,
)
from utils.team_colors import get_team_color
from utils.ui import inject_css, progress_bar, section_title

inject_css()

# ── Load teams ────────────────────────────────────────────────────────────────
with st.spinner("Loading team data…"):
    teams = get_teams()

if not teams:
    st.error("Could not load team list from the MLB Stats API.")
    st.stop()

sorted_teams = sorted(teams.values(), key=lambda t: t["name"])
team_names = [t["name"] for t in sorted_teams]
team_id_by_name = {t["name"]: t["id"] for t in sorted_teams}

# ── Sidebar team picker ───────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        "<div style='font-weight:800;font-size:1.1rem;color:#002D72;padding:8px 0 4px;'>⚾ Select Team</div>",
        unsafe_allow_html=True,
    )
    selected_name = st.selectbox(
        "Team",
        options=team_names,
        label_visibility="collapsed",
    )
    team_id = team_id_by_name[selected_name]
    team_info = teams[team_id]
    primary_color = get_team_color(team_id, "primary")
    secondary_color = get_team_color(team_id, "secondary")

    st.markdown(
        f"<div style='margin-top:16px;padding:14px;background:{primary_color}12;border-left:4px solid {primary_color};border-radius:6px;'>"
        f"<div style='font-weight:700;color:{primary_color};font-size:1rem;'>{team_info['name']}</div>"
        f"<div style='color:#6c757d;font-size:0.82rem;margin-top:4px;'>{team_info.get('division','')}</div>"
        f"</div>",
        unsafe_allow_html=True,
    )
    st.markdown("<br>", unsafe_allow_html=True)
    st.caption(f"Data as of {YESTERDAY}")

# ── Load all data for selected team ──────────────────────────────────────────
with st.spinner(f"Loading {selected_name} data…"):
    schedule = get_team_schedule(team_id)
    roster = get_team_roster(team_id)
    agg_stats = get_team_aggregate_stats(team_id)
    standings_raw = get_standings()

# Pull standings record for this team
team_record = None
for rec in standings_raw:
    for tr in rec.get("teamRecords", []):
        if tr["team"]["id"] == team_id:
            team_record = tr
            break
    if team_record:
        break

wins = team_record.get("wins", 0) if team_record else 0
losses = team_record.get("losses", 0) if team_record else 0
gp = wins + losses
win_pct = wins / gp if gp > 0 else 0.0
div_rank = team_record.get("divisionRank", "—") if team_record else "—"
games_back = team_record.get("gamesBack", "—") if team_record else "—"
streak = team_record.get("streak", {}).get("streakCode", "—") if team_record else "—"
run_diff = team_record.get("runDifferential", 0) if team_record else 0

# ── Page header ───────────────────────────────────────────────────────────────
st.markdown(
    f"""
    <div style="display:flex;align-items:center;gap:16px;padding:12px 0 20px;
                border-bottom:3px solid {primary_color};margin-bottom:28px;">
        <div style="width:56px;height:56px;background:{primary_color};border-radius:50%;
                    display:flex;align-items:center;justify-content:center;
                    font-size:1.6rem;color:white;font-weight:900;flex-shrink:0;">
            {team_info['abbreviation']}
        </div>
        <div>
            <h1 style="margin:0;font-size:1.9rem;font-weight:900;color:#1a1a2e;">{team_info['name']}</h1>
            <div style="color:#6c757d;font-size:0.9rem;margin-top:2px;">
                {team_info.get('division','')} &nbsp;·&nbsp; {SEASON} Regular Season
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Record snapshot ───────────────────────────────────────────────────────────
c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Record", f"{wins}–{losses}")
c2.metric("Win %", f".{int(win_pct * 1000):03d}")
c3.metric("Div. Rank", f"{div_rank}" + ("st" if div_rank == "1" else ("nd" if div_rank == "2" else ("rd" if div_rank == "3" else "th"))))
c4.metric("Games Back", games_back if games_back != "-" else "—")
c5.metric("Streak", streak)
c6.metric("Run Diff", f"+{run_diff}" if run_diff > 0 else str(run_diff))

st.markdown("<br>", unsafe_allow_html=True)

# ── Season progress for this team ─────────────────────────────────────────────
section_title("Season Progress")
with st.container():
    st.markdown(
        f'<div class="stat-card" style="border-top:4px solid {primary_color};padding:20px 26px 16px;">',
        unsafe_allow_html=True,
    )
    pct = gp / TOTAL_GAMES
    progress_bar(
        pct,
        label=f"{wins}W – {losses}L  ·  {gp} of {TOTAL_GAMES} games played  ({pct*100:.1f}%)",
        color=primary_color,
    )
    st.markdown("<br>", unsafe_allow_html=True)

    # W/L bar inside the card
    if gp > 0:
        fig_wl = go.Figure()
        fig_wl.add_trace(go.Bar(
            x=[wins], y=[""], orientation="h",
            name="Wins", marker_color="#1a7f4b",
            text=[f"{wins} W"], textposition="inside",
            insidetextanchor="middle", textfont={"size": 12, "color": "white"},
        ))
        fig_wl.add_trace(go.Bar(
            x=[losses], y=[""], orientation="h",
            name="Losses", marker_color="#C0392B",
            text=[f"{losses} L"], textposition="inside",
            insidetextanchor="middle", textfont={"size": 12, "color": "white"},
        ))
        fig_wl.update_layout(
            barmode="stack", height=50,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(showticklabels=False, showgrid=False, zeroline=False),
            yaxis=dict(showticklabels=False),
            margin=dict(l=0, r=0, t=0, b=0),
            legend=dict(orientation="h", yanchor="top", y=-0.3, xanchor="center", x=0.5),
        )
        st.plotly_chart(fig_wl, use_container_width=True, config={"displayModeBar": False})

    st.markdown("</div>", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── Team aggregate stats ──────────────────────────────────────────────────────
section_title("Team Stats")
hitting_agg = agg_stats.get("hitting", {})
pitching_agg = agg_stats.get("pitching", {})

ha, hb, hc, hd, he, hf = st.columns(6)
ha.metric("Team AVG", hitting_agg.get("avg", ".---"))
hb.metric("Team OBP", hitting_agg.get("obp", ".---"))
hc.metric("Team SLG", hitting_agg.get("slg", ".---"))
hd.metric("Team OPS", hitting_agg.get("ops", ".---"))
he.metric("Runs Scored", hitting_agg.get("runs", "—"))
hf.metric("Team HR", hitting_agg.get("homeRuns", "—"))

st.markdown("<br>", unsafe_allow_html=True)

pa, pb, pc, pd_, pe, pf = st.columns(6)
pa.metric("Team ERA", pitching_agg.get("era", "—"))
pb.metric("Team WHIP", pitching_agg.get("whip", "—"))
pc.metric("Team K", pitching_agg.get("strikeOuts", "—"))
pd_.metric("Team BB", pitching_agg.get("baseOnBalls", "—"))
pe.metric("Saves", pitching_agg.get("saves", "—"))
pf.metric("Runs Allowed", pitching_agg.get("runs", "—"))

st.markdown("<br>", unsafe_allow_html=True)

# ── Game log ──────────────────────────────────────────────────────────────────
section_title("Game Results")

if not schedule:
    st.info("No completed games found for this team yet.")
else:
    col_log, col_chart = st.columns([1, 2])

    with col_log:
        st.markdown(
            f'<div class="stat-card" style="border-top:4px solid {primary_color};max-height:480px;overflow-y:auto;">',
            unsafe_allow_html=True,
        )
        st.markdown(
            "<div style='font-weight:700;font-size:0.9rem;color:#002D72;margin-bottom:10px;'>Recent Games</div>",
            unsafe_allow_html=True,
        )
        for g in reversed(schedule[-20:]):
            badge_class = "badge-w" if g["result"] == "W" else "badge-l"
            margin_str = f"+{g['margin']}" if g['margin'] > 0 else str(g['margin'])
            st.markdown(
                f"""
                <div style="display:flex;justify-content:space-between;align-items:center;
                            padding:6px 0;border-bottom:1px solid #F0F0F0;font-size:0.87rem;">
                    <span style="color:#6c757d;min-width:88px;">{g['date']}</span>
                    <span style="flex:1;">{g['home_away']} {g['opponent']}</span>
                    <span style="margin-left:8px;">{g['team_score']}–{g['opp_score']}</span>
                    <span class="{badge_class}" style="margin-left:8px;">{g['result']}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        st.markdown("</div>", unsafe_allow_html=True)

    with col_chart:
        # Cumulative wins over the season
        cum_wins = []
        cum_losses = []
        dates = []
        w_count = l_count = 0
        for g in schedule:
            if g["result"] == "W":
                w_count += 1
            else:
                l_count += 1
            cum_wins.append(w_count)
            cum_losses.append(l_count)
            dates.append(g["date"])

        fig_cum = go.Figure()
        fig_cum.add_trace(go.Scatter(
            x=dates, y=cum_wins, name="Wins",
            mode="lines", line=dict(color="#1a7f4b", width=2.5),
            fill="tozeroy", fillcolor="rgba(26,127,75,0.10)",
        ))
        fig_cum.add_trace(go.Scatter(
            x=dates, y=cum_losses, name="Losses",
            mode="lines", line=dict(color="#C0392B", width=2, dash="dot"),
            fill="tozeroy", fillcolor="rgba(192,57,43,0.06)",
        ))
        # .500 reference line
        if dates:
            ref_vals = list(range(1, len(dates) + 1))
            half = [v / 2 for v in ref_vals]
            fig_cum.add_trace(go.Scatter(
                x=dates, y=half, name=".500 Pace",
                mode="lines", line=dict(color="#adb5bd", width=1.5, dash="dash"),
            ))
        fig_cum.update_layout(
            title=dict(text="Cumulative Wins & Losses", font=dict(size=14, color="#002D72"), x=0),
            height=340,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(showgrid=False, showline=True, linecolor="#DEE2E6", title=""),
            yaxis=dict(showgrid=True, gridcolor="#F0F0F0", title="Games"),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            margin=dict(l=0, r=0, t=36, b=0),
            hovermode="x unified",
        )
        st.plotly_chart(fig_cum, use_container_width=True, config={"displayModeBar": False})

        # W/L run chart (colored dots per game)
        if schedule:
            results = [g["result"] for g in schedule]
            game_nums = list(range(1, len(results) + 1))
            colors_dots = ["#1a7f4b" if r == "W" else "#C0392B" for r in results]
            margins = [g["margin"] for g in schedule]

            fig_dots = go.Figure()
            fig_dots.add_trace(go.Bar(
                x=game_nums,
                y=margins,
                marker_color=colors_dots,
                hovertemplate="Game %{x}<br>Margin: %{y}<extra></extra>",
            ))
            fig_dots.add_hline(y=0, line_color="#6c757d", line_width=1)
            fig_dots.update_layout(
                title=dict(text="Game-by-Game Margin", font=dict(size=14, color="#002D72"), x=0),
                height=200,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(showgrid=False, title="Game #"),
                yaxis=dict(showgrid=True, gridcolor="#F0F0F0", title="Run Margin"),
                margin=dict(l=0, r=0, t=36, b=0),
                showlegend=False,
            )
            st.plotly_chart(fig_dots, use_container_width=True, config={"displayModeBar": False})

st.markdown("<br>", unsafe_allow_html=True)

# ── Roster stats ──────────────────────────────────────────────────────────────
section_title("Roster Stats")

person_ids = tuple(p["person"]["id"] for p in roster)

with st.spinner("Loading player stats…"):
    hitting_stats = get_player_hitting_stats(person_ids)
    pitching_stats = get_player_pitching_stats(person_ids)

hitting_tab, pitching_tab = st.tabs(["🏏 Hitting", "⚡ Pitching"])

# ── Hitting table ──────────────────────────────────────────────────────────────
with hitting_tab:
    if not hitting_stats:
        st.info("No hitting stats available yet for this team.")
    else:
        hit_rows = []
        for stats in hitting_stats.values():
            hit_rows.append({
                "Name": stats.get("name", ""),
                "POS": stats.get("position", ""),
                "G": stats.get("gamesPlayed", 0),
                "AB": stats.get("atBats", 0),
                "R": stats.get("runs", 0),
                "H": stats.get("hits", 0),
                "2B": stats.get("doubles", 0),
                "3B": stats.get("triples", 0),
                "HR": stats.get("homeRuns", 0),
                "RBI": stats.get("rbi", 0),
                "BB": stats.get("baseOnBalls", 0),
                "SO": stats.get("strikeOuts", 0),
                "SB": stats.get("stolenBases", 0),
                "AVG": stats.get("avg", ".000"),
                "OBP": stats.get("obp", ".000"),
                "SLG": stats.get("slg", ".000"),
                "OPS": stats.get("ops", ".000"),
            })

        df_hit = pd.DataFrame(hit_rows).sort_values("AB", ascending=False).reset_index(drop=True)
        st.dataframe(
            df_hit,
            hide_index=True,
            use_container_width=True,
            height=min(len(df_hit) * 38 + 46, 640),
            column_config={
                "Name": st.column_config.TextColumn("Name", width="medium"),
                "POS": st.column_config.TextColumn("POS", width="small"),
                "G": st.column_config.NumberColumn("G", width="small"),
                "AB": st.column_config.NumberColumn("AB", width="small"),
                "R": st.column_config.NumberColumn("R", width="small"),
                "H": st.column_config.NumberColumn("H", width="small"),
                "2B": st.column_config.NumberColumn("2B", width="small"),
                "3B": st.column_config.NumberColumn("3B", width="small"),
                "HR": st.column_config.NumberColumn("HR", width="small"),
                "RBI": st.column_config.NumberColumn("RBI", width="small"),
                "BB": st.column_config.NumberColumn("BB", width="small"),
                "SO": st.column_config.NumberColumn("SO", width="small"),
                "SB": st.column_config.NumberColumn("SB", width="small"),
                "AVG": st.column_config.TextColumn("AVG", width="small"),
                "OBP": st.column_config.TextColumn("OBP", width="small"),
                "SLG": st.column_config.TextColumn("SLG", width="small"),
                "OPS": st.column_config.TextColumn("OPS", width="small"),
            },
        )

# ── Pitching table ─────────────────────────────────────────────────────────────
with pitching_tab:
    if not pitching_stats:
        st.info("No pitching stats available yet for this team.")
    else:
        pit_rows = []
        for stats in pitching_stats.values():
            ip_raw = stats.get("inningsPitched", "0.0")
            pit_rows.append({
                "Name": stats.get("name", ""),
                "POS": stats.get("position", ""),
                "G": stats.get("gamesPlayed", 0),
                "GS": stats.get("gamesStarted", 0),
                "W": stats.get("wins", 0),
                "L": stats.get("losses", 0),
                "SV": stats.get("saves", 0),
                "IP": ip_raw,
                "H": stats.get("hits", 0),
                "ER": stats.get("earnedRuns", 0),
                "BB": stats.get("baseOnBalls", 0),
                "SO": stats.get("strikeOuts", 0),
                "ERA": stats.get("era", "-.--"),
                "WHIP": stats.get("whip", "-.--"),
                "K/9": stats.get("strikeoutsPer9Inn", "-.--"),
            })

        def ip_sort_key(ip_str):
            try:
                parts = str(ip_str).split(".")
                return int(parts[0]) * 3 + (int(parts[1]) if len(parts) > 1 else 0)
            except (ValueError, IndexError):
                return 0

        df_pit = pd.DataFrame(pit_rows)
        df_pit["_ip_sort"] = df_pit["IP"].apply(ip_sort_key)
        df_pit = df_pit.sort_values("_ip_sort", ascending=False).drop(columns=["_ip_sort"]).reset_index(drop=True)

        st.dataframe(
            df_pit,
            hide_index=True,
            use_container_width=True,
            height=min(len(df_pit) * 38 + 46, 640),
            column_config={
                "Name": st.column_config.TextColumn("Name", width="medium"),
                "POS": st.column_config.TextColumn("POS", width="small"),
                "G": st.column_config.NumberColumn("G", width="small"),
                "GS": st.column_config.NumberColumn("GS", width="small"),
                "W": st.column_config.NumberColumn("W", width="small"),
                "L": st.column_config.NumberColumn("L", width="small"),
                "SV": st.column_config.NumberColumn("SV", width="small"),
                "IP": st.column_config.TextColumn("IP", width="small"),
                "H": st.column_config.NumberColumn("H", width="small"),
                "ER": st.column_config.NumberColumn("ER", width="small"),
                "BB": st.column_config.NumberColumn("BB", width="small"),
                "SO": st.column_config.NumberColumn("SO", width="small"),
                "ERA": st.column_config.TextColumn("ERA", width="small"),
                "WHIP": st.column_config.TextColumn("WHIP", width="small"),
                "K/9": st.column_config.TextColumn("K/9", width="small"),
            },
        )

st.markdown(
    f"<div style='text-align:center;color:#6c757d;font-size:0.8rem;padding:16px 0;'>"
    f"MLB 2026 Season Dashboard · Data via MLB Stats API · Updated daily"
    f"</div>",
    unsafe_allow_html=True,
)
