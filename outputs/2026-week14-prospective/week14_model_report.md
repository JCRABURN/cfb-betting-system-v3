# Week 14 model results — 2026

**11 contest picks; 10 ATS forecasts; 10 totals forecasts.** Statistics stop at Week 13. All 11 PDF team handicaps and totals are preserved.

Generated 2026-12-02T16:20:08.562441+00:00; execution code `3338514e4be034c1e61f5ec5bfc46032f231301d`.

**Confidence remains 1 for every ATS pick.** The existing policy has no calibrated per-game uncertainty. Its governed Top 5 uses deterministic tie-breaks, so it does not identify the five strongest forecasts. This run does not resolve that previously identified limitation. Research rankings are separate, unvalidated scores.

**Alabama A&M +1.5 is a mandatory contest fallback**, using the existing locked-line underdog rule. The FCS matchup has no point-in-time EPA package, ATS projection, or totals forecast. The research export retains a neutral fallback score of 0.5 for coverage; that is not an estimated win probability.

**Local draft.** No card was submitted or published. No sportsbook recommendation, offered price, expected value, or stake was generated. No injury, quarterback, weather, travel, coaching, or market adjustment was applied; raw and adjusted forecasts match.

## Complete 11-game card

Matchups below follow the PDF order. Margin means provider-designated home score minus away score. Neutral-site venues do not create a new adjustment in the unchanged baseline.

| # | PDF matchup | ATS pick | Model margin | ATS confidence | Total selection | Model total |
|---:|---|---|---:|---:|---|---:|
| 1 | Jacksonville State @ Liberty | Jacksonville State +13.5 | +12.04 | 1 | Under 51.5 | 50.10 |
| 2 | Louisiana Tech @ Georgia Southern | Georgia Southern -2.5 | +4.54 | 1 | Under 53.5 | 47.88 |
| 3 | San Diego State @ Boise State | San Diego State +16.5 | +12.54 | 1 | Under 57.5 | 53.73 |
| 4 | Texas Tech @ Utah | Utah -2.5 | +6.66 | 1 | Under 61.5 | 50.95 |
| 5 | North Dakota State @ New Mexico | North Dakota State +6.5 | +4.44 | 1 | Over 39.5 | 41.73 |
| 6 | Toledo @ Buffalo | Buffalo +7.5 | -4.26 | 1 | Under 49.5 | 46.58 |
| 7 | Wake Forest @ Miami (FL) | Wake Forest +3.5 | -0.44 | 1 | Under 58.5 | 57.70 |
| 8 | Alabama A&M @ Prairie View A&M | Alabama A&M +1.5 (fallback) | Unavailable | 1 | No forecast | Unavailable |
| 9 | Texas @ Georgia | Georgia -9.5 | +13.72 | 1 | Over 44.5 | 48.07 |
| 10 | North Texas @ UTSA | North Texas +7.5 | +1.77 | 1 | Under 54.5 | 53.72 |
| 11 | Indiana @ UCLA | UCLA +14.5 | +6.40 | 1 | Over 38.5 | 46.12 |

Indiana–UCLA is neutral-site. Both providers designate Indiana as home; the PDF lists UCLA as home. The mapping is recorded explicitly: Indiana −14.5 and UCLA +14.5 remain unchanged. Its displayed model margin is Indiana minus UCLA.

## ATS research Top 5

Within-market research ordering only; these are not calibrated betting recommendations.

| Research rank | Pick | Selected model edge |
|---:|---|---:|
| 1 | UCLA +14.5 | 8.10 |
| 2 | North Texas +7.5 | 5.73 |
| 3 | Georgia -9.5 | 4.22 |
| 4 | Utah -2.5 | 4.16 |
| 5 | San Diego State +16.5 | 3.96 |

## Totals research Top 5

| Research rank | Matchup | Selection | Model total |
|---:|---|---|---:|
| 1 | Texas Tech vs Utah | Under 61.5 | 50.95 |
| 2 | UCLA vs Indiana | Over 38.5 | 46.12 |
| 3 | Louisiana Tech vs Georgia Southern | Under 53.5 | 47.88 |
| 4 | San Diego State vs Boise State | Under 57.5 | 53.73 |
| 5 | Texas vs Georgia | Over 44.5 | 48.07 |

## Governed Top 5

Stored rank retained exactly; tie-break order only. These ranks are separate from Confidence 1–5 and the PDF chip instructions.

| Stored rank | Pick | Confidence |
|---:|---|---:|
| 1 | North Dakota State +6.5 | 1 |
| 2 | Utah -2.5 | 1 |
| 3 | San Diego State +16.5 | 1 |
| 4 | Georgia Southern -2.5 | 1 |
| 5 | Jacksonville State +13.5 | 1 |

## Verification and custody

11 canonical matches; no duplicates, unresolved teams, kickoff conflicts, or elapsed exclusions. All 10 ATS and totals forecasts replay numerically from the sealed pregame components. The FCS fallback is explicit and contains no fabricated projection. All five governed Top 5 positions are present.

Source and disposable database integrity checks passed. Every original database row was preserved, and the protected database hash is unchanged. No schema or model-policy change was made. Existing versioned migrations were applied only to the disposable copy.

See week14_model_manifest.json for model/policy versions, code SHA, data/line hashes and timestamps; week14_raw_model_components.json for replay inputs; week14_database_verification.json for row comparisons; week14_initial_seal_manifest.json for artifact checksums.

The first attempt stopped before locking or prediction because the legacy importer accepts only FBS batches. Its rejection receipt is retained in ../2026-week14-failed-attempt-v1. The successful run uses a tested Week 14 mixed-contest parser without altering the general FBS importer.
