"""Verify the sealed Week 14 outputs offline and render the readable full board."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path

from models import baseline_epa
from scripts import prepare_week14_source as source

OUT = source.ROOT / 'outputs/2026-week14-prospective'


def load(name: str):
    return json.loads((OUT / name).read_bytes())


def read_csv(name: str) -> list[dict]:
    with (OUT / name).open(newline='', encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verify() -> dict:
    source.main(True)
    card = load('week14_card_manifest.json')
    model = load('week14_model_manifest.json')
    lock = load('week14_locked_line_snapshot.json')
    raw = load('week14_raw_model_components.json')
    ats = read_csv('week14_ats_full_card.csv')
    totals = read_csv('week14_totals_full_card.csv')
    require(len(lock['lines']) == len(ats) == len(totals) == len(raw['games']) == 11, 'forecast coverage')
    require(len(lock['excluded']) == 0 and all(r['status'] == 'ELAPSED_NO_PROSPECTIVE_FORECAST' for r in lock['excluded']), 'elapsed games')
    ids = {int(r['game_id']) for r in lock['lines']}
    require(len(ids) == 11 and not ids.intersection(r['game_id'] for r in lock['excluded']), 'duplicate or elapsed prediction')
    for rows in (ats, totals, raw['games']):
        require({int(r['game_id']) for r in rows} == ids, 'market game coverage')
    require(card['ats_report']['fallback_pick_count'] == 1, 'unexpected fallback')
    require(all(r['confidence'] == '1' and r['fallback_code'] in ('','locked_line_underdog') for r in ats), 'governed confidence or fallback changed')
    top = [r for r in ats if r['top_five'] == 'True']
    require(len(top) == 5 and {int(r['rank']) for r in top} == set(range(1, 6)), 'Top 5 coverage')
    require(raw['status'] == 'PREGAME_COMPONENT_REPLAY_VERIFIED', 'component replay missing')
    require(raw['code_commit_sha'] == model['code_commit_sha'], 'model identity changed')
    require(hashlib.sha256((OUT/'week14_raw_model_components.json').read_bytes()).hexdigest() == card['raw_model_components_sha256'], 'component hash')
    require(lock['locked_line_snapshot_sha256'] == model['locked_line_snapshot_sha256'] == card['ats_card']['locked_line_snapshot_sha256'], 'locked-line hash')
    original = source.parse_pages(json.loads((source.SOURCE/'extracted-pages.json').read_bytes()))
    by_source = {r['source_row']: r for r in original}
    by_ats = {int(r['game_id']): r for r in ats}
    by_total = {int(r['game_id']): r for r in totals}
    by_lock = {r['game_id']: r for r in lock['lines']}
    for row in lock['lines'] + lock['excluded']:
        r = by_source[row['source_row']]
        require(all(row[k] == r[k] for k in ('raw_away', 'raw_home', 'home_spread', 'locked_total', 'source_kickoff_utc')), 'PDF line changed')
    require({int(r['game_id']) for r in ats if r['fallback_code']} == {401872642}, 'unexpected fallback game')
    require(raw['ats_model']['training_seasons'] == list(range(2019, 2026)), 'ATS training cutoff')
    for game in raw['games']:
        gid = game['game_id']; a = by_ats[gid]; t = by_total[gid]; line = by_lock[gid]
        require(float(a['locked_home_spread']) == line['provider_home_spread'], 'ATS spread changed')
        require(float(t['locked_total']) == line['locked_total'], 'total line changed')
        expected_provider_spread = -line['home_spread'] if line['orientation'].startswith('REVERSED') else line['home_spread']
        require(line['provider_home_spread'] == expected_provider_spread, 'source orientation changed')
        require(float(a['pick_spread']) == (line['provider_home_spread'] if a['selected_side']=='home' else -line['provider_home_spread']), 'selected spread sign')
        kickoff = datetime.fromisoformat(game['kickoff_utc'])
        require(datetime.fromisoformat(raw['card_generated_at_utc']) < kickoff, 'late card')
        if gid == 401872642:
            require(game['status']=='EXPLICIT_MISSING_POINT_IN_TIME_EPA' and game['ats'] is None and game['totals'] is None and game['raw_point_in_time_package'] is None, 'fabricated FCS forecast')
            require(line['home_classification']==line['away_classification']=='fcs', 'unexpected fallback classification')
            require(a['fallback_code']=='locked_line_underdog' and a['pick']=='Alabama A&M' and float(a['pick_spread'])==1.5, 'fallback side')
            require(all(a[k]=='' for k in ('projected_home_margin','adjusted_home_margin','home_ats_edge','uncertainty_points','shadow_uncertainty_points')), 'fabricated FCS forecast')
            require(t['skip_reason']=='missing_total_prediction' and t['probability_status']=='SKIPPED' and all(t[k]=='' for k in ('pick','projected_total','raw_selected_probability','confidence')), 'fabricated FCS total')
            continue
        for when in (raw['card_generated_at_utc'], game['ats']['prediction_generated_at'], game['totals']['prediction_generated_at']):
            require(datetime.fromisoformat(when) < kickoff, 'late forecast')
        package = game['raw_point_in_time_package']
        for side in ('home_stats', 'away_stats'):
            require((package[side]['as_of_season'], package[side]['as_of_week']) == (2026, 13), 'feature cutoff')
            require(package[side]['is_prior_season_fallback'] is False, 'unreported feature fallback')
        prediction = baseline_epa.predict_margin(package, raw['ats_model']['intercept'], raw['ats_model']['coefficients'])
        require(math.isclose(prediction, float(a['projected_home_margin']), abs_tol=1e-10), 'ATS numerical replay')
        require(float(a['locked_home_spread']) == line['provider_home_spread'], 'ATS spread changed')
        signed = prediction + line['provider_home_spread']
        require(a['selected_side'] == ('home' if signed > 0 else 'away'), 'ATS selected side')
        require(float(a['pick_spread']) == (line['provider_home_spread'] if a['selected_side']=='home' else -line['provider_home_spread']), 'selected spread sign')
        fitted = raw['totals_model']['fitted']; features = game['totals']['features']
        score = sum(fitted[s+'_intercept'] + sum(c*x for c,x in zip(fitted[s+'_coefficients'], features)) for s in ('home','away'))
        require(math.isclose(score, float(t['projected_total']), abs_tol=1e-10), 'total numerical replay')
        require(float(t['locked_total']) == line['locked_total'], 'total line changed')
        require(t['pick'] == ('over' if score > line['locked_total'] else 'under'), 'total selected direction')
    return dict(original_games=11, contest_picks=11, upcoming_forecasts=10, elapsed_exclusions=0,
                model_fallbacks=1, feature_fallbacks=0, top_five_count=5, neutral_orientation_mappings=1,
                confidence_counts={'1':11}, raw_component_replay='PASS',
                locked_line_preservation='PASS', status='LOCAL_DRAFT_MODEL_RUN_COMPLETE')


def verify_database(database: Path) -> dict:
    """Read-only multiset comparison preserves every original value and duplicate."""
    protected = source.ROOT/'data/cfb.db'
    model = load('week14_model_manifest.json')
    require(source.digest(protected.read_bytes()) == model['source_database_sha256'], 'protected database changed')
    require(source.digest(database.read_bytes()) == model['execution_database_sha256'], 'execution database changed')
    before = sqlite3.connect(protected.as_uri()+'?mode=ro', uri=True)
    after = sqlite3.connect(database.resolve().as_uri()+'?mode=ro', uri=True)
    details = {}
    try:
        for conn in (before, after):
            require(conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok', 'database integrity')
            require(not conn.execute('PRAGMA foreign_key_check').fetchall(), 'foreign key violation')
        for name, in before.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
            quoted = '"'+name.replace('"','""')+'"'
            columns = [r[1] for r in before.execute('PRAGMA table_info('+quoted+')')]
            selected = ','.join('"'+c.replace('"','""')+'"' for c in columns)
            original = Counter(before.execute('SELECT '+selected+' FROM '+quoted))
            current = Counter(after.execute('SELECT '+selected+' FROM '+quoted))
            require(not (original-current), 'original rows changed: '+name)
            details[name] = {'before':sum(original.values()), 'after':sum(current.values()), 'original_rows_changed':0}
        require(not after.execute('SELECT 1 FROM provider_ingestion_rejections').fetchall(), 'ingestion rejection')
        return dict(status='PASS', integrity='ok', foreign_key_violations=0, original_rows_changed=0,
                    source_database_sha256=model['source_database_sha256'],
                    execution_database_sha256=model['execution_database_sha256'], tables=details)
    finally:
        before.close(); after.close()


def report() -> str:
    verify()
    model=load('week14_model_manifest.json');lock=load('week14_locked_line_snapshot.json')
    ats={int(r['game_id']):r for r in read_csv('week14_ats_full_card.csv')}
    totals={int(r['game_id']):r for r in read_csv('week14_totals_full_card.csv')}
    lines=['# Week 14 model results â€” 2026', '',
           '**11 contest picks; 10 ATS forecasts; 10 totals forecasts.** Statistics stop at Week 13. All 11 PDF team handicaps and totals are preserved.', '',
           f"Generated {model['generated_at_utc']}; execution code `{model['code_commit_sha']}`.", '',
           '**Confidence remains 1 for every ATS pick.** The existing policy has no calibrated per-game uncertainty. Its governed Top 5 uses deterministic tie-breaks, so it does not identify the five strongest forecasts. This run does not resolve that previously identified limitation. Research rankings are separate, unvalidated scores.', '',
           '**Alabama A&M +1.5 is a mandatory contest fallback**, using the existing locked-line underdog rule. The FCS matchup has no point-in-time EPA package, ATS projection, or totals forecast. The research export retains a neutral fallback score of 0.5 for coverage; that is not an estimated win probability.', '',
           '**Local draft.** No card was submitted or published. No sportsbook recommendation, offered price, expected value, or stake was generated. No injury, quarterback, weather, travel, coaching, or market adjustment was applied; raw and adjusted forecasts match.', '',
           '## Complete 11-game card', '',
           'Matchups below follow the PDF order. Margin means provider-designated home score minus away score. Neutral-site venues do not create a new adjustment in the unchanged baseline.', '',
           '| # | PDF matchup | ATS pick | Model margin | ATS confidence | Total selection | Model total |',
           '|---:|---|---|---:|---:|---|---:|']
    for row in sorted(lock['lines'], key=lambda x:x['source_row']):
        a=ats[row['game_id']];t=totals[row['game_id']]
        margin=f"{float(a['projected_home_margin']):+.2f}" if a['projected_home_margin'] else 'Unavailable'
        total_pick=f"{t['pick'].title()} {float(t['locked_total']):.1f}" if t['pick'] else 'No forecast'
        total=f"{float(t['projected_total']):.2f}" if t['projected_total'] else 'Unavailable'
        fallback=' (fallback)' if a['fallback_code'] else ''
        lines.append(f"| {row['source_row']} | {row['raw_away']} @ {row['raw_home']} | {a['pick']} {float(a['pick_spread']):+.1f}{fallback} | {margin} | {a['confidence']} | {total_pick} | {total} |")
    lines += ['', 'Indianaâ€“UCLA is neutral-site. Both providers designate Indiana as home; the PDF lists UCLA as home. The mapping is recorded explicitly: Indiana âˆ’14.5 and UCLA +14.5 remain unchanged. Its displayed model margin is Indiana minus UCLA.', '',
              '## ATS research Top 5', '', 'Within-market research ordering only; these are not calibrated betting recommendations.', '',
              '| Research rank | Pick | Selected model edge |', '|---:|---|---:|']
    for r in read_csv('week14_ats_research_top5.csv'):
        lines.append(f"| {r['ats_research_rank']} | {r['pick']} {float(r['pick_spread']):+.1f} | {float(r['ats_shadow_selected_edge_points']):.2f} |")
    lines += ['', '## Totals research Top 5', '',
              '| Research rank | Matchup | Selection | Model total |', '|---:|---|---|---:|']
    for r in read_csv('week14_totals_research_top5.csv'):
        lines.append(f"| {r['totals_research_rank']} | {r['away']} vs {r['home']} | {r['pick'].title()} {float(r['locked_total']):.1f} | {float(r['projected_total']):.2f} |")
    lines += ['', '## Governed Top 5', '', 'Stored rank retained exactly; tie-break order only. These ranks are separate from Confidence 1â€“5 and the PDF chip instructions.', '',
              '| Stored rank | Pick | Confidence |', '|---:|---|---:|']
    for r in sorted(read_csv('week14_v28_governed_top5.csv'),key=lambda x:int(x['rank'])):
        lines.append(f"| {r['rank']} | {r['pick']} {float(r['pick_spread']):+.1f} | 1 |")
    lines += ['', '## Verification and custody', '',
              '11 canonical matches; no duplicates, unresolved teams, kickoff conflicts, or elapsed exclusions. All 10 ATS and totals forecasts replay numerically from the sealed pregame components. The FCS fallback is explicit and contains no fabricated projection. All five governed Top 5 positions are present.', '',
              'Source and disposable database integrity checks passed. Every original database row was preserved, and the protected database hash is unchanged. No schema or model-policy change was made. Existing versioned migrations were applied only to the disposable copy.', '',
              'See week14_model_manifest.json for model/policy versions, code SHA, data/line hashes and timestamps; week14_raw_model_components.json for replay inputs; week14_database_verification.json for row comparisons; week14_initial_seal_manifest.json for artifact checksums.', '',
              'The first attempt stopped before locking or prediction because the legacy importer accepts only FBS batches. Its rejection receipt is retained in ../2026-week14-failed-attempt-v1. The successful run uses a tested Week 14 mixed-contest parser without altering the general FBS importer.', '']
    return '\n'.join(lines)


def verify_seal() -> None:
    manifest=load('week14_initial_seal_manifest.json')
    actual={str(p.relative_to(OUT)).replace('\\','/'):source.digest(p.read_bytes())
            for p in OUT.rglob('*') if p.is_file() and p.name!='week14_initial_seal_manifest.json'}
    require(actual==manifest['files'], 'sealed artifact changed')


if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--seal',action='store_true')
    parser.add_argument('--database',type=Path);args=parser.parse_args()
    if args.seal:
        if args.database is None:parser.error('--database required for sealing')
        names=('week14_model_report.md','week14_database_verification.json','week14_verification.json','week14_initial_seal_manifest.json')
        require(not any((OUT/n).exists() for n in names),'verification outputs already exist')
        summary=verify();db=verify_database(args.database)
        (OUT/names[0]).write_bytes(report().encode())
        for name,value in ((names[1],db),(names[2],summary)):
            (OUT/name).write_bytes((json.dumps(value,indent=2,sort_keys=True)+'\n').encode())
        hashes={str(p.relative_to(OUT)).replace('\\','/'):source.digest(p.read_bytes()) for p in OUT.rglob('*') if p.is_file()}
        (OUT/names[3]).write_bytes((json.dumps({'status':'SEALED_LOCAL_DRAFT','files':hashes},indent=2,sort_keys=True)+'\n').encode())
    else:
        summary=verify()
    verify_seal()
    print(json.dumps(summary,sort_keys=True))
