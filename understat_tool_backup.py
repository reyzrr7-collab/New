"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                UNDERSTAT xG MODULE — Football Analysis Agent                ║
║                Dipisahkan dari main.py untuk modularitas                    ║
╚══════════════════════════════════════════════════════════════════════════════╝

Modul ini berisi:
  - _UNDERSTAT_TEAM_NAMES  : mapping nama tim → format Understat
  - _UNDERSTAT_LEAGUES     : mapping nama liga → format Understat
  - _normalize_team_name() : normalisasi nama tim
  - get_understat_xg()     : ambil xG & xGA rata-rata dari Understat
  - get_team_form()        : ambil form 7 match terakhir dari Understat

Cara pakai di main.py:
    from understat_tool import get_understat_xg, get_team_form
"""

import json
import asyncio
import logging

import aiohttp
from understat import Understat

log = logging.getLogger("FootballAgent.Understat")


# ══════════════════════════════════════════════════════════════════════════════
#  MAPPING NAMA TIM
# ══════════════════════════════════════════════════════════════════════════════

_UNDERSTAT_TEAM_NAMES: dict[str, str] = {
    # Bundesliga
    "fsv mainz 05":                      "Mainz 05",
    "mainz 05":                          "Mainz 05",
    "1. fc union berlin":                "Union Berlin",
    "fc union berlin":                   "Union Berlin",
    "borussia dortmund":                 "Dortmund",
    "bayer 04 leverkusen":               "Leverkusen",
    "bayer leverkusen":                  "Leverkusen",
    "rb leipzig":                        "RasenBallsport Leipzig",
    "eintracht frankfurt":               "Eintracht Frankfurt",
    "vfb stuttgart":                     "VfB Stuttgart",
    "fc bayern munich":                  "Bayern Munich",
    "fc bayern muenchen":                "Bayern Munich",
    "sc freiburg":                       "Freiburg",
    "vfl wolfsburg":                     "Wolfsburg",
    "tsg hoffenheim":                    "Hoffenheim",
    "fc augsburg":                       "Augsburg",
    "vfl bochum":                        "Bochum",
    "sv werder bremen":                  "Werder Bremen",
    "borussia monchengladbach":          "Borussia M.Gladbach",
    "borussia m\xf6nchengladbach":       "Borussia M.Gladbach",
    "fc heidenheim":                     "FC Heidenheim",
    "1. fc heidenheim":                  "FC Heidenheim",
    "holstein kiel":                     "Holstein Kiel",
    "fc st. pauli":                      "St. Pauli",

    # EPL
    "tottenham hotspur":                 "Tottenham",
    "spurs":                             "Tottenham",
    "wolves":                            "Wolverhampton Wanderers",
    "west ham united":                   "West Ham",
    "brighton & hove albion":            "Brighton",
    "nottingham forest":                 "Nottingham Forest",
    "newcastle united":                  "Newcastle United",
    "sheffield united":                  "Sheffield United",
    "manchester united":                 "Manchester United",
    "manchester city":                   "Manchester City",

    # La Liga
    "fc barcelona":                      "Barcelona",
    "atletico madrid":                   "Atletico Madrid",
    "athletic bilbao":                   "Athletic Club",
    "villarreal cf":                     "Villarreal",

    # Serie A
    "inter milan":                       "Internazionale",
    "inter":                             "Internazionale",
    "ac milan":                          "Milan",
    "as roma":                           "Roma",
    "ss lazio":                          "Lazio",
    "ssc napoli":                        "Napoli",
    "juventus fc":                       "Juventus",
    "atalanta bc":                       "Atalanta",

    # Ligue 1
    "paris saint-germain":               "Paris Saint-Germain",
    "psg":                               "Paris Saint-Germain",
    "olympique marseille":               "Marseille",
    "olympique lyonnais":                "Lyon",
    "as monaco":                         "Monaco",
}


# ══════════════════════════════════════════════════════════════════════════════
#  MAPPING LIGA
# ══════════════════════════════════════════════════════════════════════════════

_UNDERSTAT_LEAGUES: dict[str, str] = {
    "epl":        "EPL",
    "premier":    "EPL",
    "england":    "EPL",
    "la liga":    "La_liga",
    "laliga":     "La_liga",
    "spain":      "La_liga",
    "bundesliga": "Bundesliga",
    "germany":    "Bundesliga",
    "serie a":    "Serie_A",
    "seriea":     "Serie_A",
    "italy":      "Serie_A",
    "ligue 1":    "Ligue_1",
    "ligue1":     "Ligue_1",
    "france":     "Ligue_1",
}


# ══════════════════════════════════════════════════════════════════════════════
#  HELPER
# ══════════════════════════════════════════════════════════════════════════════

def _normalize_team_name(name: str) -> str:
    """Normalisasi nama tim ke format yang dikenal Understat."""
    return _UNDERSTAT_TEAM_NAMES.get(name.lower().strip(), name)


# ══════════════════════════════════════════════════════════════════════════════
#  TOOL UTAMA: get_understat_xg
# ══════════════════════════════════════════════════════════════════════════════

def get_understat_xg(params_json: str) -> str:
    """
    Ambil data xG real dari Understat untuk suatu tim.
    Hitung rata-rata xG & xGA dari 7 match terakhir.

    Format input JSON — satu tim:
    {
      "team": "Liverpool",
      "season": 2025
    }

    Format input JSON — dua tim sekaligus:
    {
      "home_team": "Liverpool",
      "away_team": "Arsenal",
      "season": 2025
    }
    """
    # ── Parse parameter ───────────────────────────────────────────────────────
    try:
        params = json.loads(params_json)
        season = int(params.get("season", 2025))
        teams: list[str] = []

        if "home_team" in params and "away_team" in params:
            teams = [params["home_team"], params["away_team"]]
        elif "team" in params:
            teams = [params["team"]]
        else:
            return "Error: Sediakan 'team' atau 'home_team'+'away_team'."

    except (json.JSONDecodeError, ValueError) as e:
        return f"Error parse input: {e}"

    # ── Async fetch per tim ───────────────────────────────────────────────────
    async def _fetch(team_name: str):
        norm_name = _normalize_team_name(team_name)
        async with aiohttp.ClientSession() as session:
            u = Understat(session)
            try:
                data = await u.get_team_results(norm_name, season)
                team_name = norm_name
            except Exception:
                data = await u.get_team_results(team_name, season)

            # Ambil 7 match terakhir yang sudah selesai
            done = [m for m in data if m.get("isResult")][-7:]

            if not done:
                return team_name, None

            xg_list = [
                float(m["xG"]["h"]) if m["h"]["title"] == team_name
                else float(m["xG"]["a"])
                for m in done
            ]
            xga_list = [
                float(m["xG"]["a"]) if m["h"]["title"] == team_name
                else float(m["xG"]["h"])
                for m in done
            ]
            goals_list = [
                int(m["goals"]["h"]) if m["h"]["title"] == team_name
                else int(m["goals"]["a"])
                for m in done
            ]
            conceded_list = [
                int(m["goals"]["a"]) if m["h"]["title"] == team_name
                else int(m["goals"]["h"])
                for m in done
            ]

            avg_xg  = round(sum(xg_list)       / len(xg_list),       3)
            avg_xga = round(sum(xga_list)       / len(xga_list),      3)
            avg_gol = round(sum(goals_list)     / len(goals_list),     2)
            avg_kms = round(sum(conceded_list)  / len(conceded_list),  2)

            form_lines = [
                f"  {m['h']['title']} {m['goals']['h']}-{m['goals']['a']} {m['a']['title']}"
                f" (xG: {m['xG']['h']} vs {m['xG']['a']})"
                for m in done
            ]

            return team_name, {
                "avg_xg":  avg_xg,
                "avg_xga": avg_xga,
                "avg_gol": avg_gol,
                "avg_kms": avg_kms,
                "n":       len(done),
                "form":    form_lines,
            }

    async def _run_all():
        return await asyncio.gather(*[_fetch(t) for t in teams])

    # ── Jalankan event loop ───────────────────────────────────────────────────
    try:
        try:
            results = asyncio.run(_run_all())
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                results = loop.run_until_complete(_run_all())
            finally:
                loop.close()
    except Exception as e:
        log.error("[UNDERSTAT] Fetch gagal: %s", e)
        return f"Error Understat: {e}"

    # ── Format output ─────────────────────────────────────────────────────────
    output: list[str] = []
    for team_name, stats in results:
        if stats is None:
            output.append(f"⚠️ {team_name}: data tidak ditemukan (cek nama tim)")
            continue

        form_str = "\n".join(stats["form"])
        output.append(
            f"📊 {team_name} — {stats['n']} Match Terakhir (Season {season})\n"
            f"  xG  rata-rata : {stats['avg_xg']:>6}  (aktual gol: {stats['avg_gol']})\n"
            f"  xGA rata-rata : {stats['avg_xga']:>6}  (aktual kemasukan: {stats['avg_kms']})\n"
            f"  Over-perform  : {round(stats['avg_gol'] - stats['avg_xg'], 3):>+6}\n"
            f"  Under-perform : {round(stats['avg_kms'] - stats['avg_xga'], 3):>+6}\n"
            f"\nForm Detail:\n{form_str}"
        )

    return "\n\n".join(output)


# ══════════════════════════════════════════════════════════════════════════════
#  TOOL: get_team_form — Form 7 Match Terakhir via Understat
# ══════════════════════════════════════════════════════════════════════════════

def get_team_form(params_json: str) -> str:
    """
    Ambil form 7 pertandingan terakhir tim dari Understat.
    Menampilkan: tanggal, venue (H/A), lawan, skor, hasil, xG, xGA.

    Format input JSON — satu tim:
    {
      "team": "Barcelona",
      "season": 2025
    }

    Format input JSON — dua tim sekaligus:
    {
      "home_team": "Barcelona",
      "away_team": "Real Madrid",
      "season": 2025
    }
    """
    # ── Parse parameter ───────────────────────────────────────────────────────
    try:
        params = json.loads(params_json)
        season = int(params.get("season", 2025))
        teams: list[str] = []

        if "home_team" in params and "away_team" in params:
            teams = [params["home_team"], params["away_team"]]
        elif "team" in params:
            teams = [params["team"]]
        else:
            return "Error: Sediakan 'team' atau 'home_team'+'away_team'."

    except (json.JSONDecodeError, ValueError) as e:
        return f"Error parse input: {e}"

    # ── Async fetch per tim ───────────────────────────────────────────────────
    async def _fetch(team_name: str):
        norm_name = _normalize_team_name(team_name)
        async with aiohttp.ClientSession() as session:
            u = Understat(session)
            try:
                data = await u.get_team_results(norm_name, season)
                used_name = norm_name
            except Exception:
                data = await u.get_team_results(team_name, season)
                used_name = team_name

            if not data:
                return used_name, None

            # Ambil 7 match terakhir yang sudah selesai
            done = [m for m in data if m.get("isResult")][-7:]

            if not done:
                return used_name, None

            rows = []
            menang = seri = kalah = 0
            total_gol = total_km = 0

            for m in done:
                is_home   = m["h"]["title"] == used_name
                lawan     = m["a"]["title"] if is_home else m["h"]["title"]
                venue     = "H" if is_home else "A"
                gol_tim   = int(m["goals"]["h"]) if is_home else int(m["goals"]["a"])
                gol_lawan = int(m["goals"]["a"]) if is_home else int(m["goals"]["h"])
                xg_tim    = float(m["xG"]["h"])  if is_home else float(m["xG"]["a"])
                xg_lawan  = float(m["xG"]["a"])  if is_home else float(m["xG"]["h"])
                tanggal   = m.get("datetime", "")[:10]

                total_gol += gol_tim
                total_km  += gol_lawan

                if gol_tim > gol_lawan:
                    hasil = "MENANG"; menang += 1
                elif gol_tim == gol_lawan:
                    hasil = "SERI";   seri   += 1
                else:
                    hasil = "KALAH";  kalah  += 1

                rows.append(
                    f"  {tanggal} [{venue}] vs {lawan:<22} "
                    f"| {gol_tim}-{gol_lawan} | {hasil:<6} "
                    f"| xG: {xg_tim:.2f} vs {xg_lawan:.2f}"
                )

            return used_name, {
                "rows":      rows,
                "menang":    menang,
                "seri":      seri,
                "kalah":     kalah,
                "total_gol": total_gol,
                "total_km":  total_km,
                "n":         len(done),
            }

    async def _run_all():
        return await asyncio.gather(*[_fetch(t) for t in teams])

    # ── Jalankan event loop ───────────────────────────────────────────────────
    try:
        try:
            results = asyncio.run(_run_all())
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                results = loop.run_until_complete(_run_all())
            finally:
                loop.close()
    except Exception as e:
        log.error("[TEAM FORM] Fetch gagal: %s", e)
        return f"Error get_team_form: {e}"

    # ── Format output ─────────────────────────────────────────────────────────
    output: list[str] = []
    for team_name, stats in results:
        if stats is None:
            output.append(f"⚠️ {team_name}: data tidak ditemukan (cek nama tim)")
            continue

        form_str = "\n".join(stats["rows"])
        output.append(
            f"📋 FORM {stats['n']} MATCH TERAKHIR — {team_name} (Season {season})\n"
            f"{'─'*60}\n"
            f"{form_str}\n"
            f"{'─'*60}\n"
            f"  Ringkasan : M:{stats['menang']}  S:{stats['seri']}  K:{stats['kalah']}\n"
            f"  Gol       : {stats['total_gol']} scored  |  {stats['total_km']} conceded\n"
            f"  Rata-rata : {stats['total_gol']/stats['n']:.2f} gol/match  |  "
            f"{stats['total_km']/stats['n']:.2f} kemasukan/match"
        )

    return "\n\n".join(output)
