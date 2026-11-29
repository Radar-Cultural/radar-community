#!/usr/bin/env python3
"""Verify a frozen Radar artifact without extracting or executing its contents."""

import argparse
import hashlib
import json
import re
import tarfile
from pathlib import Path, PurePosixPath


class ArtifactError(Exception):
    pass


def safe_path(name):
    path = PurePosixPath(name)
    if (
        not name
        or name != path.as_posix()
        or path.is_absolute()
        or any(part in ('.', '..') for part in path.parts)
    ):
        raise ArtifactError('Invalid artifact member path')
    return path


def verify_snapshot(archive_path, manifest_path, expected_sha256):
    if not re.fullmatch(r'[0-9a-f]{64}', expected_sha256):
        raise ArtifactError('Expected SHA256 is required')
    with Path(archive_path).open('rb') as archive:
        actual_hash = hashlib.file_digest(archive, 'sha256').hexdigest()
    if actual_hash != expected_sha256:
        raise ArtifactError('Artifact SHA256 differs')
    with Path(manifest_path).open('rb') as source:
        encoded = source.read(16 * 1024 * 1024 + 1)
    if len(encoded) > 16 * 1024 * 1024:
        raise ArtifactError('Manifest is too large')
    manifest = json.loads(encoded)
    if manifest.get('version') != 1 or not isinstance(manifest.get('files'), dict):
        raise ArtifactError('Unsupported manifest')
    expected = manifest['files']
    directories = set()
    for name, record in expected.items():
        path = safe_path(name)
        if not (name.startswith('backend/') or name.startswith('frontend/dist/')):
            raise ArtifactError('Unexpected artifact root')
        if (
            not isinstance(record, dict)
            or not re.fullmatch(r'[0-9a-f]{64}', str(record.get('sha256', '')))
            or type(record.get('size')) is not int
            or record['size'] < 0
            or record.get('mode') not in (0o444, 0o555)
        ):
            raise ArtifactError('Invalid file record')
        directories.update(parent.as_posix() for parent in path.parents if parent.as_posix() != '.')
    seen = set()
    with tarfile.open(archive_path, 'r|gz') as archive:
        for member in archive:
            name = member.name
            safe_path(name)
            if name in seen:
                raise ArtifactError('Duplicate artifact member')
            seen.add(name)
            if member.isdir():
                if name not in directories:
                    raise ArtifactError('Unexpected artifact directory')
                continue
            if not member.isreg():
                raise ArtifactError('Artifact contains a link or special file')
            if name == 'manifest.json':
                if member.size != len(encoded) or archive.extractfile(member).read() != encoded:
                    raise ArtifactError('Embedded manifest differs')
                continue
            record = expected.get(name)
            if record is None or member.size != record['size'] or member.mode != record['mode']:
                raise ArtifactError('Artifact content differs from manifest')
            with archive.extractfile(member) as content:
                if hashlib.file_digest(content, 'sha256').hexdigest() != record['sha256']:
                    raise ArtifactError('Artifact file SHA256 differs')
    if seen != set(expected) | directories | {'manifest.json'}:
        raise ArtifactError('Artifact is missing manifest content')
    return {
        'ok': True,
        'files': len(expected),
        'archive_sha256': actual_hash,
        'manifest_sha256': hashlib.sha256(encoded).hexdigest(),
        'release_id': manifest.get('release_id'),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--expected-sha256', required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(verify_snapshot(args.archive, args.manifest, args.expected_sha256)))
    except (ArtifactError, OSError, ValueError, TypeError, tarfile.TarError) as error:
        print(json.dumps({'ok': False, 'error': type(error).__name__}))
        raise SystemExit(1) from None
