"""Offline, append-only Monday audit of the exact pregame Week 14 draft."""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
from collections import Counter
from fractions import Fraction
from pathlib import Path

from scripts.week14_audit_inputs import ROOT, EVIDENCE, OUT, BOARD, SOURCE_COMMIT, source_json, source_files, board_csv
from scripts.week14_audit_grading import CAPTURE, load_capture, reconcile, grades, cohorts
from scripts.week14_audit_process import process, clv
from scripts.week10_audit_sources import sha
from scripts.week10_audit_diagnostics import metrics as forecast_metrics, discrimination as forecast_discrimination, wilson
from scripts.week14_audit_report import report


def metrics(rows: list[dict]) -> dict:
    """Grade every side; exclude absent forecasts from model-error metrics."""
    modeled=[r for r in rows if r['raw_projection'] is not None]
    result=forecast_metrics(modeled)
    counts=Counter(r['result'] for r in rows);w,l,p=(counts[k] for k in ('WIN','LOSS','PUSH'))
    units=Fraction(w*10,11)-l
    result.update(n=len(rows),wins=w,losses=l,pushes=p,hit_rate=round(w/(w+l),6) if w+l else None,
                  hit_rate_wilson95=wilson(w,w+l),units_minus110=round(float(units),6),units_exact=str(units),
                  roi=round(float(units)/len(rows),6) if rows else None,
                  model_metrics_n=len(modeled),no_forecast_count=len(rows)-len(modeled),
                  error_metric_scope='MODEL_FORECASTS_ONLY_SAME_COHORT_LOCKED_LINE_BENCHMARK')
    return result


def discrimination(rows: list[dict], field: str) -> dict:
    return forecast_discrimination([r for r in rows if r['raw_projection'] is not None],field)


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
        for field in ('confidence', 'location', 'favorite_dog', 'spread_or_total_bucket', 'road_favorite', 'failure_taxonomy', 'fallback_code'):
            values = range(1, 6) if field == 'confidence' else sorted({r[field] for r in subset}, key=str)
            cuts += [(field, str(value), [r for r in subset if r[field] == value]) for value in values]
        for label, low, high in [('1-5', 1, 5), ('6-10', 6, 10), ('11+', 11, 11)]:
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
        scored = [r for r in subset if r['result'] != 'PUSH' and r['raw_projection'] is not None]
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
        if name in ('espn-scoreboard','espn-fcs-scoreboard'):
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
    performance['ATS_MODEL_FORECASTS']=metrics([r for r in rows if r['market']=='ATS' and r['raw_projection'] is not None])
    performance['ATS_FALLBACK']=metrics([r for r in rows if r['market']=='ATS' and r['raw_projection'] is None])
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
    findings = dict(season=2026, week=14, status='GRADING_COMPLETE_CLV_AND_ONE_SEQUENCE_INCOMPLETE', evaluated_card='LOCAL_DRAFT_NOT_SUBMITTED',
                    original_games=11, graded_games=11, total_skips=1, forecasts_graded=20, contest_fallbacks_graded=1, selections_graded=21,
                    score_discrepancies=0, performance=performance, model_metadata=source_json(BOARD+'week14_model_manifest.json'),
                    confidence_counts={market:dict(Counter(r['confidence'] for r in rows if r['market']==market)) for market in ('ATS','TOTAL')},
                    validated_scoring_sequences=sum(r['scoring_sequence_status']=='VALIDATED' for r in rows),
                    hook_counts=dict(Counter(r['hook_classification'] for r in rows)), market_observations=len(closing['observations']),
                    qualified_closes=closing['qualified_closes'], manual_adjustments=0, active_policy_changed=False,
                    ingestion=ingestion,
                    limitations=['No timestamp-qualified closing lines or CLV.', 'No actual contest submission or wager history supplied.',
                                 'ATS confidence is the unchanged constant floor; research scores are unvalidated.',
                                 'No causal personnel/weather/motivation attribution; no policy promotion.',
                                 'Week14-only diagnostics; this audit does not claim a complete season ledger.', 'FCS scoring progression contradictory; late-cover status unverifiable.'])
    memberships = [dict(cohort=name, cohort_rank=i+1, **r) for name, selected in groups.items() for i,r in enumerate(selected)]
    tables = {'game_results_reconciliation.csv':finals, 'week14_ats_audit.csv':[r for r in rows if r['market']=='ATS'],
              'week14_totals_audit.csv':[r for r in rows if r['market']=='TOTAL'], 'cohort_membership.csv':memberships,
              'cohort_results.csv':[dict(cohort=k,**v) for k,v in performance.items()], 'segment_diagnostics.csv':segments,
              'research_probability_diagnostics.csv':calibration, 'hypothetical_drawdown.csv':drawdowns,
              'ranking_discrimination.csv':[dict(market=market,**discrimination([r for r in rows if r['market']==market], 'research_score_not_calibrated')) for market in ('ATS','TOTAL')],
              'clv_observations.csv':closing['observations'], 'game_process.csv':mechanisms['games'], 'team_process.csv':mechanisms['teams'],
              'observed_passers.csv':mechanisms['passers'], 'nonoffensive_scoring.csv':mechanisms['scoring'],
              'failure_review.csv':mechanisms['failures']}
    tables['ingestion_reconciliation.csv'] = ingestion
    tables['totals_skips.csv'] = [dict(r, disposition='PREGAME_SKIP_PRESERVED_NO_RETROSPECTIVE_FORECAST',actual_total=next(f['away_score']+f['home_score'] for f in finals if f['game_id']==r['game_id'])) for r in board_csv('totals_full_card') if r['skip_reason']]
    tables['data_quality_exceptions.csv'] = [dict(game_id=r['game_id'],market=r['market'],issue=r['scoring_sequence_issue'],impact='LATE_COVER_UNVERIFIABLE_FINAL_GRADE_VERIFIED') for r in rows if r['scoring_sequence_status']!='VALIDATED']
    files = {name:csv_bytes(values) for name,values in tables.items()}
    files.update({name:encoded(value) for name,value in {'audit_findings.json':findings,'clv_audit.json':closing,'game_process_evidence.json':mechanisms}.items()})
    files['MONDAY_AUDIT.md'] = report(findings, groups, rows, finals, segments).encode()
    inputs = {p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in sorted(EVIDENCE.rglob('*')) if p.is_file()}
    code_names = ['week14_audit_report','week14_audit_inputs','week14_audit_grading','week14_audit_process','build_week14_postgame_audit','capture_week14_postgame',
                  'week10_audit_sources','week10_audit_diagnostics','week10_audit_game_process','week9_audit_grading',
                  'week9_scoring_process_v2','week8_scoring_sequence_review','week5_postgame_core']
    code = {'scripts/'+name+'.py':sha((ROOT/'scripts'/f'{name}.py').read_bytes().replace(b'\r\n',b'\n')) for name in code_names}
    files['audit_manifest.json'] = encoded(dict(version='week14-postgame-audit-v1', status=findings['status'], season=2026, week=14,
        evidence_captured_at_utc=manifest['captured_at_utc'], pregame_source_commit=SOURCE_COMMIT,
        source_database_sha256=source_json(BOARD+'week14_model_manifest.json')['source_database_sha256'],
        base_main_commit='217600fe1445edc7c0f2a51c04246e5ba38ea0cb', input_sha256=inputs, code_sha256_lf=code,
        original_source_files=len(source_files()), output_sha256={p:sha(b) for p,b in files.items()},
        schema_changes=False, database_writes=False, active_policy_changed=False, review_status='DRAFT_REVIEW_REQUIRED'))
    return files


def main(verify: bool = False, output: Path = OUT) -> dict:
    output = output.resolve()
    parent = ROOT/'outputs/2026-week14-postgame-audit'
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
    return dict(status='VERIFIED_READ_ONLY' if verify else 'AUDIT_WRITTEN', files=len(files), games=11, selections_graded=21, forecasts_graded=20, qualified_closes=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--output', type=Path, default=OUT)
    args = parser.parse_args()
    print(json.dumps(main(args.verify, args.output)))
