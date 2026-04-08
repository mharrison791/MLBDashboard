"""
MLB Stats API helpers.
All data is fetched as-of yesterday's date and cached for 24 hours,
so the dashboard reflects the end-of-previous-day state without
requiring a refresh on every page load.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import requests
import streamlit as st

BASE_URL = "https://statsapi.mlb.com/api/v1"
SEASON = 2026
YESTERDAY = (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")
TOTAL_GAMES = 162  # regular season games per team


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _get(url: str, params: dict | None = None) -> dict | None:
    try:
        r = requests.get(url, params=params, timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Season metadata
# ---------------------------------------------------------------------------

@st.cache_data(ttl=86400, show_spinner=False)
def get_season_dates() -> dict[str, str]:
    data = _get(f"{BASE_URL}/seasons/{SEASON}", {"sportId": 1})
    fallback = {
        "regularSeasonStartDate": f"{SEASON}-03-27",
        "regularSeasonEndDate": f"{SEASON}-09-28",
    }
    if not data:
        return fallback
    seasons = data.get("seasons", [])
    if not seasons:
        return fallback
    s = seasons[0]
    return {
        "regularSeasonStartDate": s.get("regularSeasonStartDate", fallback["regularSeasonStartDate"]),
        "regularSeasonEndDate": s.get("regularSeasonEndDate", fallback["regularSeasonEndDate"]),
    }


# ---------------------------------------------------------------------------
# Teams
# ---------------------------------------------------------------------------

@st.cache_data(ttl=86400, show_spinner=False)
def get_teams() -> dict[int, dict]:
    data = _get(f"{BASE_URL}/teams", {"sportId": 1, "season": SEASON})
    if not data:
        return {}
    result: dict[int, dict] = {}
    for t in data.get("teams", []):
        if t.get("sport", {}).get("id") != 1:
            continue
        result[t["id"]] = {
            "id": t["id"],
            "name": t["name"],
            "abbreviation": t.get("abbreviation", ""),
            "teamName": t.get("teamName", ""),
            "locationName": t.get("locationName", ""),
            "division": t.get("division", {}).get("name", ""),
            "divisionId": t.get("division", {}).get("id"),
            "league": t.get("league", {}).get("name", ""),
            "leagueId": t.get("league", {}).get("id"),
        }
    return result


# ---------------------------------------------------------------------------
# Standings
# ---------------------------------------------------------------------------

@st.cache_data(ttl=86400, show_spinner=False)
def get_standings() -> list[dict]:
    data = _get(f"{BASE_URL}/standings", {
        "leagueId": "103,104",
        "season": SEASON,
        "standingsType": "regularSeason",
        "date": YESTERDAY,
    })
    if not data:
        return []
    return data.get("records", [])


def parse_standings_to_df(records: list[dict]) -> dict[str, Any]:
    """
    Returns a dict with keys 'AL' and 'NL', each containing a dict of
    division_name -> DataFrame.
    """
    leagues: dict[str, dict[str, list]] = {"AL": {}, "NL": {}}

    for record in records:
        league_name = record.get("league", {}).get("name", "")
        division_name = record.get("division", {}).get("name", "")
        if not league_name or not division_name:
            continue
        league_key = "AL" if "American" in league_name else "NL"

        rows = []
        for tr in record.get("teamRecords", []):
            w = tr.get("wins", 0)
            l = tr.get("losses", 0)
            gb = tr.get("gamesBack", "-")
            streak = tr.get("streak", {}).get("streakCode", "-")
            l10_w = tr.get("records", {}).get("lastTen", {}).get("wins", "?")
            l10_l = tr.get("records", {}).get("lastTen", {}).get("losses", "?")
            l10 = f"{l10_w}-{l10_l}" if l10_w != "?" else "-"
            rows.append({
                "team_id": tr["team"]["id"],
                "Team": tr["team"]["name"],
                "W": w,
                "L": l,
                "PCT": f".{int(w / max(w + l, 1) * 1000):03d}",
                "GB": gb,
                "Streak": streak,
                "RS": tr.get("runsScored", 0),
                "RA": tr.get("runsAllowed", 0),
                "DIFF": tr.get("runDifferential", 0),
                "L10": l10,
            })
        leagues[league_key][division_name] = rows

    return leagues


# ---------------------------------------------------------------------------
# League leaders
# ---------------------------------------------------------------------------

@st.cache_data(ttl=86400, show_spinner=False)
def get_league_leaders() -> dict[str, list]:
    categories = [
        "homeRuns", "battingAverage", "rbi", "onBasePlusSlugging",
        "stolenBases", "earnedRunAverage", "strikeouts", "wins", "whip",
    ]
    data = _get(f"{BASE_URL}/stats/leaders", {
        "leaderCategories": ",".join(categories),
        "season": SEASON,
        "limit": 10,
        "sportId": 1,
        "gameType": "R",
    })
    if not data:
        return {}
    return {
        cat["leaderCategory"]: cat.get("leaders", [])
        for cat in data.get("leagueLeaders", [])
    }


# ---------------------------------------------------------------------------
# Team schedule / results
# ---------------------------------------------------------------------------

@st.cache_data(ttl=86400, show_spinner=False)
def get_team_schedule(team_id: int) -> list[dict]:
    data = _get(f"{BASE_URL}/schedule", {
        "teamId": team_id,
        "season": SEASON,
        "gameType": "R",
        "startDate": f"{SEASON}-01-01",
        "endDate": YESTERDAY,
        "sportId": 1,
        "hydrate": "team,linescore",
    })
    if not data:
        return []

    games = []
    for date_entry in data.get("dates", []):
        for game in date_entry.get("games", []):
            if game.get("status", {}).get("detailedState") != "Final":
                continue
            away = game["teams"]["away"]
            home = game["teams"]["home"]
            is_home = home["team"]["id"] == team_id
            team_score = home.get("score", 0) if is_home else away.get("score", 0)
            opp_score = away.get("score", 0) if is_home else home.get("score", 0)
            opponent = away["team"]["name"] if is_home else home["team"]["name"]
            opponent_id = away["team"]["id"] if is_home else home["team"]["id"]
            won = team_score > opp_score
            games.append({
                "date": date_entry["date"],
                "home_away": "vs" if is_home else "@",
                "opponent": opponent,
                "opponent_id": opponent_id,
                "team_score": team_score,
                "opp_score": opp_score,
                "result": "W" if won else "L",
                "margin": team_score - opp_score,
            })
    return games


# ---------------------------------------------------------------------------
# Roster & player stats
# ---------------------------------------------------------------------------

@st.cache_data(ttl=86400, show_spinner=False)
def get_team_roster(team_id: int) -> list[dict]:
    data = _get(f"{BASE_URL}/teams/{team_id}/roster/active")
    if not data:
        return []
    return data.get("roster", [])


def _fetch_player_stats(person_ids: tuple[int, ...], group: str) -> dict[int, dict]:
    """Batch-fetch player stats for a given stat group (hitting | pitching)."""
    if not person_ids:
        return {}
    result: dict[int, dict] = {}
    for i in range(0, len(person_ids), 25):
        batch = person_ids[i : i + 25]
        data = _get(f"{BASE_URL}/people", {
            "personIds": ",".join(str(p) for p in batch),
            "hydrate": f"stats(group=[{group}],type=season,season={SEASON},gameType=R)",
        })
        if not data:
            continue
        for person in data.get("people", []):
            pid = person["id"]
            for sg in person.get("stats", []):
                if sg.get("group", {}).get("displayName") != group:
                    continue
                splits = sg.get("splits", [])
                if splits:
                    stat = splits[0].get("stat", {})
                    result[pid] = {
                        "name": person.get("fullName", ""),
                        "position": person.get("primaryPosition", {}).get("abbreviation", ""),
                        **stat,
                    }
    return result


@st.cache_data(ttl=86400, show_spinner=False)
def get_player_hitting_stats(person_ids: tuple[int, ...]) -> dict[int, dict]:
    raw = _fetch_player_stats(person_ids, "hitting")
    # Filter to players with at least 1 AB
    return {pid: d for pid, d in raw.items() if d.get("atBats", 0) > 0}


@st.cache_data(ttl=86400, show_spinner=False)
def get_player_pitching_stats(person_ids: tuple[int, ...]) -> dict[int, dict]:
    raw = _fetch_player_stats(person_ids, "pitching")
    # Filter to players with at least 0.1 IP
    return {
        pid: d for pid, d in raw.items()
        if float(str(d.get("inningsPitched", "0")).split(".")[0] or 0) > 0
    }


@st.cache_data(ttl=86400, show_spinner=False)
def get_team_aggregate_stats(team_id: int) -> dict[str, dict]:
    hitting: dict = {}
    pitching: dict = {}

    for group, target in [("hitting", hitting), ("pitching", pitching)]:
        data = _get(f"{BASE_URL}/teams/{team_id}/stats", {
            "stats": "season",
            "group": group,
            "season": SEASON,
            "gameType": "R",
        })
        if data:
            for sg in data.get("stats", []):
                splits = sg.get("splits", [])
                if splits:
                    target.update(splits[0].get("stat", {}))

    return {"hitting": hitting, "pitching": pitching}
