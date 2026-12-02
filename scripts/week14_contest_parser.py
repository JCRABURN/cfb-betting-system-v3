"""Week 14 mixed contest intake; preserve the general parser's strict FBS contract.

This scoped parser retains the existing game field validation and custody format,
while explicitly accepting the reconciled PDF's FBS and FCS classifications.
The complete target batch is independently matched to CFBD and ESPN before use.
"""
from collections.abc import Mapping
import sqlite3
from ingestion import CanonicalTeamResolver, IngestionRequest, payload_sha256
from ingestion.custody import RecordRejected
from operations.providers import (CfbdGamesParser, ParsedGameRecord, _record_integer,
    _resolved, _record_utc, _utc, _record_bool, _record_sha)

class Week14ContestGamesParser(CfbdGamesParser):
    version = "cfbd_week14_contest_games_v1"

    def parse(
        self,
        conn: sqlite3.Connection,
        resolver: CanonicalTeamResolver,
        provider: str,
        request: IngestionRequest,
        record_index: int,
        record: Mapping[str, object],
    ) -> ParsedGameRecord:
        if provider != "collegefootballdata" or request.data_type != "game_status":
            raise RecordRejected(
                "malformed_record", "CFBD games require game_status custody"
            )
        game_id = _record_integer(record.get("id"), "id", 1)
        season = _record_integer(record.get("season"), "season", 1869)
        week = _record_integer(record.get("week"), "week", 0)
        if (
            season != request.request_parameters.get("year")
            or week != request.request_parameters.get("week")
            or request.request_parameters.get("classification") != "source_contest_all"
            or season != 2026 or week != 14
            or record.get("homeClassification") not in ("fbs", "fcs")
            or record.get("awayClassification") not in ("fbs", "fcs")
        ):
            raise RecordRejected(
                "conflicting_game_mapping",
                "CFBD game conflicts with requested Week 14 source-contest FBS/FCS classification",
            )
        home = _resolved(resolver.resolve(provider, record.get("homeTeam")), "home")
        away = _resolved(resolver.resolve(provider, record.get("awayTeam")), "away")
        if home == away:
            raise RecordRejected("conflicting_game_mapping", "teams resolve identically")
        start = _record_utc(record.get("startDate"), "startDate")
        requested_at = _utc(request.requested_at, "requested_at")
        home_points = record.get("homePoints")
        away_points = record.get("awayPoints")
        if (home_points is None) != (away_points is None):
            raise RecordRejected("malformed_record", "scores must be supplied together")
        if home_points is not None:
            home_points = _record_integer(home_points, "homePoints", 0)
            away_points = _record_integer(away_points, "awayPoints", 0)
        completed_value = record.get("completed", home_points is not None)
        completed = _record_bool(completed_value, "completed")
        if completed and home_points is None:
            raise RecordRejected("malformed_record", "completed game requires final scores")
        raw_sha = _record_sha(record)
        return ParsedGameRecord(
            record_index=record_index,
            provider_record_id=str(game_id),
            record_key=payload_sha256(
                {
                    "parser": self.version,
                    "game_id": game_id,
                    "requested_at": requested_at.isoformat(),
                    "raw_record_sha256": raw_sha,
                }
            ),
            observed_at=requested_at,
            parser_version=self.version,
            raw_record_sha256=raw_sha,
            game_id=game_id,
            season=season,
            week=week,
            home_team=home,
            away_team=away,
            start_date=start.isoformat(),
            season_type=(
                str(record.get("seasonType")).strip()
                if record.get("seasonType") is not None
                else None
            ),
            venue=(
                str(record.get("venue")).strip()
                if record.get("venue") is not None
                else None
            ),
            neutral_site=_record_bool(record.get("neutralSite", False), "neutralSite"),
            conference_game=_record_bool(
                record.get("conferenceGame", False), "conferenceGame"
            ),
            home_points=home_points,
            away_points=away_points,
            completed=completed,
        )
