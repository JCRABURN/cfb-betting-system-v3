"""Week 14 execution safety gates; provider fixtures never make live calls."""
from datetime import datetime,timedelta,timezone
import pytest
from scripts.run_week14_execution import eligibility,expected_missing_features
from scripts.finalize_week14_card import require_complete_market_coverage,require_new_card_outputs
from scripts import prepare_week14_source as source
from tests.test_week14_source import fixture_schedule,pages

@pytest.mark.parametrize('seconds',[-1,301])
def test_stale_or_future_schedule_rejected(seconds):
    now=datetime(2026,12,2,tzinfo=timezone.utc)
    with pytest.raises(ValueError,match='five minutes'):
        eligibility(source.parse_pages(pages()),fixture_schedule(),now-timedelta(seconds=seconds),now)


def test_complete_coverage_requires_explicit_missing_prediction():
    require_complete_market_coverage(11,11,11,10,[(8,'missing_total_prediction')],{8})

@pytest.mark.parametrize('ats,totals,skips,expected',[
    (10,10,[(8,'missing_total_prediction')],{8}),
    (11,9,[(8,'missing_total_prediction')],{8}),
    (11,10,[],{8}),
    (11,10,[(9,'missing_total_prediction')],{8}),
    (11,10,[(8,'missing_locked_total')],{8}),
    (11,10,[(8,'missing_total_prediction')],set()),
])
def test_unexpected_omissions_rejected(ats,totals,skips,expected):
    with pytest.raises(ValueError,match='COMPLETENESS'):
        require_complete_market_coverage(11,11,ats,totals,skips,expected)


def test_unexpected_fbs_feature_loss_rejected(monkeypatch):
    monkeypatch.setattr('models.backtest_harness.get_pregame_stats',lambda *a:None)
    r={'game_id':1,'home':'A','away':'B','provider_kickoff_utc':'2026-12-05T00:00Z','home_classification':'fbs','away_classification':'fbs'}
    with pytest.raises(ValueError,match='unexpected missing FBS'):
        expected_missing_features(None,[r])
    r.update(home_classification='fcs',away_classification='fcs')
    assert expected_missing_features(None,[r])[1].startswith('missing_point_in_time_epa')


def test_no_output_overwrite(tmp_path):
    (tmp_path/'week14_ats_full_card.csv').write_text('prior')
    with pytest.raises(FileExistsError):require_new_card_outputs(tmp_path)


@pytest.mark.parametrize('classification',['fbs','fcs'])
def test_mixed_contest_parser_replay(classification):
    from scripts.week14_contest_parser import Week14ContestGamesParser
    from ingestion import CanonicalTeamResolver, IngestionRequest
    data=fixture_schedule();r=data['cfbd-games-all'][7]
    r['homeClassification']=r['awayClassification']=classification
    request=IngestionRequest(provider='collegefootballdata',endpoint='fixture://games',request_parameters={'year':2026,'week':14,'classification':'source_contest_all'},requested_at=datetime(2026,12,2,tzinfo=timezone.utc),parser_version=Week14ContestGamesParser.version,raw_payload_reference='fixture',data_type='game_status')
    resolver=CanonicalTeamResolver([t['school'] for t in data['cfbd-all-teams']])
    result=Week14ContestGamesParser().parse(None,resolver,'collegefootballdata',request,0,r)
    assert result.game_id==8 and result.home_points is None
    for key,value in [('week',13),('homeClassification','ii'),('homePoints',7)]:
        changed=dict(r);changed[key]=value
        with pytest.raises(ValueError):Week14ContestGamesParser().parse(None,resolver,'collegefootballdata',request,0,changed)
