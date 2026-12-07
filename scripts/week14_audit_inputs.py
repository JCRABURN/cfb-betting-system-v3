"""Pinned, read-only Week 14 pregame evidence; no captured code is executed."""
from __future__ import annotations

import csv
import io
import json
import tarfile
from functools import lru_cache
from pathlib import Path

from scripts.week10_audit_sources import sha

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'outputs/2026-week14-postgame-evidence'
OUT = ROOT / 'outputs/2026-week14-postgame-audit/v1'
BOARD = 'outputs/2026-week14-prospective/'
SOURCE = 'data/ingest/2026-week14-splashsports/'
SOURCE_COMMIT = 'a29787aac86528fead7a81e2f478189010beb9ac'
MANIFEST_SHA = 'cc5f4f7401c9c14199d35e1472769cfda2ed38e61a7ec01aac7029bf3bfab1c1'
ARCHIVE_SHA = '81dff27946297a3564a62a61ff3065ff0231eac2ff06c96fd97d30f64247d55b'


@lru_cache(maxsize=1)
def source_files() -> dict[str, bytes]:
    raw = (EVIDENCE / 'pr59-source-manifest.json').read_bytes()
    if sha(raw) != MANIFEST_SHA:
        raise ValueError('Pregame inventory changed')
    manifest = json.loads(raw)
    packed = (EVIDENCE / 'pr59-source.tar.gz').read_bytes()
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
    seal = json.loads(result[BOARD + 'week14_initial_seal_manifest.json'])
    if len(seal['files']) != 43 or any(sha(result[BOARD + p]) != digest for p, digest in seal['files'].items()):
        raise ValueError('Pregame sealed output mismatch')
    return result


def source_json(name: str):
    return json.loads(source_files()[name])


def source_csv(name: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(source_files()[name].decode('utf-8-sig'))))


def board_csv(name: str) -> list[dict]:
    return source_csv(BOARD + 'week14_' + name + '.csv')


def schedule() -> list[dict]:
    return source_csv(SOURCE + 'frozen-v1/provider-reconciliation.csv')
