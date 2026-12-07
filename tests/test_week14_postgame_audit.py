"""Actual evidence replay and adversarial grading/custody controls."""
from __future__ import annotations

import copy
import json
from decimal import Decimal

import pytest

from scripts import week14_audit_inputs as inputs
from scripts import week14_audit_grading as audit
from scripts import build_week14_postgame_audit as builder
from scripts.week14_audit_process import clv
from scripts.week9_audit_grading import grade_selection, grade
from scripts.week10_audit_sources import nonnegative_score, unique


@pytest.fixture(scope='module')
def captured():
    return audit.load_capture()


@pytest.fixture(scope='module')
def original():
    return dict(schedule=inputs.schedule(), ats=inputs.board_csv('ats_full_card'), totals=inputs.board_csv('totals_full_card'),
                locks=inputs.source_json(inputs.BOARD+'week14_locked_line_snapshot.json'),
                components=inputs.source_json(inputs.BOARD+'week14_raw_model_components.json'),
                model=inputs.source_json(inputs.BOARD+'week14_model_manifest.json'),
                pregame_games=inputs.source_json(inputs.BOARD+'provider-evidence/cfbd-week14-games.derived.json'))


@pytest.fixture(scope='module')
def finals(captured):
    _, records, data = captured
    return audit.reconcile(data, records)


@pytest.fixture(scope='module')
def rows(captured, finals):
    return audit.grades(finals, captured[2])


def test_all_games_and_frozen_membership(finals, rows):
    assert len(finals) == 11
    assert len(rows) == 21
    assert sum(r['custody']=='SEALED_CONTEST_FALLBACK_NO_FORECAST' for r in finals) == 1
    for market in ('ATS','TOTAL'):
        subset = [r for r in rows if r['market']==market]
        assert len(subset) == (11 if market=='ATS' else 10)
        assert sum(r['result']=='WIN' for r in subset) == (9 if market=='ATS' else 6)
        assert sum(r['result']=='LOSS' for r in subset) == (2 if market=='ATS' else 4)
    groups = audit.cohorts(rows)
    assert sum(r['result']=='WIN' for r in groups['GOVERNED_ATS_TOP5']) == 4
    assert {r['confidence'] for r in rows if r['market']=='ATS'} == {1}
    assert all(r['raw_result']==r['adjusted_result'] for r in rows)


@pytest.mark.parametrize('field,value', [('homePoints',0),('completed',False),('week',12),('homeId',0)])
def test_bad_provider_final_fails(captured, field, value):
    _, records, data = captured
    altered = dict(data, **{'cfbd-games':copy.deepcopy(data['cfbd-games'])})
    gid = inputs.schedule()[0]['game_id']
    game = next(g for g in altered['cfbd-games'] if str(g['id'])==gid)
    game[field] = value
    with pytest.raises(ValueError):
        audit.reconcile(altered, records)


def test_score_disagreement_fails(captured):
    _, records, data = captured
    gid = inputs.schedule()[0]['game_id']
    altered = dict(data)
    altered['espn-'+gid] = copy.deepcopy(data['espn-'+gid])
    competitor = altered['espn-'+gid]['header']['competitions'][0]['competitors'][0]
    competitor['score'] = str(int(competitor['score'])+1)
    with pytest.raises(ValueError, match='score discrepancy'):
        audit.reconcile(altered, records)


@pytest.mark.parametrize('change', ['late_seal','target_score','missing_pick','duplicate_pick','line','excluded','adjustment','future_features','late_prediction','projection'])
def test_pregame_contamination_or_coverage_fails(captured, original, change):
    _, records, data = captured
    altered = copy.deepcopy(original)
    if change=='late_seal':
        altered['components']['generated_at_utc']='2026-12-07T00:00:00Z'
    elif change=='target_score':
        gid=altered['ats'][0]['game_id']
        next(r for r in altered['pregame_games'] if str(r['id'])==gid)['homePoints']=0
    elif change=='missing_pick':
        altered['ats'].pop()
    elif change=='duplicate_pick':
        altered['totals'].append(altered['totals'][0])
    elif change=='line':
        altered['locks']['lines'][0]['home_spread'] += 1
    elif change=='excluded':
        altered['locks']['excluded'].append(dict(altered['locks']['lines'][0]))
    elif change=='adjustment':
        altered['model']['manual_adjustment_count']=1
    elif change=='future_features':
        altered['components']['games'][0]['raw_point_in_time_package']['home_stats']['as_of_week']=14
    elif change=='late_prediction':
        altered['components']['games'][0]['ats']['prediction_generated_at']='2026-12-07T00:00:00Z'
    else:
        altered['components']['games'][0]['totals']['projected_total']+=1
    with pytest.raises(ValueError):
        audit.reconcile(data, records, altered)


@pytest.mark.parametrize('margin,expected',[('0','PUSH'),('.5','WIN'),('-.5','LOSS')])
def test_exact_decimal_grade(margin, expected):
    assert grade(Decimal(margin)) == expected


def test_selected_spread_sign_is_enforced(original, finals):
    r = copy.deepcopy(original['ats'][0])
    r['pick_spread'] = str(-Decimal(r['pick_spread']))
    with pytest.raises(ValueError, match='selected line replacement'):
        grade_selection(r, 'ATS', unique(finals)[r['game_id']], audit.normalized_lock(unique(original['locks']['lines'])[r['game_id']]))


@pytest.mark.parametrize('score',[True,-1,'1.5',1.0,'NaN'])
def test_invalid_score_not_coerced(score):
    with pytest.raises(ValueError):
        nonnegative_score(score)


def test_missing_sequence_never_infers_backdoor(finals, captured):
    data = dict(captured[2])
    gid = inputs.board_csv('ats_full_card')[0]['game_id']
    data['espn-'+gid] = dict(data['espn-'+gid], scoringPlays=[])
    row = next(r for r in audit.grades(finals,data) if r['market']=='ATS' and r['game_id']==gid)
    assert row['backdoor_details']['classification']=='UNVERIFIABLE'
    assert row['scoring_sequence_status']=='UNAVAILABLE_OR_CONTRADICTORY'


def test_postgame_quotes_are_not_closes(finals, captured):
    result=clv(finals,captured[2],captured[1])
    assert len(result['observations'])==21
    assert result['qualified_closes']==0
    assert all(r['clv'] is None and r['qualified_closing_line'] is None for r in result['observations'])


def test_archive_inventory_tamper_rejected(tmp_path,monkeypatch):
    raw=(inputs.EVIDENCE/'pr59-source-manifest.json').read_bytes()
    (tmp_path/'pr59-source-manifest.json').write_bytes(raw+b' ')
    inputs.source_files.cache_clear()
    monkeypatch.setattr(inputs,'EVIDENCE',tmp_path)
    try:
        with pytest.raises(ValueError,match='inventory changed'):
            inputs.source_files()
    finally:
        inputs.source_files.cache_clear()


def test_replay_deterministic_and_complete(monkeypatch):
    import requests
    import sqlite3
    def forbidden(*args, **kwargs):
        raise AssertionError('Offline audit must not access network or database')
    monkeypatch.setattr(requests.sessions.Session, 'request', forbidden)
    monkeypatch.setattr(sqlite3, 'connect', forbidden)
    first=builder.build()
    assert builder.build()==first
    manifest=json.loads(first['audit_manifest.json'])
    assert set(manifest['output_sha256'])==set(first)-{'audit_manifest.json'}
    findings=json.loads(first['audit_findings.json'])
    assert findings['forecasts_graded']==20 and findings['selections_graded']==21
    assert findings['active_policy_changed'] is False


def test_output_append_only_and_verification_inventory(tmp_path,monkeypatch):
    monkeypatch.setattr(builder,'ROOT',tmp_path)
    monkeypatch.setattr(builder,'build',lambda:{'result.txt':b'verified'})
    out=tmp_path/'outputs/2026-week14-postgame-audit/v1'
    builder.main(output=out)
    with pytest.raises(FileExistsError):
        builder.main(output=out)
    builder.main(verify=True,output=out)
    (out/'untracked.txt').write_text('tampered')
    with pytest.raises(ValueError,match='replay mismatch'):
        builder.main(verify=True,output=out)
    with pytest.raises(ValueError,match='boundary'):
        builder.main(output=tmp_path/'outside')



def test_fallback_is_graded_without_fabricated_model_metrics(rows):
    fallback=next(r for r in rows if r['fallback_code'])
    assert fallback['selection']=='Alabama A&M' and fallback['result']=='LOSS'
    assert fallback['cover_margin']=='-0.5' and fallback['hook_classification']=='LOSING_HOOK'
    assert fallback['raw_projection'] is None and fallback['forecast_error_actual_minus_predicted'] is None
    assert fallback['research_score_not_calibrated'] is None
    ats=[r for r in rows if r['market']=='ATS'];m=builder.metrics(ats)
    assert (m['n'],m['wins'],m['losses'],m['model_metrics_n'],m['no_forecast_count'])==(11,9,2,10,1)
    assert builder.metrics([fallback])['mae'] is None
    _,calibration=builder.diagnostics(rows,audit.cohorts(rows))
    assert next(r for r in calibration if r['market']=='ATS' and r['confidence']=='ALL')['n']==10


@pytest.mark.parametrize('target,field,value',[
    ('ats','projected_home_margin','0'),('ats','adjusted_home_margin','0'),
    ('totals','pick','under'),('totals','projected_total','49.5'),
    ('totals','skip_reason',''),
])
def test_no_retrospective_fcs_forecast(captured,original,target,field,value):
    altered=copy.deepcopy(original)
    next(r for r in altered[target] if r['game_id']=='401872642')[field]=value
    with pytest.raises(ValueError):audit.reconcile(captured[2],captured[1],altered)


def test_neutral_site_mapping_and_three_overtimes(finals,rows):
    f=unique(finals)['401869534']
    assert (f['away'],f['home'],f['away_score'],f['home_score'])==('UCLA','Indiana',21,31)
    assert f['locked_home_spread']=='-14.5' and f['pdf_home_spread']=='14.5'
    assert f['orientation'].startswith('REVERSED') and f['neutral_site'] is True
    fcs=unique(finals)['401872642']
    assert fcs['overtime_periods']==3 and fcs['cfbd_overtime_linescore_entries']==1
    ucla=next(r for r in rows if r['market']=='ATS' and r['game_id']=='401869534')
    assert ucla['selection']=='UCLA' and ucla['result']=='WIN' and ucla['location']=='NEUTRAL'


@pytest.mark.parametrize('change',['spread','orientation','neutral_site'])
def test_neutral_mapping_tamper_fails(captured,original,change):
    altered=copy.deepcopy(original);r=next(r for r in altered['locks']['lines'] if str(r['game_id'])=='401869534')
    if change=='spread':r['provider_home_spread']=14.5
    elif change=='orientation':r['orientation']='SOURCE_MATCHES_PROVIDER'
    else:next(r for r in altered['schedule'] if r['game_id']=='401869534')['neutral_site']='False'
    with pytest.raises(ValueError):audit.reconcile(captured[2],captured[1],altered)


def test_actual_sequence_exception_and_supported_backdoor(rows):
    fcs=next(r for r in rows if r['market']=='ATS' and r['game_id']=='401872642')
    assert fcs['backdoor_details']['classification']=='UNVERIFIABLE'
    assert fcs['scoring_sequence_issue']=='contradictory scoring progression'
    sdsu=next(r for r in rows if r['market']=='ATS' and r['game_id']=='401869542')
    assert sdsu['backdoor_details']['classification']=='BACKDOOR_COVER'
    assert sdsu['backdoor_details']['game_clock']=='2:38'


def test_missing_scoring_type_requires_cross_provider_evidence(captured,finals):
    from scripts.week14_audit_process import scoring_type
    data=captured[2];gid='401869534';final=unique(finals)[gid]
    play=next(p for p in data['espn-'+gid]['scoringPlays'] if p['id']=='40186953480')
    corroboration=next(p for p in data['cfbd-plays'] if str(p['id'])==play['id'])
    assert scoring_type(play,corroboration,final,(0,0))[0]=='Fumble Return Touchdown'
    assert scoring_type(play,None,final,(0,0))[0].startswith('UNRESOLVED')
    for field,value in [('gameId',1),('defense','Indiana'),('defenseScore',0),('period',2),('scoring',False)]:
        changed=dict(corroboration,**{field:value})
        assert scoring_type(play,changed,final,(0,0))[0].startswith('UNRESOLVED')


def test_actual_report_and_explicit_skip():
    files=builder.build();report=files['MONDAY_AUDIT.md'].decode()
    assert 'ATS: 9' in report and 'Totals: 6' in report
    assert 'three overtimes' in report and 'unverifiable' in report
    assert b'missing_total_prediction' in files['totals_skips.csv']
    assert b'401872642' in files['data_quality_exceptions.csv']
