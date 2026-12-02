"""Week 14 PDF transcription integrity before provider refresh."""
import json
from datetime import datetime, timezone

import pytest

from scripts import prepare_week14_source as source


def pages():
    return json.loads((source.SOURCE/'extracted-pages.json').read_bytes())


def test_exact_pdf_and_transcription():
    assert source.digest((source.SOURCE/'original.pdf').read_bytes()) == source.PDF_SHA
    rows=source.parse_pages(pages())
    assert len(rows)==11
    assert source.csv_bytes(rows)==(source.SOURCE/'transcribed-lines.csv').read_bytes()
    assert rows[0]['raw_away']=='Jacksonville State'
    assert rows[0]['home_spread']==-13.5 and rows[0]['locked_total']==51.5
    assert rows[0]['source_kickoff_utc']=='2026-12-04T23:00:00+00:00'
    assert rows[7]['raw_away']=='Alabama A&M' and rows[7]['raw_home']=='Prairie View A&M'
    assert rows[-1]['raw_away']=='Indiana' and rows[-1]['raw_home']=='UCLA'
    assert rows[-1]['home_spread']==14.5 and rows[-1]['locked_total']==38.5
    assert rows[-1]['source_kickoff_utc']=='2026-12-06T01:00:00+00:00'


@pytest.mark.parametrize('old,new', [
    ('+13.5','-13.5'),('Under 51.5','Under 50.5'),
    ('12/1/26, 3:30 PM','11/30/26, 3:30 PM'),
    ('Fri 5:00pm','Fri 25:00pm'),('JVST @ LIB','JVST AT LIB'),
    ('1/2','1/3'),('Week 14','Week 13'),
])
def test_source_corruption_rejected(old,new):
    value=pages();assert old in value[0]
    value[0]=value[0].replace(old,new,1)
    with pytest.raises(ValueError):source.parse_pages(value)


def test_missing_page_rejected():
    with pytest.raises(ValueError):source.parse_pages(pages()[:1])


def test_duplicate_page_rejected():
    value=pages();value[1]=value[0]
    with pytest.raises(ValueError):source.parse_pages(value)


def fixture_schedule():
    """Synthetic provider records used only to test intake controls."""
    teams=[];games=[];events=[]
    for r in source.parse_pages(pages()):
        gid=r['source_row']; names={s:source.DEFAULT_TEAM_ALIASES['SplashSports'].get(r['raw_'+s],r['raw_'+s]) for s in ('away','home')}
        ids={'away':gid*2,'home':gid*2+1}
        classification='fcs' if gid==8 else 'fbs'
        teams += [{'id':ids[s],'school':names[s]} for s in names]
        games.append(dict(id=gid,season=2026,week=14,startDate=r['source_kickoff_utc'],completed=False,startTimeTBD=False,neutralSite=True,
                          homeId=ids['home'],awayId=ids['away'],homeTeam=names['home'],awayTeam=names['away'],homePoints=None,awayPoints=None,
                          homeClassification=classification,awayClassification=classification))
        events.append(dict(id=str(gid),competitions=[dict(date=r['source_kickoff_utc'],status={'type':{'state':'pre'}},
                           competitors=[{'homeAway':s,'team':{'id':str(ids[s])}} for s in names])]))
    return {'cfbd-all-teams':teams,'cfbd-games-all':games,'espn-schedule':dict(season={'type':2,'year':2026},week={'number':14},events=events),
            'espn-fcs-schedule':dict(season={'type':2,'year':2026},week={'number':14},events=[])}


def test_all_contest_games_including_fcs_preserved():
    rows,extras=source.reconcile(source.parse_pages(pages()),fixture_schedule(),datetime(2026,12,1,tzinfo=timezone.utc))
    assert len(rows)==11 and not extras
    assert all(r['status']=='UPCOMING' for r in rows)
    assert rows[7]['home_classification']==rows[7]['away_classification']=='fcs'


@pytest.mark.parametrize('change',['wrong_week','score','team_id','duplicate'])
def test_provider_conflicts_rejected(change):
    data=fixture_schedule()
    if change=='wrong_week':data['espn-schedule']['week']['number']=13
    elif change=='score':data['cfbd-games-all'][0]['homePoints']=1
    elif change=='team_id':data['espn-schedule']['events'][0]['competitions'][0]['competitors'][0]['team']['id']='999999'
    else:data['cfbd-games-all'].append(data['cfbd-games-all'][0])
    with pytest.raises(ValueError):source.reconcile(source.parse_pages(pages()),data,datetime(2026,12,1,tzinfo=timezone.utc))


@pytest.mark.parametrize('neutral',[True,False])
def test_reversed_source_orientation_requires_neutral_and_preserves_team_handicap(neutral):
    data=fixture_schedule();g=data['cfbd-games-all'][-1]
    for suffix in ('Id','Team','Classification'):
        g['home'+suffix],g['away'+suffix]=g['away'+suffix],g['home'+suffix]
    g['neutralSite']=neutral
    c=data['espn-schedule']['events'][-1]['competitions'][0];c['neutralSite']=neutral
    for item in c['competitors']:item['homeAway']='home' if item['homeAway']=='away' else 'away'
    if not neutral:
        with pytest.raises(ValueError,match='neutral-site'):source.reconcile(source.parse_pages(pages()),data,datetime(2026,12,1,tzinfo=timezone.utc))
    else:
        r=source.reconcile(source.parse_pages(pages()),data,datetime(2026,12,1,tzinfo=timezone.utc))[0][-1]
        assert r['raw_home']=='UCLA' and r['home_spread']==14.5
        assert r['home']=='Indiana' and r['provider_home_spread']==-14.5
        assert r['provider_raw_home']=='Indiana' and r['orientation'].startswith('REVERSED')


def test_fcs_requires_separate_schedule_evidence():
    data=fixture_schedule();event=data['espn-schedule']['events'].pop(7)
    with pytest.raises(ValueError,match='missing ESPN'):source.reconcile(source.parse_pages(pages()),data,datetime(2026,12,1,tzinfo=timezone.utc))
    data['espn-fcs-schedule']['events'].append(event)
    assert len(source.reconcile(source.parse_pages(pages()),data,datetime(2026,12,1,tzinfo=timezone.utc))[0])==11


def test_frozen_source_replays():
    source.main(True)
