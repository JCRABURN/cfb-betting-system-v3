"""Actual evidence replay and adversarial grading/custody controls."""
from __future__ import annotations

import copy
import json
from decimal import Decimal

import pytest

from scripts import week13_audit_inputs as inputs
from scripts import week13_audit_grading as audit
from scripts import build_week13_postgame_audit as builder
from scripts.week13_audit_process import clv
from scripts.week9_audit_grading import grade_selection, grade
from scripts.week10_audit_sources import nonnegative_score, unique


@pytest.fixture(scope='module')
def captured():
    return audit.load_capture()


@pytest.fixture(scope='module')
def original():
    return dict(schedule=inputs.schedule(), ats=inputs.board_csv('ats_full_card'), totals=inputs.board_csv('totals_full_card'),
                locks=inputs.source_json(inputs.BOARD+'week13_locked_line_snapshot.json'),
                components=inputs.source_json(inputs.BOARD+'week13_raw_model_components.json'),
                model=inputs.source_json(inputs.BOARD+'week13_model_manifest.json'),
                pregame_games=inputs.source_json(inputs.BOARD+'provider-evidence/cfbd-week13-games.derived.json'))


@pytest.fixture(scope='module')
def finals(captured):
    _, records, data = captured
    return audit.reconcile(data, records)


@pytest.fixture(scope='module')
def rows(captured, finals):
    return audit.grades(finals, captured[2])


def test_all_games_and_frozen_membership(finals, rows):
    assert len(finals) == 69
    assert len(rows) == 134
    assert sum(r['custody']=='NO_ORIGINAL_FORECAST_TUESDAY' for r in finals) == 2
    for market in ('ATS','TOTAL'):
        subset = [r for r in rows if r['market']==market]
        assert len(subset) == 67
        assert sum(r['result']=='WIN' for r in subset) == 27
        assert sum(r['result']=='LOSS' for r in subset) == 40
    groups = audit.cohorts(rows)
    assert sum(r['result']=='WIN' for r in groups['GOVERNED_ATS_TOP5']) == 1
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
        altered['components']['generated_at_utc']='2026-11-30T00:00:00Z'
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
        altered['locks']['excluded'].pop()
    elif change=='adjustment':
        altered['model']['manual_adjustment_count']=1
    elif change=='future_features':
        altered['components']['games'][0]['raw_point_in_time_package']['home_stats']['as_of_week']=13
    elif change=='late_prediction':
        altered['components']['games'][0]['ats']['prediction_generated_at']='2026-11-30T00:00:00Z'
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
        grade_selection(r, 'ATS', unique(finals)[r['game_id']], unique(original['locks']['lines'])[r['game_id']])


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
    assert len(result['observations'])==138
    assert result['qualified_closes']==0
    assert all(r['clv'] is None and r['qualified_closing_line'] is None for r in result['observations'])


def test_archive_inventory_tamper_rejected(tmp_path,monkeypatch):
    raw=(inputs.EVIDENCE/'pr57-source-manifest.json').read_bytes()
    (tmp_path/'pr57-source-manifest.json').write_bytes(raw+b' ')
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
    assert findings['forecasts_graded']==134
    assert findings['active_policy_changed'] is False


def test_output_append_only_and_verification_inventory(tmp_path,monkeypatch):
    monkeypatch.setattr(builder,'ROOT',tmp_path)
    monkeypatch.setattr(builder,'build',lambda:{'result.txt':b'verified'})
    out=tmp_path/'outputs/2026-week13-postgame-audit/v1'
    builder.main(output=out)
    with pytest.raises(FileExistsError):
        builder.main(output=out)
    builder.main(verify=True,output=out)
    (out/'untracked.txt').write_text('tampered')
    with pytest.raises(ValueError,match='replay mismatch'):
        builder.main(verify=True,output=out)
    with pytest.raises(ValueError,match='boundary'):
        builder.main(output=tmp_path/'outside')
