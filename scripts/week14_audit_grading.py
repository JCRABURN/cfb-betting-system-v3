"""Strict source reconciliation and grading of the frozen Week 14 draft."""
from __future__ import annotations

import json
from decimal import Decimal

from scripts.week14_audit_inputs import EVIDENCE, ROOT, BOARD, SOURCE_COMMIT, MANIFEST_SHA, board_csv, source_json, schedule
from scripts.week10_audit_sources import unique, instant, load_response, nonnegative_score, sha
from scripts.week9_audit_grading import grade_selection, decimal
from scripts.week8_scoring_sequence_review import validate_sequence
from scripts.week5_postgame_core import classify_late_score

CAPTURE = EVIDENCE / '20261207-v1'


def load_capture():
    manifest = json.loads((CAPTURE / 'capture-manifest.json').read_bytes())
    records = unique(manifest['records'], 'name')
    ids = sorted(r['game_id'] for r in schedule())
    expected = {'espn-' + gid for gid in ids} | {'espn-scoreboard', 'espn-fcs-scoreboard', 'cfbd-games', 'cfbd-team-stats', 'cfbd-player-stats', 'cfbd-advanced', 'cfbd-drives', 'cfbd-plays', 'cfbd-lines'}
    if (manifest['required_game_ids'] != ids or set(records) != expected or manifest['required_failures']
            or manifest['optional_failures'] or manifest['season'] != 2026 or manifest['week'] != 14
            or manifest['pregame_source_commit'] != SOURCE_COMMIT or manifest['pregame_inventory_sha256'] != MANIFEST_SHA):
        raise ValueError('Capture identity or coverage mismatch')
    if manifest['status'] != 'CAPTURED_REQUIRES_RECONCILIATION' or manifest['postgame_only'] is not True or manifest['prediction_or_database_writes'] is not False:
        raise ValueError('Capture status contradiction')
    if sha((ROOT / 'scripts/capture_week14_postgame.py').read_bytes().replace(b'\r\n', b'\n')) != manifest['capture_code_sha256_lf']:
        raise ValueError('Capture code changed')
    if {p.name for p in CAPTURE.iterdir()} != {'capture-manifest.json'} | {r['path'] for r in records.values()}:
        raise ValueError('Capture file inventory mismatch')
    return manifest, records, {k: load_response(CAPTURE, v) for k, v in records.items()}


def espn_score(event: dict, game: dict) -> tuple[int, int]:
    week = event['week']['number'] if isinstance(event['week'], dict) else event['week']
    if str(event['id']) != str(game['id']) or event['season']['year'] != 2026 or week != 14:
        raise ValueError('ESPN event season/week/identity mismatch')
    if len(event['competitions']) != 1:
        raise ValueError('Ambiguous competition')
    match = event['competitions'][0]
    if match['status']['type']['completed'] is not True:
        raise ValueError('ESPN not final')
    sides = unique(match['competitors'], 'homeAway')
    if set(sides) != {'home', 'away'} or any(str(sides[s]['team']['id']) != str(game[s + 'Id']) for s in sides):
        raise ValueError('ESPN orientation mismatch')
    return tuple(nonnegative_score(sides[s]['score']) for s in ('away', 'home'))


def normalized_lock(lock: dict) -> dict:
    """Normalize provider orientation without changing either team's PDF handicap."""
    return dict(lock, home_spread=lock['provider_home_spread'])


def grade_fallback(row: dict, final: dict, lock: dict) -> dict:
    from scripts.week9_audit_grading import grade, spread_bucket
    if (str(row['game_id']) != '401872642' or str(lock['game_id']) != row['game_id']
            or row['home'] != final['home'] or row['away'] != final['away']
            or row['fallback_code'] != 'locked_line_underdog'
            or row['pick'] != 'Alabama A&M' or row['selected_side'] != 'away'
            or int(row['confidence']) != 1 or decimal(row['pick_spread']) != Decimal('1.5')
            or decimal(row['locked_home_spread']) != decimal(lock['provider_home_spread'])
            or decimal(row['pick_spread']) != -decimal(lock['provider_home_spread'])
            or decimal(row['context_adjustment_points']) != 0
            or any(row[k] != '' for k in ('projected_home_margin','home_ats_edge','adjusted_home_margin','uncertainty_points','shadow_uncertainty_points'))):
        raise ValueError('Invalid fallback or fabricated prediction')
    actual=final['home_score']-final['away_score'];line=decimal(row['pick_spread'])
    cover=-decimal(actual)+line;outcome=grade(cover)
    return dict(week=14,game_id=row['game_id'],market='ATS',away=row['away'],home=row['home'],
                selection=row['pick'],locked_line=str(line),raw_projection=None,actual_model_target=actual,
                away_score=final['away_score'],home_score=final['home_score'],result=outcome,cover_margin=str(cover),
                forecast_error_actual_minus_predicted=None,
                hypothetical_units_minus110='10/11' if outcome=='WIN' else '-1' if outcome=='LOSS' else '0',
                confidence=1,research_rank=int(row['ats_research_rank']),research_score_not_calibrated=None,
                selected_forecast_edge=None,uncertainty_points=None,selected_side='away',
                locked_home_spread=row['locked_home_spread'],governed_top5=row['top_five'],governed_rank=row['rank'],
                location='NEUTRAL' if final['neutral_site'] else 'AWAY',favorite_dog='UNDERDOG',road_favorite=False,
                spread_or_total_bucket=spread_bucket(line),raw_result=outcome,manual_adjustment_points='0',adjusted_projection=None,
                qualified_closing_line=None,qualified_clv=None,clv_status='INCOMPLETE',
                key_number_crossing='UNVERIFIABLE_NO_QUALIFIED_CLOSE',owner_approval='PENDING')


def reconcile(data: dict, records: dict, original: dict | None = None) -> list[dict]:
    original = original or dict(schedule=schedule(), ats=board_csv('ats_full_card'), totals=board_csv('totals_full_card'),
                               locks=source_json(BOARD+'week14_locked_line_snapshot.json'),
                               components=source_json(BOARD+'week14_raw_model_components.json'),
                               model=source_json(BOARD+'week14_model_manifest.json'),
                               pregame_games=source_json(BOARD+'provider-evidence/cfbd-week14-games.derived.json'))
    source=unique(original['schedule']);games=unique(data['cfbd-games'],'id')
    events=unique(data['espn-scoreboard']['events']+data['espn-fcs-scoreboard']['events'],'id')
    ats,totals,locks=unique(original['ats']),unique(original['totals']),unique(original['locks']['lines'])
    components=unique(original['components']['games']);pregame=unique(original['pregame_games'],'id')
    if (len(source)!=11 or any(set(value)!=set(source) for value in (ats,totals,locks,components,pregame))
            or original['locks']['excluded']):
        raise ValueError('11-game pregame coverage mismatch')
    if ({gid for gid,r in ats.items() if r['fallback_code']} != {'401872642'}
            or {gid for gid,r in totals.items() if r['skip_reason']} != {'401872642'}):
        raise ValueError('Fallback/total skip coverage mismatch')
    sealed=instant(original['components']['generated_at_utc']);generated=instant(original['model']['generated_at_utc'])
    if generated>sealed or original['model']['manual_adjustment_count']!=0:
        raise ValueError('Invalid generation time or adjustment history')
    rows=[]
    for gid,s in sorted(source.items()):
        g=games[gid];old=pregame[gid];lock=locks[gid];component=components[gid]
        if g['season']!=2026 or g['week']!=14 or g['seasonType']!='regular' or g['completed'] is not True:
            raise ValueError('CFBD final identity mismatch')
        if any(g[side+'Team']!=s[side] or str(g[side+'Id'])!=s[side+'_id'] for side in ('away','home')):
            raise ValueError('Archived canonical matchup mismatch')
        if g['neutralSite'] != (s['neutral_site']=='True'):
            raise ValueError('Venue classification conflict')
        scores=tuple(nonnegative_score(g[side+'Points']) for side in ('away','home'))
        if any(sum(g[side+'LineScores'])!=scores[i] for i,side in enumerate(('away','home'))):
            raise ValueError('Period scores do not reconcile')
        if espn_score(data['espn-'+gid]['header'],g)!=scores or espn_score(events[gid],g)!=scores:
            raise ValueError('Provider score discrepancy: '+gid)
        if instant(records['espn-'+gid]['requested_at_utc'])<=instant(g['startDate']):
            raise ValueError('Postgame capture must follow kickoff')
        if any(decimal(s[k])!=decimal(lock[k]) for k in ('home_spread','locked_total','provider_home_spread')):
            raise ValueError('Archived locked line changed')
        if (s['orientation']!=lock['orientation'] or s['raw_home']!=lock['raw_home'] or s['raw_away']!=lock['raw_away']
                or decimal(s['provider_home_spread'])!=decimal(s['home_spread'])*(-1 if s['orientation'].startswith('REVERSED') else 1)):
            raise ValueError('Archived source orientation changed')
        if (s['status']!='UPCOMING' or old['completed'] or old['homePoints'] is not None or old['awayPoints'] is not None
                or sealed>=min(instant(s['source_kickoff_utc']),instant(g['startDate']))):
            raise ValueError('Forecast custody or postgame contamination')
        if any(old[side+'Team']!=s[side] or str(old[side+'Id'])!=s[side+'_id'] or component[side]!=s[side] for side in ('away','home')):
            raise ValueError('Pregame source identity mismatch')
        final=dict(away=s['away'],home=s['home'],away_score=scores[0],home_score=scores[1],neutral_site=g['neutralSite'])
        if gid=='401872642':
            if (component['raw_point_in_time_package'] is not None or component['ats'] is not None or component['totals'] is not None
                    or component['status']!='EXPLICIT_MISSING_POINT_IN_TIME_EPA'
                    or any(totals[gid][k]!='' for k in ('pick','projected_total','raw_selected_probability','confidence'))
                    or totals[gid]['skip_reason']!='missing_total_prediction'):
                raise ValueError('Fabricated FCS forecast')
            grade_fallback(ats[gid],final,lock)
        else:
            for side in ('away','home'):
                stats=component['raw_point_in_time_package'][side+'_stats']
                if stats['as_of_season']!=2026 or stats['as_of_week']!=13 or stats['is_prior_season_fallback']:
                    raise ValueError('Point-in-time feature mismatch')
            if (decimal(component['ats']['projected_home_margin'])!=decimal(ats[gid]['projected_home_margin'])
                    or decimal(component['totals']['projected_total'])!=decimal(totals[gid]['projected_total'])
                    or decimal(component['locked_home_spread'])!=decimal(lock['provider_home_spread'])
                    or decimal(component['totals']['locked_total'])!=decimal(lock['locked_total'])):
                raise ValueError('Frozen component/forecast mismatch')
            if any(instant(component[m]['prediction_generated_at'])>generated for m in ('ats','totals')):
                raise ValueError('Prediction timestamp after card generation')
            for market,r in [('ATS',ats[gid]),('TOTAL',totals[gid])]:
                grade_selection(r,market,final,normalized_lock(lock))
        observed_period=max(p['period'] for p in data['cfbd-plays'] if str(p['gameId'])==gid)
        ot=max(0,observed_period-4)
        detail=data['espn-'+gid]['header']['competitions'][0]['status']['type']['shortDetail']
        expected_detail='Final' if ot==0 else 'Final/OT' if ot==1 else f'Final/{ot}OT'
        if detail!=expected_detail:
            raise ValueError('Overtime period evidence conflict')
        rows.append(dict(week=14,game_id=gid,source_order=int(s['source_row']),**final,
                         away_id=g['awayId'],home_id=g['homeId'],final_status='FINAL_BOTH_PROVIDERS',
                         locked_home_spread=s['provider_home_spread'],pdf_home_spread=s['home_spread'],locked_total=s['locked_total'],
                         pdf_home=s['raw_home'],pdf_away=s['raw_away'],orientation=s['orientation'],
                         kickoff_utc=s['source_kickoff_utc'],actual_kickoff_utc=g['startDate'],
                         conference_game=g.get('conferenceGame'),overtime_periods=ot,cfbd_overtime_linescore_entries=max(0,len(g['homeLineScores'])-4),
                         custody='SEALED_CONTEST_FALLBACK_NO_FORECAST' if gid=='401872642' else 'FORWARD_SEALED',
                         espn_raw_sha256=records['espn-'+gid]['raw_sha256'],cfbd_raw_sha256=records['cfbd-games']['raw_sha256'],
                         espn_source_url=records['espn-'+gid]['resolved_url'],cfbd_source_url=records['cfbd-games']['resolved_url'],
                         espn_retrieved_at_utc=records['espn-'+gid]['received_at_utc'],cfbd_retrieved_at_utc=records['cfbd-games']['received_at_utc']))
    return rows


def grades(finals: list[dict], data: dict) -> list[dict]:
    final, locks = unique(finals), unique(source_json(BOARD + 'week14_locked_line_snapshot.json')['lines'])
    result = []
    for market, name in [('ATS', 'ats'), ('TOTAL', 'totals')]:
        for original in board_csv(name + '_full_card'):
            gid = original['game_id']; f = final[gid]
            if market=='TOTAL' and original['skip_reason']:
                continue
            row = grade_fallback(original,f,locks[gid]) if original.get('fallback_code') else grade_selection(original,market,f,normalized_lock(locks[gid]))
            row.update(week=14, custody=f['custody'], kickoff_utc=f['kickoff_utc'],
                       conference_game=f['conference_game'], overtime_periods=f['overtime_periods'],
                       owner_approval='LOCAL_DRAFT_NOT_SUBMITTED', adjusted_result=row['raw_result'],
                       fallback_code=original.get('fallback_code') or None,
                       production_uncertainty_points=original.get('uncertainty_points') or None,
                       confidence_kind='GOVERNED_CONSTANT_FLOOR' if market == 'ATS' else 'UNCALIBRATED_RESEARCH_LABEL')
            seq = data['espn-' + gid].get('scoringPlays', [])
            try:
                validate_sequence(seq, f['away_score'], f['home_score'])
                row['scoring_sequence_status'] = 'VALIDATED'
                row['scoring_sequence_issue'] = None
            except (ValueError, KeyError, TypeError) as exc:
                row['scoring_sequence_issue'] = str(exc)
                row['scoring_sequence_status'] = 'UNAVAILABLE_OR_CONTRADICTORY'
            boundary = abs(decimal(row['cover_margin'])) == Decimal('.5') and abs(decimal(row['locked_line'])) % 1 == Decimal('.5')
            row['hook_classification'] = ('WINNING_HOOK' if row['result'] == 'WIN' else 'LOSING_HOOK') if boundary else 'NOT_APPLICABLE'
            row['backdoor_details'] = (classify_late_score(seq, original['selected_side'], original['locked_home_spread'], f['away_score'], f['home_score'])
                                       if market == 'ATS' and row['scoring_sequence_status'] == 'VALIDATED' else {'classification': 'NOT_APPLICABLE_TOTAL' if market == 'TOTAL' else 'UNVERIFIABLE'})
            error = abs(decimal(row['forecast_error_actual_minus_predicted'])) if row['raw_projection'] is not None else None
            row['failure_taxonomy'] = ('FALLBACK_NO_MODEL_FORECAST' if error is None else 'WIN_WITH_LARGE_FORECAST_MISS' if row['result'] == 'WIN' and error >= 20 else
                                       'LOSS_WITH_SMALL_FORECAST_ERROR' if row['result'] == 'LOSS' and error <= 7 else
                                       'FORECAST_SELECTION_LOSS_CAUSE_UNRESOLVED' if row['result'] == 'LOSS' else 'NO_SELECTION_LOSS')
            result.append(row)
        subset = [r for r in result if r['market'] == market]
        if sorted(r['research_rank'] for r in subset) != list(range(1,12 if market=='ATS' else 11)):
            raise ValueError('Research rank coverage')
    return result


def cohorts(rows: list[dict]) -> dict[str, list[dict]]:
    lookup = {(r['market'], r['game_id']): r for r in rows}
    groups = {}
    for market in ('ATS', 'TOTAL'):
        for count in (5, 10):
            groups[f'{market}_RESEARCH_TOP{count}'] = sorted([r for r in rows if r['market'] == market and r['research_rank'] <= count], key=lambda r: r['research_rank'])
    groups['GOVERNED_ATS_TOP5'] = sorted([r for r in rows if r['market'] == 'ATS' and r['governed_top5'] == 'True'], key=lambda r: int(r['governed_rank']))
    saved_governed = unique(board_csv('v28_governed_top5'))
    if set(saved_governed) != {r['game_id'] for r in groups['GOVERNED_ATS_TOP5']}:
        raise ValueError('Governed cohort membership mismatch')
    groups['LEGACY_MIXED_RESEARCH_TOP5'] = []
    for r in board_csv('legacy_mixed_research_top5'):
        row = lookup[r['market'], r['game_id']]
        if row['selection'] != r['pick'] or decimal(row['locked_line']) != decimal(r['locked_line']) or decimal(row['raw_projection']) != decimal(r['projection']):
            raise ValueError('Original mixed cohort changed')
        groups['LEGACY_MIXED_RESEARCH_TOP5'].append(row)
    if any(len(v) != (10 if k.endswith('TOP10') else 5) for k, v in groups.items()):
        raise ValueError('Frozen cohort membership count')
    return groups
