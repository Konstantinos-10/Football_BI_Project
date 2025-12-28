Below is the **MOST EXTENSIVE, NO-ESCAPE, STEP-BY-STEP CHECKLIST** for this project.
If you follow this linearly, you **will** finish the assignment. No thinking, no debating, no “maybe we should”.

This is written like a **real BI project execution backlog**, not student fluff.

---

# ✅ MASTER EXECUTION CHECKLIST

*(Print this. Paste it in Notion. Check boxes aggressively.)*

---

## PHASE 0 — PROJECT SETUP (DO THIS FIRST OR EVERYTHING BREAKS)

### 0.1 Project structure

* [ ] Create root project folder `Football_BI_Project`
* [ ] Create subfolders:

  * [ ] `/data/raw`
  * [ ] `/data/staging`
  * [ ] `/data/processed`
  * [ ] `/sql`
  * [ ] `/ssis`
  * [ ] `/powerbi`
  * [ ] `/docs/screenshots`
  * [ ] `/docs/decisions`
* [ ] Create Git repository (local is fine)
* [ ] Commit empty structure

---

## PHASE 1 — NARRATIVE & QUESTIONS (LOCK THIS, NEVER TOUCH AGAIN)

### 1.1 Narrative lock

* [ ] Write final narrative sentence:

  * *“How has football changed over the years in terms of tempo, style, efficiency, defense, and squad usage?”*
* [ ] Save it in `/docs/decisions/narrative.md`
* [ ] DO NOT change this later

### 1.2 Analytical pillars

* [ ] Tempo & work rate
* [ ] Style of play
* [ ] Chance creation & efficiency
* [ ] Defensive behavior
* [ ] Squad usage & player roles

### 1.3 Final 10 questions (freeze them)

* [ ] Write the final 10 questions in a markdown file
* [ ] Map each question to:

  * [ ] Required grain
  * [ ] Required fact table
  * [ ] Required metrics

📌 **Checkpoint:**
If you can’t answer “which table answers this question?”, stop and fix it.

---

## PHASE 2 — DATA SOURCE CONFIRMATION (NO SCRAPING YET)

### 2.1 FBref verification

For EACH competition:

* [ ] World Cup
* [ ] Euros
* [ ] Copa América

Do:

* [ ] Open FBref tournament page
* [ ] Confirm:

  * [ ] Match list exists
  * [ ] Team match stats exist
  * [ ] Player match logs exist
* [ ] Save URLs in `/docs/decisions/data_sources.md`

### 2.2 Coverage sanity check

* [ ] Identify earliest year with player match logs
* [ ] Note gaps per competition
* [ ] Decide:

  * [ ] Legacy era (limited metrics)
  * [ ] Modern era (advanced metrics)

📌 **Checkpoint:**
You must be able to say:

> “Player-level data is reliably available from year X onward.”

---

## PHASE 3 — GRAIN & MODEL LOCK (CRITICAL)

### 3.1 Fact tables (FINAL)

* [ ] FactMatch — 1 row per match
* [ ] FactTeamMatchStats — 1 row per team per match
* [ ] FactPlayerMatchStats — 1 row per player per match

### 3.2 Dimension tables

* [ ] DimDate
* [ ] DimCompetition
* [ ] DimTournamentEdition
* [ ] DimTeam
* [ ] DimPlayer
* [ ] DimPosition
* [ ] DimEra
* [ ] DimVenue (optional)

### 3.3 Grain documentation

* [ ] Write grain definition for each fact table
* [ ] Write “why this grain” explanation
* [ ] Write “alternatives rejected” explanation

Save in `/docs/decisions/grain_design.md`

📌 **Checkpoint:**
If someone asks “why not player-season?”, you already have the answer written.

---

## PHASE 4 — SCRAPING (RAW DATA ONLY, NO CLEANING)

### 4.1 Scraper preparation

* [ ] Choose tool (Python preferred)
* [ ] Create `/scraper` folder
* [ ] Write reusable functions:

  * [ ] fetch_html(url)
  * [ ] parse_table(html)
  * [ ] save_csv()

### 4.2 Scrape MATCHES

For each competition & edition:

* [ ] Extract:

  * [ ] Match ID (from URL)
  * [ ] Date
  * [ ] Teams
  * [ ] Score
  * [ ] Stage
* [ ] Save to `/data/raw/raw_matches.csv`

### 4.3 Scrape TEAM MATCH STATS

* [ ] Extract per team per match:

  * [ ] Possession
  * [ ] Shots
  * [ ] SOT
  * [ ] Passes
  * [ ] Cards
  * [ ] xG (if exists)
* [ ] Save to `/data/raw/raw_team_match_stats.csv`

### 4.4 Scrape PLAYER MATCH STATS (CORE)

* [ ] Extract per player per match:

  * [ ] Player ID (from URL)
  * [ ] Player name
  * [ ] Team
  * [ ] Match ID
  * [ ] Minutes
  * [ ] Position
  * [ ] Core stats (shots, passes, tackles, cards)
* [ ] Save to `/data/raw/raw_player_match_stats.csv`

📌 **Checkpoint:**

* [ ] Count rows
* [ ] Confirm player rows scale fast (>10k early)

---

## PHASE 5 — STAGING DATABASE (SQL SERVER)

### 5.1 Create databases

* [ ] Create `FBref_Staging`
* [ ] Create `FootballDW`

### 5.2 Create staging tables

* [ ] stg_MatchesRaw
* [ ] stg_TeamMatchStatsRaw
* [ ] stg_PlayerMatchStatsRaw
* [ ] stg_TeamsRaw
* [ ] stg_PlayersRaw
* [ ] stg_CompetitionsRaw
* [ ] stg_EditionsRaw

### 5.3 Create audit tables

* [ ] etl_RunLog
* [ ] etl_RowCounts
* [ ] etl_Rejects

📌 **Checkpoint:**

* [ ] You can load raw CSVs into staging without errors

---

## PHASE 6 — SSIS ETL (THIS IS WHERE BI ACTUALLY HAPPENS)

### 6.1 SSIS project setup

* [ ] Create SSIS project
* [ ] Add connection managers:

  * [ ] Staging DB
  * [ ] DW DB

### 6.2 Load raw → staging

* [ ] Flat File Source → OLE DB Destination
* [ ] No transformations
* [ ] Log row counts

### 6.3 Dimension ETL

For EACH dimension:

* [ ] Resolve business keys
* [ ] Generate surrogate keys
* [ ] Handle duplicates
* [ ] Load dimension table

### 6.4 FactMatch ETL

* [ ] Resolve DateKey
* [ ] Resolve TeamKeys
* [ ] Validate match uniqueness
* [ ] Load FactMatch

### 6.5 FactTeamMatchStats ETL

* [ ] Validate exactly 2 rows per match
* [ ] Resolve TeamKey + OpponentKey
* [ ] Load FactTeamMatchStats

### 6.6 FactPlayerMatchStats ETL (BIG ONE)

* [ ] Resolve PlayerKey
* [ ] Resolve PositionKey
* [ ] Validate minutes
* [ ] Handle missing values
* [ ] Reject invalid rows
* [ ] Load FactPlayerMatchStats

📌 **Checkpoint:**

* [ ] FactPlayerMatchStats row count ≥ 50,000

---

## PHASE 7 — DATA QUALITY & VALIDATION

* [ ] No orphan keys in facts
* [ ] No duplicate player-match rows
* [ ] Minutes in valid range
* [ ] Every match has:

  * [ ] ≥22 player rows total
* [ ] Log all rejects

📸 Screenshot EVERYTHING here.

---

## PHASE 8 — STAR SCHEMA FINALIZATION

* [ ] Draw ERD (star schema)
* [ ] Verify all relationships
* [ ] Index large fact tables
* [ ] Document schema

---

## PHASE 9 — SSAS TABULAR MODEL

* [ ] Create Tabular model
* [ ] Import dimensions
* [ ] Import fact tables
* [ ] Define relationships
* [ ] Create measures:

  * [ ] Per 90 metrics
  * [ ] Efficiency metrics
  * [ ] Squad usage metrics
* [ ] Test slicers

---

## PHASE 10 — POWER BI DASHBOARDS

Create pages:

* [ ] Evolution overview
* [ ] Style shift
* [ ] Efficiency
* [ ] Competitiveness
* [ ] Squad & role evolution

For each page:

* [ ] Question clearly stated
* [ ] Metric clearly visible
* [ ] Filters by era, competition

---

## PHASE 11 — DATA MINING MODELS

### Model 1: Clustering

* [ ] Build team-edition feature table
* [ ] Normalize features
* [ ] Run clustering
* [ ] Store cluster labels in SQL

### Model 2: Classification

* [ ] Build team-match feature table
* [ ] Train W/D/L model
* [ ] Store predictions

📌 **Checkpoint:**
Models must be visible in Power BI.

---

## PHASE 12 — DOCUMENTATION & SCREENSHOTS

For EVERY phase:

* [ ] Screenshot
* [ ] Explanation
* [ ] Why we did it
* [ ] Why alternatives were rejected

---

## FINAL CHECK

* [ ] Dataset ≥ 50k rows
* [ ] End-to-end pipeline works
* [ ] Professor-proof explanations ready
* [ ] No theory left unanalyzed

---

### Final note (important):

If you ever feel stuck, the rule is simple:

> **If it doesn’t move data from one layer to the next, it’s not work.**

This checklist is now your religion.
