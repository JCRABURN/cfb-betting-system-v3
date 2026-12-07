# Week 14 Monday audit — December 7, 2026

**ATS: 9–2. Totals: 6–4.** Every saved selection is graded: 11 contest sides and 10 totals. The ten actual ATS model forecasts went 9–1; the separate FCS fallback lost.

All 11 final scores agree across CFBD, ESPN summaries, and FBS/FCS scoreboards. This audits the sealed December 2 local draft, not a submitted SplashSports entry or actual wagers. Closing-line value remains unavailable, and the FCS scoring sequence has a documented contradiction.

| Frozen cohort | Picks | W | L | P | Illustrative units | Forecasts | Model MAE | Locked-line MAE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ATS_ALL | 11 | 9 | 2 | 0 | 6.18 | 10 | 5.66 | 8.00 |
| TOTAL_ALL | 10 | 6 | 4 | 0 | 1.45 | 10 | 11.62 | 12.00 |
| ATS_RESEARCH_TOP5 | 5 | 4 | 1 | 0 | 2.64 | 5 | 2.97 | 5.10 |
| ATS_RESEARCH_TOP10 | 10 | 9 | 1 | 0 | 7.18 | 10 | 5.66 | 8.00 |
| TOTAL_RESEARCH_TOP5 | 5 | 3 | 2 | 0 | 0.73 | 5 | 8.74 | 8.50 |
| TOTAL_RESEARCH_TOP10 | 10 | 6 | 4 | 0 | 1.45 | 10 | 11.62 | 12.00 |
| GOVERNED_ATS_TOP5 | 5 | 4 | 1 | 0 | 2.64 | 5 | 8.63 | 9.70 |
| LEGACY_MIXED_RESEARCH_TOP5 | 5 | 3 | 2 | 0 | 0.73 | 5 | 8.74 | 8.50 |
| ATS_MODEL_FORECASTS | 10 | 9 | 1 | 0 | 7.18 | 10 | 5.66 | 8.00 |
| ATS_FALLBACK | 1 | 0 | 1 | 0 | -1.00 | 0 |  |  |

Units illustrate one unit risked at −110 per pick (win +10/11, loss −1, push 0); they are not actual returns or evidence of profitability. Overlapping cohorts must not be added. Model-error metrics and their locked-line comparator use the same ten games with real forecasts; the fallback has no projection or error.

## Complete results

| PDF order | Matchup / provider orientation | Final away–home | ATS pick | ATS | Total pick | Total |
|---:|---|---|---|---|---|---|
| 1 | Jacksonville State vs Liberty | 20–17 | Jacksonville State +13.5 | WIN | Under 51.5 | WIN |
| 2 | Louisiana Tech vs Georgia Southern | 17–41 | Georgia Southern -2.5 | WIN | Under 53.5 | LOSS |
| 3 | San Diego State vs Boise State | 17–28 | San Diego State +16.5 | WIN | Under 57.5 | WIN |
| 4 | Texas Tech vs Utah | 33–34 | Utah -2.5 | LOSS | Under 61.5 | LOSS |
| 5 | North Dakota State vs New Mexico | 27–30 | North Dakota State +6.5 | WIN | Over 39.5 | WIN |
| 6 | Toledo vs Buffalo | 17–16 | Buffalo +7.5 | WIN | Under 49.5 | WIN |
| 7 | Wake Forest vs Miami | 34–31 | Wake Forest +3.5 | WIN | Under 58.5 | LOSS |
| 8 | Alabama A&M vs Prairie View A&M | 57–59 | Alabama A&M +1.5 (fallback) | LOSS | No forecast — pregame skip | NOT GRADED |
| 9 | Texas vs Georgia | 17–34 | Georgia -9.5 | WIN | Over 44.5 | WIN |
| 10 | North Texas vs UTSA | 38–39 | North Texas +7.5 | WIN | Under 54.5 | LOSS |
| 11 | UCLA vs Indiana | 21–31 | UCLA +14.5 | WIN | Over 38.5 | WIN |

Indiana–UCLA follows provider orientation (UCLA 21, Indiana 31). The PDF listed the reverse order; UCLA +14.5 and Indiana −14.5 are preserved. No line, pick, confidence, rank, or projection was rewritten.

## Top 5 and forecast diagnostics

### GOVERNED ATS TOP5: 4–1

| Pick | Locked line | Result | Saved confidence |
| --- | --- | --- | --- |
| North Dakota State | 6.5 | WIN | 1 |
| Utah | -2.5 | LOSS | 1 |
| San Diego State | 16.5 | WIN | 1 |
| Georgia Southern | -2.5 | WIN | 1 |
| Jacksonville State | 13.5 | WIN | 1 |

### ATS RESEARCH TOP5: 4–1

| Pick | Locked line | Result | Saved confidence |
| --- | --- | --- | --- |
| UCLA | 14.5 | WIN | 1 |
| North Texas | 7.5 | WIN | 1 |
| Georgia | -9.5 | WIN | 1 |
| Utah | -2.5 | LOSS | 1 |
| San Diego State | 16.5 | WIN | 1 |

### TOTAL RESEARCH TOP5: 3–2

| Pick | Locked line | Result | Saved confidence |
| --- | --- | --- | --- |
| under | 61.5 | LOSS | 4 |
| over | 38.5 | WIN | 3 |
| under | 53.5 | LOSS | 3 |
| under | 57.5 | WIN | 2 |
| over | 44.5 | WIN | 2 |

The governed ATS Top 5 went 4–1; the remaining six contest sides went 5–1. Research ATS Top 5 went 4–1; the remainder went 5–1. Totals research Top 5 went 3–2; the other five went 3–2.

Every ATS pick still has Confidence 1, so confidence monotonicity cannot be evaluated across levels. The governed list uses deterministic tie-breaks. Research scores remain unvalidated; the fallback’s archived neutral score is excluded from probability and forecast-error diagnostics.

ATS forecast MAE: 5.66 versus 8.00 for the locked-line benchmark; RMSE: 8.26 versus 9.91. Totals MAE: 11.62 versus 12.00; RMSE: 12.90 versus 13.30. The benchmark uses original contest lines, not closing prices.

Raw and adjusted results are identical because no manual adjustments were recorded. The audit does not assign causal credit or blame to injuries, quarterback availability, weather, motivation, or other factors without evidence.

## Scoring-path findings and gaps

- San Diego State +16.5: sequence-verified late cover at 2:38 in period 4; score 10-28 → 17-28. Javion Kinnard 1 Yd Run (Cooper DiLeva Kick).

Validated scoring sequences cover 20 of 21 graded selections. Hook counts: {'NOT_APPLICABLE': 20, 'LOSING_HOOK': 1}.

Alabama A&M +1.5 lost 57–59 in three overtimes, a losing half-point hook. Its ESPN sequence advances both teams on one scoring entry and repeats the score on the next; the final score is independently agreed, but no backdoor/late-cover label is assigned. CFBD combines overtime points in one line-score cell; the three-overtime count is corroborated by play periods and ESPN’s Final/3OT status.

Two UCLA–Indiana defensive fumble-return touchdowns are documented using matched play IDs, clocks, score changes, and descriptions across providers. One ESPN scoring event omits its type; another labels the play as a sack. Derived classifications retain the original evidence.

## Weekly segments

| Market | Dimension | Segment | N | W | L | P |
| --- | --- | --- | --- | --- | --- | --- |
| ATS | confidence | 1 | 11 | 9 | 2 | 0 |
| ATS | confidence | 2 | 0 | 0 | 0 | 0 |
| ATS | confidence | 3 | 0 | 0 | 0 | 0 |
| ATS | confidence | 4 | 0 | 0 | 0 | 0 |
| ATS | confidence | 5 | 0 | 0 | 0 | 0 |
| ATS | location | AWAY | 5 | 4 | 1 | 0 |
| ATS | location | HOME | 1 | 1 | 0 | 0 |
| ATS | location | NEUTRAL | 5 | 4 | 1 | 0 |
| ATS | favorite_dog | FAVORITE | 3 | 2 | 1 | 0 |
| ATS | favorite_dog | UNDERDOG | 8 | 7 | 1 | 0 |
| ATS | spread_or_total_bucket | 0-2.5 | 3 | 1 | 2 | 0 |
| ATS | spread_or_total_bucket | 14-20.5 | 2 | 2 | 0 | 0 |
| ATS | spread_or_total_bucket | 3-6.5 | 2 | 2 | 0 | 0 |
| ATS | spread_or_total_bucket | 7-13.5 | 4 | 4 | 0 | 0 |
| ATS | road_favorite | False | 11 | 9 | 2 | 0 |
| ATS | research_rank | 1-5 | 5 | 4 | 1 | 0 |
| ATS | research_rank | 6-10 | 5 | 5 | 0 | 0 |
| ATS | research_rank | 11+ | 1 | 0 | 1 | 0 |
| TOTAL | confidence | 1 | 3 | 1 | 2 | 0 |
| TOTAL | confidence | 2 | 4 | 4 | 0 | 0 |
| TOTAL | confidence | 3 | 2 | 1 | 1 | 0 |
| TOTAL | confidence | 4 | 1 | 0 | 1 | 0 |
| TOTAL | confidence | 5 | 0 | 0 | 0 | 0 |
| TOTAL | location | NOT_APPLICABLE | 10 | 6 | 4 | 0 |
| TOTAL | favorite_dog | NOT_APPLICABLE | 10 | 6 | 4 | 0 |
| TOTAL | spread_or_total_bucket | 50-59.5 | 5 | 2 | 3 | 0 |
| TOTAL | spread_or_total_bucket | 60-69.5 | 1 | 0 | 1 | 0 |
| TOTAL | spread_or_total_bucket | <50 | 4 | 4 | 0 | 0 |
| TOTAL | road_favorite | False | 10 | 6 | 4 | 0 |
| TOTAL | research_rank | 1-5 | 5 | 3 | 2 | 0 |
| TOTAL | research_rank | 6-10 | 5 | 3 | 2 | 0 |
| TOTAL | research_rank | 11+ | 0 | 0 | 0 | 0 |

## Closing evidence and custody

21 postgame book observations were retained. None establishes an actual pre-kickoff closing quote timestamp. Qualified closing lines, CLV, and key-number crossings remain null/unverifiable. CLV-positive versus CLV-negative results cannot be evaluated. Monday retrieval time is not quote time.

A single 11-game slate and overlapping cohorts do not establish a profitable edge or justify a policy change. Ledgers include descriptive failure classifications, postgame box/drive/advanced statistics, observed passers, and nonoffensive scoring. Causal claims remain unresolved.

Pregame source commit `a29787aac86528fead7a81e2f478189010beb9ac`: all 52 archived files and 43 sealed outputs verify by checksum. All 20 provider responses verify by raw and compressed checksums. Original model/policy versions, point-in-time cutoff, and raw/adjusted projections remain intact. The audit writes no database or forecast data.

Replay: `python -m scripts.build_week14_postgame_audit --verify`. The audit manifest records input, executed-module, and output hashes. `totals_skips.csv` preserves the FCS game’s missing-prediction disposition; no retrospective total was created.
