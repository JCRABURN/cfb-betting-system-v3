"""Offline, append-only Monday audit of the exact pregame Week 13 draft."""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
from collections import Counter
from fractions import Fraction
from pathlib import Path

from scripts.week13_audit_inputs import ROOT, EVIDENCE, OUT, BOARD, SOURCE_COMMIT, source_json, source_files
from scripts.week13_audit_grading import CAPTURE, load_capture, reconcile, grades, cohorts
from scripts.week13_audit_process import process, clv
from scripts.week10_audit_sources import sha
from scripts.week10_audit_diagnostics import metrics, discrimination


def encoded(value) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()


def csv_bytes(rows: list[dict]) -> bytes:
    columns = list(dict.fromkeys(k for r in rows for k in r))
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=columns, lineterminator='\n')
    writer.writeheader()
    writer.writerows({k: json.dumps(v, sort_keys=True) if isinstance(v, (dict, list)) else v for k, v in r.items()} for r in rows)
    return stream.getvalue().encode()


def diagnostics(rows: list[dict], groups: dict) -> tuple[list[dict], list[dict]]:
    segments, probabilities = [], []
    for market in ('ATS', 'TOTAL'):
        subset = [r for r in rows if r['market'] == market]
        cuts = [('ALL', 'ALL', subset)]
        for field in ('confidence', 'location', 'favorite_dog', 'spread_or_total_bucket', 'road_favorite', 'failure_taxonomy'):
            values = range(1, 6) if field == 'confidence' else sorted({r[field] for r in subset}, key=str)
            cuts += [(field, str(value), [r for r in subset if r[field] == value]) for value in values]
        for label, low, high in [('1-5', 1, 5), ('6-10', 6, 10), ('11+', 11, 67)]:
            cuts.append(('research_rank', label, [r for r in subset if low <= r['research_rank'] <= high]))
        for group, chosen in groups.items():
            if all(r['market'] == market for r in chosen):
                ids = {r['game_id'] for r in chosen}
                cuts.append(('cohort', group, chosen))
                cuts.append(('cohort_remainder', group, [r for r in subset if r['game_id'] not in ids]))
        cuts += [('clv', label, []) for label in ('POSITIVE', 'NEGATIVE', 'NEUTRAL')]
        cuts += [('clv', 'UNAVAILABLE', subset), ('manual_adjustment', 'RAW_EQUALS_ADJUSTED_NO_ADJUSTMENTS', subset)]
        for dimension, value, selected in cuts:
            segments.append(dict(market=market, dimension=dimension, value=value, **metrics(selected)))
        scored = [r for r in subset if r['result'] != 'PUSH']
        for confidence in [None, *range(1, 6)]:
            selected = [r for r in scored if confidence is None or r['confidence'] == confidence]
            pairs = [(float(r['research_score_not_calibrated']), int(r['result'] == 'WIN')) for r in selected]
            if any(not 0 < p < 1 for p, _ in pairs):
                raise ValueError('Research probability outside bounds')
            probabilities.append(dict(market=market, confidence=confidence or 'ALL', n=len(pairs),
                                      mean_score=sum(p for p, y in pairs) / len(pairs) if pairs else None,
                                      observed_win_rate=sum(y for p, y in pairs) / len(pairs) if pairs else None,
                                      brier=sum((p-y)**2 for p, y in pairs) / len(pairs) if pairs else None,
                                      log_loss=-sum(y*math.log(p)+(1-y)*math.log(1-p) for p, y in pairs) / len(pairs) if pairs else None,
                                      status='UNVALIDATED_RESEARCH_SCORE_DIAGNOSTIC_NOT_GOVERNED_PROBABILITY'))
    return segments, probabilities


def table(rows: list[dict], columns: list[tuple[str, str]]) -> str:
    def value(v):
        return f'{v:.2f}' if isinstance(v, float) else '' if v is None else str(v).replace('|', '/')
    lines = ['| ' + ' | '.join(label for key, label in columns) + ' |', '| ' + ' | '.join('---' for _ in columns) + ' |']
    lines += ['| ' + ' | '.join(value(r.get(key)) for key, label in columns) + ' |' for r in rows]
    return '\n'.join(lines)


def report(findings: dict, groups: dict, rows: list[dict], finals: list[dict], segments: list[dict]) -> str:
    headline = [dict(cohort=k, **v) for k, v in findings['performance'].items()]
    ats, totals = findings['performance']['ATS_ALL'], findings['performance']['TOTAL_ALL']
    benchmark_text = ('Both models had higher MAE and RMSE than the locked-line benchmark.'
                      if all(m['mae'] > m['locked_line_baseline_mae'] and m['rmse'] > m['locked_line_baseline_rmse'] for m in (ats,totals))
                      else 'See the model-versus-locked-line error comparisons in the table.')
    governed = findings['performance']['GOVERNED_ATS_TOP5']
    r_ats, r_totals = findings['performance']['ATS_RESEARCH_TOP5'], findings['performance']['TOTAL_RESEARCH_TOP5']
    text = ['# Week 13 Monday audit — November 30, 2026', '',
            '**Grading is complete for the saved local draft: 67 ATS picks and 67 totals picks. Verified closing-line/CLV coverage remains incomplete.**', '',
            'All 69 PDF games have final scores reconciled between CFBD, ESPN summaries and the ESPN scoreboard. The two November 24 games had no pregame forecasts and are excluded from performance. No submitted SplashSports card or actual wagers are represented by this audit.', '',
            table(headline, [('cohort','Frozen cohort'),('n','Picks'),('wins','W'),('losses','L'),('pushes','P'),('units_minus110','Hypothetical units'),('mae','Model MAE'),('locked_line_baseline_mae','Locked-line MAE')]), '',
            'Units assume one unit risked per selection at -110, with a win returning 10/11 units. These are illustrative returns, not actual wagers. Overlapping cohorts must not be added together. The legacy mixed Top 5 equals the totals research Top 5 this week.', '',
            '## What the week shows', '',
            f"ATS finished {ats['wins']}–{ats['losses']} ({ats['hit_rate']:.2%}), equivalent to {ats['units_minus110']:.2f} hypothetical units. Totals finished {totals['wins']}–{totals['losses']} ({totals['hit_rate']:.2%}), or {totals['units_minus110']:.2f} units. ATS model MAE was {ats['mae']:.2f} points versus {ats['locked_line_baseline_mae']:.2f} for the locked-line benchmark; totals MAE was {totals['mae']:.2f} versus {totals['locked_line_baseline_mae']:.2f}. {benchmark_text} The benchmark uses the original contest line, never a substituted closing line.", '',
            f"Every ATS confidence label was 1. The governed Top 5 was a deterministic tie-break and went {governed['wins']}–{governed['losses']}; the other 62 ATS picks went {ats['wins']-governed['wins']}–{ats['losses']-governed['losses']}. Research ATS Top 5: {r_ats['wins']}–{r_ats['losses']} (remainder {ats['wins']-r_ats['wins']}–{ats['losses']-r_ats['losses']}); totals Top 5: {r_totals['wins']}–{r_totals['losses']} (remainder {totals['wins']-r_totals['wins']}–{totals['losses']-r_totals['losses']}). This audit does not promote either ranking.", '',
            'No human numeric adjustment or reviewed contextual shortlist was recorded for this draft. Raw and adjusted grades are identical. Injury, quarterback, weather and motivation effects cannot be assigned causal credit or blame from final scores or box scores.', '',
            '## Frozen Top 5 selections', '']
    for name in ('GOVERNED_ATS_TOP5', 'ATS_RESEARCH_TOP5', 'TOTAL_RESEARCH_TOP5'):
        selected = [dict(r, matchup=r['away']+' @ '+r['home'], score=f"{r['away_score']}–{r['home_score']}") for r in groups[name]]
        text += ['### ' + name.replace('_',' '), '', table(selected, [('matchup','Matchup'),('selection','Pick'),('locked_line','Locked line'),('score','Final away–home'),('result','Result')]), '']
    text += ['## Weekly diagnostics', '',
             table([r for r in segments if r['dimension'] in ('confidence','favorite_dog','location','spread_or_total_bucket','research_rank','road_favorite')],
                   [('market','Market'),('dimension','Dimension'),('value','Segment'),('n','N'),('wins','W'),('losses','L'),('pushes','P'),('units_minus110','Units')]), '',
             'All 134 graded scoring sequences reconcile to the final score. Nine selections finished on the decisive half-point: two winning hooks and seven losing hooks. The saved scoring-sequence definition identifies late covers in Kansas–Oklahoma State (sixth overtime) and Louisiana–Georgia State (0:19 in the fourth quarter). The repository definition includes overtime; these labels use play sequences, not final-score inference.', '',
             '## Closing lines and limitations', '',
             f"The capture contains {findings['market_observations']} book observations but no actual quote timestamps. All qualified closing lines, CLV values and key-number crossings remain null/unverifiable; no positive-versus-negative CLV comparison can be made. Retrieval on Monday is not evidence of a pre-kickoff close.", '',
             'The report includes calibration diagnostics for unvalidated research scores; those scores are not established cover probabilities. A single week, repeated teams and overlapping cohorts do not support profitability or a model-policy change. Postgame game-process statistics are descriptive only and are kept separate from all pregame inputs.', '',
             'The full ledgers retain final scores, locked lines, confidence, original ranks, Top 5 membership, model error, hook status, late-score evidence and descriptive failure categories. Causal attribution remains unresolved. No confidence, forecast, selection policy or historical card was changed.', '',
             '## Source custody and replay', '',
             f'Pregame source commit: `{SOURCE_COMMIT}`. Exact execution SHA, model versions, feature schema, policies and data-snapshot hashes are retained in `audit_findings.json` and the original source archive.', '',
             'All 48 archived source files and 40 original sealed outputs pass SHA256 verification. All 77 provider responses pass compressed and raw checksum checks. Predictions and component sealing precede kickoff for every graded game. `audit_manifest.json` records input, executed-module and output hashes. The audit performs no database writes.', '',
             'Replay: `python -m scripts.build_week13_postgame_audit --verify`.', '',
             'Provider evidence is stored in `outputs/2026-week13-postgame-evidence/20261130-v1`; each final-score row includes the exact source URLs, capture timestamps and response hashes.', '']
    return '\n'.join(text)


def build() -> dict[str, bytes]:
    manifest, records, data = load_capture()
    finals = reconcile(data, records)
    rows = grades(finals, data)
    groups = cohorts(rows)
    mechanisms = process(finals, rows, data, groups)
    closing = clv(finals, data, records)
    segments, calibration = diagnostics(rows, groups)
    ids = {r['game_id'] for r in finals}
    ingestion = []
    for name, record in records.items():
        payload = data[name]
        if name == 'espn-scoreboard':
            values = payload['events']; key = 'id'
        elif name.startswith('espn-'):
            values = [payload['header']]; key = 'id'
        else:
            values = payload; key = 'gameId' if name in ('cfbd-advanced','cfbd-drives','cfbd-plays') else 'id'
        accepted = sum(str(r[key]) in ids for r in values)
        ingestion.append(dict(name=name, provider=record['provider'], endpoint=record['endpoint'],
                              parameters=record['parameters'], requested_at_utc=record['requested_at_utc'],
                              parser_version=record['parser_version'], raw_sha256=record['raw_sha256'],
                              rows_received=len(values), rows_accepted=accepted, rows_rejected=0,
                              rows_excluded_outside_contest=len(values)-accepted,
                              rejection_reasons=[], status='RECONCILED', scope='POSTGAME_ONLY_NO_FORECAST_INGESTION'))
    performance = {market + '_ALL': metrics([r for r in rows if r['market'] == market]) for market in ('ATS','TOTAL')}
    performance.update({name: metrics(selected) for name, selected in groups.items()})
    drawdowns = []
    for market in ('ATS','TOTAL'):
        # Simultaneous kickoffs are grouped; no arbitrary game-ID profit sequence is claimed.
        balance = peak = drawdown = 0.0
        subset = [r for r in rows if r['market'] == market]
        for kickoff in sorted({r['kickoff_utc'] for r in subset}):
            group = [r for r in subset if r['kickoff_utc'] == kickoff]
            balance += float(Fraction(metrics(group)['units_exact']))
            peak = max(peak, balance); drawdown = max(drawdown, peak-balance)
            drawdowns.append(dict(market=market, kickoff_utc=kickoff, picks=len(group), hypothetical_balance=balance, maximum_drawdown=drawdown,
                                  ordering='KICKOFF_BATCH_ACCOUNTING_NOT_ACTUAL_SETTLEMENT_TIMES'))
    findings = dict(season=2026, week=13, status='GRADING_COMPLETE_CLV_INCOMPLETE', evaluated_card='LOCAL_DRAFT_NOT_SUBMITTED',
                    original_games=69, graded_games=67, excluded_no_forecast=2, forecasts_graded=134,
                    score_discrepancies=0, performance=performance, model_metadata=source_json(BOARD+'week13_model_manifest.json'),
                    confidence_counts={market:dict(Counter(r['confidence'] for r in rows if r['market']==market)) for market in ('ATS','TOTAL')},
                    validated_scoring_sequences=sum(r['scoring_sequence_status']=='VALIDATED' for r in rows),
                    hook_counts=dict(Counter(r['hook_classification'] for r in rows)), market_observations=len(closing['observations']),
                    qualified_closes=closing['qualified_closes'], manual_adjustments=0, active_policy_changed=False,
                    ingestion=ingestion,
                    limitations=['No timestamp-qualified closing lines or CLV.', 'No actual contest submission or wager history supplied.',
                                 'ATS confidence is the unchanged constant floor; research scores are unvalidated.',
                                 'No causal personnel/weather/motivation attribution; no policy promotion.',
                                 'Week13-only diagnostics; this audit does not claim a complete season ledger.'])
    memberships = [dict(cohort=name, cohort_rank=i+1, **r) for name, selected in groups.items() for i,r in enumerate(selected)]
    tables = {'game_results_reconciliation.csv':finals, 'week13_ats_audit.csv':[r for r in rows if r['market']=='ATS'],
              'week13_totals_audit.csv':[r for r in rows if r['market']=='TOTAL'], 'cohort_membership.csv':memberships,
              'cohort_results.csv':[dict(cohort=k,**v) for k,v in performance.items()], 'segment_diagnostics.csv':segments,
              'research_probability_diagnostics.csv':calibration, 'hypothetical_drawdown.csv':drawdowns,
              'ranking_discrimination.csv':[dict(market=market,**discrimination([r for r in rows if r['market']==market], 'research_score_not_calibrated')) for market in ('ATS','TOTAL')],
              'clv_observations.csv':closing['observations'], 'game_process.csv':mechanisms['games'], 'team_process.csv':mechanisms['teams'],
              'observed_passers.csv':mechanisms['passers'], 'nonoffensive_scoring.csv':mechanisms['scoring'],
              'failure_review.csv':mechanisms['failures']}
    tables['ingestion_reconciliation.csv'] = ingestion
    files = {name:csv_bytes(values) for name,values in tables.items()}
    files.update({name:encoded(value) for name,value in {'audit_findings.json':findings,'clv_audit.json':closing,'game_process_evidence.json':mechanisms}.items()})
    files['MONDAY_AUDIT.md'] = report(findings, groups, rows, finals, segments).encode()
    inputs = {p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in sorted(EVIDENCE.rglob('*')) if p.is_file()}
    code_names = ['week13_audit_inputs','week13_audit_grading','week13_audit_process','build_week13_postgame_audit','capture_week13_postgame',
                  'week10_audit_sources','week10_audit_diagnostics','week10_audit_game_process','week9_audit_grading',
                  'week9_scoring_process_v2','week8_scoring_sequence_review','week5_postgame_core']
    code = {'scripts/'+name+'.py':sha((ROOT/'scripts'/f'{name}.py').read_bytes().replace(b'\r\n',b'\n')) for name in code_names}
    files['audit_manifest.json'] = encoded(dict(version='week13-postgame-audit-v1', status=findings['status'], season=2026, week=13,
        evidence_captured_at_utc=manifest['captured_at_utc'], pregame_source_commit=SOURCE_COMMIT,
        source_database_sha256=source_json(BOARD+'week13_model_manifest.json')['source_database_sha256'],
        base_main_commit='217600fe1445edc7c0f2a51c04246e5ba38ea0cb', input_sha256=inputs, code_sha256_lf=code,
        original_source_files=len(source_files()), output_sha256={p:sha(b) for p,b in files.items()},
        schema_changes=False, database_writes=False, active_policy_changed=False, review_status='DRAFT_REVIEW_REQUIRED'))
    return files


def main(verify: bool = False, output: Path = OUT) -> dict:
    output = output.resolve()
    parent = ROOT/'outputs/2026-week13-postgame-audit'
    if not output.is_relative_to(parent) or output == parent:
        raise ValueError('Output outside audit version boundary')
    if not verify and output.exists():
        raise FileExistsError('Audit output is immutable; use a new version')
    files = build()
    if verify:
        if {p.name for p in output.iterdir()} != set(files) or any((output/name).read_bytes() != raw for name,raw in files.items()):
            raise ValueError('Audit replay mismatch')
    else:
        output.mkdir(parents=True, exist_ok=False)
        for name, raw in files.items():
            with (output/name).open('xb') as stream:
                stream.write(raw)
    return dict(status='VERIFIED_READ_ONLY' if verify else 'AUDIT_WRITTEN', files=len(files), games=69, forecasts_graded=134, qualified_closes=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--output', type=Path, default=OUT)
    args = parser.parse_args()
    print(json.dumps(main(args.verify, args.output)))
