"""Independent coverage, source custody and adversarial sealed-output checks."""
import copy

import pytest

from scripts import verify_week14_results as results


def test_complete_saved_model_run():
    actual = results.verify()
    assert actual['upcoming_forecasts'] == 10
    assert actual['elapsed_exclusions'] == 0
    assert actual['model_fallbacks'] == 1 and actual['feature_fallbacks'] == 0


@pytest.mark.parametrize('field,value,error', [
    ('confidence','5','confidence'),
    ('fallback_code','unrecorded','confidence'),
    ('projected_home_margin','999','numerical replay'),
    ('locked_home_spread','99','spread changed'),
    ('pick_spread','99','spread sign'),
])
def test_mutated_ats_rejected(monkeypatch, field, value, error):
    original = results.read_csv
    def altered(name):
        rows = original(name)
        if name == 'week14_ats_full_card.csv':
            rows[0][field] = value
        return rows
    monkeypatch.setattr(results, 'read_csv', altered)
    with pytest.raises(ValueError,match=error):
        results.verify()


@pytest.mark.parametrize('kind,error', [
    ('future_feature','feature cutoff'),
    ('late_prediction','late forecast'),
    ('altered_line','PDF line changed'),
    ('altered_orientation','ATS spread changed'),
])
def test_lookahead_and_source_changes_rejected(monkeypatch, kind, error):
    original = results.load
    def altered(name):
        value = copy.deepcopy(original(name))
        if name == 'week14_raw_model_components.json':
            game = value['games'][0]
            if kind == 'future_feature':
                game['raw_point_in_time_package']['home_stats']['as_of_week'] = 14
            if kind == 'late_prediction':
                game['ats']['prediction_generated_at'] = game['kickoff_utc']
        if name == 'week14_locked_line_snapshot.json':
            if kind == 'altered_line':
                value['lines'][0]['home_spread'] += 1
            if kind == 'altered_orientation':
                value['lines'][-1]['provider_home_spread'] *= -1
        return value
    monkeypatch.setattr(results,'load',altered)
    with pytest.raises(ValueError,match=error):
        results.verify()


def test_report_exposes_coverage_and_calibration_limits():
    report = results.report()
    assert 'Complete 11-game card' in report
    assert '(fallback)' in report
    assert 'Confidence' in report and 'tie-breaks' in report
    assert 'No card was submitted or published' in report


@pytest.mark.parametrize('market,field,value',[
    ('ats','projected_home_margin','0'),('ats','shadow_uncertainty_points','0'),
    ('totals','projected_total','49.5'),('totals','pick','over'),
])
def test_no_fabricated_fcs_values(monkeypatch,market,field,value):
    original=results.read_csv
    def altered(name):
        rows=original(name)
        if name==f'week14_{market}_full_card.csv':
            next(r for r in rows if r['game_id']=='401872642')[field]=value
        return rows
    monkeypatch.setattr(results,'read_csv',altered)
    with pytest.raises(ValueError,match='fabricated FCS'):
        results.verify()


def test_sealed_file_hashes():
    results.verify_seal()


def test_duplicate_card_game_rejected(monkeypatch):
    original=results.read_csv
    def altered(name):
        rows=original(name)
        if name=='week14_ats_full_card.csv':rows[-1]=dict(rows[0])
        return rows
    monkeypatch.setattr(results,'read_csv',altered)
    with pytest.raises(ValueError,match='coverage'):results.verify()
