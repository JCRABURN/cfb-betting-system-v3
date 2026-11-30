"""Pinned, read-only Week 13 pregame evidence; no captured code is executed."""
from __future__ import annotations

import csv
import io
import json
import tarfile
from functools import lru_cache
from pathlib import Path

from scripts.week10_audit_sources import sha

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'outputs/2026-week13-postgame-evidence'
OUT = ROOT / 'outputs/2026-week13-postgame-audit/v1'
BOARD = 'outputs/2026-week13-prospective/'
SOURCE = 'data/ingest/2026-week13-splashsports/'
SOURCE_COMMIT = '9ccb0eeb9238176312b987098bc220451101e000'
MANIFEST_SHA = 'e72a27d94061657bde883a6cff4b85f5d37c88d21d46fed5ad9d17daeceaa097'
ARCHIVE_SHA = '26edb76b52bda12c8968560cce8013e6f50305ee21ed2e885d60abaf501a7080'


@lru_cache(maxsize=1)
def source_files() -> dict[str, bytes]:
    raw = (EVIDENCE / 'pr57-source-manifest.json').read_bytes()
    if sha(raw) != MANIFEST_SHA:
        raise ValueError('Pregame inventory changed')
    manifest = json.loads(raw)
    packed = (EVIDENCE / 'pr57-source.tar.gz').read_bytes()
    if manifest['commit'] != SOURCE_COMMIT or sha(packed) != ARCHIVE_SHA or manifest['archive_sha256'] != ARCHIVE_SHA:
        raise ValueError('Pregame archive custody failure')
    result = {}
    with tarfile.open(fileobj=io.BytesIO(packed), mode='r:gz') as archive:
        for member in archive.getmembers():
            if member.isdir():
                continue
            if not member.isfile() or member.name in result or member.name not in manifest['files_sha256']:
                raise ValueError('Unexpected archive member')
            result[member.name] = archive.extractfile(member).read()
    if {p: sha(b) for p, b in result.items()} != manifest['files_sha256']:
        raise ValueError('Pregame source member changed')
    seal = json.loads(result[BOARD + 'week13_artifact_checksums.json'])
    if len(seal['files']) != 40 or any(sha(result[BOARD + p]) != digest for p, digest in seal['files'].items()):
        raise ValueError('Pregame sealed output mismatch')
    return result


def source_json(name: str):
    return json.loads(source_files()[name])


def source_csv(name: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(source_files()[name].decode('utf-8-sig'))))


def board_csv(name: str) -> list[dict]:
    return source_csv(BOARD + 'week13_' + name + '.csv')


def schedule() -> list[dict]:
    return source_csv(SOURCE + 'frozen-v1/provider-reconciliation.csv')
