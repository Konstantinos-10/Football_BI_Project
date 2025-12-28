# Execution Plan (Deep + Correct-Proof)

## Phase 1: Narrative → Analytical Framework (so we don’t build random charts)

### 1.1 Narrative (locked, measurable)

**“How has football changed over the years?”** becomes 5 measurable pillars:

1. **Tempo & Work Rate**

* Are matches “busier” now (more actions per 90)?
* Are teams completing more actions under pressure (proxy via errors, dispossessions if available)?

2. **Style of Play**

* Possession vs direct play (possession %, pass volume, long pass share).
* Progression (progressive passes/carries if available; otherwise proxies like final third entries are hard).

3. **Chance Creation & Shot Quality**

* Shots per 90, xG per 90, xG per shot (where available), shot accuracy.

4. **Defensive Behavior**

* Tackles, interceptions, fouls, cards (and pressures if available).

5. **Squad Usage & Roles (THIS is why we added FactPlayerMatchStats)**

* Minutes distribution, substitution impact, position mix, role evolution.

### 1.2 Era strategy (so old data doesn’t wreck modern metrics)

We explicitly model **Data Availability** by era:

* **Legacy era:** core stats only (goals, shots, cards, maybe passes)
* **Modern era:** richer stats (xG, advanced passing, progression)

We’ll build measures that:

* degrade gracefully (show “N/A” not lies)
* include a **coverage badge** (what % of matches/editions have the metric)

**Deliverables**

* A 1-page “Metric Coverage Matrix” (metric × competition × era) inside your documentation.

---

## Phase 2: Grain + Entities + Questions (design before scraping)

### 2.1 Grains (non-negotiable)

We build three facts with clean grains:

1. **FactMatch**

* **Grain:** 1 row per match (match-level context)

2. **FactTeamMatchStats**

* **Grain:** 1 row per team per match (best for team performance metrics)

3. **FactPlayerMatchStats**

* **Grain:** 1 row per player per match (this is the volume driver and the “football changed” driver)

### 2.2 The 10 questions (refined to exploit player grain)

These are chosen because they map cleanly to facts and avoid “we need event data” traps:

1. **Tempo trend:** Do actions per 90 rise by era and competition?
2. **Possession dominance:** Has possession concentration increased (top teams vs field)?
3. **Directness shift:** Has long-pass share dropped? (or changed)
4. **Shot profile:** More shots or better shots? (shots/90 vs xG/shot in modern era)
5. **Finishing efficiency:** Goals/xG trend (modern era)
6. **Defensive intensity:** Tackles+interceptions per 90 trend
7. **Discipline evolution:** Cards per match trend, fouls per 90
8. **Competitiveness:** share of close games (|GD| ≤ 1) and GD distribution by era
9. **Squad usage:** Are minutes more distributed (bench impact)? % minutes outside top 11
10. **Role evolution:** Position minutes share (DF/MF/FW) and contribution per 90 by position group

**Deliverables**

* A mapping table: each question → required fields → fact table → measure definitions.

---

## Phase 3: Data Acquisition (FBref)

### 3.1 Tools

* **Python** (requests, BeautifulSoup, pandas) for scraping and writing flat files
* **SQL Server** staging database to ingest raw extracts
* **Git** to version: scraper + schemas + SSIS packages + documentation

### 3.2 Extraction strategy (3-layer ingestion)

We enforce a pipeline that is repeatable and auditable:

**Layer A: Raw Files (immutable)**

* Store the raw tables as CSV (or parquet if you want speed later)
* Naming convention:

  * `fbref_{competition}_{edition}_{entity}_{YYYYMMDDHHMM}.csv`

**Layer B: Staging Tables (raw but structured)**

* Load raw files into `stg_*Raw` tables with minimal typing, no business rules.

**Layer C: DW (clean star schema)**

* Apply standardization, key resolution, and data quality enforcement here.

### 3.3 What we scrape (explicit)

For each competition edition:

* **Match list**: match ID (from URL), date, teams, score, stage, venue
* **Team match stats**: possession, shots, SOT, passes, pass%, fouls, cards, xG (if available)
* **Player match logs**: player ID (from URL), minutes, position, core stats

**Hard rule:** we scrape and store **stable IDs**:

* `MatchId` (from match URL)
* `TeamId` (from team URL)
* `PlayerId` (from player URL)

Names are descriptive metadata, IDs are keys.

**Deliverables**

* A “Source-to-Staging Data Dictionary” describing each scraped table and its keys.

## Data Acquisition Strategy Update

In addition to international tournaments, data extraction includes **Big 5 European Leagues Combined** using the FBref reader via the `soccerdata` library.

This competition set was selected because:
- it is explicitly supported by the extraction tool
- it offers consistent schemas across seasons
- it provides large, stable datasets with minimal scraping risk

This approach prioritizes **pipeline reliability and analytical completeness** over maximal competition coverage.

---

## Phase 4: Staging Database + Auditability (aka the part everyone skips and regrets)

### 4.1 Staging DB: `FBref_Staging`

Tables:

* `stg_MatchesRaw`
* `stg_TeamMatchStatsRaw`
* `stg_PlayerMatchStatsRaw`
* `stg_TeamsRaw`
* `stg_PlayersRaw`
* `stg_CompetitionsRaw`
* `stg_EditionsRaw`

### 4.2 ETL audit tables (so we can prove things)

* `etl_RunLog` (RunId, start/end time, status)
* `etl_SourceFileLog` (RunId, filename, checksum/hash, rows loaded)
* `etl_RowCounts` (RunId, table, inserted/updated/rejected counts)
* `etl_Rejects` (RunId, entity, raw row, reject reason code)

This is how you avoid “why does 1998 have 0 player rows” becoming a 4-hour cry session.

**Deliverables**

* A run log report: last run stats, row counts, reject counts.

---

## Phase 5: Data Cleaning + Standardization in SSIS (real rules, not vibes)

### 5.1 Tools (SSIS components)

* Control Flow:

  * Sequence Containers per entity (Dimensions, Facts)
  * Execute SQL Tasks (pre/post, merge procedures)
* Data Flow:

  * Flat File Source → OLE DB Destination (raw to staging)
  * Derived Column (type fixes, normalization)
  * Data Conversion
  * Conditional Split (bad rows to rejects)
  * Lookup (resolve surrogate keys)

### 5.2 Cleaning rules (by entity)

**Teams**

* Standardize naming collisions (“USA” vs “United States”)
* Use TeamId as truth; name is attribute.

**Players**

* Parse PlayerId from URL.
* Standardize name encoding.
* Optional: nationality/DOB if available (but don’t force it).

**Player match logs**

* Unique constraint candidate: `(MatchId, TeamId, PlayerId)`
* Minutes:

  * If missing: set to 0 and `MinutesMissingFlag=1`
* Position:

  * Map raw position strings into `DimPosition` standard taxonomy

### 5.3 Data quality validation (must pass)

At minimum:

* **No orphans:** every fact row resolves all dimension keys
* **Row sanity checks:**

  * minutes in [0, 130]
  * possession in [0, 1] or [0, 100] normalized to one format
  * shots ≥ SOT ≥ 0
* **Match completeness checks:**

  * Each match should have exactly 2 team-match rows
* **Player completeness checks:**

  * Each team-match should have “reasonable” player count (e.g., 11–25). Outliers flagged.

**Deliverables**

* A “DQ Dashboard” table or Power BI page: rejects by reason, completeness by edition.

---

## Phase 6: DW Star Schema (built to scale + slice cleanly)

### 6.1 DW DB: `FootballDW`

We build a classic star schema because that’s literally what your assignment expects.

### 6.2 Dimensions (designed for slicing)

* `DimDate` (DateKey, year, month, etc.)
* `DimCompetition` (World Cup/Euro/Copa, confederation)
* `DimEdition` (EditionKey, year, host, teams_count, format notes)
* `DimTeam` (TeamKey, TeamId, name, confed)
* `DimPlayer` (PlayerKey, PlayerId, name, nationality, DOB optional)
* `DimPosition` (PositionKey, PositionGroup = GK/DF/MF/FW, PositionDetail optional)
* `DimEra` (EraKey, label, year_start, year_end)
* `DimVenue` optional

### 6.3 Facts (with clear measures)

**FactMatch**

* Keys: DateKey, CompetitionKey, EditionKey, HomeTeamKey, AwayTeamKey
* Measures: home_goals, away_goals, stage, attendance

**FactTeamMatchStats**

* Keys: MatchKey, TeamKey, OpponentTeamKey
* Measures: possession, shots, SOT, passes, pass%, fouls, cards, xG (if)

**FactPlayerMatchStats** (the star)

* Keys: MatchKey, TeamKey, OpponentTeamKey, PlayerKey, PositionKey, DateKey, EditionKey
* Measures: minutes, goals, assists (if), shots, passes, tackles, interceptions, cards, xG/xA (if)
* Flags: starter flag if possible, missing minutes, data availability level

### 6.4 Performance notes (because 50k becomes 5M fast)

Even if you’re “only” aiming for 50k, design like you’re not naive:

* Clustered index on facts: `(EditionKey, MatchKey)` or `(MatchKey, TeamKey)`
* Nonclustered index for player fact queries: `(PlayerKey, DateKey)` and `(TeamKey, DateKey)`
* Partition by edition/year if needed (optional)

**Deliverables**

* Star schema diagram (ERD)
* Data dictionary for DW tables

---

## Phase 7: ETL to DW (idempotent loads, not duplicate spam)

### 7.1 Load order

1. Dimensions: Competition → Edition → Team → Player → Position → Date → Era
2. Facts: Match → TeamMatchStats → PlayerMatchStats

### 7.2 Surrogate keys + business keys

* Surrogate keys in DW for performance and modeling
* Business keys stored as attributes (`PlayerId`, `MatchId`, `TeamId`) for traceability

### 7.3 Idempotency

Re-running ETL should:

* update existing rows (if new attributes appear)
* not duplicate facts

Use either:

* `MERGE` stored procedures, or
* SSIS SCD where appropriate (usually Dimensions only)

**Deliverables**

* A rerun test: run ETL twice, row counts stable.

---

## Phase 8: OLAP Model (SSAS Tabular) + Measures (the BI “product” layer)

### 8.1 Tools

* **SSAS Tabular**
* DAX measures
* Perspectives (optional) to simplify model views

### 8.2 Measure strategy (built for narrative)

We build measures in three groups:

**A) Tempo**

* Actions/90 (team level)
* Passes/90, Shots/90

**B) Efficiency**

* Shot accuracy = SOT/Shots
* Goals per Shot
* xG per Shot (modern era only)
* Goals/xG (modern era only)

**C) Player role metrics**

* Minutes share by position group
* Minutes outside top 11 per match (bench utilization proxy)
* Per-90 player contributions by position group (shots/90, tackles/90, etc.)

### 8.3 Metric coverage handling

Measures include logic:

* if xG is missing for an era/edition → return BLANK, not 0
* build a “Coverage %” measure to show how much data supports each metric

**Deliverables**

* Measure catalogue: name, definition, grain, filters, availability.

---

## Phase 9: Power BI Dashboards (story-first, not chart soup)

### 9.1 Tools

* Power BI Desktop
* Connect to SSAS Tabular (best) or DW (acceptable)

### 9.2 Dashboards (final set)

1. **Evolution Overview**

* tempo, goals, shots trends by era and competition
* filters: competition, era, stage

2. **Style Shift**

* possession, pass volume, directness proxies
* “style radar” for editions

3. **Efficiency**

* shot quality and finishing (modern era)
* goals vs xG comparisons

4. **Competitiveness**

* close game rate, GD distributions
* upset proxies if implemented

5. **Squad & Role Evolution (player-powered)**

* minutes distribution
* substitution impact proxy
* position share evolution
* per-90 contributions by position group

**Deliverables**

* PBIX + a PDF export for submission
* A one-page “How to read the dashboards” explanation

---

## Phase 10: Data Mining Models (2 minimum, done with outputs stored back in DW)

SSAS classic data mining exists, but it’s basically a fossil. We’ll do the models in **Python** and store results in SQL so they are BI-native.

### 10.1 Tools

* Python (pandas, scikit-learn)
* SQL Server tables for model outputs
* Power BI for visualization

### Model 1: Clustering (team style archetypes)

**Input table:** Team-edition aggregates (built from team-match + player-match)

* features: possession, shots/90, passes/90, tackles+interceptions/90, xG/90 (modern), directness
  **Output table:** `dm_TeamEditionCluster`
* TeamKey, EditionKey, ClusterId, centroid distance, feature z-scores
  **BI use:** show how cluster prevalence shifts by era.

### Model 2: Classification (result prediction W/D/L)

**Input table:** team-match rows with engineered features:

* xG diff (modern), shots diff, possession diff, cards diff, defensive actions diff
  **Output table:** `dm_MatchOutcomePred`
* MatchKey, TeamKey, PredClass, Probabilities
  **BI use:** “Has football become more predictable?” by era.

### Optional: Association Rules (style bundles)

Discretize features into bins (High/Med/Low) then mine bundles.
Output: rule, support, confidence, lift.

**Deliverables**

* Notebook/script + SQL output tables
* Power BI page “Models” showing clusters and prediction accuracy by era

---

## Phase 11: Final Packaging (what you submit)

You’ll deliver:

1. **Star schema diagram**
2. **ETL documentation**

   * source → staging → DW mapping
   * DQ rules and reject counts
3. **SSAS model + measure list**
4. **Power BI report**
5. **Data mining outputs + interpretation**
6. **Narrative write-up**

   * not “we did ETL”
   * but “we found evidence football changed like X, with charts Y, and metric Z”

---

## Phase 12: “Correct-proof” acceptance criteria (so we know we’re done)

### Row volume targets

* `FactPlayerMatchStats` ≥ **50,000**
* `FactTeamMatchStats` ≈ `2 × matches`
* `FactMatch` consistent with scraped match list

### Integrity

* 0 orphan keys in facts
* stable reruns (idempotency)
* DQ thresholds met per edition (coverage displayed)

### Analytical success

* each of the 10 questions answered by at least 1 visualization + 1 supporting measure
* mining model outputs visible inside BI (not hidden in a notebook graveyard)
