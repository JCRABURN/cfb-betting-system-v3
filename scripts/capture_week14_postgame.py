"""Append-only Week 14 final-score and game-path capture. Never writes forecasts."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import requests

from scripts.capture_week6_core import _key
from scripts.week14_audit_inputs import EVIDENCE, schedule, SOURCE_COMMIT, MANIFEST_SHA


ROOT = Path(__file__).resolve().parents[1]
PARENT = EVIDENCE
BOARD = ROOT / "data/ingest/2026-week14-splashsports/frozen-v1/provider-reconciliation.csv"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/football/college-football/"
CFBD = "https://api.collegefootballdata.com"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def capture(output: Path) -> dict:
    output = output.resolve()
    if not output.is_relative_to(PARENT) or output == PARENT or output.exists():
        raise ValueError("requires a new evidence directory")
    board = schedule()
    ids = sorted(row["game_id"] for row in board)
    if len(ids) != 11 or len(set(ids)) != 11:
        raise ValueError("requires 11 unique reconciled games")
    if any(datetime.fromisoformat(row["source_kickoff_utc"]) >= datetime.now(timezone.utc) for row in board):
        raise ValueError("slate has not elapsed")
    key = _key()
    output.mkdir(parents=True, exist_ok=False)
    specs = [("espn-scoreboard", "ESPN", ESPN + "scoreboard",
              dict(year=2026, week=14, seasontype=2, groups=80, limit=300))]
    specs += [("espn-fcs-scoreboard", "ESPN", ESPN + "scoreboard", dict(year=2026,week=14,seasontype=2,groups=81,limit=300))]
    specs += [("espn-" + gid, "ESPN", ESPN + "summary", dict(event=gid)) for gid in ids]
    specs += [("cfbd-" + name, "CFBD", CFBD + endpoint,
               dict(year=2026, week=14, seasonType="regular"))
              for name, endpoint in [("games", "/games"), ("team-stats", "/games/teams"),
                                     ("player-stats", "/games/players"), ("advanced", "/stats/game/advanced"),
                                     ("drives", "/drives"),
                                     ("plays", "/plays"), ("lines", "/lines")]]

    specs = [(n, p, u, dict(params, excludeGarbageTime="false") if n == "cfbd-advanced" else params)
             for n, p, u, params in specs]

    def fetch(spec: tuple[str, str, str, dict]) -> dict:
        name, provider, url, params = spec
        row = dict(name=name, provider=provider, endpoint=url, parameters=params,
                   requested_at_utc=utc_now(), parser_version="week14-postgame-capture-v1")
        headers = {"User-Agent": "CFB-Forensic-Audit/1.0"}
        if provider == "CFBD":
            headers["Authorization"] = "Bearer " + key
        try:
            response = requests.get(url, params=params, headers=headers, timeout=90)
            raw = response.content
            packed = gzip.compress(raw, mtime=0)
            with (output / (name + ".json.gz")).open("xb") as stream:
                stream.write(packed)
            try:
                data = json.loads(raw)
                status = "CAPTURED" if response.status_code == 200 else "HTTP_ERROR"
            except ValueError:
                data, status = None, "INVALID_JSON"
            row.update(received_at_utc=utc_now(), resolved_url=response.url,
                       http_status=response.status_code, raw_sha256=digest(raw),
                       raw_bytes=len(raw), stored_sha256=digest(packed),
                       path=name + ".json.gz", status=status,
                       records=len(data) if isinstance(data, list) else None)
        except requests.RequestException as exc:
            row.update(received_at_utc=utc_now(), status="REQUEST_FAILED",
                       error_type=type(exc).__name__)
        return row

    with ThreadPoolExecutor(max_workers=6) as executor:
        records = list(executor.map(fetch, specs))
    required = {"espn-scoreboard", "espn-fcs-scoreboard", "cfbd-games"} | {"espn-" + gid for gid in ids}
    failures = [row["name"] for row in records if row["name"] in required and row["status"] != "CAPTURED"]
    manifest = dict(version="week14-postgame-capture-v1", captured_at_utc=utc_now(),
                    source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                    capture_code_sha256_lf=digest(Path(__file__).read_bytes().replace(b"\r\n", b"\n")),
                    pregame_source_commit=SOURCE_COMMIT, pregame_inventory_sha256=MANIFEST_SHA,
                    season=2026, week=14, required_game_ids=ids,
                    records=records, required_failures=failures,
                    optional_failures=[r["name"] for r in records if r["name"] not in required and r["status"] != "CAPTURED"],
                    status="INCOMPLETE" if failures else "CAPTURED_REQUIRES_RECONCILIATION",
                    postgame_only=True, prediction_or_database_writes=False,
                    closing_lines_qualification="POSTGAME_LABELS_NOT_TIMESTAMP_QUALIFIED_PREGAME_QUOTES")
    with (output / "capture-manifest.json").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return dict(output=str(output), requests=len(records), failures=failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(capture(parser.parse_args().output)))
