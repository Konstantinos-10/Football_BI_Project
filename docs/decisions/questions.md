# Question → Grain → Fact → Metrics Mapping

This document maps each analytical question to its **required grain**, **required fact table**, and **required metrics**, so every question is directly supported by the data model.

---

## 1. Tempo trend
**Question:** Do actions per 90 rise by era and competition?

**Required grain:** Team per match  
**Required fact table:** `FactTeamMatchStats`  
**Required metrics:**
- **Actions per 90** *(proxy: passes + shots + tackles, normalized per 90)*

**Rationale:** Tempo is a team-level behavior observed at match level.

---

## 2. Possession dominance
**Question:** Has possession concentration increased (top teams vs field)?

**Required grain:** Team per match *(aggregated to team–edition)*  
**Required fact table:** `FactTeamMatchStats`  
**Required metrics:**
- **Average possession %**
- **Possession concentration** *(e.g., share of total possession held by top X teams vs rest)*

**Rationale:** Possession is defined per team per match; dominance emerges through aggregation.

---

## 3. Directness shift
**Question:** Has long-pass share dropped (or changed)?

**Required grain:** Team per match  
**Required fact table:** `FactTeamMatchStats`  
**Required metrics:**
- **Long-pass share** = Long Passes / Total Passes
- **Long-pass share trend** by era/competition

**Rationale:** Directness is a tactical team choice, best measured at team-match level.

---

## 4. Shot profile
**Question:** More shots or better shots? *(shots/90 vs xG/shot in modern era)*

**Required grain:** Team per match  
**Required fact table:** `FactTeamMatchStats`  
**Required metrics:**
- **Shots per 90**
- **xG per shot** *(modern era only)*

**Rationale:** Shot volume and quality are team outputs across a match.

---

## 5. Finishing efficiency
**Question:** Goals/xG trend (modern era)

**Required grain:** Team per match  
**Required fact table:** `FactTeamMatchStats`  
**Required metrics:**
- **Goals / xG** *(modern era only)*

**Rationale:** Finishing efficiency requires xG and is most meaningful at team-match level.

---

## 6. Defensive intensity
**Question:** Tackles + interceptions per 90 trend

**Required grain:** Team per match  
**Required fact table:** `FactTeamMatchStats`  
**Required metrics:**
- **Defensive actions per 90** = (Tackles + Interceptions) / (Minutes/90)

**Rationale:** Defensive intensity is a collective team behavior.

---

## 7. Discipline evolution
**Question:** Cards per match trend, fouls per 90

**Required grain:** Team per match  
**Required fact table:** `FactTeamMatchStats`  
**Required metrics:**
- **Cards per match**
- **Fouls per 90**

**Rationale:** Discipline is tracked and compared consistently at the team-match level.

---

## 8. Competitiveness
**Question:** Share of close games (|GD| ≤ 1) and goal difference distribution by era

**Required grain:** Match  
**Required fact table:** `FactMatch`  
**Required metrics:**
- **Goal difference (GD)** = HomeGoals − AwayGoals
- **Close game flag** = 1 if |GD| ≤ 1 else 0
- **Close game rate** = AVG(Close game flag)

**Rationale:** Competitiveness is a property of match outcomes, not individual teams or players.

---

## 9. Squad usage
**Question:** Are minutes more distributed (bench impact)? % minutes outside top 11

**Required grain:** Player per match  
**Required fact table:** `FactPlayerMatchStats`  
**Required metrics:**
- **Minutes played** (per player per match)
- **Minutes outside top 11 %**  
  - per match: (Total team minutes − minutes of top 11 by minutes) / Total team minutes  
  - then aggregate by edition/era

**Rationale:** Squad usage cannot be measured without player-level minutes.

---

## 10. Role evolution
**Question:** Position minutes share (DF/MF/FW) and contribution per 90 by position group

**Required grain:** Player per match  
**Required fact table:** `FactPlayerMatchStats`  
**Required metrics:**
- **Minutes share by position group** (DF/MF/FW)
- **Contributions per 90 by position group** *(e.g., shots/90, tackles/90, passes/90 depending on available fields)*

**Rationale:** Role evolution requires both minutes and positional context at player-match level.
