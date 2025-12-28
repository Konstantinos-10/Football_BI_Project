# Grain Design & Fact Table Strategy

This document defines the **analytical grain** of the project and explains the rationale behind each fact table. Establishing and locking the grain is a critical design decision, as it determines how data can be aggregated, joined, and analyzed throughout the BI pipeline.

Once defined, the grain is treated as **non-negotiable** and is not altered during later phases of the project.

---

## Why Grain Design Matters

In Business Intelligence, the *grain* specifies **what a single row in a fact table represents**.

Incorrect or ambiguous grain leads to:
- double counting
- invalid aggregations
- misleading KPIs
- dashboards that “look right” but answer the wrong question

For this project, grain design is driven by the narrative:

> *“How has football changed over the years in terms of tempo, style, efficiency, defense, and squad usage?”*

Answering this question requires analysis at **multiple levels of observation**, which cannot be satisfied by a single fact table.

---

## Overview of Fact Tables and Grains

The project uses **three core fact tables**, each with a clearly defined and documented grain:

| Fact Table | Grain | Purpose |
|-----------|------|---------|
| FactMatch | 1 row per match | Match-level outcomes and competitiveness |
| FactTeamMatchStats | 1 row per team per match | Team performance and tactical behavior |
| FactPlayerMatchStats | 1 row per player per match | Squad usage, roles, and player contribution |

These grains are complementary and together support all analytical questions defined in the narrative.

---

## FactMatch

### Grain Definition
**One row represents one match.**

Each record corresponds to a single completed football match, regardless of competition type (international or club).

### What This Grain Captures
- Match outcome (scoreline, goal difference)
- Match context (date, competition, edition, stage)
- Structural properties of the match itself

### Why This Grain Is Required
Certain analytical questions describe properties of the **match as a whole**, not of individual teams or players. For example:
- competitiveness
- frequency of close games
- goal difference distributions

These cannot be reliably derived from team-level or player-level tables without risking duplication.

### Example Metrics Supported
- Goal difference
- Close game indicator (|GD| ≤ 1)
- Match counts by era and competition

### Alternatives Considered and Rejected
- **Team–match grain only:** rejected because it duplicates match-level properties across two rows per match.
- **Aggregated season-level grain:** rejected because it hides match-level variability and distributional properties.

---

## FactTeamMatchStats

### Grain Definition
**One row represents one team in one match.**

Each match therefore produces exactly **two rows** in this table.

### What This Grain Captures
- Team-level performance within a specific match
- Tactical and behavioral indicators
- Discipline and defensive intensity

### Why This Grain Is Required
Most football performance metrics are naturally defined at the **team–match level**, such as:
- possession
- shots
- passes
- fouls
- defensive actions

This grain enables:
- fair comparison across matches
- normalization per 90 minutes
- aggregation to team, season, or era level without loss of meaning

### Example Metrics Supported
- Possession %
- Shots per 90
- Pass volume and directness proxies
- Cards per match
- Defensive actions per 90

### Alternatives Considered and Rejected
- **Match-only grain:** rejected because it cannot distinguish team behaviors within the same match.
- **Team–season grain:** rejected because it removes match-to-match variability and prevents accurate per-90 normalization.

---

## FactPlayerMatchStats

### Grain Definition
**One row represents one player in one match.**

This is the **lowest-level grain** in the project and the primary driver of data volume.

### What This Grain Captures
- Player participation
- Minutes played
- Position context
- Individual contributions within a match

### Why This Grain Is Required
Several core narrative questions cannot be answered without player-level data, including:
- squad usage and rotation
- bench impact
- role and position evolution
- distribution of minutes across players

Team-level aggregates cannot capture these dynamics accurately.

### Example Metrics Supported
- Minutes played
- Minutes share by position group (DF/MF/FW)
- Contributions per 90 by position
- % of minutes outside the starting XI

### Alternatives Considered and Rejected
- **Player–season grain:** rejected because it hides substitution patterns and match-level squad usage.
- **Event-level grain:** rejected due to unnecessary complexity and tooling risk, given that player-match logs sufficiently support the narrative.

---

## Relationship Between Grains

The three fact tables form a **hierarchical but non-redundant structure**:

- FactMatch provides match context and outcomes
- FactTeamMatchStats explains *how* teams performed within those matches
- FactPlayerMatchStats explains *who* played, *how much*, and *in what role*

Each table answers questions that the others cannot, and no table attempts to replicate another’s grain.

---

## Impact of Club Football Inclusion

The inclusion of **Big 5 European Leagues Combined** data does not alter the grain strategy.

Club football data:
- naturally conforms to all three defined grains
- significantly increases row counts
- improves temporal continuity for trend analysis

The same grain definitions apply consistently across:
- international tournaments
- domestic league competitions

This consistency enables unified modeling, slicing, and visualization across competition types.

---

## Grain Lock Statement

The grains defined in this document are **final and locked**.

All subsequent phases of the project — including:
- data acquisition
- staging
- ETL
- data warehouse design
- OLAP modeling
- Power BI reporting
- data mining

must conform strictly to these grain definitions.

Any metric or dataset that cannot be aligned to one of the defined grains is excluded from the project.

---

## Summary

The grain design ensures that:
- each analytical question is supported at the correct level
- aggregations are mathematically valid
- the star schema remains clean and scalable
- the BI outputs are defensible and reproducible

This design forms the structural backbone of the project.
