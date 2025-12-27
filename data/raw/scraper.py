"""
FBref Match Scraper (World Cup / Euros / Copa America)
- Step A: scrape match URLs from a schedule page
- Step B: visit each match page and extract:
    1) team match stats (2 rows per match)
    2) player match stats (many rows per match)
- Handles FBref "tables inside HTML comments"
- Writes incremental CSVs + checkpoints so you can resume safely

Requirements:
    pip install requests beautifulsoup4 pandas lxml

Usage (example):
    python fbref_scraper.py --schedule "https://fbref.com/en/comps/1/2022/schedule/2022-World-Cup-Scores-and-Fixtures" --outdir "./data/raw" --competition "World Cup" --edition "2022"

Notes:
- FBref may rate-limit. Keep sleep_seconds >= 1.5.
- This is a skeleton: tables' IDs can vary by competition/season, but the structure is solid.
"""

from __future__ import annotations

import argparse
import csv
import os
import random
import re
import sys
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import pandas as pd
import requests
from bs4 import BeautifulSoup, Comment

BASE = "https://fbref.com"


# -----------------------------
# Utilities
# -----------------------------

def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def normalize_fbref_url(href: str) -> str:
    if href.startswith("http"):
        return href
    return BASE + href


def extract_match_id(url: str) -> str:
    # Match URL pattern: /en/matches/<match_id>/<slug>
    m = re.search(r"/en/matches/([a-zA-Z0-9]+)/", url)
    if not m:
        raise ValueError(f"Could not extract match id from URL: {url}")
    return m.group(1)


def polite_sleep(base_seconds: float, jitter: float = 0.6) -> None:
    time.sleep(base_seconds + random.random() * jitter)


# -----------------------------
# HTTP client with retry
# -----------------------------

@dataclass
class FetchConfig:
    timeout: int = 30
    max_retries: int = 5
    sleep_seconds: float = 2.0


class FBrefClient:
    def __init__(self, cfg: FetchConfig):
        self.cfg = cfg
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://fbref.com/en/",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        })


    def get_html(self, url: str) -> str:
        last_err = None
        for attempt in range(1, self.cfg.max_retries + 1):
            try:
                resp = self.session.get(url, timeout=self.cfg.timeout)
                if resp.status_code == 429:
                    # rate limited
                    wait = self.cfg.sleep_seconds * attempt * 2
                    print(f"[429] Rate limited. Sleeping {wait:.1f}s then retrying ({attempt}/{self.cfg.max_retries})...")
                    time.sleep(wait)
                    continue
                resp.raise_for_status()
                return resp.text
            except Exception as e:
                last_err = e
                wait = self.cfg.sleep_seconds * attempt
                print(f"[WARN] Fetch failed ({attempt}/{self.cfg.max_retries}) {url}: {e}. Sleeping {wait:.1f}s...")
                time.sleep(wait)
        raise RuntimeError(f"Failed to fetch {url} after retries: {last_err}")


# -----------------------------
# Parsing helpers
# -----------------------------

def soup_with_uncommented_tables(html: str) -> BeautifulSoup:
    """
    FBref often puts tables inside HTML comments.
    This function:
      - parses main HTML
      - finds comment blocks
      - if a comment contains <table ...> it injects that HTML into the soup
    """
    soup = BeautifulSoup(html, "lxml")

    comments = soup.find_all(string=lambda text: isinstance(text, Comment))
    for c in comments:
        if "<table" in c:
            try:
                new_soup = BeautifulSoup(c, "lxml")
                # Insert the parsed content right after the comment node
                c.replace_with(new_soup)
            except Exception:
                # If parsing comment fails, ignore
                continue
    return soup


def read_html_table_by_id(soup: BeautifulSoup, table_id: str) -> Optional[pd.DataFrame]:
    """
    Try to find a table by its HTML id and return it as a DataFrame.
    Returns None if not found.
    """
    table = soup.find("table", id=table_id)
    if table is None:
        return None
    # pandas can read from string
    df_list = pd.read_html(str(table))
    if not df_list:
        return None
    df = df_list[0]
    return df


def find_all_tables(soup: BeautifulSoup) -> Dict[str, pd.DataFrame]:
    """
    Return all tables found in page keyed by their id (if any).
    Useful for debugging: you can print available table ids.
    """
    out: Dict[str, pd.DataFrame] = {}
    for table in soup.find_all("table"):
        tid = table.get("id")
        if not tid:
            continue
        try:
            df = pd.read_html(str(table))[0]
            out[tid] = df
        except Exception:
            continue
    return out


# -----------------------------
# Step A: schedule -> match urls
# -----------------------------

def scrape_match_urls_from_schedule(html: str) -> pd.DataFrame:
    soup = BeautifulSoup(html, "lxml")

    # Match Report links appear in the score/fixture table rows
    # This keeps us from collecting random /en/matches/ links.
    match_links = []
    for a in soup.select('a[href^="/en/matches/"]'):
        text = a.get_text(strip=True).lower()
        href = a.get("href", "")
        # Usually the link text is "Match Report"
        if "match report" in text:
            match_links.append(normalize_fbref_url(href))

    # Fallback: if FBref uses empty text and only href, keep old approach but dedupe
    if not match_links:
        links = soup.select('a[href^="/en/matches/"]')
        for a in links:
            href = a.get("href", "")
            match_links.append(normalize_fbref_url(href))

    seen = set()
    rows = []
    for u in match_links:
        try:
            mid = extract_match_id(u)
        except ValueError:
            continue
        if mid in seen:
            continue
        seen.add(mid)
        rows.append({"match_id": mid, "match_url": u})

    return pd.DataFrame(rows)



# -----------------------------
# Step B: match page -> team + player stats
# -----------------------------

def extract_team_match_stats(soup: BeautifulSoup, match_id: str) -> pd.DataFrame:
    """
    Extract a compact "team match stats" table from a match page.
    FBref match pages usually have a table like 'team_stats' or similar.
    Table IDs can vary, so we:
      - attempt common IDs
      - if not found, search all tables for a likely candidate
    Output: 2-row DataFrame (one per team)
    """
    # Common candidates across FBref match pages
    candidates = [
        "team_stats",              # common
        "team_stats_extra",        # sometimes
        "team_stats_combined",     # sometimes
    ]

    for tid in candidates:
        df = read_html_table_by_id(soup, tid)
        if df is not None:
            return normalize_team_stats_df(df, match_id)

    # Fallback: heuristic search
    tables = find_all_tables(soup)
    for tid, df in tables.items():
        # heuristic: look for a small table with "Possession" / "Shots" style rows
        cols = [str(c).lower() for c in df.columns]
        if tid.startswith("stats_") and tid.endswith("_summary"):
            # could be vertical stat table; skip
            continue
        flat = " ".join(cols)
        if "possession" in flat or "shots" in flat or "passes" in flat:
            # It's a candidate. Try normalizing.
            try:
                return normalize_team_stats_df(df, match_id)
            except Exception:
                continue

    raise ValueError(f"Could not find team match stats table for match {match_id}")

def extract_team_ids_from_match_page(soup: BeautifulSoup) -> Dict[str, Dict[str, Optional[str]]]:
    """
    Attempts to find the two team links on the match page and return:
    {team_name: {team_url, team_id}}
    """
    team_map: Dict[str, Dict[str, Optional[str]]] = {}

    # Common: team names appear in scorebox with links
    scorebox = soup.find("div", class_="scorebox")
    if not scorebox:
        return team_map

    for a in scorebox.find_all("a", href=True):
        href = a["href"]
        if "/en/squads/" in href:
            name = a.get_text(" ", strip=True)
            team_url = normalize_fbref_url(href)
            team_id = extract_entity_id_from_url(href, "squads")
            team_map[name] = {"team_url": team_url, "team_id": team_id}

    return team_map


def normalize_team_stats_df(df: pd.DataFrame, match_id: str) -> pd.DataFrame:
    """
    Normalize team stats into a clean, wide 2-row table:
    columns include match_id, team, opponent, and numeric stats if available.
    FBref team stats tables sometimes come in various orientations; we handle a few cases.
    """
    df = df.copy()

    # Case 1: already wide with team names in first column(s)
    # Try to detect a 'Team' column
    team_col = None
    for c in df.columns:
        if str(c).lower() in ("team", "squad"):
            team_col = c
            break

    if team_col is not None:
        # likely already good
        df["match_id"] = match_id
        return df

    # Case 2: vertical stat table like: Statistic | Qatar | Ecuador
    # Often the first column is "Statistic"
    first_col = df.columns[0]
    if str(first_col).lower() in ("statistic", "stats"):
        # pivot it: rows=statistic, cols=teams
        df2 = df.set_index(first_col)
        # team columns are remaining columns
        team_names = list(df2.columns)
        if len(team_names) != 2:
            # still accept, but not expected
            pass
        # Build 2 rows
        rows = []
        for t in team_names:
            row = df2[t].to_dict()
            row["team"] = t
            row["match_id"] = match_id
            rows.append(row)
        out = pd.DataFrame(rows)
        return out

    # If we can't normalize, return as-is but add match_id (better than crashing in early tests)
    df["match_id"] = match_id
    return df

def extract_entity_id_from_url(url: str, entity: str) -> Optional[str]:
    """
    entity: 'players' or 'squads' (fbref uses /en/players/<id>/..., /en/squads/<id>/...)
    Returns the id string or None.
    """
    m = re.search(rf"/en/{re.escape(entity)}/([a-zA-Z0-9]+)/", url)
    return m.group(1) if m else None


def parse_player_links_from_table(table_tag) -> List[Dict[str, Optional[str]]]:
    """
    Reads the HTML table rows and extracts:
      - Player (name as shown in HTML header cell)
      - player_url
      - player_id
    Returns a list aligned with the table body order.
    """
    rows_out: List[Dict[str, Optional[str]]] = []

    tbody = table_tag.find("tbody")
    if not tbody:
        return rows_out

    for tr in tbody.find_all("tr"):
        # FBref sometimes uses separator rows without player data
        th_player = tr.find("th", attrs={"data-stat": "player"})
        if not th_player:
            continue

        a = th_player.find("a", href=True)
        player_name = th_player.get_text(" ", strip=True)

        player_url = normalize_fbref_url(a["href"]) if a else None
        player_id = extract_entity_id_from_url(a["href"], "players") if a else None

        # Also attempt to infer if it's a repeated header row
        if player_name.strip().lower() == "player":
            continue

        rows_out.append({
            "Player": player_name,
            "player_url": player_url,
            "player_id": player_id,
        })

    return rows_out


def safe_flatten_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    FBref tables sometimes have MultiIndex columns. Flatten them safely.
    """
    df = df.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [
            " ".join([str(x) for x in col if str(x) != "nan"]).strip()
            for col in df.columns.values
        ]
    return df


def extract_player_match_stats(soup: BeautifulSoup, match_id: str) -> pd.DataFrame:
    """
    Extract player match stats from match page SUMMARY tables only,
    plus player_url and player_id from HTML anchors.

    Output grain: 1 row per player per match (per team).
    """
    out_tables: List[pd.DataFrame] = []

    for table in soup.find_all("table"):
        tid = table.get("id")
        if not tid:
            continue

        # IMPORTANT: only summary tables to avoid duplicate rows across categories
        if not (tid.startswith("stats_") and tid.endswith("_summary")):
            continue

        # 1) Stats via pandas
        try:
            df_stats = pd.read_html(str(table))[0]
        except Exception:
            continue

        df_stats = safe_flatten_columns(df_stats)

        # Standardize Player column
        player_col = None
        for c in df_stats.columns:
            if str(c).strip().lower() == "player":
                player_col = c
                break
        if player_col is None:
            # sometimes weird column naming
            for c in df_stats.columns:
                if "player" in str(c).lower():
                    player_col = c
                    break
        if player_col is None:
            # If we can't find player col, skip this table
            continue

        if player_col != "Player":
            df_stats.rename(columns={player_col: "Player"}, inplace=True)

        # 2) Player links from HTML rows
        link_rows = parse_player_links_from_table(table)
        df_links = pd.DataFrame(link_rows)

        # 3) Merge: align by row order, but also keep safety by Player name
        # Row-order alignment is usually correct. We'll do both:
        df_stats = df_stats.reset_index(drop=True)
        df_links = df_links.reset_index(drop=True)

        # If lengths mismatch, attempt name-based merge as fallback.
        if len(df_links) == len(df_stats):
            df = pd.concat([df_stats, df_links[["player_url", "player_id"]]], axis=1)
        else:
            # fallback: merge on Player (can still fail if names differ slightly)
            df = df_stats.merge(df_links, on="Player", how="left")

        # Add metadata columns
        team_name = infer_team_from_table(table, tid)
        df["match_id"] = match_id
        df["team"] = team_name
        df["table_id"] = tid

        # Remove repeated header row if any slipped through
        df = df[df["Player"].astype(str).str.lower() != "player"]

        out_tables.append(df)

    if not out_tables:
        raise ValueError(
            f"No player SUMMARY tables found for match {match_id}. "
            f"Check soup_with_uncommented_tables() and table id patterns."
        )

    out = pd.concat(out_tables, ignore_index=True)

    # Basic sanity: ensure player_id exists for most rows
    # (Some rows like 'Bench' might not have links, but players should.)
    return out


def infer_team_from_table(table_tag, table_id: str) -> str:
    cap = table_tag.find("caption")
    if cap and cap.get_text(strip=True):
        text = cap.get_text(" ", strip=True)
        # Captions often like: "Qatar Player Stats"
        text = re.sub(r"\bPlayer Stats\b", "", text, flags=re.I).strip()
        return text

    # fallback from id: stats_<something>_summary
    m = re.match(r"stats_(.+)_summary$", table_id)
    if m:
        return m.group(1).replace("_", " ").title()
    return "Unknown"



def normalize_player_df(df: pd.DataFrame, match_id: str, team: str, table_id: str) -> pd.DataFrame:
    df = df.copy()
    # FBref player tables often have multi-level columns; flatten them
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [" ".join([str(x) for x in col if str(x) != "nan"]).strip() for col in df.columns.values]

    # Standardize common column names
    # Ensure we have a Player column
    player_col = None
    for c in df.columns:
        if str(c).strip().lower() in ("player", "players"):
            player_col = c
            break
    if player_col is None:
        # Sometimes 'Unnamed: 0_level_0 Player' etc.
        for c in df.columns:
            if "player" in str(c).lower():
                player_col = c
                break
    if player_col is None:
        raise ValueError("Could not locate Player column in player table")

    df.rename(columns={player_col: "Player"}, inplace=True)

    df["match_id"] = match_id
    df["team"] = team
    df["table_id"] = table_id

    # Extract player URLs/IDs if present in HTML? pandas read_html loses hrefs.
    # We'll optionally enrich later using BeautifulSoup row parsing.
    return df


# -----------------------------
# CSV Writers + Checkpoint
# -----------------------------

def append_df_to_csv(df: pd.DataFrame, path: str) -> None:
    file_exists = os.path.exists(path)
    df.to_csv(path, mode="a", index=False, header=not file_exists, encoding="utf-8")


def load_checkpoint(path: str) -> set:
    if not os.path.exists(path):
        return set()
    with open(path, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())


def save_checkpoint(path: str, match_id: str) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(match_id + "\n")


# -----------------------------
# Main runner
# -----------------------------

def run(schedule_url: str, outdir: str, competition: str, edition: str, sleep_seconds: float = 2.0) -> None:
    ensure_dir(outdir)

    cfg = FetchConfig(sleep_seconds=sleep_seconds)
    client = FBrefClient(cfg)

    print(f"[INFO] Fetching schedule: {schedule_url}")
    # Warm-up request to get cookies/session set
    client.get_html("https://fbref.com/en/")
    schedule_html = client.get_html(schedule_url)
    match_df = scrape_match_urls_from_schedule(schedule_html)

    if match_df.empty:
        raise RuntimeError("No match URLs found on schedule page. Check the URL or HTML parsing.")

    matches_csv = os.path.join(outdir, f"{competition}_{edition}_matches.csv".replace(" ", "_"))
    team_csv = os.path.join(outdir, f"{competition}_{edition}_team_match_stats.csv".replace(" ", "_"))
    player_csv = os.path.join(outdir, f"{competition}_{edition}_player_match_stats.csv".replace(" ", "_"))
    checkpoint = os.path.join(outdir, f"{competition}_{edition}_checkpoint_done_match_ids.txt".replace(" ", "_"))

    # Save match list (as reference)
    match_df["competition"] = competition
    match_df["edition"] = edition
    match_df.to_csv(matches_csv, index=False, encoding="utf-8")
    print(f"[INFO] Saved match list: {matches_csv} ({len(match_df)} matches)")

    done = load_checkpoint(checkpoint)
    print(f"[INFO] Loaded checkpoint: {len(done)} matches already processed")

    failures: List[Tuple[str, str]] = []

    for i, row in match_df.iterrows():
        match_id = row["match_id"]
        match_url = row["match_url"]

        if match_id in done:
            continue

        print(f"[{i+1}/{len(match_df)}] Processing match {match_id} ...")

        try:
            html = client.get_html(match_url)
            soup = soup_with_uncommented_tables(html)

            # Extract team stats (2 rows)
            tdf = extract_team_match_stats(soup, match_id)
            tdf["competition"] = competition
            tdf["edition"] = edition
            tdf["match_url"] = match_url
            append_df_to_csv(tdf, team_csv)

            # Extract player stats (many rows)
            pdf = extract_player_match_stats(soup, match_id)
            pdf["competition"] = competition
            pdf["edition"] = edition
            pdf["match_url"] = match_url
            append_df_to_csv(pdf, player_csv)

            # Mark done
            save_checkpoint(checkpoint, match_id)

        except Exception as e:
            failures.append((match_id, str(e)))
            print(f"[ERROR] Match {match_id} failed: {e}")

        polite_sleep(cfg.sleep_seconds)

    # Save failures log
    if failures:
        fail_path = os.path.join(outdir, f"{competition}_{edition}_failures.csv".replace(" ", "_"))
        with open(fail_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["match_id", "error"])
            w.writerows(failures)
        print(f"[WARN] Failures saved: {fail_path} ({len(failures)} failures)")
    else:
        print("[INFO] No failures. Nice.")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--schedule", required=True, help="FBref schedule URL (Scores & Fixtures)")
    p.add_argument("--outdir", required=True, help="Output directory for CSVs/checkpoints")
    p.add_argument("--competition", required=True, help='e.g., "World Cup"')
    p.add_argument("--edition", required=True, help='e.g., "2022"')
    p.add_argument("--sleep_seconds", type=float, default=2.0, help="Base sleep between requests")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    run(
        schedule_url=args.schedule,
        outdir=args.outdir,
        competition=args.competition,
        edition=args.edition,
        sleep_seconds=args.sleep_seconds,
    )
