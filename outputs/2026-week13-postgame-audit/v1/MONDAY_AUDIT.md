# Week 13 Monday audit — November 30, 2026

**Grading is complete for the saved local draft: 67 ATS picks and 67 totals picks. Verified closing-line/CLV coverage remains incomplete.**

All 69 PDF games have final scores reconciled between CFBD, ESPN summaries and the ESPN scoreboard. The two November 24 games had no pregame forecasts and are excluded from performance. No submitted SplashSports card or actual wagers are represented by this audit.

| Frozen cohort | Picks | W | L | P | Hypothetical units | Model MAE | Locked-line MAE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ATS_ALL | 67 | 27 | 40 | 0 | -15.45 | 13.23 | 11.62 |
| TOTAL_ALL | 67 | 27 | 40 | 0 | -15.45 | 13.14 | 11.65 |
| ATS_RESEARCH_TOP5 | 5 | 2 | 3 | 0 | -1.18 | 25.64 | 16.10 |
| ATS_RESEARCH_TOP10 | 10 | 5 | 5 | 0 | -0.45 | 18.57 | 12.70 |
| TOTAL_RESEARCH_TOP5 | 5 | 2 | 3 | 0 | -1.18 | 19.21 | 10.50 |
| TOTAL_RESEARCH_TOP10 | 10 | 4 | 6 | 0 | -2.36 | 15.14 | 9.90 |
| GOVERNED_ATS_TOP5 | 5 | 1 | 4 | 0 | -3.09 | 11.66 | 6.30 |
| LEGACY_MIXED_RESEARCH_TOP5 | 5 | 2 | 3 | 0 | -1.18 | 19.21 | 10.50 |

Units assume one unit risked per selection at -110, with a win returning 10/11 units. These are illustrative returns, not actual wagers. Overlapping cohorts must not be added together. The legacy mixed Top 5 equals the totals research Top 5 this week.

## What the week shows

ATS finished 27–40 (40.30%), equivalent to -15.45 hypothetical units. Totals finished 27–40 (40.30%), or -15.45 units. ATS model MAE was 13.23 points versus 11.62 for the locked-line benchmark; totals MAE was 13.14 versus 11.65. Both models had higher MAE and RMSE than the locked-line benchmark. The benchmark uses the original contest line, never a substituted closing line.

Every ATS confidence label was 1. The governed Top 5 was a deterministic tie-break and went 1–4; the other 62 ATS picks went 26–36. Research ATS Top 5: 2–3 (remainder 25–37); totals Top 5: 2–3 (remainder 25–37). This audit does not promote either ranking.

No human numeric adjustment or reviewed contextual shortlist was recorded for this draft. Raw and adjusted grades are identical. Injury, quarterback, weather and motivation effects cannot be assigned causal credit or blame from final scores or box scores.

## Frozen Top 5 selections

### GOVERNED ATS TOP5

| Matchup | Pick | Locked line | Final away–home | Result |
| --- | --- | --- | --- | --- |
| Nebraska @ Iowa | Nebraska | 4.5 | 7–31 | LOSS |
| Buffalo @ Akron | Akron | 7.5 | 17–9 | LOSS |
| Mississippi State @ Ole Miss | Mississippi State | 19.5 | 17–41 | LOSS |
| Toledo @ Ohio | Ohio | 3.5 | 34–31 | WIN |
| TCU @ Texas Tech | TCU | 14.5 | 27–48 | LOSS |

### ATS RESEARCH TOP5

| Matchup | Pick | Locked line | Final away–home | Result |
| --- | --- | --- | --- | --- |
| USC @ UCLA | UCLA | 6.5 | 45–10 | LOSS |
| Georgia Tech @ Georgia | Georgia Tech | 35.5 | 0–63 | LOSS |
| Notre Dame @ Syracuse | Syracuse | 25.5 | 52–17 | LOSS |
| Boise State @ Colorado State | Colorado State | 21.5 | 49–28 | WIN |
| Navy @ Charlotte | Charlotte | 16.5 | 28–26 | WIN |

### TOTAL RESEARCH TOP5

| Matchup | Pick | Locked line | Final away–home | Result |
| --- | --- | --- | --- | --- |
| Kansas @ Oklahoma State | under | 65.5 | 47–49 | LOSS |
| Temple @ Memphis | under | 67.5 | 35–31 | WIN |
| West Virginia @ Utah | under | 68.5 | 28–52 | LOSS |
| Boise State @ Colorado State | under | 76.5 | 49–28 | LOSS |
| Tulsa @ UTSA | under | 58.5 | 22–28 | WIN |

## Weekly diagnostics

| Market | Dimension | Segment | N | W | L | P | Units |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ATS | confidence | 1 | 67 | 27 | 40 | 0 | -15.45 |
| ATS | confidence | 2 | 0 | 0 | 0 | 0 | 0.00 |
| ATS | confidence | 3 | 0 | 0 | 0 | 0 | 0.00 |
| ATS | confidence | 4 | 0 | 0 | 0 | 0 | 0.00 |
| ATS | confidence | 5 | 0 | 0 | 0 | 0 | 0.00 |
| ATS | location | AWAY | 32 | 9 | 23 | 0 | -14.82 |
| ATS | location | HOME | 35 | 18 | 17 | 0 | -0.64 |
| ATS | favorite_dog | FAVORITE | 12 | 7 | 5 | 0 | 1.36 |
| ATS | favorite_dog | UNDERDOG | 55 | 20 | 35 | 0 | -16.82 |
| ATS | spread_or_total_bucket | 0-2.5 | 10 | 2 | 8 | 0 | -6.18 |
| ATS | spread_or_total_bucket | 14-20.5 | 11 | 4 | 7 | 0 | -3.36 |
| ATS | spread_or_total_bucket | 21+ | 6 | 1 | 5 | 0 | -4.09 |
| ATS | spread_or_total_bucket | 3-6.5 | 28 | 13 | 15 | 0 | -3.18 |
| ATS | spread_or_total_bucket | 7-13.5 | 12 | 7 | 5 | 0 | 1.36 |
| ATS | road_favorite | False | 66 | 27 | 39 | 0 | -14.45 |
| ATS | road_favorite | True | 1 | 0 | 1 | 0 | -1.00 |
| ATS | research_rank | 1-5 | 5 | 2 | 3 | 0 | -1.18 |
| ATS | research_rank | 6-10 | 5 | 3 | 2 | 0 | 0.73 |
| ATS | research_rank | 11+ | 57 | 22 | 35 | 0 | -15.00 |
| TOTAL | confidence | 1 | 24 | 10 | 14 | 0 | -4.91 |
| TOTAL | confidence | 2 | 17 | 7 | 10 | 0 | -3.64 |
| TOTAL | confidence | 3 | 22 | 9 | 13 | 0 | -4.82 |
| TOTAL | confidence | 4 | 3 | 1 | 2 | 0 | -1.09 |
| TOTAL | confidence | 5 | 1 | 0 | 1 | 0 | -1.00 |
| TOTAL | location | NOT_APPLICABLE | 67 | 27 | 40 | 0 | -15.45 |
| TOTAL | favorite_dog | NOT_APPLICABLE | 67 | 27 | 40 | 0 | -15.45 |
| TOTAL | spread_or_total_bucket | 50-59.5 | 33 | 13 | 20 | 0 | -8.18 |
| TOTAL | spread_or_total_bucket | 60-69.5 | 4 | 1 | 3 | 0 | -2.09 |
| TOTAL | spread_or_total_bucket | 70+ | 1 | 0 | 1 | 0 | -1.00 |
| TOTAL | spread_or_total_bucket | <50 | 29 | 13 | 16 | 0 | -4.18 |
| TOTAL | road_favorite | False | 67 | 27 | 40 | 0 | -15.45 |
| TOTAL | research_rank | 1-5 | 5 | 2 | 3 | 0 | -1.18 |
| TOTAL | research_rank | 6-10 | 5 | 2 | 3 | 0 | -1.18 |
| TOTAL | research_rank | 11+ | 57 | 23 | 34 | 0 | -13.09 |

All 134 graded scoring sequences reconcile to the final score. Nine selections finished on the decisive half-point: two winning hooks and seven losing hooks. The saved scoring-sequence definition identifies late covers in Kansas–Oklahoma State (sixth overtime) and Louisiana–Georgia State (0:19 in the fourth quarter). The repository definition includes overtime; these labels use play sequences, not final-score inference.

## Closing lines and limitations

The capture contains 138 book observations but no actual quote timestamps. All qualified closing lines, CLV values and key-number crossings remain null/unverifiable; no positive-versus-negative CLV comparison can be made. Retrieval on Monday is not evidence of a pre-kickoff close.

The report includes calibration diagnostics for unvalidated research scores; those scores are not established cover probabilities. A single week, repeated teams and overlapping cohorts do not support profitability or a model-policy change. Postgame game-process statistics are descriptive only and are kept separate from all pregame inputs.

The full ledgers retain final scores, locked lines, confidence, original ranks, Top 5 membership, model error, hook status, late-score evidence and descriptive failure categories. Causal attribution remains unresolved. No confidence, forecast, selection policy or historical card was changed.

## Source custody and replay

Pregame source commit: `9ccb0eeb9238176312b987098bc220451101e000`. Exact execution SHA, model versions, feature schema, policies and data-snapshot hashes are retained in `audit_findings.json` and the original source archive.

All 48 archived source files and 40 original sealed outputs pass SHA256 verification. All 77 provider responses pass compressed and raw checksum checks. Predictions and component sealing precede kickoff for every graded game. `audit_manifest.json` records input, executed-module and output hashes. The audit performs no database writes.

Replay: `python -m scripts.build_week13_postgame_audit --verify`.

Provider evidence is stored in `outputs/2026-week13-postgame-evidence/20261130-v1`; each final-score row includes the exact source URLs, capture timestamps and response hashes.
