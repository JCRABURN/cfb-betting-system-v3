"""Reconcile the original Week 14 PDF transcription without changing its lines."""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ingestion import CanonicalTeamResolver
from ingestion.custody import DEFAULT_TEAM_ALIASES
from scripts.capture_week14_readiness import ROOT, SPECS, digest
from scripts.prepare_week11_readiness import read_payload, serialized, timestamp, unique

SOURCE = ROOT / 'data/ingest/2026-week14-splashsports'
PDF_SHA = 'ad67656219421e74f999f2c8927078a29b19b7d6884799f0f79a5c271da26dc8'
CAPTURE = ROOT / 'outputs/2026-week14-readiness/reconciliation-v2'
OUT = SOURCE / 'frozen-v1'
DAY = {'Fri': 4, 'Sat': 5}


def parse_pages(pages: list[str]) -> list[dict]:
    if len(pages) != 2 or 'Week 14' not in pages[0]:
        raise ValueError('two original Week 14 pages required')
    rows = []
    for page, text in enumerate(pages, 1):
        if '12/1/26, 3:30 PM' not in text or f'{page}/2' not in text:
            raise ValueError('page date or pagination changed')
        lines = text.splitlines()
        for i, line in enumerate(lines):
            match = re.fullmatch(r'([A-Z0-9-]+) @ ([A-Z0-9-]+)', line)
            if not match:
                continue
            away_code, home_code = match.groups()
            pattern = (re.escape(away_code) + r' (.+?) \d+-\d+ · ([+-]\d+\.5) '
                       + re.escape(home_code) + r' (.+?) \d+-\d+ · ([+-]\d+\.5) '
                       + r'(Fri|Sat) (\d{1,2}:\d{2}[ap]m) CST')
            detail = re.fullmatch(pattern, lines[i+1])
            total = re.fullmatch(r'Over (\d+\s*\.5) Under (\d+\s*\.5)', lines[i+2])
            if not detail or not total:
                raise ValueError(f'unparsed source row {page}: {line}')
            away, aspread, home, hspread, day, clock = detail.groups()
            a, h = float(aspread), float(hspread)
            over, under = (float(v.replace(' ', '')) for v in total.groups())
            if a != -h or over != under or not 0 < over < 150:
                raise ValueError('spread sign or paired total mismatch')
            # This dated December source explicitly displays CST (UTC-6).
            local = datetime.strptime(f'2026-12-{DAY[day]} {clock}', '%Y-%m-%d %I:%M%p').replace(tzinfo=timezone(timedelta(hours=-6)))
            rows.append(dict(source_row=len(rows)+1, pdf_page=page, raw_away=away,
                             raw_home=home, away_abbreviation=away_code, home_abbreviation=home_code,
                             away_spread=a, home_spread=h, locked_total=over,
                             displayed_kickoff=f'{day} {clock}', source_kickoff_utc=local.astimezone(timezone.utc).isoformat()))
    if len(rows) != 11 or len({(r['raw_away'], r['raw_home']) for r in rows}) != 11:
        raise ValueError('exactly 11 unique matchups required')
    if len({t for r in rows for t in (r['raw_away'], r['raw_home'])}) != 22:
        raise ValueError('duplicate team on weekly board')
    return rows


def load_capture(folder: Path = CAPTURE) -> tuple[dict, dict, dict]:
    manifest = json.loads((folder/'capture-manifest.json').read_bytes())
    if manifest['season'] != 2026 or manifest['week'] != 14 or manifest['feature_cutoff'] != {'season': 2026, 'end_week': 13}:
        raise ValueError('Week 14 prior-week cutoff required')
    records = unique(manifest['records'], 'name')
    expected = {name: (endpoint, parameters) for name, endpoint, parameters in SPECS}
    if set(records) != set(expected) or manifest['status'] != 'CAPTURED_REQUIRES_RECONCILIATION':
        raise ValueError('incomplete provider custody')
    for name, (endpoint, parameters) in expected.items():
        if records[name]['endpoint'] != endpoint or records[name]['parameters'] != parameters:
            raise ValueError('provider request specification changed')
    data = {key: read_payload(folder, value) for key, value in records.items()}
    if records['cfbd-prior-season-advanced']['parameters'] != {'year':2026,'endWeek':13,'excludeGarbageTime':'true'}:
        raise ValueError('feature request contamination')
    return manifest, records, data


def reconcile(rows: list[dict], data: dict, as_of: datetime) -> tuple[list[dict], list[dict]]:
    teams = unique(data['cfbd-all-teams'], 'id')
    resolver = CanonicalTeamResolver(sorted({t['school'] for t in teams.values()}), DEFAULT_TEAM_ALIASES)
    games = {gid: g for gid, g in unique(data['cfbd-games-all'], 'id').items()
             if g['season'] == 2026 and g['week'] == 14}
    events = {}
    for key in ('espn-schedule', 'espn-fcs-schedule'):
        espn = data[key]
        if espn['season'] != {'type': 2, 'year': 2026} or espn['week']['number'] != 14:
            raise ValueError('ESPN season/week conflict')
        for gid, event in unique(espn['events'], 'id').items():
            if gid in events and events[gid] != event:
                raise ValueError('conflicting ESPN cross-classification event')
            events[gid] = event
    matched = []
    for raw in rows:
        names = {}
        for side in ('away', 'home'):
            resolved = resolver.resolve('SplashSports', raw['raw_'+side])
            if resolved.status != 'resolved':
                raise ValueError('unrecognized team: '+raw['raw_'+side])
            names[side] = resolved.canonical_name
        choices = [g for g in games.values() if {g['homeTeam'],g['awayTeam']} == set(names.values())]
        if len(choices) != 1:
            raise ValueError('missing/ambiguous/reversed provider matchup: '+str(names))
        g = choices[0]
        if str(g['id']) not in events:
            raise ValueError('missing ESPN schedule game')
        event = events[str(g['id'])]
        if len(event['competitions']) != 1:
            raise ValueError('ambiguous ESPN competition')
        c = event['competitions'][0]
        reversed_order = g['homeTeam'] != names['home']
        if reversed_order and not (g['neutralSite'] and c.get('neutralSite')):
            raise ValueError('reversed source matchup requires both neutral-site confirmations')
        sides = unique(c['competitors'], 'homeAway')
        if set(sides) != {'home', 'away'} or any(str(g[s+'Id']) != str(sides[s]['team']['id']) for s in sides):
            raise ValueError('provider orientation/identity conflict')
        if any(teams[str(g[s+'Id'])]['school'] != g[s+'Team'] for s in sides):
            raise ValueError('canonical provider registry conflict')
        times = {timestamp(x) for x in (g['startDate'], c['date'], raw['source_kickoff_utc'])}
        issues = [] if len(times) == 1 else ['KICKOFF_DIFFERENCE_PRESERVE_SOURCE']
        elapsed = min(times) <= as_of or g['completed'] or c['status']['type']['state'] != 'pre'
        if not elapsed and (g['homePoints'] is not None or g['awayPoints'] is not None):
            raise ValueError('upcoming score contamination')
        if g['startTimeTBD']:
            issues.append('KICKOFF_TBD')
        matched.append(dict(**raw, game_id=g['id'], away=g['awayTeam'], home=g['homeTeam'], away_id=g['awayId'], home_id=g['homeId'],
                            provider_raw_home=raw['raw_away'] if reversed_order else raw['raw_home'],
                            provider_raw_away=raw['raw_home'] if reversed_order else raw['raw_away'],
                            provider_home_spread=-raw['home_spread'] if reversed_order else raw['home_spread'],
                            orientation='REVERSED_NEUTRAL_SITE_TEAM_HANDICAPS_PRESERVED' if reversed_order else 'SOURCE_MATCHES_PROVIDER',
                            away_classification=g['awayClassification'], home_classification=g['homeClassification'], neutral_site=g['neutralSite'],
                            provider_kickoff_utc=g['startDate'], espn_kickoff_utc=c['date'],
                            status='ELAPSED_NO_PROSPECTIVE_FORECAST' if elapsed else ('BLOCKED_PROVIDER_CONFLICT' if issues else 'UPCOMING'),
                            issues=';'.join(issues)))
    if len({r['game_id'] for r in matched}) != 11:
        raise ValueError('duplicate provider game')
    included = {r['game_id'] for r in matched}
    extras = [dict(game_id=g['id'], away=g['awayTeam'], home=g['homeTeam'], kickoff_utc=g['startDate'],
                   classification=f"{g['awayClassification']}_vs_{g['homeClassification']}",
                   status='NOT_DISPLAYED_ON_ORIGINAL_11_GAME_PDF_NO_CONTEST_LINE')
              for g in games.values() if g['id'] not in included]
    return matched, extras


def csv_bytes(rows: list[dict]) -> bytes:
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader(); writer.writerows(rows)
    return stream.getvalue().encode()


def build() -> dict[str, bytes]:
    if digest((SOURCE/'original.pdf').read_bytes()) != PDF_SHA:
        raise ValueError('original PDF checksum changed')
    receipt = json.loads((SOURCE/'receipt.json').read_bytes())
    if receipt['sha256'] != PDF_SHA or receipt['displayed_print_time'] != '2026-12-01T15:30:00-06:00':
        raise ValueError('source receipt contradiction')
    pages = json.loads((SOURCE/'extracted-pages.json').read_bytes())
    rows = parse_pages(pages)
    manifest, records, data = load_capture()
    as_of = max(timestamp(r['received_at_utc']) for r in records.values())
    reconciled, extras = reconcile(rows, data, as_of)
    outputs = {'contest-lines.csv': csv_bytes(rows), 'provider-reconciliation.csv': csv_bytes(reconciled),
               'scheduled-games-not-on-pdf.json': serialized(extras)}
    report = dict(version='week14-source-v1', source='SplashSports', season=2026, week=14,
                  source_timestamp=receipt['displayed_print_time'], source_timestamp_kind='PDF_PRINT_TIME_NOT_MODEL_FORECAST',
                  actual_recovery_timestamp=receipt['recovered_at_utc'], pdf_sha256=PDF_SHA,
                  extracted_text_sha256=digest((SOURCE/'extracted-pages.json').read_bytes()),
                  receipt_sha256=digest((SOURCE/'receipt.json').read_bytes()),
                  provider_manifest_sha256=digest((CAPTURE/'capture-manifest.json').read_bytes()),
                  eligibility_as_of_utc=as_of.isoformat(), game_count=11, ats_count=11, totals_count=11,
                  canonical_matches=11, duplicate_games=0, unresolved_teams=0,
                  kickoff_differences=sum(bool(r['issues']) for r in reconciled),
                  elapsed_games=sum(r['status'].startswith('ELAPSED') for r in reconciled),
                  upcoming_games=sum(r['status']=='UPCOMING' for r in reconciled),
                  additional_provider_games=len(extras),
                  visual_validation='All two original PDF pages inspected; all 11 names, signed spreads, paired totals and displayed kickoffs checked.',
                  calibrated_cross_market_probabilities_available=False, policy='v2.8 unchanged',
                  files={name:digest(raw) for name,raw in outputs.items()})
    outputs['manifest.json'] = serialized(report)
    return outputs


def main(verify: bool = False) -> None:
    outputs = build()
    if verify:
        if {p.name for p in OUT.iterdir()} != set(outputs):
            raise ValueError('frozen source file coverage')
        for name, raw in outputs.items():
            if (OUT/name).read_bytes() != raw:
                raise ValueError('frozen source changed: '+name)
    else:
        OUT.mkdir(exist_ok=False)
        for name,raw in outputs.items():
            with (OUT/name).open('xb') as stream:
                stream.write(raw)
    print(outputs['manifest.json'].decode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--verify', action='store_true')
    main(parser.parse_args().verify)
