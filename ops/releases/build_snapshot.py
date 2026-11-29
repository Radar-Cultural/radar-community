#!/usr/bin/env python3
"""Package a consistent Radar source/build snapshot without Git or local secrets."""

import argparse
import hashlib
import json
import os
import re
import stat
import tarfile
import tempfile
from datetime import UTC, datetime
from pathlib import Path


class SnapshotError(Exception):
    pass


EXCLUDED_DIRECTORIES = {
    '.git',
    '.venv',
    'venv',
    '__pycache__',
    '.pytest_cache',
    '.ruff_cache',
    '.mypy_cache',
    '.aws',
    '.ssh',
    '.codex',
    '.agents',
    'node_modules',
    'staticfiles',
    'backups',
    'logs',
    'media',
    'uploads',
}
EXCLUDED_NAMES = {'credentials.json', 'secrets.json', 'service-account.json', '.coverage'}
EXCLUDED_SUFFIXES = (
    '.pyc',
    '.pyo',
    '.pem',
    '.key',
    '.p12',
    '.pfx',
    '.sqlite3',
    '.sqlite',
    '.db',
    '.dump',
    '.backup',
    '.bak',
    '.log',
)
PRIVATE_KEY = re.compile(rb'-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----')


def excluded(name):
    lowered = name.casefold()
    return (
        lowered in EXCLUDED_DIRECTORIES
        or lowered in EXCLUDED_NAMES
        or lowered.startswith('.env')
        or '.private.' in lowered
        or lowered.endswith(EXCLUDED_SUFFIXES)
        or re.search(r'\.(?:sqlite3?|db)(?:-|\.)', lowered) is not None
    )


def inventory(root):
    files = {}
    for current, directories, names in os.walk(root, followlinks=False):
        current = Path(current)
        for name in list(directories):
            if excluded(name):
                directories.remove(name)
            elif (current / name).is_symlink():
                raise SnapshotError('Selected source contains a symlink directory')
        for name in names:
            if excluded(name):
                continue
            path = current / name
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode):
                raise SnapshotError('Selected source contains a nonregular file')
            files[path.relative_to(root).as_posix()] = path
    return files


def identity(info):
    return (
        info.st_dev,
        info.st_ino,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
        stat.S_IMODE(info.st_mode),
    )


def read_record(path, destination=None):
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(path, flags)
    digest = hashlib.sha256()
    with os.fdopen(fd, 'rb') as source:
        before = source.fileno()
        metadata = os.fstat(before)
        if not stat.S_ISREG(metadata.st_mode):
            raise SnapshotError('Selected source is not a regular file')
        previous = b''
        for block in iter(lambda: source.read(1024 * 1024), b''):
            if PRIVATE_KEY.search(previous + block):
                raise SnapshotError('Private key material found in selected source')
            previous = block[-128:]
            digest.update(block)
            if destination is not None:
                destination.write(block)
        if identity(metadata) != identity(os.fstat(before)):
            raise SnapshotError('Source changed during reading')
    if identity(metadata) != identity(path.lstat()):
        raise SnapshotError('Source was replaced during reading')
    return {
        'sha256': digest.hexdigest(),
        'size': metadata.st_size,
        'mode': 0o555 if metadata.st_mode & 0o111 else 0o444,
        '_identity': identity(metadata),
    }


def source_records(roots):
    records = {}
    files = {}
    for prefix, root in roots.items():
        for relative, path in inventory(root).items():
            key = prefix + '/' + relative
            files[key] = path
            records[key] = read_record(path)
    return records, files


def build_snapshot(repository, output, release_id):
    repository, output = Path(repository).resolve(), Path(output).resolve()
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,79}', release_id):
        raise SnapshotError('Invalid release identifier')
    for marker in (
        'backend/manage.py',
        'backend/radar_api/settings.py',
        'frontend/package.json',
        'frontend/dist/index.html',
    ):
        if not (repository / marker).is_file():
            raise SnapshotError('Repository/build marker missing')
    roots = {'backend': repository / 'backend', 'frontend/dist': repository / 'frontend/dist'}
    if any(root.is_symlink() or not root.is_dir() for root in roots.values()):
        raise SnapshotError('Selected roots must be real directories')
    if any(root == output or root in output.parents for root in roots.values()):
        raise SnapshotError('Output cannot be inside selected source roots')
    output.mkdir(parents=True, exist_ok=True)
    target = output / (release_id + '.tar.gz')
    manifest_target = output / (release_id + '.manifest.json')
    if target.exists() or manifest_target.exists():
        raise SnapshotError('Refusing to overwrite an existing release')
    initial, files = source_records(roots)
    with tempfile.TemporaryDirectory(prefix=release_id + '-', dir=output) as temporary:
        stage = Path(temporary) / 'release'
        stage.mkdir()
        for key, source in files.items():
            destination = stage / key
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open('xb') as copied:
                record = read_record(source, copied)
            if record != initial[key]:
                raise SnapshotError('Source changed after initial hash')
            destination.chmod(record['mode'])
        final, _files = source_records(roots)
        if initial != final:
            raise SnapshotError('Source tree changed during snapshot creation')
        manifest = {
            'version': 1,
            'release_id': release_id,
            'created_at': datetime.now(UTC).isoformat(),
            'files': {
                key: {k: v for k, v in record.items() if not k.startswith('_')}
                for key, record in sorted(initial.items())
            },
        }
        encoded = (json.dumps(manifest, sort_keys=True, indent=2) + '\n').encode()
        (stage / 'manifest.json').write_bytes(encoded)
        for key, record in manifest['files'].items():
            if read_record(stage / key)['sha256'] != record['sha256']:
                raise SnapshotError('Staged snapshot does not match its manifest')
        partial = Path(temporary) / 'archive.tar.gz'

        def public_metadata(member):
            member.uid = member.gid = 0
            member.uname = member.gname = ''
            member.mtime = 0
            member.pax_headers = {}
            return member

        with tarfile.open(partial, 'w:gz') as archive:
            for path in sorted(stage.rglob('*')):
                archive.add(
                    path,
                    arcname=path.relative_to(stage).as_posix(),
                    recursive=False,
                    filter=public_metadata,
                )
        # Link publishes without overwriting a concurrently created release.
        os.link(partial, target)
        try:
            fd = os.open(manifest_target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, 'wb') as file:
                file.write(encoded)
        except BaseException:
            target.unlink()
            raise
    target.chmod(0o444)
    archive_hash = read_record(target)['sha256']
    return {
        'release_id': release_id,
        'files': len(manifest['files']),
        'archive_sha256': archive_hash,
        'manifest_sha256': hashlib.sha256(encoded).hexdigest(),
        'archive': str(target),
        'manifest': str(manifest_target),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--release-id', required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(build_snapshot(args.repository, args.output, args.release_id)))
    except (SnapshotError, OSError) as error:
        print(json.dumps({'ok': False, 'error': type(error).__name__}))
        raise SystemExit(1) from None
